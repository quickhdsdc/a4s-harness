"""Install the bundled skills into a user-selected project, without overwrites."""
from __future__ import annotations

import argparse
from importlib.resources import files
from pathlib import Path


def install(project: Path, client: str) -> list[Path]:
    root = project.resolve() / (".agents" if client == "codex" else ".claude") / "skills"
    names = ("dpp-generation", "bulk-editing")
    targets = [root / f"aas-{name}" / "SKILL.md" for name in names]
    # Preflight both to avoid a routine conflict causing a partial installation.
    for target in targets:
        if target.parent.exists():
            raise FileExistsError(f"Skill directory already exists: {target.parent}")
    for name, target in zip(names, targets):
        target.parent.mkdir(parents=True)
        text = files("aas_agent").joinpath("skills", name, "SKILL.md").read_text("utf-8")
        target.write_text(text, encoding="utf-8")
    return targets


def main() -> None:
    parser = argparse.ArgumentParser(description="Install AAS skills into a Codex or Claude Code project")
    parser.add_argument("--client", choices=("codex", "claude"), required=True)
    parser.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    try:
        for path in install(args.project, args.client):
            print(path)
    except FileExistsError as exc:
        parser.exit(1, f"{exc}\nExisting skills were preserved.\n")


if __name__ == "__main__":
    main()
