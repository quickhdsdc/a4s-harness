"""Run the installed CLI without a shell; policy is checked before execution."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import uuid

from a4s.aasctl.__main__ import build_parser

# An explicit list fails closed when the underlying CLI grows. Local cache/plan
# writes are allowed in read-only mode; repository mutations require opt-in.
READ = {
    "cmd_shell_list", "cmd_shell_show", "cmd_sm_list", "cmd_sm_tree",
    "cmd_el_ls", "cmd_el_show", "cmd_get", "cmd_smt_list", "cmd_smt_show",
    "cmd_smt_diff", "cmd_validate", "cmd_index", "cmd_find", "cmd_match",
}
WRITE = {
    "cmd_shell_create", "cmd_shell_delete", "cmd_shell_attach", "cmd_shell_detach",
    "cmd_sm_create", "cmd_sm_delete", "cmd_sm_repair", "cmd_el_add", "cmd_el_rm",
    "cmd_set", "cmd_smt_instantiate", "cmd_smt_author", "cmd_populate",
}


class Bridge:
    def __init__(self, workspace: Path, allow_writes: bool = False, timeout: int = 120):
        self.workspace = workspace.resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.allow_writes = allow_writes
        self.timeout = timeout
        self.lock = threading.Lock()

    def artifact_path(self, name: str) -> Path:
        path = (self.workspace / name).resolve()
        if not path.is_relative_to(self.workspace) or path == self.workspace:
            raise ValueError("Artifact path must be a file inside the configured workspace")
        return path

    def environment(self) -> dict[str, str]:
        env = dict(os.environ)
        env["A4S_ENV_FILE"] = str(Path(__file__).with_name("isolated.env"))
        env["A4S_INDEX_HOME"] = str(self.workspace / "indexes")
        env["PYTHONIOENCODING"] = "utf-8"
        return env

    def prepare(self, argv: list[str]) -> list[str]:
        if not argv or len(argv) > 200 or any(not isinstance(s, str) for s in argv):
            raise ValueError("Pass 1..200 argument strings, without the aas executable")
        # Help output has its own tool. Reject abbreviations accepted by argparse
        # by checking the parsed endpoint, and prohibit endpoint overrides here.
        output = io.StringIO()
        try:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                args = build_parser().parse_args(argv)
        except SystemExit as exc:
            raise ValueError(output.getvalue().strip() or "Use aas_help for help") from exc
        if args.endpoint is not None:
            raise ValueError("Configure A4S_AAS_ENDPOINT on the server; omit --endpoint")
        handler = args.func.__name__
        if handler not in READ | WRITE:
            raise ValueError("This integration supports AAS modeling only; operation/OPC access is excluded")
        # Optional source repositories are operator configuration too.
        if getattr(args, "from_endpoint", None):
            raise ValueError("Configure A4S_SMT_ENDPOINT on the server; omit --from-endpoint")
        mutates = handler in WRITE and not getattr(args, "dry_run", False)
        if handler == "cmd_sm_repair" and not args.apply:
            mutates = False
        if mutates and not self.allow_writes:
            raise ValueError("Repository writes are disabled; restart the server with --allow-writes")
        # Files consumed/produced by CLI commands stay in the shared workspace.
        for field in ("entities", "out", "plan", "structure", "index_home"):
            value = getattr(args, field, None)
            if value:
                self.artifact_path(value)
        return ["--json", *argv]

    def run(self, argv: list[str]) -> dict:
        with self.lock:
            prepared = self.prepare(argv)
            return self._run("a4s.aasctl", prepared)

    def batch(self, commands: list[list[str]]) -> dict:
        if not 1 <= len(commands) <= 50:
            raise ValueError("A batch must contain 1..50 commands")
        with self.lock:
            # Validate ALL commands before the first mutation. argparse's output
            # redirection is process-global, so parsing shares the execution lock.
            prepared = [self.prepare(command) for command in commands]
            results = []
            remaining = 60000
            for index, argv in enumerate(prepared):
                result = self._run("a4s.aasctl", argv)
                encoded = json.dumps(result, ensure_ascii=False)
                if len(encoded) > remaining:
                    target = self.workspace / f"result-{uuid.uuid4().hex}.json"
                    target.write_text(encoded, encoding="utf-8")
                    result = {
                        key: result[key] for key in ("ok", "exit_code", "timed_out", "state_uncertain")
                    } | {"result_artifact": target.name, "response_omitted": True}
                else:
                    remaining -= len(encoded)
                results.append({"index": index, "argv": commands[index], **result})
                if not result["ok"]:
                    break
        return {
            "ok": all(result["ok"] for result in results), "results": results,
            "not_run": len(commands) - len(results), "transactional": False,
        }

    def _run(self, module: str, argv: list[str]) -> dict:
        # Files, rather than PIPE buffers, bound RAM even for large CLI output.
        with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
            timed_out = False
            try:
                completed = subprocess.run(
                    [sys.executable, "-m", module, *argv], cwd=self.workspace,
                    env=self.environment(), stdin=subprocess.DEVNULL,
                    stdout=stdout, stderr=stderr, timeout=self.timeout, shell=False,
                )
                code = completed.returncode
            except subprocess.TimeoutExpired:
                timed_out, code = True, None
            stdout.seek(0)
            stderr.seek(0)
            raw = stdout.read(48001)
            error = stderr.read(8001)
            output_artifact = None
            if len(raw) > 48000:
                output_artifact = f"stdout-{uuid.uuid4().hex}.txt"
                stdout.seek(0)
                with (self.workspace / output_artifact).open("xb") as target:
                    import shutil
                    shutil.copyfileobj(stdout, target)
        truncated = len(raw) > 48000
        text = raw[:48000].decode("utf-8", errors="replace")
        data = None
        if not truncated:
            try:
                data = json.loads(text)
            except ValueError:
                pass
        # Some CLI commands report semantic failures in JSON with exit code 0.
        semantic_failure = isinstance(data, dict) and (
            data.get("ok") is False or bool(data.get("failures"))
            or bool(data.get("failed"))
            or (isinstance(data.get("cleanup"), dict) and bool(data["cleanup"].get("failed")))
        )
        return {
            "ok": code == 0 and not semantic_failure and not truncated, "exit_code": code,
            "data": data, "stdout": text if data is None else "",
            "stderr": error[:8000].decode("utf-8", errors="replace"),
            "truncated": truncated, "stderr_truncated": len(error) > 8000,
            "timed_out": timed_out,
            "state_uncertain": timed_out or truncated,
            "output_artifact": output_artifact,
        }
