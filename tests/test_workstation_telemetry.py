"""Measured values, provenance, transport revisions and real file previews."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import math
import wave

from fastapi import FastAPI
from fastapi.testclient import TestClient
import numpy as np
import pytest

from a4s.machines.drilling_riveting import previews, telemetry
from a4s.machines.drilling_riveting.model import custom_models
from a4s.server import workstation_data_routes as routes


@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.setenv("A4S_WORKSTATION_DATA", str(tmp_path / "data"))
    return tmp_path / "data"


@pytest.fixture
def api(storage, monkeypatch):
    class Repo:
        models = {row["id"]: row for row in custom_models()[0]}

        def get_submodel(self, key):
            return deepcopy(self.models[key])

    monkeypatch.setattr(routes, "_run", lambda fn: fn(Repo()))
    monkeypatch.setattr(routes, "_recorded", lambda *args: None)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        yield client


def metadata(**updates):
    return {
        "asset": "cell",
        "profile_key": "pcd_04_b",
        "condition_key": "case_1",
        "execution_id": "cycle-test",
        "data_origin": "recorded",
        "source_revision": 1,
        **updates,
    }


def frames(age=0):
    return [
        {
            "timestamp": (datetime.now(timezone.utc) - timedelta(seconds=age + i)).isoformat(),
            "signals": {
                "spindle_speed": {"value": 9000 + i, "unit": "rpm"},
                "clamp_force": {"value": 400 + i * 10, "unit": "N"},
            },
        }
        for i in range(3)
    ]


def configure(api, modality="process"):
    response = api.put(
        "/api/workstation/data/sources/" + modality,
        json={"expected_revision": 0, "config": {"adapter": "http_push", "asset": "cell"}},
    )
    assert response.status_code == 200


def dashboard(api, **params):
    result = api.get("/api/workstation/telemetry", params={"execution_id": "cycle-test", **params})
    assert result.status_code == 200, result.text
    return {row["key"]: row for row in result.json()["signals"]}


def test_no_data_is_null_not_zero(api):
    data = dashboard(api)
    assert all(row["latest"] is None and not row["points"] for row in data.values())
    assert {"drilling_force", "drilling_torque", "riveting_force", "displacement"} <= data.keys()


def test_push_projects_unit_normalized_values_and_actual_timestamps(api):
    configure(api)
    payload = {"metadata": metadata(), "frames": frames()}
    response = api.post("/api/workstation/data/stream/process", json=payload)
    assert response.status_code == 200, response.text
    data = dashboard(api)
    assert data["clamp_force"]["latest"]["value"] == 40
    assert data["clamp_force"]["latest"]["original_value"] == 400
    assert data["clamp_force"]["latest"]["unit"] == "daN"
    assert data["spindle_speed"]["latest"]["value"] == 9000
    assert data["spindle_speed"]["latest"]["status"] == "live"
    assert data["spindle_speed"]["count"] == 3
    record = response.json()
    assert record["metadata"]["quality_flags"] == []
    assert record["id"] == data["spindle_speed"]["latest"]["sample_id"]
    assert data["drilling_torque"]["latest"] is None
    preview = api.get(f"/api/workstation/data/samples/{record['id']}/preview").json()
    assert next(s for s in preview["series"] if s["key"] == "clamp_force")["points"][0][1] == 40
    original = api.get(f"/api/workstation/data/samples/{record['id']}/content").json()
    assert original["frames"][0]["signals"]["clamp_force"]["value"] == 400


def test_transport_config_and_origin_must_be_explicit(api):
    payload = {"metadata": metadata(), "frames": frames()}
    assert api.post("/api/workstation/data/stream/process", json=payload).status_code == 409
    configure(api)
    payload["metadata"]["data_origin"] = "unspecified"
    assert api.post("/api/workstation/data/stream/process", json=payload).status_code == 422
    assert api.get("/api/workstation/data").json()["storage"]["sample_count"] == 0


def test_bad_second_frame_is_atomic_and_leaves_no_objects(api, storage):
    configure(api)
    batch = frames()
    batch[1]["signals"]["clamp_force"]["unit"] = "MPa"
    assert (
        api.post(
            "/api/workstation/data/stream/process", json={"metadata": metadata(), "frames": batch}
        ).status_code
        == 422
    )
    assert api.get("/api/workstation/data").json()["storage"]["sample_count"] == 0
    assert all(row["latest"] is None for row in dashboard(api).values())
    assert not list((storage / "objects").glob("*"))


@pytest.mark.parametrize("bad", [True, float("nan"), float("inf"), "9000"])
def test_non_numeric_and_non_finite_signals_are_rejected(bad):
    batch = frames()
    batch[0]["signals"]["spindle_speed"]["value"] = bad
    with pytest.raises(ValueError):
        telemetry.normalize(batch, "process")


def test_historical_push_stays_stale_and_other_batches_assets_do_not_leak(api):
    configure(api)
    assert (
        api.post(
            "/api/workstation/data/stream/process",
            json={"metadata": metadata(), "frames": frames(age=60)},
        ).status_code
        == 200
    )
    assert dashboard(api)["spindle_speed"]["latest"]["status"] == "stale"
    assert dashboard(api, asset="r1")["spindle_speed"]["latest"] is None
    assert dashboard(api, execution_id="different")["spindle_speed"]["latest"] is None
    assert dashboard(api, profile_key="pcd_07_c")["spindle_speed"]["latest"] is None
    assert dashboard(api, condition_key="case_2")["spindle_speed"]["latest"] is None


def test_simulation_never_becomes_an_acquired_reading(api):
    configure(api)
    assert (
        api.post(
            "/api/workstation/data/stream/process",
            json={"metadata": metadata(data_origin="simulation"), "frames": frames()},
        ).status_code
        == 200
    )
    assert dashboard(api)["spindle_speed"]["latest"] is None
    assert dashboard(api, origin="simulation")["spindle_speed"]["latest"]["status"] == "simulation"


def test_changed_config_rejects_stale_ingest_and_does_not_reuse_old_values(api):
    configure(api)
    payload = {"metadata": metadata(), "frames": frames()}
    assert api.post("/api/workstation/data/stream/process", json=payload).status_code == 200
    assert (
        api.put(
            "/api/workstation/data/sources/process",
            json={"expected_revision": 1, "config": {"adapter": "http_push", "asset": "r1"}},
        ).status_code
        == 200
    )
    assert dashboard(api)["spindle_speed"]["latest"] is None
    assert api.post("/api/workstation/data/stream/process", json=payload).status_code == 409
    payload["metadata"]["source_revision"] = 2
    assert api.post("/api/workstation/data/stream/process", json=payload).status_code == 409


def test_manual_file_never_claims_live_and_unknown_json_does_not_guess_signals(api):
    meta = metadata(source_revision=0)
    result = api.post(
        "/api/workstation/data/ingest/process",
        files={"file": ("a.json", json.dumps({"frames": frames()}).encode())},
        data={"metadata": json.dumps(meta)},
    )
    assert result.status_code == 200
    assert dashboard(api)["spindle_speed"]["latest"]["status"] == "recorded"
    meta["execution_id"] = "unknown-json"
    assert (
        api.post(
            "/api/workstation/data/ingest/process",
            files={"file": ("b.json", b'{"speed":9000}')},
            data={"metadata": json.dumps(meta)},
        ).status_code
        == 200
    )
    assert dashboard(api, execution_id="unknown-json")["spindle_speed"]["latest"] is None


def test_wav_preview_uses_decoded_pcm_values_and_actual_sample_rate(tmp_path):
    path = tmp_path / "sound.wav"
    raw = np.array([0, 32767, -32768, 16384], dtype="<i2")
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        output.writeframes(raw.tobytes())
    result = previews.preview(
        path,
        {
            "id": "audio",
            "extension": ".wav",
            "modality": "audio",
            "filename": "sound.wav",
            "metadata": {},
        },
    )
    assert result["sample_rate_hz"] == 8000 and result["duration_seconds"] == 4 / 8000
    assert result["series"][0]["unit"] == "FS"
    assert min(p[1] for p in result["series"][0]["points"]) == -1
    assert max(p[0] for p in result["series"][0]["points"]) == 3 / 8000


def test_hdf5_preview_keeps_dataset_unit_rate_and_values(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "vibration.h5"
    with h5py.File(path, "w") as file:
        data = file.create_dataset("sensor/accel", data=np.array([1.0, -2.0, 3.0]))
        data.attrs["unit"] = "m/s²"
        data.attrs["sample_rate_hz"] = 1000
    result = previews.preview(
        path,
        {
            "id": "hdf",
            "extension": ".h5",
            "modality": "vibration",
            "filename": "vibration.h5",
            "metadata": {},
        },
    )
    series = result["series"][0]
    assert series["key"] == "sensor/accel" and series["unit"] == "m/s²" and series["x_unit"] == "s"
    assert series["points"] == [[0, 1.0], [0.001, -2.0], [0.002, 3.0]]


def test_parquet_and_csv_use_explicit_timestamp_and_units(tmp_path, storage):
    pa = pytest.importorskip("pyarrow")
    parquet = pytest.importorskip("pyarrow.parquet")
    date = datetime.now(timezone.utc)
    rows = [
        {"timestamp": date.isoformat(), "joint_1_angle": math.pi},
        {"timestamp": (date + timedelta(seconds=1)).isoformat(), "joint_1_angle": 0.0},
    ]
    path = tmp_path / "robot.parquet"
    parquet.write_table(pa.Table.from_pylist(rows), path)
    record = {
        "id": "p",
        "extension": ".parquet",
        "modality": "robot_state",
        "filename": path.name,
        "metadata": {"units": '{"joint_1_angle":"rad"}'},
    }
    result = previews.preview(path, record)
    assert result["x_unit"] == "epoch" and result["row_count"] == 2
    series = next(s for s in result["series"] if s["key"] == "joint_1_angle")
    assert series["unit"] == "rad" and series["points"][0][0] == date.timestamp()
    normalized = telemetry.extract(path, ".parquet", "robot_state", record["metadata"])
    assert normalized[0][1]["joint_1_angle"]["value"] == 180
    csvpath = tmp_path / "robot.csv"
    csvpath.write_text(
        "timestamp,joint_1_angle\n" + date.isoformat() + ",3.141592653589793\n", encoding="utf-8"
    )
    assert (
        telemetry.extract(csvpath, ".csv", "robot_state", record["metadata"])[0][1][
            "joint_1_angle"
        ]["value"]
        == 180
    )


def test_peak_preserving_preview_keeps_a_single_short_impulse():
    raw = np.zeros(10000)
    raw[5123] = 100
    points = previews.envelope(raw)
    assert max(p[1] for p in points) == 100 and len(points) <= 600


def test_spectrum_uses_the_file_sampling_rate():
    rate = 1000
    values = np.sin(2 * np.pi * 125 * np.arange(4096) / rate)
    points = previews.spectrum(values, rate)
    peak = max(points, key=lambda point: point[1])
    assert peak[0] == 125 and peak[1] == pytest.approx(1, abs=0.001)


def test_discrete_robot_events_keep_their_timestamp_without_inventing_numeric_readings(api):
    configure(api, "robot_state")
    batch = [
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "states": {"run_mode": "AUT", "task_status": "waiting", "alarm_code": 0},
        }
    ]
    result = api.post(
        "/api/workstation/data/stream/robot_state", json={"metadata": metadata(), "frames": batch}
    )
    assert result.status_code == 200, result.text
    data = api.get("/api/workstation/telemetry", params={"execution_id": "cycle-test"}).json()
    assert data["events"][0]["states"]["task_status"] == "waiting"
    assert all(row["latest"] is None for row in data["signals"])
