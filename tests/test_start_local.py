"""Launcher checks are offline: never start services, Docker, browsers or models."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def launcher():
    path = Path(__file__).resolve().parents[1] / "scripts/start-local.py"
    spec = importlib.util.spec_from_file_location("start_local_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "url,allowed",
    [
        ("http://localhost:8081", True),
        ("http://127.0.0.1:8081/", True),
        ("http://example.com:8081", False),
        ("http://localhost:9999", False),
        ("http://user:pass@localhost:8081", False),
        ("http://localhost:8081/custom", False),
        ("http://localhost:8081?target=other", False),
    ],
)
def test_only_exact_local_deployment_can_be_started(launcher, url, allowed):
    assert launcher.local_endpoint(url, 8081) is allowed


def test_readonly_check_never_starts_anything(launcher, monkeypatch):
    monkeypatch.setattr(launcher, "configure", lambda: None)
    monkeypatch.setenv("A4S_AAS_ENDPOINT", "http://localhost:8081")
    monkeypatch.setattr(launcher, "aas_ready", lambda e: True)
    monkeypatch.setattr(launcher, "mes_ready", lambda e: True)
    monkeypatch.setattr(launcher, "backend_ready", lambda e: True)
    monkeypatch.setattr(launcher, "frontend_ready", lambda: True)
    monkeypatch.setattr(launcher, "select_backend", lambda *args: 8000)
    for name in ("launch", "start_compose"):
        monkeypatch.setattr(
            launcher, name, lambda *a, **k: pytest.fail("Read-only check mutated state")
        )
    assert launcher.main(["--check"]) == 0
    monkeypatch.setattr(launcher, "backend_ready", lambda e: False)
    assert launcher.main(["--check"]) == 1


def test_backend_probe_requires_expected_repository(launcher, monkeypatch):
    monkeypatch.setattr(
        launcher,
        "fetch",
        lambda url: SimpleNamespace(
            status_code=200, json=lambda: {"ok": True, "repository": "http://other:8081"}
        ),
    )
    assert not launcher.backend_ready("http://localhost:8081")


def test_frontend_must_use_the_selected_backend_port(launcher, monkeypatch):
    launcher.BACKEND = "http://localhost:8001"

    def fetch(url):
        return SimpleNamespace(
            status_code=200,
            text=(
                "Phone housing production"
                if "RecoveryWorkspace" in url
                else 'VITE_APP_BACKEND_URL: "http://localhost:8000"'
            ),
        )

    monkeypatch.setattr(launcher, "fetch", fetch)
    assert not launcher.frontend_ready()
    monkeypatch.setattr(
        launcher,
        "fetch",
        lambda url: SimpleNamespace(
            status_code=200,
            text='Phone housing production VITE_APP_BACKEND_URL: "http://localhost:8001"',
        ),
    )
    assert launcher.frontend_ready()


def test_workstation_check_does_not_require_or_probe_mes(launcher, monkeypatch):
    monkeypatch.setattr(launcher, "configure", lambda: None)
    monkeypatch.setenv("A4S_AAS_ENDPOINT", "http://localhost:8081")
    monkeypatch.setattr(launcher, "select_backend", lambda *args: 8000)
    monkeypatch.setattr(launcher, "aas_ready", lambda endpoint: True)
    monkeypatch.setattr(launcher, "backend_ready", lambda endpoint: True)
    monkeypatch.setattr(launcher, "frontend_ready", lambda: True)
    monkeypatch.setattr(
        launcher, "mes_ready", lambda endpoint: pytest.fail("Workstation does not need MES")
    )
    assert launcher.main(["--check", "--skip-mes"]) == 0


def test_dotenv_is_loaded_without_overriding_process_or_changing_file(
    launcher, monkeypatch, tmp_path
):
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("A4S_ENV_FILE", raising=False)
    monkeypatch.setenv("A4S_AAS_ENDPOINT", "http://explicit:8081")
    monkeypatch.delenv("A4S_LAUNCH_TEST", raising=False)
    monkeypatch.setenv("PATH", launcher.os.environ.get("PATH", ""))
    monkeypatch.setenv("PYTHONUTF8", "1")
    config = tmp_path / ".env"
    original = "A4S_AAS_ENDPOINT=http://file:8081\nA4S_LAUNCH_TEST=loaded\n"
    config.write_text(original, encoding="utf-8")
    launcher.configure()
    assert launcher.os.environ["A4S_AAS_ENDPOINT"] == "http://explicit:8081"
    assert launcher.os.environ["A4S_LAUNCH_TEST"] == "loaded"
    assert config.read_text(encoding="utf-8") == original
    launcher.os.environ.pop("A4S_LAUNCH_TEST")


def test_agent_mode_forwards_task_without_starting_services(launcher, monkeypatch):
    monkeypatch.setattr(launcher, "configure", lambda: None)
    seen = []
    monkeypatch.setattr("a4s.cli.main", lambda args: seen.append(args) or 0)
    monkeypatch.setattr(
        launcher, "fetch", lambda *a: pytest.fail("CLI mode must not start the web stack")
    )
    assert launcher.main(["--agent", "List the instances"]) == 0
    assert seen == [["run", "List the instances"]]


def test_missing_deployment_is_recreated_without_removing_volumes(launcher, monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.shutil, "which", lambda _: "docker")
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout=b"[]")

    monkeypatch.setattr(launcher.subprocess, "run", run)
    monkeypatch.setattr(launcher, "run_logged", lambda name, command, logs: calls.append(command))
    launcher.start_compose("BaSyx", [], tmp_path)
    up = next(command for command in calls if "up" in command)
    assert up[-4:] == ["up", "-d", "--pull", "missing"]
    assert not any(
        token in command
        for command in calls
        for token in ("down", "--force-recreate", "--renew-anon-volumes")
    )


def test_other_application_keeps_its_port_and_backend_uses_free_port(
    launcher, monkeypatch, tmp_path
):
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    monkeypatch.setattr(launcher, "occupied", lambda port: port == 8000)
    monkeypatch.setattr(launcher, "backend_ready", lambda endpoint: False)
    assert launcher.select_backend("http://localhost:8081") == 8001
    assert launcher.BACKEND == "http://localhost:8001"


def test_saved_backend_is_reused_after_restart(launcher, monkeypatch, tmp_path):
    import json

    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    folder = tmp_path / "work/temp/startup"
    folder.mkdir(parents=True)
    (folder / "service-urls.json").write_text(
        json.dumps({"repository": "http://localhost:8081", "backend": "http://localhost:8002"})
    )
    monkeypatch.setattr(launcher, "occupied", lambda port: port == 8002)
    monkeypatch.setattr(
        launcher, "backend_ready", lambda endpoint: launcher.BACKEND.endswith(":8002")
    )
    assert launcher.select_backend("http://localhost:8081") == 8002


def test_docker_unavailable_does_not_attempt_container_creation(launcher, monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.shutil, "which", lambda _: "docker")
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1))
    monkeypatch.setattr(
        launcher, "run_logged", lambda *a: pytest.fail("Docker engine is unavailable")
    )
    with pytest.raises(RuntimeError, match="Docker engine unavailable"):
        launcher.start_compose("BaSyx", [], tmp_path)
