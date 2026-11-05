"""Bounded previews of stored signals/media; physical units are never inferred."""

import csv
from datetime import datetime
import json
import math
import wave

import numpy as np

from .service import WorkcellError


def spectrum(values, rate):
    values = np.asarray(values, dtype=float)[:65536]
    if len(values) < 4 or not np.isfinite(values).all() or not math.isfinite(rate) or rate <= 0:
        return []
    window = np.hanning(len(values))
    amplitude = 2 * np.abs(np.fft.rfft(values * window)) / window.sum()
    amplitude[0] /= 2
    return envelope(amplitude, np.fft.rfftfreq(len(values), 1 / rate))


def envelope(values, x=None, maximum=600):
    values = np.asarray(values, dtype=float).reshape(-1)
    times = np.arange(len(values)) if x is None else np.asarray(x)
    if len(times) != len(values):
        raise WorkcellError("Time and signal lengths differ")
    result = []
    size = max(1, math.ceil(len(values) / ((maximum - 2) // 2)))
    for start in range(0, len(values), size):
        block = values[start : start + size]
        indices = np.flatnonzero(np.isfinite(block))
        if not len(indices):
            continue
        for i in sorted(
            {int(indices[np.argmin(block[indices])]), int(indices[np.argmax(block[indices])])}
        ):
            at = float(times[start + i])
            if math.isfinite(at):
                result.append([at, float(block[i])])
    for index in (0, len(values) - 1):
        if (
            len(values)
            and math.isfinite(float(values[index]))
            and math.isfinite(float(times[index]))
        ):
            point = [float(times[index]), float(values[index])]
            if point not in result:
                result.append(point)
    return sorted(result, key=lambda point: point[0])


def _columns(rows, units=""):
    keys = list(dict.fromkeys(key for row in rows[:100] for key in row))[:48]
    series = []
    times = None
    try:
        field = next(key for key in ("timestamp", "capture_time") if rows and key in rows[0])
        dates = [
            row[field]
            if isinstance(row[field], datetime)
            else datetime.fromisoformat(str(row[field]).replace("Z", "+00:00"))
            for row in rows
        ]
        if all(date.tzinfo for date in dates):
            times = [date.timestamp() for date in dates]
    except (KeyError, ValueError, TypeError, StopIteration):
        pass
    try:
        unit_map = json.loads(units) if units.strip().startswith("{") else {}
    except ValueError:
        unit_map = {}
    for key in keys:
        values = []
        for row in rows:
            try:
                values.append(float(row.get(key)))
            except (ValueError, TypeError):
                values.append(float("nan"))
        if any(math.isfinite(v) for v in values):
            series.append(
                {
                    "key": key,
                    "unit": unit_map.get(key, ""),
                    "points": envelope(values, times),
                    "samples": len(values),
                }
            )
    return {
        "kind": "table",
        "x_unit": "epoch" if times is not None else "sample",
        "series": series,
        "columns": keys,
        "rows": [{key: str(row.get(key, ""))[:300] for key in keys} for row in rows[:50]],
        "row_count": len(rows),
    }


def preview(path, record):
    extension = record["extension"]
    base = {
        "id": record["id"],
        "modality": record["modality"],
        "metadata": record["metadata"],
        "filename": record["filename"],
        "series": [],
    }
    if extension in (".png", ".mp4"):
        return {**base, "kind": "image" if extension == ".png" else "video"}
    if extension == ".wav":
        with wave.open(str(path), "rb") as audio:
            rate, channels, width = audio.getframerate(), audio.getnchannels(), audio.getsampwidth()
            count = min(audio.getnframes(), rate * 60)
            payload = audio.readframes(count)
            total = audio.getnframes()
        if width == 1:
            data = (np.frombuffer(payload, np.uint8).astype(float) - 128) / 128
        elif width in (2, 4):
            data = np.frombuffer(payload, "<i" + str(width)).astype(float) / 2 ** (width * 8 - 1)
        elif width == 3:
            data = np.frombuffer(payload, np.uint8).reshape(-1, 3).astype(np.int32)
            data = data[:, 0] | (data[:, 1] << 8) | (data[:, 2] << 16)
            data = ((data ^ 0x800000) - 0x800000) / 8388608
        else:
            raise WorkcellError("Unsupported WAV sample encoding")
        data = data.reshape(-1, channels)
        return {
            **base,
            "kind": "audio",
            "x_unit": "s",
            "sample_rate_hz": rate,
            "duration_seconds": total / rate,
            "preview_seconds": count / rate,
            "series": [
                {
                    "key": f"channel_{i + 1}",
                    "unit": "FS",
                    "samples": total,
                    "points": envelope(data[:, i], np.arange(count) / rate),
                    "spectrum": spectrum(data[:, i], rate),
                }
                for i in range(min(channels, 8))
            ],
        }
    if extension in (".h5", ".hdf5"):
        import h5py

        series = []
        with h5py.File(path, "r") as source:
            names = []
            source.visititems(
                lambda name, item: (
                    names.append(name)
                    if isinstance(item, h5py.Dataset)
                    and 1 <= len(item.shape) <= 2
                    and (
                        np.issubdtype(item.dtype, np.floating)
                        or np.issubdtype(item.dtype, np.integer)
                    )
                    else None
                )
            )
            for name in names[:16]:
                dataset = source[name]
                # Read a bounded preview; retain actual dataset path, units and sampling metadata.
                count = min(dataset.shape[0], 1_000_000)
                columns = 1 if len(dataset.shape) == 1 else min(dataset.shape[1], 8)
                rate = dataset.attrs.get("sample_rate_hz", record["metadata"].get("sample_rate_hz"))
                rate = float(rate) if rate is not None and float(rate) > 0 else None
                unit = dataset.attrs.get("unit", dataset.attrs.get("units", ""))
                unit = unit.decode(errors="replace") if isinstance(unit, bytes) else str(unit)
                for column in range(columns):
                    values = dataset[:count] if len(dataset.shape) == 1 else dataset[:count, column]
                    series.append(
                        {
                            "key": name + (f"[{column}]" if columns > 1 else ""),
                            "unit": unit,
                            "samples": dataset.shape[0],
                            "preview_samples": count,
                            "sample_rate_hz": rate,
                            "x_unit": "s" if rate else "sample",
                            "points": envelope(values, np.arange(count) / rate if rate else None),
                            "spectrum": spectrum(values, rate) if rate else [],
                        }
                    )
        return {**base, "kind": "signals", "x_unit": "sample", "series": series}
    rows = []
    if extension == ".parquet":
        import pyarrow.parquet as parquet

        file = parquet.ParquetFile(path)
        for batch in file.iter_batches(batch_size=10000):
            rows.extend(batch.to_pylist())
            if len(rows) >= 10000:
                break
        table = _columns(rows[:10000], record["metadata"].get("units", ""))
        table["row_count"] = file.metadata.num_rows
        return {**base, **table}
    if path.stat().st_size > 8 * 1024 * 1024:
        raise WorkcellError("Structured preview is limited to 8 MiB; download the original file")
    with path.open(encoding="utf-8-sig") as stream:
        if extension == ".csv":
            for row in csv.DictReader(stream):
                rows.append(row)
                if len(rows) == 10000:
                    break
        elif extension == ".jsonl":
            for line in stream:
                if line.strip():
                    rows.append(json.loads(line))
                if len(rows) == 10000:
                    break
        else:
            document = json.load(stream)
            if not isinstance(document, (dict, list)):
                raise WorkcellError("Preview expects an object or object rows")
            rows = (
                document
                if isinstance(document, list)
                else document.get("frames", document.get("samples", [document]))
            )
    # Canonical timestamped process records become real-time axes, not index-based animation.
    if rows and isinstance(rows[0], dict) and "signals" in rows[0] and "timestamp" in rows[0]:
        from .telemetry import normalize, descriptors

        normalized = normalize(rows[:2000], record["modality"])
        series = []
        for key, spec in descriptors().items():
            points = [[at, values[key]["value"]] for at, values in normalized if key in values]
            if points:
                series.append(
                    {"key": key, "unit": spec["unit"], "samples": len(points), "points": points}
                )
        return {**base, "kind": "signals", "x_unit": "epoch", "series": series}
    if not all(isinstance(row, dict) for row in rows):
        raise WorkcellError("Preview expects object rows")
    return {**base, **_columns(rows[:10000], record["metadata"].get("units", ""))}
