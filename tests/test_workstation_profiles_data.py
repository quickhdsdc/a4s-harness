"""Document variants, transactional programs and durable multimodal integration."""

from copy import deepcopy
import io
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from a4s.machines.drilling_riveting import multimodal, profiles, service
from a4s.machines.drilling_riveting.model import STATE_ID, custom_models
from a4s.server import workstation_data_routes, workstation_routes


class Repository:
    def __init__(self):
        self.models = {sm["id"]: deepcopy(sm) for sm in custom_models()[0]}
        self.writes = 0

    def get_shell(self, identifier):
        return {"id": identifier}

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


def mutate(repo, action, **payload):
    revision = service.read_state(repo)[1]["revision"]
    return service.mutate(repo, action, revision, payload)


def test_all_pcds_preserve_material_cases_and_current_revision_programs():
    catalog = profiles.reviewed_catalog()["profiles"]
    assert len(catalog) == 9 and sum(len(p["conditions"]) for p in catalog) == 43
    assert sum(p["page_count"] for p in catalog) == 38
    assert [len(p["rivet_segments"]) for p in catalog] == [3, 3, 3, 3, 3, 3, 13, 13, 3]
    assert catalog[4]["rivet_segments"]["segment_03"]["duration_ms"] == 225
    assert catalog[8]["rivet_segments"]["segment_03"]["duration_ms"] == 800
    assert catalog[7]["rivet_segments"]["segment_03"]["duration_ms"] == 150
    assert catalog[7]["rivet_segments"]["segment_13"]["duration_ms"] == 300
    assert all(len(p["source_sha256"]) == 64 for p in catalog)


def test_source_conflicts_are_retained_without_correcting_the_pcd():
    p = profiles.builtin_profile("pcd_09_b")
    case = p["conditions"]["case_1"]
    assert case["stated_total_mm"] == 3.4 and case["calculated_total_mm"] == 4
    assert not case["layer_sum_consistent"] and "issues" in p
    p = profiles.builtin_profile("pcd_07_c")
    assert not p["conditions"]["case_1"]["within_product_range"]


def test_selecting_a_profile_atomically_binds_recipe_case_and_segment_program(repo):
    result = mutate(repo, "profile", profile_key="pcd_07_c", condition_key="case_3")
    state = result["state"]
    assert state["profile_key"] == "pcd_07_c" and state["condition_key"] == "case_3"
    assert state["parameters"]["countersink_offset"] == -0.38
    assert state["parameters"]["rivet_time"] == 150
    assert len(state["rivet_segments"]) == 13
    assert (
        result["event"]["configuration"]["source_sha256"]
        == state["profile_snapshot"]["source_sha256"]
    )
    spec = service.snapshot(repo)["specification"]
    assert "RI-07-C" in spec["source"]["document"]
    assert (
        next(p for p in spec["parameters"] if p["key"] == "countersink_offset")["nominal"] == -0.38
    )
    with pytest.raises(service.WorkcellError, match="State changed"):
        service.mutate(repo, "profile", 0, {"profile_key": "pcd_05_d", "condition_key": "case_1"})


def test_profile_switch_does_not_interrupt_a_paused_process(repo):
    mutate(repo, "start")
    mutate(repo, "advance")
    mutate(repo, "pause")
    before = repo.get_submodel(STATE_ID)
    with pytest.raises(service.WorkcellError):
        mutate(repo, "profile", profile_key="pcd_05_d", condition_key="case_1")
    assert repo.get_submodel(STATE_ID) == before


@pytest.mark.parametrize("paused", [False, True])
def test_confirmed_profile_switch_preserves_previous_cycle_and_starts_ready(repo, paused):
    mutate(repo, "start")
    mutate(repo, "advance")
    if paused:
        mutate(repo, "pause")
    before = service.read_state(repo)[1]
    writes = repo.writes
    result = mutate(
        repo, "profile", profile_key="pcd_07_c", condition_key="case_3", restart_cycle=True
    )
    state = result["state"]
    assert repo.writes == writes + 1
    assert state["phase"] == "ready" and state["step"] == -1
    assert state["execution_id"] != before["execution_id"]
    assert state["completed_holes"] == 0
    assert state["profile_key"] == "pcd_07_c" and state["condition_key"] == "case_3"
    assert len(state["rivet_segments"]) == 13
    assert state["events"][:-1] == before["events"]
    previous = result["event"]["details"]["previous_execution"]
    for key in ("execution_id", "phase", "step", "parameters", "rivet_segments", "profile_key"):
        assert previous[key] == before[key]


