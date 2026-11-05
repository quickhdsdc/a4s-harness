"""Read actual OpenMES work orders and registered equipment without creating records."""

from datetime import datetime, timezone
import threading
import time

from fastapi import APIRouter, HTTPException

from ..mesctl.client import Config, MesClient, MesError

router = APIRouter(prefix="/api/workstation", tags=["Workstation MES"])
_lock = threading.Lock()
_cache = None
_cache_at = 0
_cache_key = None


@router.get("/mes")
def mes_context():
    global _cache, _cache_at, _cache_key
    try:
        config = Config.from_env()
        # Include identity in the private cache key; credentials never enter responses.
        key = (config.endpoint, config.token)
        with _lock:
            if _cache is not None and key == _cache_key and time.monotonic() - _cache_at < 5:
                return _cache
            with MesClient(config) as client:
                lines = client.rows("/api/v1/lines")
                orders = client.rows("/api/v1/work-orders")
                workstations = []
                for line in lines:
                    rows = line.get("workstations")
                    if rows is None:
                        rows = client.rows(f"/api/v1/lines/{int(line['id'])}/workstations")
                    workstations.extend({**row, "line_id": line["id"]} for row in rows)
            _cache = {
                "endpoint": config.endpoint,
                "observed_at": datetime.now(timezone.utc).isoformat(),
                "lines": [
                    {k: row.get(k) for k in ("id", "code", "name", "is_active")} for row in lines
                ],
                "orders": [
                    {
                        k: row.get(k)
                        for k in (
                            "id",
                            "order_no",
                            "line_id",
                            "status",
                            "planned_qty",
                            "produced_qty",
                            "planned_start_at",
                            "planned_end_at",
                            "due_date",
                            "product_type",
                        )
                    }
                    for row in orders
                ],
                "workstations": [
                    {
                        k: row.get(k)
                        for k in ("id", "name", "code", "line_id", "status", "custom_fields")
                    }
                    for row in workstations
                ],
            }
            _cache_key, _cache_at = key, time.monotonic()
            return _cache
    except (MesError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "OpenMES is unavailable or not configured") from exc
