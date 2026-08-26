import json
import logging
import time
from collections import Counter, defaultdict
from threading import Lock
from typing import Any, Optional

SERVICE_NAME = "websocket-service"

logger = logging.getLogger("extension_bot")
logging.basicConfig(level=logging.INFO)

_COUNTERS: Counter[str] = Counter()
_LATENCY_SUMS: Counter[str] = Counter()
_LATENCY_COUNTS: Counter[str] = Counter()

_error_counts_by_stage: dict[str, int] = defaultdict(int)
_disconnect_counts_by_stage: dict[str, int] = defaultdict(int)
_error_counts_total: int = 0

_LOCK = Lock()


def elapsed_ms(start_time: float) -> float:
    return round((time.perf_counter() - start_time) * 1000, 2)


def _label_key(metric: str, labels: dict[str, Any]) -> str:
    if not labels:
        return metric

    label_part = ",".join(f"{key}={value}" for key, value in sorted(labels.items()))
    return f"{metric}|{label_part}"


def log_event(*args, **kwargs) -> None:
    """
    Supports both call styles.

    Old style:
        log_event(request_id, event, message, error_code=..., extra=...)

    New style:
        log_event(event, service=..., request_id=..., error_type=..., ...)
    """

    if len(args) >= 3:
        request_id = args[0]
        event = args[1]
        message = args[2]

    elif len(args) == 1:
        event = args[0]
        request_id = kwargs.pop("request_id", None)
        message = kwargs.pop("message", None)

    else:
        raise TypeError(
            "log_event requires either (request_id, event, message) or (event, ...)"
        )

    service = kwargs.pop("service", SERVICE_NAME)
    chat_id = kwargs.pop("chat_id", None)
    model_key = kwargs.pop("model_key", None)
    status = kwargs.pop("status", "info")
    error_code = kwargs.pop("error_code", None)
    error_type = kwargs.pop("error_type", None)
    error = kwargs.pop("error", None)
    latency_ms = kwargs.pop("latency_ms", None)
    extra = kwargs.pop("extra", None)

    entry = {
        "ts": time.time(),
        "service": service,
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
    if error_type is not None:
        entry["error_type"] = error_type
    if error is not None:
        entry["error"] = error
    if latency_ms is not None:
        entry["latency_ms"] = latency_ms

    if extra:
        entry.update(extra)

    if kwargs:
        entry.update(kwargs)

    logger.info(json.dumps(entry, default=str))


def incr(metric: str, **labels: Any) -> None:
    key = _label_key(metric, labels)

    with _LOCK:
        _COUNTERS[key] += 1


def observe_latency(metric: str, latency_ms: float, **labels: Any) -> None:
    key = _label_key(metric, labels)

    with _LOCK:
        _LATENCY_SUMS[key] += latency_ms
        _LATENCY_COUNTS[key] += 1


def record_error(stage: str, error_code: Optional[str] = None) -> None:
    global _error_counts_total

    with _LOCK:
        _error_counts_total += 1
        _error_counts_by_stage[stage] += 1

    labels: dict[str, Any] = {
        "service": SERVICE_NAME,
        "stage": stage,
    }

    if error_code is not None:
        labels["error_code"] = error_code

    incr("error_count_total", **labels)


def record_disconnect(stage: str) -> None:
    with _LOCK:
        _disconnect_counts_by_stage[stage] += 1

    incr(
        "websocket_disconnect_count",
        service=SERVICE_NAME,
        stage=stage,
    )


def metrics_snapshot() -> dict[str, Any]:
    with _LOCK:
        return {
            "service": SERVICE_NAME,
            "error_count_total": _error_counts_total,
            "error_count_by_stage": dict(_error_counts_by_stage),
            "disconnect_count_by_stage": dict(_disconnect_counts_by_stage),
            "counters": dict(_COUNTERS),
            "latency_sums_ms": dict(_LATENCY_SUMS),
            "latency_counts": dict(_LATENCY_COUNTS),
        }


def get_metrics() -> dict[str, Any]:
    return metrics_snapshot()