def test_confirmed_profile_switch_does_not_bypass_fault_review_or_invalid_selection(repo):
    mutate(repo, "start")
    before = repo.get_submodel(STATE_ID)
    with pytest.raises(service.WorkcellError):
        mutate(repo, "profile", profile_key="missing", condition_key="case_1", restart_cycle=True)
    assert repo.get_submodel(STATE_ID) == before
    mutate(repo, "fault", fault="guard_open")
    before = repo.get_submodel(STATE_ID)
    with pytest.raises(service.WorkcellError):
        mutate(repo, "profile", profile_key="pcd_07_c", condition_key="case_3", restart_cycle=True)
    assert repo.get_submodel(STATE_ID) == before


def test_profile_restart_confirmation_is_supported_by_http_contract(repo, monkeypatch):
    mutate(repo, "start")
    monkeypatch.setattr(workstation_routes, "_client", lambda: repo)
    monkeypatch.setattr(workstation_routes, "_recorded", lambda *args: None)
    app = FastAPI()
    app.include_router(workstation_routes.router)
    payload = {
        "expected_revision": service.read_state(repo)[1]["revision"],
        "profile_key": "pcd_07_c",
        "condition_key": "case_3",
    }
    with TestClient(app) as client:
        assert client.post("/api/workstation/actions/profile", json=payload).status_code == 409
        assert (
            client.post(
                "/api/workstation/actions/profile", json={**payload, "restart_cycle": "true"}
            ).status_code
            == 422
        )
        result = client.post(
            "/api/workstation/actions/profile", json={**payload, "restart_cycle": True}
        )
        assert result.status_code == 200
        assert result.json()["state"]["phase"] == "ready"
        assert result.json()["event"]["details"]["previous_execution"]["phase"] == "running"


def test_riveting_changes_preserve_wait_semantics_and_capture_the_full_program(repo):
    state = service.read_state(repo)[1]
    program = deepcopy(state["rivet_segments"])
    program["segment_03"]["duration_ms"] = 575
    result = mutate(repo, "recipe", parameters=state["parameters"], rivet_segments=program)
    assert result["state"]["recipe_status"] == "demo_modified"
    assert result["event"]["program_change"]["after"]["segment_03"]["duration_ms"] == 575
    program["segment_02"]["flow_channels"] = 2
    before = repo.get_submodel(STATE_ID)
    with pytest.raises(service.WorkcellError, match="wait segment"):
        mutate(repo, "recipe", parameters=state["parameters"], rivet_segments=program)
    assert repo.get_submodel(STATE_ID) == before


def test_first_segment_aliases_cannot_diverge(repo):
    state = service.read_state(repo)[1]
    program = deepcopy(state["rivet_segments"])
    program["segment_01"]["duration_ms"] = 120
    with pytest.raises(service.WorkcellError, match="must agree"):
        mutate(repo, "recipe", parameters=state["parameters"], rivet_segments=program)
    state = mutate(repo, "recipe", parameters={"rivet_time": 120})["state"]
    assert state["rivet_segments"]["segment_01"]["duration_ms"] == 120


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("A4S_WORKSTATION_DATA", str(tmp_path / "multimodal"))
    return tmp_path / "multimodal"


def test_data_catalog_is_empty_until_real_ingestion_and_reserved_adapters_stay_reserved(storage):
    first = multimodal.overview()
    assert first["storage"]["ready"] and first["storage"]["sample_count"] == 0
    assert len(first["sources"]) == 7
    config = first["sources"][0]["config"] | {
        "adapter": "database",
        "connection_ref": "A4S_DATA_BENCH",
    }
    key = first["sources"][0]["modality"]
    saved = multimodal.configure(key, 0, config)
    assert saved["revision"] == 1 and saved["adapter_state"] == "reserved"
    assert (
        next(s for s in multimodal.overview()["sources"] if s["modality"] == key)["config"]
        == config
    )
    with pytest.raises(service.WorkcellError, match="changed"):
        multimodal.configure(key, 0, config)


def test_sample_payload_and_metadata_survive_new_database_connections(storage):
    contract = next(c for c in multimodal.contracts() if c["key"] == "process")
    raw = b'{"spindle_speed":9000,"unit":"r/min"}'
    record = multimodal.ingest(
        contract, "drilling.json", io.BytesIO(raw), {"profile_key": "pcd_04_b", "quality_flags": []}
    )
    observed = multimodal.samples("process")[0]
    assert record == observed and observed["bytes"] == len(raw)
    assert multimodal.sample_file(record["id"]).read_bytes() == raw
    assert multimodal.overview()["storage"]["sample_count"] == 1


@pytest.mark.parametrize(
    "filename,payload",
    [
        ("bad.json", b"{broken"),
        ("nan.json", b'{"value":NaN}'),
        ("wrong.csv", b"a,b"),
        ("empty.json", b""),
    ],
)
def test_invalid_samples_leave_neither_database_rows_nor_payload_files(storage, filename, payload):
    contract = next(c for c in multimodal.contracts() if c["key"] == "process")
    with pytest.raises(service.WorkcellError):
        multimodal.ingest(contract, filename, io.BytesIO(payload), {})
    assert multimodal.overview()["storage"]["sample_count"] == 0
    assert not list((storage / "objects").glob("*"))


