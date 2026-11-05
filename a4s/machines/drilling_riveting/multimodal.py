"""Seven document-derived data contracts and durable source/sample storage.

AAS describes meaning and supported formats. SQLite stores source configuration
and sample provenance; large payloads are files addressed by generated IDs.
External sensor/database transports are explicitly reserved, not fake connections.
"""

from __future__ import annotations

from contextlib import contextmanager
import csv
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uuid

SOURCE = "多模态数据格式与类型总表.docx"
SOURCE_HASH = "7ad988e78f3b1f20e7dcd409c455d4dae182aa948faeb6bed902d2a059e5ecd9"
CONTRACTS = [
    (
        "image",
        "图像数据",
        "Images",
        "PNG",
        ".png",
        "image/png",
        "2D raster",
        "铆钉头部、孔口与周边表面；几何测量另需标定与成像条件。",
        "Rivet heads, holes and surfaces. Geometry requires calibration and imaging conditions.",
    ),
    (
        "video",
        "视频流数据",
        "Video",
        "MP4,PNG",
        ".mp4,.png",
        "video/mp4",
        "Encoded video / keyframes",
        "连续钻铆、机械臂运动和关键工序片段，关联工序与传感时间轴。",
        "Drilling/riveting video and keyframes linked to process and sensor timelines.",
    ),
    (
        "audio",
        "音频数据",
        "Audio",
        "WAV",
        ".wav",
        "audio/wav",
        "Sampled waveform",
        "单通道或多通道钻削、铆接及设备背景录音。",
        "Single/multichannel recordings of drilling, riveting and background sound.",
    ),
    (
        "vibration",
        "振动传感数据",
        "Vibration",
        "HDF5",
        ".h5,.hdf5",
        "application/x-hdf5",
        "Numeric time series",
        "单轴或三轴加速度，记录通道、采样时刻与传感器位置。",
        "Single/three-axis acceleration with channels, sample times and sensor placement.",
    ),
    (
        "robot_state",
        "机械臂状态数据",
        "Robot state",
        "Parquet,CSV,JSON,JSONL",
        ".parquet,.csv,.json,.jsonl",
        "application/octet-stream",
        "Time series / events",
        "关节角、速度、末端位姿、运行模式、任务与报警；力矩按接口能力采集。",
        "Joint angles, velocities, tool pose, modes, task and alarms; torque where supported.",
    ),
    (
        "process",
        "钻铆设备过程数据",
        "Process data",
        "JSON",
        ".json",
        "application/json",
        "Process records",
        "转速、进给、钻削力与扭矩、铆接力、压紧力、位移和工序事件。",
        "Speed, feed, drilling force/torque, riveting/clamping forces, displacement and process events.",
    ),
    (
        "annotation",
        "数据标注及元数据",
        "Annotations & metadata",
        "CSV",
        ".csv",
        "text/csv",
        "Annotation table",
        "类别、框、掩膜路径、工件与孔位、时间、设备、采样、单位及标定版本。",
        "Labels, boxes, mask paths, workpiece/hole IDs, timestamps, assets, sampling, units and calibration versions.",
    ),
]
ADAPTERS = {
    "manual_upload": "implemented",
    "http_push": "implemented",
    "database": "reserved",
    "mqtt": "reserved",
    "opcua": "reserved",
}


def contracts():
    return [
        {
            "key": key,
            "label": {"zh": zh, "en": en},
            "formats": formats.split(","),
            "extensions": extensions.split(","),
            "media_type": media,
            "data_type": dtype,
            "description": {"zh": desc, "en": desc_en},
            "source": SOURCE,
            "required_context": "asset,profile,condition,execution_id; capture_time when known",
            "metadata_fields": "capture_time,sample_rate_hz,channels,units,calibration_version,sensor_position,hole_id",
        }
        for key, zh, en, formats, extensions, media, dtype, desc, desc_en in CONTRACTS
    ]


def interface_model():
    from .model import DATA_ID, encode, submodel
    from .telemetry import descriptors, STATE_FIELDS

    return submodel(
        DATA_ID,
        "MultimodalDataInterfaces",
        [
            encode("source", {"document": SOURCE, "sha256": SOURCE_HASH}),
            encode(
                "modalities",
                {
                    row["key"]: {
                        **row,
                        "formats": ",".join(row["formats"]),
                        "extensions": ",".join(row["extensions"]),
                    }
                    for row in contracts()
                },
            ),
            encode("adapters", ADAPTERS),
            encode("signals", descriptors()),
            encode("state_fields", STATE_FIELDS),
            encode(
                "stream_contract",
                {
                    "schema_version": 1,
                    "endpoint": "/api/workstation/data/stream/{modality}",
                    "frame_fields": "timestamp (ISO8601 offset),signals.{key}.{value,unit}",
                    "modalities": "process,robot_state",
                    "maximum_frames": 2000,
                    "live_max_age_seconds": 10,
                },
            ),
            encode(
                "storage",
                {
                    "metadata": "sqlite",
                    "payloads": "file_objects",
                    "ingestion": "/api/workstation/data/ingest/{modality}",
                    "real_device_connected": False,
                },
            ),
        ],
    )


