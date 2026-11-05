"""MES projection reads real resources and never invents a drilling order or machine."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from a4s.server import workstation_mes_routes as routes
from a4s.mesctl.client import Config, MesError


def test_mes_projection_is_read_only_and_preserves_real_order_identity(monkeypatch):
    calls = []

    class Client:
        def __init__(self, config):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def rows(self, path):
            calls.append(path)
            if path == "/api/v1/lines":
                return [
                    {"id": 1, "name": "Existing housing line", "code": "FESTO", "workstations": []}
                ]
            if path == "/api/v1/work-orders":
                return [
                    {
                        "id": 29,
                        "order_no": "EXISTING-ORDER",
                        "line_id": 1,
                        "planned_qty": "90",
                        "produced_qty": "0",
                        "status": "ACCEPTED",
                    }
                ]
            pytest.fail("Unexpected MES call: " + path)

    monkeypatch.setattr(routes, "MesClient", Client)
    monkeypatch.setattr(
        routes.Config, "from_env", lambda: Config("http://localhost:8092", "private-token")
    )
    monkeypatch.setattr(routes, "_cache", None)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.get("/api/workstation/mes")
        assert response.status_code == 200
        data = response.json()
        assert data["orders"][0]["order_no"] == "EXISTING-ORDER"
        assert data["workstations"] == []
        assert "private-token" not in response.text
        assert client.get("/api/workstation/mes").json() == data
    assert calls == ["/api/v1/lines", "/api/v1/work-orders"]


def test_mes_failure_does_not_serve_a_fake_or_stale_healthy_projection(monkeypatch):
    def missing():
        raise MesError("private connection detail")

    monkeypatch.setattr(routes.Config, "from_env", missing)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        response = client.get("/api/workstation/mes")
    assert response.status_code == 503 and "private connection detail" not in response.text