def test_stale_source_revision_does_not_attribute_a_file_to_a_new_source(storage):
    multimodal.overview()
    config = {
        "adapter": "http_push",
        "asset": "r1",
        "endpoint": "",
        "topic": "",
        "connection_ref": "",
    }
    multimodal.configure("process", 0, config)
    contract = next(c for c in multimodal.contracts() if c["key"] == "process")
    with pytest.raises(service.WorkcellError, match="changed"):
        multimodal.ingest(contract, "a.json", io.BytesIO(b"{}"), {"source_revision": 0})
    assert multimodal.overview()["storage"]["sample_count"] == 0


def test_http_ingestion_validates_context_and_records_missing_metadata(storage, repo, monkeypatch):
    monkeypatch.setattr(workstation_data_routes, "_run", lambda fn: fn(repo))
    monkeypatch.setattr(workstation_data_routes, "_recorded", lambda *args: None)
    app = FastAPI()
    app.include_router(workstation_data_routes.router)
    metadata = {"profile_key": "pcd_04_b", "condition_key": "case_1", "execution_id": "test-cycle"}
    with TestClient(app) as client:
        assert len(client.get("/api/workstation/data").json()["contracts"]) == 7
        response = client.post(
            "/api/workstation/data/ingest/process",
            files={"file": ("run.json", b'{"speed":9000}', "application/json")},
            data={"metadata": json.dumps(metadata)},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["metadata"]["data_origin"] == "unspecified"
        assert data["metadata"]["quality_flags"] == ["missing_capture_time", "units_not_provided"]
        assert (
            data["metadata"]["profile_source_sha256"] == profiles.builtin_profile()["source_sha256"]
        )
        assert (
            client.get(f"/api/workstation/data/samples/{data['id']}/content").content
            == b'{"speed":9000}'
        )
        metadata["condition_key"] = "missing"
        assert (
            client.post(
                "/api/workstation/data/ingest/process",
                files={"file": ("run.json", b"{}")},
                data={"metadata": json.dumps(metadata)},
            ).status_code
            == 422
        )
        assert client.get("/api/workstation/data").json()["storage"]["sample_count"] == 1


def test_connection_configuration_is_a_reference_and_does_not_store_credentials(
    storage, monkeypatch, repo
):
    monkeypatch.setattr(workstation_data_routes, "_run", lambda fn: fn(repo))
    monkeypatch.setattr(workstation_data_routes, "_recorded", lambda *args: None)
    app = FastAPI()
    app.include_router(workstation_data_routes.router)
    with TestClient(app) as client:
        response = client.put(
            "/api/workstation/data/sources/audio",
            json={
                "expected_revision": 0,
                "config": {"adapter": "database", "connection_ref": "postgresql://user:secret@db"},
            },
        )
        assert response.status_code == 422
        response = client.put(
            "/api/workstation/data/sources/audio",
            json={
                "expected_revision": 0,
                "config": {"adapter": "database", "connection_ref": "A4S_DATA_ACOUSTIC"},
            },
        )
        assert response.status_code == 200 and response.json()["adapter_state"] == "reserved"


def test_media_lookup_matches_asset_batch_origin_and_profile(storage, repo, monkeypatch):
    monkeypatch.setattr(workstation_data_routes, "_run", lambda fn: fn(repo))
    monkeypatch.setattr(workstation_data_routes, "_recorded", lambda *args: None)
    app = FastAPI()
    app.include_router(workstation_data_routes.router)
    with TestClient(app) as client:
        for batch, origin, profile in [
            ("old", "recorded", "pcd_04_b"),
            ("current", "recorded", "pcd_04_b"),
            ("current", "simulation", "pcd_04_b"),
            ("current", "recorded", "pcd_07_c"),
        ]:
            context = {
                "asset": "cell",
                "execution_id": batch,
                "data_origin": origin,
                "profile_key": profile,
                "condition_key": "case_1",
            }
            result = client.post(
                "/api/workstation/data/ingest/process",
                files={"file": ("record.json", b"{}")},
                data={"metadata": json.dumps(context)},
            )
            assert result.status_code == 200
        params = {
            "modality": "process",
            "asset": "cell",
            "execution_id": "current",
            "origin": "recorded",
            "profile_key": "pcd_04_b",
            "condition_key": "case_1",
            "limit": 1,
        }
        rows = client.get("/api/workstation/data/samples", params=params).json()
        assert (
            len(rows) == 1
            and rows[0]["metadata"]["execution_id"] == "current"
            and rows[0]["metadata"]["data_origin"] == "recorded"
        )
        params["asset"] = "r2"
        assert client.get("/api/workstation/data/samples", params=params).json() == []
