import json
import os
import time

from model_service.instrumentation import (
    elapsed_ms,
    incr,
    log_event,
    observe_latency,
)
from model_service.openai_adapter import OpenAICompatAdapter
from model_service.schemas import ModelInput, ModelOutput
from model_service.vllm_adapter import VLLMAdapter

# Only used for the older local models (adapter "causal_lm").
# NRP models ("adapter": "openai_compatible") ignore this setting.
MODEL_BACKEND = os.getenv(
    "MODEL_BACKEND",
    "huggingface",
).strip().lower()

SERVICE_NAME = "model-service"

# ---------------------------------------------------------------------------
# NRP managed LLMs (OpenAI-compatible, https://ellm.nrp-nautilus.io/v1)
#
# context_window       from NRP's Available models page
# history_token_budget how much chat history to send per request. This is a
#                      practical cap, far below the context window, to keep
#                      requests fast and cheap. Raise it per model if needed.
# min_output_tokens    floor for max_tokens. Reasoning models spend tokens
#                      thinking before they answer.
# chat_template_kwargs / reasoning_effort
#                      per-request thinking controls. NRP's docs do not
#                      confirm exact names, so check output_tokens on a short
#                      prompt to see whether they take effect.
#
# Only US-origin models are enabled. Other NRP models (qwen3, glm-5, kimi,
# minimax, deepseek) can be added here later.
# ---------------------------------------------------------------------------
NRP_MODELS = {
    "nrp-gemma-small": {
        "display_name": "Gemma 4 12B (NRP)",
        "model_id": "gemma-small",
        "adapter": "openai_compatible",
        "provider": "nrp",
        "enabled": True,
        "context_window": 262144,
        "history_token_budget": 8000,
        "min_output_tokens": 1024,
        "max_output_tokens": 8192,
        "reasoning": True,
        "chat_template_kwargs": {"enable_thinking": False},
    },
    "nrp-gemma": {
        "display_name": "Gemma 4 31B (NRP)",
        "model_id": "gemma",
        "adapter": "openai_compatible",
        "provider": "nrp",
        "enabled": True,
        "context_window": 262144,
        "history_token_budget": 8000,
        "min_output_tokens": 1024,
        "max_output_tokens": 8192,
        "reasoning": True,
        "chat_template_kwargs": {"enable_thinking": False},
    },
    "nrp-gpt-oss": {
        "display_name": "gpt-oss 120B (NRP)",
        "model_id": "gpt-oss",
        "adapter": "openai_compatible",
        "provider": "nrp",
        "enabled": True,
        "context_window": 131072,
        "history_token_budget": 8000,
        "min_output_tokens": 2048,
        "max_output_tokens": 8192,
        "reasoning": True,
        "reasoning_effort": "low",
    },
}

LOCAL_MODELS = {
    "llama-3.2-1b-instruct": {
        "display_name": "Llama 3.2 1B Instruct",
        "model_id": "meta-llama/Llama-3.2-1B-Instruct",
        "adapter": "causal_lm",
        "enabled": True,
    },
    "llama-3.2-3b": {
        "display_name": "Llama 3.2 3B",
        "model_id": "meta-llama/Llama-3.2-3B",
        "adapter": "causal_lm",
        "enabled": True,
    },
    "qwen-2.5-1.5b": {
        "display_name": "Qwen 2.5 1.5B Instruct",
        "model_id": "Qwen/Qwen2.5-1.5B-Instruct",
        "adapter": "causal_lm",
        "enabled": True,
    },
    "gemma-3-4b": {
        "display_name": "Gemma 3 4B",
        "model_id": "google/gemma-3-4b-it",
        "adapter": "gemma_or_multimodal",
        "enabled": False,
    },
}

MODELS = {**NRP_MODELS, **LOCAL_MODELS}

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "nrp-gemma-small")

# Optional JSON map of old model keys to current ones, for example
# {"qwen-2.5-1.5b": "nrp-gemma-small"}. Lets clients that still send an old
# key keep working without a frontend rebuild.
MODEL_ALIASES = json.loads(os.getenv("MODEL_ALIASES", "{}"))


def resolve_model_key(model_key: str) -> str:
    return MODEL_ALIASES.get(model_key, model_key)


_loaded_adapters = {}


