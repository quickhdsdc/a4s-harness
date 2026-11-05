"""Multimodal data preparation: contracts in AAS, payload provenance in SQLite."""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..machines.drilling_riveting import multimodal, profiles, service, telemetry
from ..machines.drilling_riveting.model import CELL_ID, now
from .workstation_routes import _run
from .write_routes import _recorded

router = APIRouter(prefix="/api/workstation", tags=["Workstation data"])


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    adapter: Literal["manual_upload", "http_push", "database", "mqtt", "opcua"]
    asset: Literal["cell", "r1", "r2", "fixture"] = "cell"
    endpoint: str = Field(default="", max_length=500)
    topic: str = Field(default="", max_length=200)
    connection_ref: str = Field(default="", max_length=100)

    @model_validator(mode="after")
    def connection_is_a_reference(self):
        if self.connection_ref and not re.fullmatch(
            r"A4S_DATA_[A-Z0-9_]{1,70}", self.connection_ref
        ):
            raise ValueError("Use an A4S_DATA_ environment-variable name for connection_ref")
        if self.endpoint:
            parsed = urlsplit(self.endpoint)
            if (
                parsed.scheme not in ("http", "https", "mqtt", "mqtts", "opc.tcp")
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
            ):
                raise ValueError(
                    "Use a service endpoint without embedded credentials or query parameters"
                )
        return self


class SourceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0, strict=True)
    config: SourceConfig


class SampleMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    asset: Literal["cell", "r1", "r2", "fixture"] = "cell"
    profile_key: str = Field(min_length=1, max_length=80)
    condition_key: str = Field(min_length=1, max_length=80)
    execution_id: str = Field(min_length=1, max_length=100)
    workpiece_id: str = Field(default="", max_length=120)
    hole_id: int | None = Field(default=None, ge=1)
    capture_time: AwareDatetime | None = None
    sample_rate_hz: float | None = Field(default=None, gt=0)
    channels: int | None = Field(default=None, ge=1, le=128)
    units: str = Field(default="", max_length=200)
    calibration_version: str = Field(default="", max_length=120)
    sensor_position: str = Field(default="", max_length=200)
    label_version: str = Field(default="", max_length=120)
    data_origin: Literal["unspecified", "recorded", "simulation"] = "unspecified"
    source_revision: int = Field(default=0, ge=0, strict=True)


class StreamBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metadata: SampleMetadata
    frames: list[dict] = Field(min_length=1, max_length=2000)


@router.get("/telemetry")
def telemetry_dashboard(
    asset: Literal["cell", "r1", "r2", "fixture"] = "cell",
    execution_id: str = Query(min_length=1, max_length=100),
    seconds: int = Query(default=900, ge=10, le=86400),
    origin: Literal["recorded", "simulation", "unspecified"] = "recorded",
    profile_key: str | None = Query(default=None, max_length=80),
    condition_key: str | None = Query(default=None, max_length=80),
):
    return _data_call(
        lambda: telemetry.dashboard(
            asset, execution_id, seconds, origin, profile_key, condition_key
        )
    )


@router.post("/data/stream/{modality}")
def stream_batch(modality: Literal["process", "robot_state"], body: StreamBatch):
    _data_call(lambda: telemetry.normalize(body.frames, modality))
    status = _data_call(multimodal.overview)
    source = next(row for row in status["sources"] if row["modality"] == modality)
    if source["config"]["adapter"] != "http_push":
        raise HTTPException(409, "Configure HTTP push for this source before streaming")
    if body.metadata.data_origin == "unspecified":
        raise HTTPException(422, "Declare recorded or simulation origin for a stream")
    try:
        payload = json.dumps({"frames": body.frames}, allow_nan=False).encode()
    except ValueError as exc:
        raise HTTPException(422, "Stream values must be finite") from exc
    metadata = body.metadata.model_dump(mode="json")
    metadata["capture_time"] = metadata["capture_time"] or body.frames[0]["timestamp"]
    metadata["units"] = json.dumps(
        {
            key: telemetry.SIGNALS[key][2]
            for frame in body.frames
            for key in frame.get("signals", {})
        }
    )
    return ingest_sample(
        modality, UploadFile(filename="stream.json", file=io.BytesIO(payload)), json.dumps(metadata)
    )


def _data_call(fn):
    try:
        return fn()
    except service.WorkcellError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "Workstation data storage unavailable") from exc


@router.get("/data")
def data_status():
    contracts = _run(multimodal.read_contracts)
    return {
        **_data_call(multimodal.overview),
        "contracts": contracts,
        "source_document": multimodal.SOURCE,
        "source_sha256": multimodal.SOURCE_HASH,
    }


