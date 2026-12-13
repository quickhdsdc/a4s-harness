"""Local stdio MCP server, sharing the installed AAS CLI implementation."""
from __future__ import annotations

import argparse
import json
import os
from importlib.resources import files
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .bridge import Bridge


def create_server(bridge: Bridge) -> FastMCP:
    server = FastMCP(
        "A4S AAS",
        instructions=(
            "AAS modeling with the aas CLI. Read aas_skill for dpp-generation or bulk-editing. "
            "Use aas_help to discover syntax, then aas_cli or aas_batch with argument arrays. "
            "Artifacts are on the server in its configured workspace. Batch writes are not atomic. "
            "This adapter does not run the A4S agent loop, its approval gate, or its ledger."
        ),
    )

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def aas_help(topic: list[str] | None = None) -> dict[str, Any]:
        """Discover CLI syntax and server policy; topic is e.g. ['smt','instantiate']."""
        from a4s.aasctl.__main__ import build_parser, command_synopsis
        import argparse

        parser = build_parser()
        for word in topic or []:
            choices = next(
                (action.choices for action in parser._actions
                 if isinstance(action, argparse._SubParsersAction)), {},
            )
            if word not in choices:
                raise ValueError(f"Unknown help topic: {word}")
            parser = choices[word]
        return {
            "help": parser.format_help(),
            "synopsis": command_synopsis() if not topic else [],
            "workspace": str(bridge.workspace), "allow_writes": bridge.allow_writes,
            "excluded": "Operation invocation and all OPC commands",
            "skills": ["dpp-generation", "bulk-editing"],
        }

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    def aas_cli(argv: list[str]) -> dict[str, Any]:
        """Run one AAS command. Omit 'aas' and --json. Example: ['shell','list']."""
        return bridge.run(argv)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    def aas_batch(commands: list[list[str]]) -> dict[str, Any]:
        """Run 1..50 AAS commands in order, stopping on failure. No rollback or transaction.

        Validate every command before starting. Inspect each result before retrying a partial batch.
        Delete list children in descending index order. Operation invocation is excluded.
        """
        return bridge.batch(commands)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def aas_skill(name: Literal["dpp-generation", "bulk-editing"]) -> str:
        """Read the workflow instructions, also available as installable Codex/Claude skills."""
        return files("aas_agent").joinpath("skills", name, "SKILL.md").read_text("utf-8")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False))
    def aas_artifact(
        action: Literal["read", "write"], path: str, content: str = "", offset: int = 0,
    ) -> dict[str, Any]:
        """Read/write UTF-8 workspace files (entities, plans, snapshots); paths are server-local.

        Reads return at most 24000 characters with the next offset. Writes create new files only.
        """
        target = bridge.artifact_path(path)
        with bridge.lock:
            if action == "write":
                if len(content) > 1_000_000:
                    raise ValueError("Write at most 1000000 characters per artifact")
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("x", encoding="utf-8") as stream:
                    stream.write(content)
                return {"path": str(target), "characters": len(content)}
            if offset < 0:
                raise ValueError("offset must be nonnegative")
            if target.stat().st_size > 10_000_000:
                raise ValueError("Artifact exceeds the 10 MB read limit; inspect locally")
            text = target.read_text("utf-8")
            end = min(len(text), offset + 24000)
            return {"content": text[offset:end], "next_offset": end, "truncated": end < len(text)}

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False))
    def aas_snapshot(submodel_id: str, output: str) -> dict[str, Any]:
        """Save a complete submodel JSON backup before bulk edits; does not mutate the repository.

        The CLI tree/ls views are bounded summaries, not complete element JSON. Read this artifact
        to select elements by type/value. Existing backup files are preserved.
        """
        from a4s.aasctl.client import BasyxClient, Endpoint

        target = bridge.artifact_path(output)
        with bridge.lock:
            with BasyxClient(Endpoint.from_env()) as client:
                snapshot = client.get_submodel(submodel_id)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("x", encoding="utf-8") as stream:
                json.dump(snapshot, stream, ensure_ascii=False, indent=2)
        return {"path": str(target), "submodel_id": submodel_id, "bytes": target.stat().st_size}

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False))
    def aas_extract(
        kind: Literal["pdf", "image", "text", "table"], source: str, output: str,
        intent: str = "", dpi: int = 200,
    ) -> dict[str, Any]:
        """Extract source-grounded entities into a new workspace file using a4s extract.

        Requires server-side model credentials and documents dependencies. Codex/Claude login
        does not supply credentials to this command. May send document content to that provider.
        """
        source_path = bridge.artifact_path(source)
        output_path = bridge.artifact_path(output)
        if not source_path.is_file():
            raise ValueError("Place the source document in the server workspace first")
        if not 50 <= dpi <= 600:
            raise ValueError("dpi must be between 50 and 600")
        argv = ["extract", f"--{kind}", str(source_path), "--out", str(output_path), "--dpi", str(dpi)]
        if intent:
            argv.extend(["--intent", intent])
        with bridge.lock:
            if output_path.exists():
                raise ValueError("Choose a new output filename; extraction preserves existing files")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            return bridge._run("a4s", argv)

    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="A4S AAS MCP server (local stdio)")
    parser.add_argument("--workspace", type=Path, required=True, help="artifact directory shared with the agent")
    parser.add_argument("--allow-writes", action="store_true", help="enable AAS repository mutations")
    parser.add_argument("--timeout", type=int, default=120, help="per-command timeout in seconds")
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    if not os.getenv("A4S_AAS_ENDPOINT"):
        parser.error("set A4S_AAS_ENDPOINT explicitly in the MCP server environment")
    create_server(Bridge(args.workspace, args.allow_writes, args.timeout)).run(transport="stdio")


if __name__ == "__main__":
    main()