def read_contracts(client):
    from .model import DATA_ID, decode

    sm = client.get_submodel(DATA_ID)
    rows = next(decode(el) for el in sm["submodelElements"] if el["idShort"] == "modalities")
    result = []
    for row in rows.values():
        result.append(
            {
                **row,
                "formats": row["formats"].split(","),
                "extensions": row["extensions"].split(","),
            }
        )
    return result


def storage_root():
    explicit = os.getenv("A4S_WORKSTATION_DATA")
    if explicit:
        return Path(explicit).expanduser()
    return (
        Path(os.getenv("A4S_HOME", str(Path.home() / ".a4s"))).expanduser()
        / "workstation"
        / "drilling-riveting"
    )


@contextmanager
def database():
    root = storage_root()
    root.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(root / "multimodal.sqlite3", timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sources (
              modality TEXT PRIMARY KEY, revision INTEGER NOT NULL, config TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS source_changes (
              id TEXT PRIMARY KEY, modality TEXT NOT NULL, revision INTEGER NOT NULL,
              config TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS samples (
              id TEXT PRIMARY KEY, modality TEXT NOT NULL, source_revision INTEGER NOT NULL,
              filename TEXT NOT NULL, extension TEXT NOT NULL, sha256 TEXT NOT NULL, bytes INTEGER NOT NULL,
              object_key TEXT NOT NULL, received_at TEXT NOT NULL, metadata TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS sample_modality ON samples(modality, received_at);
            CREATE TABLE IF NOT EXISTS telemetry_frames (
              id TEXT PRIMARY KEY, sample_id TEXT NOT NULL, modality TEXT NOT NULL,
              asset TEXT NOT NULL, capture_at REAL NOT NULL, execution_id TEXT NOT NULL,
              origin TEXT NOT NULL, source_revision INTEGER NOT NULL, signals TEXT NOT NULL, context TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS telemetry_context ON telemetry_frames(asset,execution_id,origin,capture_at);
            PRAGMA user_version=2;
        """)
        from .model import now

        for row in contracts():
            config = {
                "adapter": "manual_upload",
                "asset": "cell",
                "endpoint": "",
                "topic": "",
                "connection_ref": "",
            }
            conn.execute(
                "INSERT OR IGNORE INTO sources VALUES (?,0,?,?)",
                (row["key"], json.dumps(config), now()),
            )
        conn.commit()
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def overview():
    with database() as conn:
        counts = {
            row["modality"]: row["n"]
            for row in conn.execute("SELECT modality,COUNT(*) AS n FROM samples GROUP BY modality")
        }
        sources = [
            {
                "modality": row["modality"],
                "revision": row["revision"],
                "config": json.loads(row["config"]),
                "updated_at": row["updated_at"],
                "sample_count": counts.get(row["modality"], 0),
                "adapter_state": ADAPTERS[json.loads(row["config"])["adapter"]],
            }
            for row in conn.execute("SELECT * FROM sources ORDER BY modality")
        ]
        return {
            "storage": {
                "backend": "SQLite",
                "ready": conn.execute("PRAGMA quick_check").fetchone()[0] == "ok",
                "schema_version": 2,
                "sample_count": sum(counts.values()),
            },
            "sources": sources,
            "adapters": ADAPTERS,
        }


def configure(modality, expected_revision, config):
    from .model import now
    from .service import WorkcellError

    with database() as conn:
        stamp = now()
        payload = json.dumps(config, ensure_ascii=False)
        changed = conn.execute(
            "UPDATE sources SET revision=revision+1,config=?,updated_at=? WHERE modality=? AND revision=?",
            (payload, stamp, modality, expected_revision),
        ).rowcount
        if not changed:
            raise WorkcellError("Data source changed. Refresh before saving.", 409)
        revision = expected_revision + 1
        conn.execute(
            "INSERT INTO source_changes VALUES (?,?,?,?,?)",
            (uuid.uuid4().hex, modality, revision, payload, stamp),
        )
    return {
        "modality": modality,
        "revision": revision,
        "config": config,
        "adapter_state": ADAPTERS[config["adapter"]],
    }


def _check_payload(path, extension):
    from .service import WorkcellError

    with path.open("rb") as stream:
        header = stream.read(512)
        stream.seek(max(0, path.stat().st_size - 4))
        tail = stream.read()
    if extension == ".png":
        from PIL import Image

        try:
            with Image.open(path) as img:
                if img.format != "PNG":
                    raise ValueError("Not a PNG")
                img.verify()
        except Exception as exc:
            raise WorkcellError("Invalid PNG payload.") from exc
    elif extension == ".mp4" and b"ftyp" not in header[:64]:
        raise WorkcellError("Invalid MP4 container signature.")
    elif extension == ".wav" and not (header.startswith(b"RIFF") and header[8:12] == b"WAVE"):
        raise WorkcellError("Invalid WAV container signature.")
    elif extension in (".h5", ".hdf5") and not header.startswith(b"\x89HDF\r\n\x1a\n"):
        raise WorkcellError("Invalid HDF5 container signature.")
    elif extension == ".parquet" and not (header.startswith(b"PAR1") and tail == b"PAR1"):
        raise WorkcellError("Invalid Parquet container signature.")
    elif extension in (".json", ".jsonl", ".csv"):
        try:
            with path.open(encoding="utf-8-sig") as stream:
                if extension == ".json":
                    json.load(
                        stream,
                        parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
                    )
                elif extension == ".jsonl":
                    count = 0
                    for line in stream:
                        if line.strip():
                            json.loads(
                                line,
                                parse_constant=lambda value: (_ for _ in ()).throw(
                                    ValueError(value)
                                ),
                            )
                            count += 1
                    if not count:
                        raise ValueError("Empty JSONL")
                else:
                    reader = csv.reader(stream, strict=True)
                    first = next(reader)
                    if not first or not any(first):
                        raise ValueError("Empty CSV header")
                    for _ in reader:
                        pass
        except (ValueError, UnicodeError, StopIteration, csv.Error) as exc:
            raise WorkcellError("Invalid structured text payload.") from exc


def ingest(contract, filename, stream, metadata):
    from .model import now
    from .service import WorkcellError

    extension = Path(filename).suffix.lower()
    if extension not in contract["extensions"]:
        raise WorkcellError("File format does not match the selected data contract.")
    identifier = uuid.uuid4().hex
    folder = storage_root() / "objects"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (identifier + extension)
    partial = folder / (identifier + ".part")
    digest, size = hashlib.sha256(), 0
    maximum = int(os.getenv("A4S_WORKSTATION_UPLOAD_MAX", str(128 * 1024 * 1024)))
    try:
        with partial.open("xb") as out:
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                if size > maximum:
                    raise WorkcellError("Data payload exceeds the configured upload limit.", 413)
                digest.update(chunk)
                out.write(chunk)
        if not size:
            raise WorkcellError("Data payload is empty.")
        _check_payload(partial, extension)
        from . import telemetry

        frames = telemetry.extract(partial, extension, contract["key"], metadata)
        partial.replace(target)
        with database() as conn:
            source = conn.execute(
                "SELECT * FROM sources WHERE modality=?", (contract["key"],)
            ).fetchone()
            if source["revision"] != metadata.get("source_revision", source["revision"]):
                raise WorkcellError("Data source changed. Refresh before uploading.", 409)
            if json.loads(source["config"])["adapter"] not in ("manual_upload", "http_push"):
                raise WorkcellError(
                    "This transport adapter is reserved and cannot receive uploads yet.", 409
                )
            if metadata.get("asset", "cell") != json.loads(source["config"])["asset"]:
                raise WorkcellError("Sample asset does not match the configured source", 409)
            conn.execute(
                "INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    identifier,
                    contract["key"],
                    source["revision"],
                    Path(filename.replace("\\", "/")).name,
                    extension,
                    digest.hexdigest(),
                    size,
                    target.name,
                    now(),
                    json.dumps(metadata, ensure_ascii=False),
                ),
            )
            record = _sample_dict(
                conn.execute("SELECT * FROM samples WHERE id=?", (identifier,)).fetchone()
            )
            telemetry.store(
                conn,
                frames,
                {**metadata, "source_revision": source["revision"]},
                identifier,
                contract["key"],
                record["received_at"],
            )
        return record
    except Exception:
        partial.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise


def samples(
    modality=None,
    limit=50,
    asset=None,
    execution_id=None,
    origin=None,
    profile_key=None,
    condition_key=None,
):
    with database() as conn:
        clauses, values = [], []
        if modality:
            clauses.append("modality=?")
            values.append(modality)
        for field, value in {
            "asset": asset,
            "execution_id": execution_id,
            "data_origin": origin,
            "profile_key": profile_key,
            "condition_key": condition_key,
        }.items():
            if value is not None:
                clauses.append(f"json_extract(metadata,'$.{field}')=?")
                values.append(value)
        query = (
            "SELECT * FROM samples"
            + (" WHERE " + " AND ".join(clauses) if clauses else "")
            + " ORDER BY received_at DESC LIMIT ?"
        )
        rows = conn.execute(query, [*values, limit])
        return [_sample_dict(row) for row in rows]


def _sample_dict(row):
    return {
        key: value for key, value in dict(row).items() if key not in ("object_key", "metadata")
    } | {"metadata": json.loads(row["metadata"])}


def sample(identifier):
    from .service import WorkcellError

    with database() as conn:
        row = conn.execute("SELECT * FROM samples WHERE id=?", (identifier,)).fetchone()
        if not row:
            raise WorkcellError("Data sample not found.", 404)
        return _sample_dict(row)


def sample_file(identifier):
    from .service import WorkcellError

    with database() as conn:
        row = conn.execute("SELECT object_key FROM samples WHERE id=?", (identifier,)).fetchone()
        if not row:
            raise WorkcellError("Data sample not found.", 404)
        path = storage_root() / "objects" / row["object_key"]
        if not path.is_file():
            raise WorkcellError("Stored payload is unavailable.", 404)
        return path
