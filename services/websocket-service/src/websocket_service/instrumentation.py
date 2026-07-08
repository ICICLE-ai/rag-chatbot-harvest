import json
import time
from collections import defaultdict
from typing import Optional

SERVICE_NAME = "websocket-service"

_error_counts_by_stage: dict[str, int] = defaultdict(int)
_error_counts_total: int = 0
_disconnect_counts_by_stage: dict[str, int] = defaultdict(int)


def log_event(
    request_id: Optional[str],
    event: str,
    message: str,
    error_code: Optional[str] = None,
    error: Optional[str] = None,
    extra: Optional[dict] = None,
    chat_id: Optional[int] = None,
    model_key: Optional[str] = None,
    status: str = "info",
    latency_ms: Optional[float] = None,
):
    entry = {
        "ts": time.time(),
        "service": SERVICE_NAME,
        "event": event,
        "request_id": request_id,
        "message": message,
        "status": status,
    }
    
    if chat_id is not None:
        entry["chat_id"] = chat_id
    if model_key is not None:
        entry["model_key"] = model_key
    if error_code is not None:
        entry["error_code"] = error_code
    if error is not None:
        entry["error"] = error
    if latency_ms is not None:
        entry["latency_ms"] = latency_ms
    if extra:
        entry.update(extra)
 
    print(json.dumps(entry))


def record_error(stage: str, error_code: Optional[str] = None):
    global _error_counts_total
    _error_counts_total += 1
    _error_counts_by_stage[stage] += 1


def record_disconnect(stage: str):
    _disconnect_counts_by_stage[stage] += 1


def get_metrics() -> dict:
    return {
        "service": SERVICE_NAME,
        "error_count_total": _error_counts_total,
        "error_count_by_stage": dict(_error_counts_by_stage),
        "disconnect_count_by_stage": dict(_disconnect_counts_by_stage),
    }