def public_models() -> dict:
    """Model list for other services (safe to expose: no keys, no URLs)."""
    return {
        key: {
            "display_name": config["display_name"],
            "provider": config.get("provider", "local"),
            "enabled": config["enabled"],
            "context_window": config.get("context_window"),
            "reasoning": config.get("reasoning", False),
        }
        for key, config in MODELS.items()
    }


def get_adapter(model_key: str):
    if model_key not in MODELS:
        raise ValueError(f"Unsupported model: {model_key}")

    config = MODELS[model_key]

    if not config["enabled"]:
        raise ValueError(f"Model is currently disabled: {model_key}")

    if model_key in _loaded_adapters:
        return _loaded_adapters[model_key]

    adapter_type = config["adapter"]

    if adapter_type == "openai_compatible":
        adapter = OpenAICompatAdapter(model_key=model_key, config=config)

    elif MODEL_BACKEND == "vllm":
        adapter = VLLMAdapter(model_key=model_key, config=config)

    elif MODEL_BACKEND == "huggingface":
        from model_service.adapters import CausalLMAdapter

        if adapter_type == "causal_lm":
            adapter = CausalLMAdapter(model_key=model_key, config=config)
        else:
            raise ValueError(
                f"Adapter '{adapter_type}' is not implemented yet for {model_key}"
            )

    else:
        raise ValueError(f"Unsupported MODEL_BACKEND: {MODEL_BACKEND}")

    _loaded_adapters[model_key] = adapter
    return adapter


async def get_model_response(model_input: ModelInput) -> ModelOutput:
    start_time = time.perf_counter()

    try:
        log_event(
            "model_generation_started",
            service=SERVICE_NAME,
            request_id=model_input.request_id,
            model_key=model_input.model_key,
            max_new_tokens=model_input.max_new_tokens,
            temperature=model_input.temperature,
        )
        adapter = get_adapter(model_input.model_key)
        output = await adapter.generate(model_input)

        latency_ms = output.latency_ms

        if output.status == "success":
            incr(
                "model_generation_success_count",
                service=SERVICE_NAME,
                model_key=model_input.model_key,
            )

            observe_latency(
                "model_generation_latency_ms",
                latency_ms,
                model_key=model_input.model_key,
                result="success",
            )

            log_event(
                "model_generation_completed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                status="success",
                latency_ms=latency_ms,
                input_tokens=output.input_tokens,
                output_tokens=output.output_tokens,
                finish_reason=output.finish_reason,
            )

        else:
            incr(
                "model_generation_failure_count",
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                error_type="model_output_error",
            )

            log_event(
                "model_generation_failed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                status="error",
                error_type="model_output_error",
                error=output.error,
                latency_ms=latency_ms,
                finish_reason=output.finish_reason,
            )

        return output

    except TimeoutError as exc:
        latency_ms = elapsed_ms(start_time)

        incr(
            "timeout_count",
            service=SERVICE_NAME,
            stage="model_generation",
            model_key=model_input.model_key,
        )

        log_event(
            "model_generation_timeout",
            service=SERVICE_NAME,
            request_id=model_input.request_id,
            model_key=model_input.model_key,
            status="error",
            error_type="model_generation_timeout",
            error=str(exc),
            latency_ms=latency_ms,
        )

        return ModelOutput(
            text="",
            model_key=model_input.model_key,
            input_tokens=0,
            output_tokens=0,
            latency_ms=latency_ms,
            status="error",
            error="Model generation timed out.",
            finish_reason="timeout",
        )

    except Exception as e:
        latency_ms = (time.perf_counter() - start_time) * 1000

        incr(
            "model_generation_failure_count",
            service=SERVICE_NAME,
            model_key=model_input.model_key,
            error_type=type(e).__name__,
        )

        observe_latency(
            "model_generation_latency_ms",
            latency_ms,
            model_key=model_input.model_key,
            result="error",
        )

        log_event(
            "model_generation_failed",
            service=SERVICE_NAME,
            request_id=model_input.request_id,
            model_key=model_input.model_key,
            status="error",
            error_type=type(e).__name__,
            error=str(e),
            latency_ms=latency_ms,
        )

        return ModelOutput(
            text="",
            model_key=model_input.model_key,
            input_tokens=0,
            output_tokens=0,
            latency_ms=latency_ms,
            status="error",
            error=str(e),
            finish_reason="error",
        )