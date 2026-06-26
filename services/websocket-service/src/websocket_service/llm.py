import torch
import time
from transformers import AutoTokenizer, AutoModelForCausalLM
from websocket_service.schemas import ModelInput, ModelOutput, ChatMessage
from websocket_service.adapters import CausalLMAdapter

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

def format_messages(messages: list[ChatMessage]) -> str:
    """
    Basic prompt formatter for now.
    Later, each adapter can have its own formatter.
    """
    prompt_parts = []

    for message in messages:
        if message.role == "system":
            prompt_parts.append(f"System: {message.content}")
        elif message.role == "user":
            prompt_parts.append(f"User: {message.content}")
        elif message.role == "assistant":
            prompt_parts.append(f"Assistant: {message.content}")

    prompt_parts.append("Assistant:")
    return "\n".join(prompt_parts)

def get_adapter(model_key: str):
    if model_key not in MODELS:
        raise ValueError(f"Unsupported model: {model_key}")

    config = MODELS[model_key]

    if not config["enabled"]:
        raise ValueError(f"Model is currently disabled: {model_key}")

    if model_key in _loaded_adapters:
        return _loaded_adapters[model_key]

    adapter_type = config["adapter"]

    if adapter_type == "causal_lm":
        adapter = CausalLMAdapter(model_key=model_key, config=config)
    else:
        raise ValueError(
            f"Adapter '{adapter_type}' is not implemented yet for {model_key}"
        )

    _loaded_adapters[model_key] = adapter
    return adapter

async def get_model_response(model_input: ModelInput) -> ModelOutput:
    start_time = time.perf_counter()

    try:
        adapter = get_adapter(model_input.model_key)
        return await adapter.generate(model_input)

    except Exception as e:
        latency_ms = (time.perf_counter() - start_time) * 1000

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