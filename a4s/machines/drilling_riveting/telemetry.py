"""Timestamped, unit-normalized process/robot observations; no synthetic values."""

from datetime import datetime, timezone
import csv
import json
import math

from .service import WorkcellError

SIGNALS = {
    "spindle_speed": ("主轴转速", "Spindle speed", "r/min", "process"),
    "feed_rate": ("进给速度", "Feed rate", "mm/min", "process"),
    "drilling_force": ("钻削力", "Drilling force", "N", "process"),
    "drilling_torque": ("钻削扭矩", "Drilling torque", "N·m", "process"),
    "riveting_force": ("铆接力", "Riveting force", "N", "process"),
    "clamp_force": ("压脚夹紧力", "Clamping force", "daN", "process"),
    "displacement": ("位移", "Displacement", "mm", "process"),
    "air_pressure": ("设备气压", "Air pressure", "MPa", "process"),
    **{
        f"joint_{i}_{kind}": (f"关节{i}{zh}", f"Joint {i} {en}", unit, "robot_state")
        for i in range(1, 7)
        for kind, zh, en, unit in (
            ("angle", "角度", "angle", "deg"),
            ("velocity", "速度", "velocity", "deg/s"),
            ("torque", "力矩", "torque", "N·m"),
        )
    },
    **{
        f"tcp_{axis}": (f"末端{axis.upper()}", f"TCP {axis.upper()}", "mm", "robot_state")
        for axis in "xyz"
    },
    **{
        f"tcp_r{axis}": (f"末端R{axis.upper()}", f"TCP R{axis.upper()}", "deg", "robot_state")
        for axis in "xyz"
    },
}
STATE_FIELDS = {
    "run_mode": "robot_state",
    "task_status": "robot_state",
    "alarm_code": "robot_state",
    "process_event": "process",
}
CONVERSIONS = {
    "r/min": {"r/min": 1, "rpm": 1, "rad/s": 60 / (2 * math.pi)},
    "mm/min": {"mm/min": 1, "mm/s": 60, "m/s": 60000},
    "N": {"N": 1, "kN": 1000, "daN": 10},
    "daN": {"daN": 1, "N": 0.1, "kN": 100},
    "N·m": {"N·m": 1, "Nm": 1, "N*m": 1, "Nmm": 0.001},
    "mm": {"mm": 1, "m": 1000, "um": 0.001},
    "MPa": {"MPa": 1, "bar": 0.1, "kPa": 0.001, "Pa": 0.000001},
    "deg": {"deg": 1, "rad": 180 / math.pi},
    "deg/s": {"deg/s": 1, "rad/s": 180 / math.pi},
}


def descriptors():
    return {
        key: {"key": key, "label": {"zh": zh, "en": en}, "unit": unit, "modality": modality}
        for key, (zh, en, unit, modality) in SIGNALS.items()
    }


def normalize(frames, modality):
    if not isinstance(frames, list) or not 1 <= len(frames) <= 2000:
        raise WorkcellError("Provide between 1 and 2000 timestamped frames")
    normalized = []
    for frame in frames:
        try:
            moment = datetime.fromisoformat(frame["timestamp"].replace("Z", "+00:00"))
            if moment.tzinfo is None:
                raise ValueError()
            timestamp = moment.timestamp()
            if not math.isfinite(timestamp):
                raise ValueError()
            values = {}
            for key, item in frame.get("signals", {}).items():
                if key not in SIGNALS or SIGNALS[key][3] != modality:
                    raise WorkcellError("Signal is not declared for this modality: " + key)
                raw = item["value"]
                if (
                    isinstance(raw, bool)
                    or not isinstance(raw, (int, float))
                    or not math.isfinite(raw)
                ):
                    raise ValueError()
                unit = SIGNALS[key][2]
                multiplier = CONVERSIONS[unit].get(item["unit"])
                if multiplier is None:
                    raise WorkcellError("Unsupported unit for signal " + key)
                value = raw * multiplier
                if not math.isfinite(value):
                    raise ValueError()
                values[key] = {
                    "value": value,
                    "unit": unit,
                    "original_value": raw,
                    "original_unit": item["unit"],
                }
            states = frame.get("states", {})
            if not isinstance(states, dict) or any(
                key not in STATE_FIELDS
                or STATE_FIELDS[key] != modality
                or not isinstance(value, (str, int))
                or isinstance(value, bool)
                or len(str(value)) > 200
                for key, value in states.items()
            ):
                raise WorkcellError("State fields do not match the declared modality")
            if states:
                values["__states__"] = states
            if not values:
                raise ValueError()
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
            if isinstance(exc, WorkcellError):
                raise
            raise WorkcellError(
                "Frames require an offset timestamp and finite values with explicit units"
            ) from exc
        normalized.append((timestamp, values))
    return normalized


