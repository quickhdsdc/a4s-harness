"""Build an online-install bundle using Python packaging, with no checkout data."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


def main() -> None:
    package = Path(__file__).resolve().parents[1]
    repo = package.parent
    destination = package / "dist" / "bundle"
    if destination.exists():
        raise SystemExit(f"Preserving existing bundle: {destination}. Move it before rebuilding.")
    destination.mkdir(parents=True)
    for source in (repo, package):
        subprocess.run(
            [sys.executable, "-m", "build", "--wheel", "--outdir", str(destination), str(source)],
            check=True,
        )
    for wheel in destination.glob("*.whl"):
        with zipfile.ZipFile(wheel) as archive:
            for name in archive.namelist():
                parts = Path(name).parts
                if (
                    any(part in {".env", ".git", "__pycache__"} for part in parts)
                    or any(part.startswith(".env.") for part in parts)
                    or not (name.startswith(("a4s/", "aas_agent/")) or ".dist-info/" in name)
                ):
                    raise SystemExit(f"Unexpected wheel member: {wheel.name}: {name}")
    for name in ("LICENSE", "LICENSING.md", "README.md", "README.zh-CN.md"):
        shutil.copyfile(package / name, destination / name)
    shutil.copytree(package / "examples", destination / "examples")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True,
    ).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=repo))
    metadata = {"source_revision": revision, "source_dirty": dirty, "sha256": {}}
    for path in sorted(destination.rglob("*")):
        if path.is_file():
            metadata["sha256"][path.relative_to(destination).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (destination / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    archive = shutil.make_archive(str(package / "dist" / "a4s-aas-agent-0.1.0"), "zip", destination)
    print(f"Bundle ready: {destination}")
    print(f"Shareable archive: {archive}")


if __name__ == "__main__":
    main()
