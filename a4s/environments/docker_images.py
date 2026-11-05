"""Select images from a Docker-save archive without importing unrelated tags."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tarfile


def _tag(value: str) -> str:
    return value if ":" in value.rsplit("/", 1)[-1] or "@" in value else value + ":latest"


def select_archive_images(archive: Path, destination: Path, requested, aliases=None):
    """Write only requested configs/layers and tags; never extract archive paths."""
    aliases = aliases or {}
    manifest = None
    with tarfile.open(archive, "r|*") as source:
        for member in source:
            if member.name == "manifest.json":
                manifest = json.load(source.extractfile(member))
                break
    if not isinstance(manifest, list):
        raise ValueError("Expected a Docker-save archive with manifest.json")
    selected = []
    restored = []
    for image in requested:
        choices = {_tag(image), *(_tag(t) for t in aliases.get(image, []))}
        entry = next(
            (row for row in manifest if choices.intersection(map(_tag, row.get("RepoTags", [])))),
            None,
        )
        if entry:
            selected.append({**entry, "RepoTags": [_tag(image)]})
            restored.append(image)
    if not selected:
        return []
    required = {row["Config"] for row in selected}
    required.update(layer for row in selected for layer in row["Layers"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(".partial")
    try:
        with tarfile.open(archive, "r|*") as source, tarfile.open(partial, "w") as output:
            for member in source:
                if member.name in required:
                    if not member.isfile():
                        raise ValueError("An image config/layer is not a regular file")
                    output.addfile(member, source.extractfile(member))
                    required.remove(member.name)
            if required:
                raise ValueError("Docker image archive is incomplete")
            payload = json.dumps(selected).encode()
            member = tarfile.TarInfo("manifest.json")
            member.size = len(payload)
            output.addfile(member, io.BytesIO(payload))
        partial.replace(destination)
        return restored
    except Exception:
        partial.unlink(missing_ok=True)
        raise
