import os
from typing import Any, Optional
import time

import httpx

from websocket_service.instrumentation import incr
from websocket_service.schemas import ModelOutput


MODEL_SERVICE_URL = os.getenv("MODEL_SERVICE_URL", "http://127.0.0.1:8002")

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "llama-3.2-3b")

MODELS = {
    "llama-3.2-1b-instruct": {
        "display_name": "Llama 3.2 1B Instruct",
        "adapter": "model-service",
        "enabled": False,
    },
    "llama-3.2-3b": {
        "display_name": "Llama 3.2 3B",
        "adapter": "model-service",
        "enabled": True,
    },
    "qwen-2.5-1.5b": {
        "display_name": "Qwen 2.5 1.5B Instruct",
        "adapter": "model-service",
        "enabled": False,
    },
    "gemma-3-4b": {
        "display_name": "Gemma 3 4B",
        "adapter": "model-service",
        "enabled": False,
    },
}


async def get_model_response(
    chat_id: Optional[int],
    current_message: str,
    model_key: str,
    request_id: str,
    max_new_tokens: int = 40, #local testing
    temperature: float = 0.7,
    system_prompt: str = "You are a helpful agricultural extension chatbot.",
    rag_chunks: Optional[list[dict[str, Any]]] = None,
) -> ModelOutput:
    start_time = time.perf_counter()
    payload = {
        "request_id": request_id,
        "model_key": model_key,
        "chat_id": chat_id,
        "current_message": current_message,
        "system_prompt": system_prompt,
        "rag_chunks": rag_chunks or [],
        "generation_config": {
            "max_new_tokens": max_new_tokens,
            "temperature": temperature,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{MODEL_SERVICE_URL}/generate",
                json=payload,
            )

        response.raise_for_status()
        data: dict[str, Any] = response.json()
        usage = data.get("usage") or {}
        
        response_latency_ms = data.get("latency_ms")
        if response_latency_ms is None:
            response_latency_ms = usage.get("latency_ms")
        if response_latency_ms is None:
            response_latency_ms = (time.perf_counter() - start_time) * 1000

        return ModelOutput(
            text=data.get("text", ""),
            model_key=data.get("model_key", model_key),
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            latency_ms=data.get("latency_ms") or 0.0,
            status=data.get("status", "success"),
            error=data.get("error"),
            finish_reason=None,
        )

    except httpx.TimeoutException as e:
        incr("model_service_timeout_count")

        return ModelOutput(
            text="",
            model_key=model_key,
            input_tokens=0,
            output_tokens=0,
            latency_ms=(time.perf_counter() - start_time) * 1000,
            status="error",
            error=str(e),
            finish_reason="timeout",
        )

    except Exception as e:
        return ModelOutput(
            text="",
            model_key=model_key,
            input_tokens=0,
            output_tokens=0,
            latency_ms=0.0,
            status="error",
            error=str(e),
            finish_reason="error",
        )
