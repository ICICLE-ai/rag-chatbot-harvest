import time
from model_service.schemas import ModelInput, ModelOutput
from model_service.instrumentation import (
    elapsed_ms,
    incr,
    log_event,
    observe_latency,
)
from model_service.schemas import ModelInput, ModelOutput
import os
from model_service.vllm_adapter import VLLMAdapter

MODEL_BACKEND = os.getenv(
    "MODEL_BACKEND",
    "huggingface",

).strip().lower() 

SERVICE_NAME = "model-service"
MODELS = {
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

DEFAULT_MODEL = "qwen-2.5-1.5b"

_loaded_adapters = {}

# def format_messages(messages: list[ChatMessage]) -> str:
#     """
#     Basic prompt formatter for now.
#     Later, each adapter can have its own formatter.
#     """
#     prompt_parts = []

#     for message in messages:
#         if message.role == "system":
#             prompt_parts.append(f"System: {message.content}")
#         elif message.role == "user":
#             prompt_parts.append(f"User: {message.content}")
#         elif message.role == "assistant":
#             prompt_parts.append(f"Assistant: {message.content}")

#     prompt_parts.append("Assistant:")
#     return "\n".join(prompt_parts)

def get_adapter(model_key: str):
    if model_key not in MODELS:
        raise ValueError(f"Unsupported model: {model_key}")

    config = MODELS[model_key]

    if not config["enabled"]:
        raise ValueError(f"Model is currently disabled: {model_key}")

    if model_key in _loaded_adapters:
        return _loaded_adapters[model_key]

    adapter_type = config["adapter"]

    if MODEL_BACKEND == "vllm":
        adapter = VLLMAdapter(
            model_key=model_key,
            config=config,
        )

    elif MODEL_BACKEND == "huggingface":
        from model_service.adapters import CausalLMAdapter
        
        if adapter_type == "causal_lm":
            adapter = CausalLMAdapter(
                model_key=model_key,
                config=config,
            )
        else:
            raise ValueError(
                f"Adapter '{adapter_type}' is not implemented yet for {model_key}"
            )

    else:
        raise ValueError(
            f"Unsupported MODEL_BACKEND: {MODEL_BACKEND}"
        )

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
            error=str(e),
            finish_reason="error",
        )