def extract(path, extension, modality, metadata=None):
    # Arbitrary archived JSON remains storable. Only the explicit schema projects onto KPI cards.
    if (
        modality not in ("process", "robot_state")
        or extension not in (".json", ".jsonl", ".csv", ".parquet")
        or path.stat().st_size > 8 * 1024 * 1024
    ):
        return []
    if extension in (".csv", ".parquet"):
        if extension == ".csv":
            with path.open(encoding="utf-8-sig") as stream:
                import itertools

                rows = list(itertools.islice(csv.DictReader(stream), 2000))
        else:
            import pyarrow.parquet as parquet

            batches = parquet.ParquetFile(path).iter_batches(batch_size=2000)
            batch = next(batches, None)
            rows = batch.to_pylist() if batch is not None else []
        try:
            units = json.loads((metadata or {}).get("units", ""))
        except (ValueError, TypeError):
            return []
        if not isinstance(units, dict):
            return []
        frames = []
        for row in rows:
            timestamp = row.get("timestamp") or row.get("capture_time")
            if not timestamp:
                return []
            values = {
                key: {"value": float(row[key]), "unit": unit}
                for key, unit in units.items()
                if key in SIGNALS and key in row and row[key] is not None and row[key] != ""
            }
            if values:
                frames.append(
                    {
                        "timestamp": timestamp.isoformat()
                        if isinstance(timestamp, datetime)
                        else str(timestamp),
                        "signals": values,
                    }
                )
        return normalize(frames, modality) if frames else []
    with path.open(encoding="utf-8-sig") as stream:
        document = (
            [json.loads(line) for line in stream if line.strip()]
            if extension == ".jsonl"
            else json.load(stream)
        )
    frames = document.get("frames") if isinstance(document, dict) else document
    if (
        isinstance(document, dict)
        and "timestamp" in document
        and ("signals" in document or "states" in document)
    ):
        frames = [document]
    if (
        not isinstance(frames, list)
        or not frames
        or not isinstance(frames[0], dict)
        or not ("signals" in frames[0] or "states" in frames[0])
    ):
        return []
    return normalize(frames, modality)


def store(conn, frames, metadata, sample_id, modality, received_at):
    conn.executemany(
        "INSERT INTO telemetry_frames VALUES (?,?,?,?,?,?,?,?,?,?)",
        [
            (
                sample_id + ":" + str(i),
                sample_id,
                modality,
                metadata["asset"],
                at,
                metadata["execution_id"],
                metadata.get("data_origin", "unspecified"),
                metadata["source_revision"],
                json.dumps(values),
                json.dumps({**metadata, "received_at": received_at}),
            )
            for i, (at, values) in enumerate(frames)
        ],
    )


def dashboard(
    asset, execution_id, seconds=900, origin="recorded", profile_key=None, condition_key=None
):
    from .multimodal import database

    now = datetime.now(timezone.utc).timestamp()
    with database() as conn:
        sources = {row["modality"]: dict(row) for row in conn.execute("SELECT * FROM sources")}
        rows = conn.execute(
            """SELECT * FROM telemetry_frames WHERE asset=? AND execution_id=? AND origin=?
            AND capture_at>=? AND capture_at<=? ORDER BY capture_at DESC LIMIT 10000""",
            (asset, execution_id, origin, now - seconds, now + 5),
        ).fetchall()
    series = {key: [] for key in SIGNALS}
    latest = {}
    events = []
    for row in reversed(rows):
        # A changed source/asset mapping must not silently inherit the old live values.
        source = sources[row["modality"]]
        if row["source_revision"] != source["revision"]:
            continue
        context = json.loads(row["context"])
        if (profile_key and context.get("profile_key") != profile_key) or (
            condition_key and context.get("condition_key") != condition_key
        ):
            continue
        for key, value in json.loads(row["signals"]).items():
            if key == "__states__":
                events.append(
                    {
                        "timestamp": row["capture_at"],
                        "states": value,
                        "sample_id": row["sample_id"],
                        "origin": origin,
                    }
                )
                continue
            series[key].append([row["capture_at"], value["value"]])
            age = max(0, now - row["capture_at"])
            adapter = json.loads(source["config"])["adapter"]
            status = (
                "simulation"
                if origin == "simulation"
                else "unspecified"
                if origin == "unspecified"
                else "live"
                if age <= 10 and adapter == "http_push" and origin == "recorded"
                else "stale"
                if adapter == "http_push" and age > 10
                else "recorded"
            )
            latest[key] = {
                **value,
                "timestamp": row["capture_at"],
                "status": status,
                "sample_id": row["sample_id"],
                "source_revision": row["source_revision"],
                "profile_key": context["profile_key"],
                "condition_key": context["condition_key"],
                "hole_id": context.get("hole_id"),
                "origin": origin,
            }
    counts = {key: len(points) for key, points in series.items()}
    for key, points in series.items():
        if len(points) > 600:
            from .previews import envelope

            series[key] = envelope([p[1] for p in points], [p[0] for p in points])
    return {
        "asset": asset,
        "execution_id": execution_id,
        "observed_at": now,
        "events": events[-200:],
        "signals": [
            {**spec, "latest": latest.get(key), "count": counts[key], "points": series[key]}
            for key, spec in descriptors().items()
        ],
    }
