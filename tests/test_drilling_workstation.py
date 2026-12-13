"""Behavioral checks at the recipe, state-machine and AAS persistence boundaries."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from a4s.machines.drilling_riveting import service
from a4s.machines.drilling_riveting.model import (
    CELL_ID,
    STATE_ID,
    SPEC_ID,
    SCENARIO_ID,
    custom_models,
)
from a4s.server import workstation_routes
from a4s.machines.drilling_riveting.semantics import domain_key


def test_local_port_rebinding_updates_skill_routes_without_changing_execution():
    from a4s.machines.drilling_riveting.model import SKILLS_ID

    repo = Repository()
    before = repo.get_submodel(STATE_ID)
    assert service.bind_service_url(repo, "http://localhost:8001")
    assert repo.get_submodel(STATE_ID) == before
    for contract in repo.get_submodel(SKILLS_ID)["submodelElements"]:
        operation = next(el for el in contract["value"] if el["modelType"] == "Operation")
        qualifier = next(q for q in operation["qualifiers"] if q["type"] == "invocationDelegation")
        assert qualifier["value"] == "http://localhost:8001/api/workstation/skills/" + domain_key(
            contract
        )
    assert not service.bind_service_url(repo, "http://localhost:8001")
    with pytest.raises(service.WorkcellError, match="local HTTP"):
        service.bind_service_url(repo, "http://another-machine:8000")


class Repository:
    def __init__(self):
        self.models = {sm["id"]: deepcopy(sm) for sm in custom_models()[0]}
        self.writes = 0

    def get_shell(self, identifier):
        assert identifier == CELL_ID
        return {"id": CELL_ID}

    def get_submodel(self, identifier):
        return deepcopy(self.models[identifier])

    def replace_submodel(self, identifier, body):
        self.models[identifier] = deepcopy(body)
        self.writes += 1

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


@pytest.fixture
def repo():
    return Repository()


def action(repo, name, **payload):
    revision = service.read_state(repo)[1]["revision"]
    return service.mutate(repo, name, revision, payload)["state"]


def test_recipe_and_actual_are_distinct_and_survive_service_recreation(repo):
    state = action(repo, "recipe", parameters={"spindle_speed": 8500})
    assert state["parameters"]["spindle_speed"] == 8500
    assert state["telemetry"]["spindle_speed"] == 0
    assert state["recipe_status"] == "demo_modified"
    # A new service read reconstructs its complete state from the repository.
    assert service.snapshot(repo)["state"] == state
    assert state["events"][-1]["details"]["spindle_speed"] == {"before": 9000, "after": 8500}
    action(repo, "start")
    action(repo, "advance")
    state = action(repo, "advance")
    assert state["step"] == 2
    assert state["telemetry"]["spindle_speed"] == 8500
    assert state["telemetry"]["clamp_force"] == 40
    assert state["telemetry"]["bucking_force"] == 40


@pytest.mark.parametrize("value", [0, 12001, float("nan"), float("inf"), True, "9000"])
def test_invalid_recipe_never_mutates_aas(repo, value):
    before = repo.get_submodel(STATE_ID)
    with pytest.raises(service.WorkcellError):
        action(repo, "recipe", parameters={"spindle_speed": value})
    assert repo.get_submodel(STATE_ID) == before
    assert repo.writes == 0


def test_revision_conflict_cannot_overwrite_newer_recipe(repo):
    action(repo, "recipe", parameters={"feed_rate": 800})
    with pytest.raises(service.WorkcellError, match="State changed"):
        service.mutate(repo, "recipe", 0, {"parameters": {"feed_rate": 700}})
    assert service.read_state(repo)[1]["parameters"]["feed_rate"] == 800


@pytest.mark.parametrize(
    "fault,condition",
    [("guard_open", "guard_closed"), ("low_pressure", "pressure_ok"), ("tool_worn", "tool_ok")],
)
def test_fault_blocks_execution_and_requires_review_then_manual_resume(repo, fault, condition):
    action(repo, "start")
    action(repo, "advance")
    action(repo, "advance")
    state = action(repo, "fault", fault=fault)
    assert not state["interlocks"][condition]
    assert state["phase"] == "fault" and state["telemetry"]["spindle_speed"] == 0
    for blocked in ("start", "advance", "reset", "recipe"):
        with pytest.raises(service.WorkcellError):
            action(repo, blocked, parameters={"spindle_speed": 8500})
    state = action(repo, "recover")
    assert state["phase"] == "paused"
    assert state["telemetry"]["spindle_speed"] == 0
    state = action(repo, "start")
    assert state["telemetry"]["spindle_speed"] == 9000
    assert [e["action"] for e in state["events"]][-3:] == ["fault", "recover", "start"]


def test_cycle_completes_every_hole_and_retains_evidence_on_reset(repo):
    action(repo, "start")
    for _ in range(12 * 7):
        state = action(repo, "advance")
    assert state["phase"] == "completed"
    assert state["completed_holes"] == state["telemetry"]["tool_holes"] == 12
    inspections = [e for e in state["events"] if e["details"].get("stage") == "inspect"]
    assert len(inspections) == 12
    assert all(e["details"]["hole_diameter"] == 4.075 for e in inspections)
    assert len(set(e["id"] for e in state["events"])) == len(state["events"])
    count = len(state["events"])
    state = action(repo, "reset")
    assert state["completed_holes"] == 0 and len(state["events"]) == count + 1
    assert state["telemetry"]["tool_holes"] == 12


def test_validation_uses_current_aas_contract(repo):
    spec = repo.models[SPEC_ID]["submodelElements"][0]["value"][0]
    next(q for q in spec["qualifiers"] if q["type"] == "demoMax")["value"] = "9500"
    with pytest.raises(service.WorkcellError):
        action(repo, "recipe", parameters={"spindle_speed": 10000})


def test_execution_order_comes_from_aas_scenario_rules(repo):
    templates = repo.models[SCENARIO_ID]["submodelElements"][0]["value"]
    scenario = next(el for el in templates if domain_key(el) == "panel_drilling_riveting")
    rules = next(el for el in scenario["value"] if el["idShort"] == "rules")
    rules["value"] = "locate > clamp > inspect > release"
    action(repo, "start")
    action(repo, "advance")
    state = action(repo, "advance")
    assert state["step"] == 4


def test_incompatible_role_binding_is_rejected_and_inspection_reuses_sequence(repo):
    with pytest.raises(service.WorkcellError, match="does not provide"):
        action(
            repo,
            "scenario",
            scenario="panel_drilling_riveting",
            roles={"tool_robot": "r2", "backing_robot": "r1", "inspection": "fixture"},
        )
    state = action(
        repo,
        "scenario",
        scenario="panel_inspection",
        roles={"tool_robot": "r1", "backing_robot": "r2", "inspection": "fixture"},
    )
    assert state["scenario"] == "panel_inspection"
    action(repo, "start")
    stages = []
    for _ in range(4):
        state = action(repo, "advance")
        stages.append(state["events"][-1]["details"]["stage"])
    assert stages == ["locate", "clamp", "inspect", "release"]
    assert state["completed_holes"] == 1
    assert state["telemetry"]["tool_holes"] == 0


def test_physical_mode_is_never_driven_by_demo_service(repo):
    prop = next(e for e in repo.models[STATE_ID]["submodelElements"] if e["idShort"] == "mode")
    prop["value"] = "physical"
    with pytest.raises(service.WorkcellError, match="simulation assets only"):
        action(repo, "start")
    assert repo.writes == 0


def test_rest_skill_preconditions_and_trace(repo, monkeypatch):
    monkeypatch.setattr(workstation_routes, "_client", lambda: repo)
    records = []
    monkeypatch.setattr(workstation_routes, "_recorded", lambda *args: records.append(args))
    app = FastAPI()
    app.include_router(workstation_routes.router)
    with TestClient(app) as client:
        assert client.get("/api/workstation").json()["state"]["revision"] == 0
        assert (
            client.post("/api/workstation/skills/drill", json={"expected_revision": 0}).status_code
            == 409
        )
        assert (
            client.post("/api/workstation/actions/start", json={"expected_revision": 0}).status_code
            == 200
        )
        assert (
            client.post("/api/workstation/skills/drill", json={"expected_revision": 1}).status_code
            == 409
        )
        result = client.post("/api/workstation/skills/position", json={"expected_revision": 1})
        assert result.status_code == 200 and result.json()["verified"]
        assert records[-1][0] == "workstation_skill"
        assert (
            client.post("/api/workstation/actions/start", json={"expected_revision": 0}).status_code
            == 409
        )
        assert (
            client.post(
                "/api/workstation/actions/pause", json={"expected_revision": 2, "ignored": True}
            ).status_code
            == 422
        )


def test_boolean_input_cannot_become_a_numeric_recipe_or_revision(repo, monkeypatch):
    monkeypatch.setattr(workstation_routes, "_client", lambda: repo)
    app = FastAPI()
    app.include_router(workstation_routes.router)
    with TestClient(app) as client:
        response = client.post(
            "/api/workstation/actions/recipe",
            json={"expected_revision": 0, "parameters": {"countersink_offset": False}},
        )
        assert response.status_code == 422
        response = client.post("/api/workstation/actions/start", json={"expected_revision": False})
        assert response.status_code == 422
    assert repo.writes == 0


def test_chat_workstation_context_is_scoped_and_distinguishes_values():
    from a4s.server.chat import _with_context

    text = _with_context("speed?", {"workstation_context": {"aas_id_short": "DualRobotDrillingRivetingCell01", "language": "zh"}})
    assert "WorkcellExecution" in text and CELL_ID not in text and "telemetry.spindle_speed" in text
    assert "parameters.spindle_speed" in text and "Chinese" in text
    assert _with_context("speed?", {"workstation_context": {"aas_id": "other"}}) == "speed?"


def test_maintained_seed_is_sdk_readable_and_resolves_own_references():
    from io import StringIO
    from basyx.aas.adapter.json import read_aas_json_file

    path = (
        Path(__file__).resolve().parents[1] / "BaSyxMinimal/aas/drilling-riveting-workstation.json"
    )
    raw = path.read_text(encoding="utf-8")
    store = read_aas_json_file(StringIO(raw), failsafe=False)
    document = json.loads(raw)
    assert len(document["assetAdministrationShells"]) == 5
    assert len(document["submodels"]) == 27
    assert len(document["conceptDescriptions"]) >= 300
    assert len(store) == sum(
        len(document[key])
        for key in ("assetAdministrationShells", "submodels", "conceptDescriptions")
    )
    assert sum(sm["kind"] == "Template" for sm in document["submodels"]) == 8
    own = {item["id"] for item in document["submodels"]}
    for shell in document["assetAdministrationShells"]:
        for r in shell["submodels"]:
            identifier = r["keys"][0]["value"]
            assert identifier in own or identifier.startswith(
                "https://admin-shell.io/idta/SubmodelTemplate/"
            )
