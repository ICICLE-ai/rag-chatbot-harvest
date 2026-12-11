import asyncio
import os
import time

import httpx

from model_service.instrumentation import (
    elapsed_ms,
    incr,
    log_event,
    observe_latency,
)
from model_service.schemas import ModelInput, ModelOutput


SERVICE_NAME = "model-service"

# One base URL per provider. Override with <PROVIDER>_BASE_URL in the environment.
DEFAULT_BASE_URLS = {
    "nrp": "https://ellm.nrp-nautilus.io/v1",
}

# NRP applies per-model concurrency limits, so 429 and 5xx are worth a retry.
RETRY_STATUS = {429, 502, 503, 504}
MAX_ATTEMPTS = 3


def _describe_error(exc: Exception) -> str:
    """Short error text. Never includes request headers, so the API key stays out."""
    if isinstance(exc, httpx.HTTPStatusError):
        body = exc.response.text[:300].replace("\n", " ")
        return f"HTTP {exc.response.status_code} from model provider: {body}"
    if isinstance(exc, httpx.TimeoutException):
        return "Model provider timed out"
    return f"{type(exc).__name__}: {exc}"


class OpenAICompatAdapter:
    """Calls any OpenAI-compatible /chat/completions endpoint.

    Used for NRP managed LLMs. Per-model settings come from the MODELS
    registry in llm.py:
      model_id             name the provider expects (for NRP: "gemma-small")
      provider             "nrp" -> reads NRP_API_KEY and NRP_BASE_URL
      min_output_tokens    floor for max_tokens (thinking models need room)
      max_output_tokens    ceiling for max_tokens
      chat_template_kwargs sent as-is (for example {"enable_thinking": False})
      reasoning_effort     sent as-is (for example "low" for gpt-oss)
    """

    def __init__(self, model_key: str, config: dict):
        self.model_key = model_key
        self.config = config
        self.model_id = config["model_id"]

        provider = config.get("provider", "nrp")
        env_prefix = provider.upper()
        self.base_url = os.getenv(
            f"{env_prefix}_BASE_URL", DEFAULT_BASE_URLS.get(provider, "")
        ).rstrip("/")
        self.api_key = os.getenv(f"{env_prefix}_API_KEY", "")
        self.api_key_env = f"{env_prefix}_API_KEY"
        self.timeout = float(config.get("timeout_s", 180))

    def build_payload(self, model_input: ModelInput) -> dict:
        max_tokens = max(
            model_input.max_new_tokens,
            int(self.config.get("min_output_tokens", 0)),
        )
        ceiling = self.config.get("max_output_tokens")
        if ceiling:
            max_tokens = min(max_tokens, int(ceiling))

        payload = {
            "model": self.model_id,
            "messages": [
                {"role": m.role, "content": m.content}
                for m in model_input.messages
            ],
            "max_tokens": max_tokens,
            "temperature": model_input.temperature,
        }
        if "chat_template_kwargs" in self.config:
            payload["chat_template_kwargs"] = dict(self.config["chat_template_kwargs"])
        if "reasoning_effort" in self.config:
            payload["reasoning_effort"] = self.config["reasoning_effort"]
        return payload

    async def _post(self, payload: dict) -> dict:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                response = await client.post(url, json=payload, headers=headers)

                if response.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS:
                    try:
                        delay = float(response.headers.get("retry-after", 2 * attempt))
                    except ValueError:
                        delay = 2 * attempt
                    await asyncio.sleep(min(delay, 10))
                    continue

                response.raise_for_status()
                return response.json()

        raise RuntimeError("unreachable")

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        start_time = time.perf_counter()

        try:
            log_event(
                "nrp_generation_started",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="info",
            )

            if not self.base_url:
                raise RuntimeError("No base URL configured for this model's provider")
            if not self.api_key:
                raise RuntimeError(f"{self.api_key_env} is not set in the model-service environment")

            data = await self._post(self.build_payload(model_input))

            choice = data["choices"][0]
            finish_reason = choice.get("finish_reason")
            answer = ((choice.get("message") or {}).get("content") or "").strip()
            usage = data.get("usage") or {}

            if not answer:
                if finish_reason == "length":
                    raise RuntimeError(
                        "Model used all its output tokens before answering "
                        "(reasoning). Raise min_output_tokens or turn thinking off "
                        "for this model."
                    )
                raise RuntimeError("Model returned an empty reply")

            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)
            latency_ms = elapsed_ms(start_time)

            observe_latency(
                "model_generation_latency_ms",
                latency_ms,
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                model_id=self.model_id,
                backend="nrp",
                result="success",
            )

            log_event(
                "nrp_generation_completed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="success",
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                finish_reason=finish_reason,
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
                finish_reason=finish_reason,
            )

        except Exception as exc:
            latency_ms = elapsed_ms(start_time)
            message = _describe_error(exc)

            incr(
                "model_generation_failure_count",
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                model_id=self.model_id,
                backend="nrp",
                error_type=type(exc).__name__,
            )

            log_event(
                "nrp_generation_failed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="error",
                error_type=type(exc).__name__,
                error=message,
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
                error=message,
                finish_reason="error",
            )