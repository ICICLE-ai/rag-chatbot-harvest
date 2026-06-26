import os
from typing import Any

import httpx

from websocket_service.schemas import ModelInput, ModelOutput


MODEL_SERVICE_URL = os.getenv("MODEL_SERVICE_URL", "http://127.0.0.1:8002")

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "qwen-2.5-1.5b")

MODELS = {
    "llama-3.2-1b-instruct": {
        "display_name": "Llama 3.2 1B Instruct",
        "adapter": "model-service",
        "enabled": True,
    },
    "llama-3.2-3b": {
        "display_name": "Llama 3.2 3B",
        "adapter": "model-service",
        "enabled": True,
    },
    "qwen-2.5-1.5b": {
        "display_name": "Qwen 2.5 1.5B Instruct",
        "adapter": "model-service",
        "enabled": True,
    },
    "gemma-3-4b": {
        "display_name": "Gemma 3 4B",
        "adapter": "model-service",
        "enabled": False,
    },
}


async def get_model_response(model_input: ModelInput) -> ModelOutput:
    payload = {
        "request_id": model_input.request_id,
        "model_key": model_input.model_key,
        "messages": [
            message.model_dump()
            for message in model_input.messages
        ],
        "generation_config": {
            "max_new_tokens": model_input.max_new_tokens,
            "temperature": model_input.temperature,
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

        return ModelOutput(
            text=data.get("text", ""),
            model_key=data.get("model_key", model_input.model_key),
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            latency_ms=data.get("latency_ms"),
            status=data.get("status", "success"),
            error=data.get("error"),
            finish_reason=None,
        )

    except Exception as e:
        return ModelOutput(
            text="",
            model_key=model_input.model_key,
            input_tokens=0,
            output_tokens=0,
            latency_ms=None,
            status="error",
            error=str(e),
            finish_reason="error",
        )