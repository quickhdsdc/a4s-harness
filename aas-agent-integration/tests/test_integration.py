"""Exercise the actual CLI and MCP wire protocol against a disposable AAS server."""
from __future__ import annotations

import asyncio
import base64
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import sys
import threading
from urllib.parse import unquote

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from aas_agent.bridge import Bridge
from aas_agent.install import install


@pytest.fixture
def repository():
    state = {
        "id": "urn:test:sm", "idShort": "Test", "modelType": "Submodel",
        "kind": "Instance", "submodelElements": [
            {"idShort": "A", "modelType": "Property", "valueType": "xs:string", "value": "old"},
            {"idShort": "Empty", "modelType": "Property", "valueType": "xs:string", "value": ""},
        ],
    }
    requests = []
    models = {state["id"]: state}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, code, body=None):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if body is not None:
                self.wfile.write(json.dumps(body).encode())

        def do_GET(self):
            requests.append(("GET", self.path))
            if "/submodel-elements/" in self.path:
                name = unquote(self.path.split("/submodel-elements/", 1)[1]).removesuffix("/$value")
                element = next((e for e in state["submodelElements"] if e["idShort"] == name), None)
                if element is None:
                    self.respond(404, {"error": "missing"})
                else:
                    self.respond(200, element["value"] if self.path.endswith("/$value") else element)
            elif self.path.startswith("/submodels/"):
                encoded = self.path.split("/", 2)[2]
                identifier = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
                self.respond(200, models[identifier]) if identifier in models else self.respond(404)
            elif self.path.startswith("/submodels"):
                self.respond(200, {"result": list(models.values())})
            elif self.path.startswith("/shells"):
                self.respond(200, {"result": []})
            else:
                self.respond(404)

        def do_POST(self):
            requests.append(("POST", self.path))
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/submodels":
                models[body["id"]] = body
                self.respond(201, body)
            elif self.path == "/shells" or self.path.endswith("/submodel-refs"):
                self.respond(201, body)
            else:
                self.respond(404)

        def do_PATCH(self):
            requests.append(("PATCH", self.path))
            name = unquote(self.path.split("/submodel-elements/", 1)[1]).removesuffix("/$value")
            value = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            element = next((e for e in state["submodelElements"] if e["idShort"] == name), None)
            if element is None:
                self.respond(404, {"error": "missing"})
            else:
                element["value"] = value
                self.respond(204)

        def do_DELETE(self):
            requests.append(("DELETE", self.path))
            name = unquote(self.path.split("/submodel-elements/", 1)[1])
            element = next((e for e in state["submodelElements"] if e["idShort"] == name), None)
            if element is None:
                self.respond(404, {"error": "missing"})
            else:
                state["submodelElements"].remove(element)
                self.respond(204)

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{http.server_port}", state, requests
    http.shutdown()
    thread.join()
    http.server_close()


def test_cli_read_preview_write_and_partial_batch(repository, tmp_path, monkeypatch):
    endpoint, state, requests = repository
    monkeypatch.setenv("A4S_AAS_ENDPOINT", endpoint)
    bridge = Bridge(tmp_path)
    assert bridge.run(["get", state["id"], "A"])["data"] == "old"
    assert bridge.run(["set", state["id"], "A", "preview", "--dry-run"])["ok"]
    with pytest.raises(ValueError, match="writes are disabled"):
        bridge.run(["set", state["id"], "A", "changed"])
    assert not any(method != "GET" for method, _ in requests)

    bridge.allow_writes = True
    before = deepcopy(state)
    # A malformed final command is rejected before the valid first write runs.
    with pytest.raises(ValueError):
        bridge.batch([["set", state["id"], "A", "bad"], ["el", "rm"]])
    assert state == before
    result = bridge.batch([
        ["set", state["id"], "A", "new; $(echo no-shell)"],
        ["el", "rm", state["id"], "Missing"],
        ["el", "rm", state["id"], "Empty"],
    ])
    assert not result["ok"] and result["not_run"] == 1
    assert result["results"][0]["ok"] and result["results"][1]["exit_code"] != 0
    assert state["submodelElements"][0]["value"] == "new; $(echo no-shell)"
    assert len(state["submodelElements"]) == 2


@pytest.mark.parametrize("argv", [
    ["op", "invoke", "urn:test:sm", "Move"],
    ["opc", "read", "opc.tcp://localhost:4840", "ns=1;i=1"],
    ["--end", "http://elsewhere", "shell", "list"],
    ["smt", "list", "--from-endpoint", "http://elsewhere"],
    ["match", "--entities", "../private.json", "--into", "urn:test:sm"],
])
def test_excluded_capabilities_and_file_escape(argv, tmp_path):
    with pytest.raises(ValueError):
        Bridge(tmp_path, allow_writes=True).prepare(argv)


def test_workspace_env_is_not_loaded(repository, tmp_path, monkeypatch):
    endpoint, _, _ = repository
    monkeypatch.delenv("A4S_AAS_ENDPOINT", raising=False)
    (tmp_path / ".env").write_text(f"A4S_AAS_ENDPOINT={endpoint}\n", encoding="utf-8")
    result = Bridge(tmp_path).run(["shell", "list"])
    assert not result["ok"]
    assert "No AAS endpoint" in result["stderr"]


