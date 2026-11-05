"""Selective offline recovery preserves unrelated Docker tags and never extracts paths."""

import io
import json
import tarfile

import pytest

from a4s.environments.docker_images import select_archive_images


def archive_fixture(path, incomplete=False):
    rows = [
        {"RepoTags": ["postgres:17-alpine"], "Config": "db-config", "Layers": ["db-layer"]},
        {"RepoTags": ["saved-mes:v1"], "Config": "mes-config", "Layers": ["mes-layer"]},
        {"RepoTags": ["unrelated:latest"], "Config": "other-config", "Layers": ["other-layer"]},
    ]
    members = {name: name.encode() for row in rows for name in [row["Config"], *row["Layers"]]}
    members["manifest.json"] = json.dumps(rows).encode()
    members["../../must-not-extract"] = b"unrelated"
    if incomplete:
        del members["mes-layer"]
    with tarfile.open(path, "w:gz") as archive:
        for name, payload in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))


def test_restore_selects_only_missing_images_and_maps_reviewed_alias(tmp_path):
    archive, output = tmp_path / "images.tar.gz", tmp_path / "selected.tar"
    archive_fixture(archive)
    assert select_archive_images(
        archive, output, ["local-mes", "postgres:17-alpine"], {"local-mes": ["saved-mes:v1"]}
    ) == ["local-mes", "postgres:17-alpine"]
    with tarfile.open(output) as selected:
        assert set(selected.getnames()) == {
            "db-config",
            "db-layer",
            "mes-config",
            "mes-layer",
            "manifest.json",
        }
        manifest = json.load(selected.extractfile("manifest.json"))
        assert [row["RepoTags"] for row in manifest] == [
            ["local-mes:latest"],
            ["postgres:17-alpine"],
        ]
    assert not (tmp_path.parent / "must-not-extract").exists()


def test_incomplete_archive_leaves_no_loadable_partial_image(tmp_path):
    archive, output = tmp_path / "images.tar.gz", tmp_path / "selected.tar"
    archive_fixture(archive, incomplete=True)
    with pytest.raises(ValueError, match="incomplete"):
        select_archive_images(archive, output, ["saved-mes:v1"])
    assert not output.exists() and not output.with_suffix(".partial").exists()


def test_unknown_image_does_not_create_a_load_archive(tmp_path):
    archive, output = tmp_path / "images.tar.gz", tmp_path / "selected.tar"
    archive_fixture(archive)
    assert select_archive_images(archive, output, ["missing:v2"]) == []
    assert not output.exists()