@router.put("/data/sources/{modality}")
def configure_source(modality: str, body: SourceRequest):
    contracts = _run(multimodal.read_contracts)
    if modality not in {row["key"] for row in contracts}:
        raise HTTPException(404, "Unknown modality")
    result = _data_call(
        lambda: multimodal.configure(modality, body.expected_revision, body.config.model_dump())
    )
    warning = _recorded("workstation.data.source", CELL_ID, result)
    return {**result, "recording_warning": warning}


@router.get("/data/samples")
def list_samples(
    modality: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    asset: Literal["cell", "r1", "r2", "fixture"] | None = None,
    execution_id: str | None = Query(default=None, max_length=100),
    origin: Literal["recorded", "simulation", "unspecified"] | None = None,
    profile_key: str | None = Query(default=None, max_length=80),
    condition_key: str | None = Query(default=None, max_length=80),
):
    return _data_call(
        lambda: multimodal.samples(
            modality, limit, asset, execution_id, origin, profile_key, condition_key
        )
    )


@router.post("/data/ingest/{modality}")
def ingest_sample(modality: str, file: UploadFile = File(...), metadata: str = Form(...)):
    try:
        context = SampleMetadata.model_validate_json(metadata)
    except ValidationError as exc:
        raise HTTPException(
            422, "Invalid sample metadata: " + "; ".join(e["msg"] for e in exc.errors())
        ) from exc
    contracts = _run(multimodal.read_contracts)
    contract = next((row for row in contracts if row["key"] == modality), None)
    if not contract:
        raise HTTPException(404, "Unknown modality")
    catalog = _run(profiles.read_profiles)
    if (
        context.profile_key not in catalog
        or context.condition_key not in catalog[context.profile_key]["conditions"]
    ):
        raise HTTPException(422, "Unknown PCD profile or applicability condition")
    profile = catalog[context.profile_key]
    data = context.model_dump(mode="json")
    data.update(aas_id=CELL_ID, profile_source_sha256=profile["source_sha256"], assigned_at=now())
    flags = []
    if not context.capture_time:
        flags.append("missing_capture_time")
    if modality in ("audio", "vibration") and not context.sample_rate_hz:
        flags.append("missing_sample_rate")
    if modality in ("image", "video") and not context.calibration_version:
        flags.append("calibration_not_provided")
    if modality in ("vibration", "robot_state", "process") and not context.units:
        flags.append("units_not_provided")
    data["quality_flags"] = flags
    try:
        result = _data_call(
            lambda: multimodal.ingest(contract, file.filename or "", file.file, data)
        )
    finally:
        file.file.close()
    warning = _recorded(
        "workstation.data.ingest",
        CELL_ID,
        {"sample_id": result["id"], "sha256": result["sha256"], "modality": modality},
    )
    return {**result, "recording_warning": warning}


@router.get("/data/samples/{identifier}/content")
def sample_content(identifier: str):
    path = _data_call(lambda: multimodal.sample_file(identifier))
    record = _data_call(lambda: multimodal.sample(identifier))
    media = {".png": "image/png", ".mp4": "video/mp4", ".wav": "audio/wav"}.get(
        record["extension"], "application/octet-stream"
    )
    return FileResponse(path, media_type=media, filename=record["filename"])


@router.get("/data/samples/{identifier}/preview")
def sample_preview(identifier: str):
    from ..machines.drilling_riveting.previews import preview
    import wave

    try:
        return _data_call(
            lambda: preview(multimodal.sample_file(identifier), multimodal.sample(identifier))
        )
    except (ValueError, TypeError, KeyError, wave.Error) as exc:
        raise HTTPException(422, "Sample cannot be decoded with its declared format") from exc
    except ImportError as exc:
        raise HTTPException(503, "Install the UI extra for this preview format") from exc


@router.get("/profiles/{key}/document")
def profile_document(key: str):
    catalog = _run(profiles.read_profiles)
    if key not in catalog:
        raise HTTPException(404, "Unknown PCD profile")
    configured = os.getenv("A4S_WORKSTATION_DOCUMENTS")
    if not configured:
        raise HTTPException(404, "PCD source directory is not configured")
    root = Path(configured).resolve()
    path = (root / catalog[key]["source_file"]).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(404, "PCD source document is unavailable")
    if hashlib.sha256(path.read_bytes()).hexdigest() != catalog[key]["source_sha256"]:
        raise HTTPException(
            409, "PCD source has changed; re-review before serving this document revision"
        )
    return FileResponse(
        path, media_type="application/pdf", filename=path.name, content_disposition_type="inline"
    )