def test_semantic_failure_stops_batch(repository, tmp_path, monkeypatch):
    endpoint, state, _ = repository
    monkeypatch.setenv("A4S_AAS_ENDPOINT", endpoint)
    # Invalid idShort is a validation failure with an underlying CLI exit code of zero.
    state["submodelElements"][0]["idShort"] = "bad-name"
    result = Bridge(tmp_path).batch([["validate", state["id"]], ["shell", "list"]])
    assert result["results"][0]["exit_code"] == 0
    assert result["results"][0]["data"]["ok"] is False
    assert result["not_run"] == 1


def test_large_output_is_preserved_and_batch_response_is_bounded(repository, tmp_path, monkeypatch):
    endpoint, state, _ = repository
    monkeypatch.setenv("A4S_AAS_ENDPOINT", endpoint)
    state["submodelElements"][0]["value"] = "x" * 50000
    bridge = Bridge(tmp_path)
    result = bridge.batch([["get", state["id"], "A"], ["shell", "list"]])
    first = result["results"][0]
    assert first["truncated"] and first["state_uncertain"] and not first["ok"]
    assert result["not_run"] == 1
    assert json.loads((tmp_path / first["output_artifact"]).read_text("utf-8")) == "x" * 50000

    state["submodelElements"][0]["value"] = "x" * 40000
    result = bridge.batch([["get", state["id"], "A"], ["get", state["id"], "A"]])
    assert result["ok"] and len(json.dumps(result)) < 65000
    stored = result["results"][1]["result_artifact"]
    assert json.loads((tmp_path / stored).read_text("utf-8"))["data"] == "x" * 40000


def test_dpp_template_instantiation_and_completeness(repository, tmp_path, monkeypatch):
    endpoint, state, _ = repository
    monkeypatch.setenv("A4S_AAS_ENDPOINT", endpoint)
    state["kind"] = "Template"
    state["semanticId"] = {"type": "ExternalReference", "keys": [{"type": "GlobalReference", "value": "urn:test:concept"}]}
    bridge = Bridge(tmp_path, allow_writes=True)
    discovered = bridge.run(["smt", "list"])
    assert discovered["data"][0]["id"] == state["id"]
    commands = [
        ["shell", "create", "urn:test:passport", "--id-short", "Passport", "--global-asset-id", "urn:test:asset"],
        ["smt", "instantiate", state["id"], "--as", "urn:test:passport:sm", "--id-short", "Nameplate", "--attach-to", "urn:test:passport"],
        ["validate", "urn:test:passport:sm"],
        ["smt", "diff", state["id"], "urn:test:passport:sm"],
    ]
    result = bridge.batch(commands)
    assert result["ok"], result
    assert result["results"][1]["data"]["kind"] == "Instance"
    assert result["results"][3]["data"]  # completeness is reported separately from metamodel validation


@pytest.mark.parametrize("client,folder", [("codex", ".agents"), ("claude", ".claude")])
def test_skill_installation_preserves_existing(client, folder, tmp_path):
    paths = install(tmp_path, client)
    assert len(paths) == 2 and all(folder in path.parts for path in paths)
    original = paths[0].read_bytes()
    assert b"aas-dpp-generation" in original
    with pytest.raises(FileExistsError):
        install(tmp_path, client)
    assert paths[0].read_bytes() == original


def test_real_stdio_mcp_session(repository, tmp_path):
    endpoint, state, _ = repository

    async def exercise():
        env = {**os.environ, "A4S_AAS_ENDPOINT": endpoint}
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "aas_agent.server", "--workspace", str(tmp_path), "--allow-writes"],
            env=env,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "aas_help", "aas_cli", "aas_batch", "aas_skill", "aas_artifact",
                    "aas_snapshot", "aas_extract",
                }

                async def call(name, args):
                    result = await session.call_tool(name, args)
                    assert not result.isError, result
                    return result.structuredContent

                help_result = await call("aas_help", {"topic": ["set"]})
                assert help_result["allow_writes"] and "--lang" in help_result["help"]
                skill = await session.call_tool("aas_skill", {"name": "bulk-editing"})
                assert not skill.isError and "descending" in skill.content[0].text
                await call("aas_snapshot", {"submodel_id": state["id"], "output": "before.json"})
                backup = json.loads((tmp_path / "before.json").read_text("utf-8"))
                assert backup == state
                duplicate = await session.call_tool("aas_snapshot", {
                    "submodel_id": state["id"], "output": "before.json",
                })
                assert duplicate.isError
                artifact = await call("aas_artifact", {"action": "read", "path": "before.json"})
                assert json.loads(artifact["content"]) == backup
                escaped = await session.call_tool("aas_artifact", {"action": "write", "path": "../outside.txt"})
                assert escaped.isError
                result = await call("aas_batch", {"commands": [
                    ["set", state["id"], "A", "via MCP"],
                    ["el", "rm", state["id"], "Empty"],
                    ["validate", state["id"]],
                ]})
                assert result["ok"] and result["not_run"] == 0
                assert len(state["submodelElements"]) == 1
                read_result = await call("aas_cli", {"argv": ["get", state["id"], "A"]})
                assert read_result["data"] == "via MCP"
                assert json.loads((tmp_path / "before.json").read_text("utf-8")) == backup

    asyncio.run(exercise())
