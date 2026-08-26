import os
import time

import httpx

from model_service.schemas import ModelInput, ModelOutput
from model_service.instrumentation import (
    elapsed_ms,
    incr,
    log_event,
    observe_latency,
)


SERVICE_NAME = "model-service"

VLLM_BASE_URL = os.getenv(
    "VLLM_BASE_URL",
    "http://vllm-service:8000",
).rstrip("/")


class VLLMAdapter:
    def __init__(self, model_key: str, config: dict):
        self.model_key = model_key
        self.config = config
        self.model_id = config["model_id"]

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        start_time = time.perf_counter()

        try:
            log_event(
                "vllm_generation_started",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="info",
            )

            messages = [
                {
                    "role": message.role,
                    "content": message.content,
                }
                for message in model_input.messages
            ]

            payload = {
                "model": self.model_id,
                "messages": messages,
                "max_tokens": model_input.max_new_tokens,
                "temperature": model_input.temperature,
            }

            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    f"{VLLM_BASE_URL}/v1/chat/completions",
                    json=payload,
                )

            response.raise_for_status()
            data = response.json()

            choice = data["choices"][0]
            usage = data.get("usage", {})

            answer = choice["message"]["content"].strip()

            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)

            latency_ms = elapsed_ms(start_time)

            observe_latency(
                "model_generation_latency_ms",
                latency_ms,
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                model_id=self.model_id,
                backend="vllm",
                result="success",
            )

            log_event(
                "vllm_generation_completed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="success",
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                finish_reason=choice.get("finish_reason"),
            )

            return ModelOutput(
                text=answer,
                model_key=model_input.model_key,
                model_id=self.model_id,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                status="success",
                error=None,
                finish_reason=choice.get("finish_reason"),
            )

        except Exception as exc:
            latency_ms = elapsed_ms(start_time)

            incr(
                "model_generation_failure_count",
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                model_id=self.model_id,
                backend="vllm",
                error_type=type(exc).__name__,
            )

            log_event(
                "vllm_generation_failed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="error",
                error_type=type(exc).__name__,
                error=str(exc),
                latency_ms=latency_ms,
            )

            return ModelOutput(
                text="",
                model_key=model_input.model_key,
                model_id=self.model_id,
                input_tokens=0,
                output_tokens=0,
                latency_ms=latency_ms,
                status="error",
                error=str(exc),
                finish_reason="error",
            )