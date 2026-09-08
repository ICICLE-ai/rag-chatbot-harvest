import asyncio
import time
import traceback

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

from model_service.schemas import ModelInput, ModelOutput, ChatMessage
from model_service.instrumentation import (
    elapsed_ms,
    incr,
    log_event,
    observe_latency,
)


SERVICE_NAME = "model-service"


class CausalLMAdapter:
    _loaded_models: dict = {}
    _loaded_tokenizers: dict = {}
    _load_locks: dict = {}  # one lock per model_id, created lazily

    def __init__(self, model_key: str, config: dict):
        self.model_key = model_key
        self.config = config
        self.model_id = config["model_id"]

    @property
    def tokenizer(self):
        return CausalLMAdapter._loaded_tokenizers.get(self.model_id)

    @property
    def model(self):
        return CausalLMAdapter._loaded_models.get(self.model_id)

    def format_messages(self, messages: list[ChatMessage]) -> str:
        # This prevents the model from hallucinating the next user turn.
        chat = [{"role": m.role, "content": m.content} for m in messages]
        return self.tokenizer.apply_chat_template(
            chat,
            tokenize=False,
            add_generation_prompt=True,
        )

    def _load_sync(self):
        start_time = time.perf_counter()

        try:
            log_event(
                "model_load_started",
                service=SERVICE_NAME,
                model_key=self.model_key,
                model_id=self.model_id,
                status="info",
            )

            tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token

            model = AutoModelForCausalLM.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16,
                device_map="auto",
            )
            model.eval()

            CausalLMAdapter._loaded_tokenizers[self.model_id] = tokenizer
            CausalLMAdapter._loaded_models[self.model_id] = model

            latency_ms = elapsed_ms(start_time)

            observe_latency(
                "model_load_latency_ms",
                latency_ms,
                service=SERVICE_NAME,
                model_key=self.model_key,
                model_id=self.model_id,
                result="success",
            )

            log_event(
                "model_load_completed",
                service=SERVICE_NAME,
                model_key=self.model_key,
                model_id=self.model_id,
                status="success",
                latency_ms=latency_ms,
            )

        except Exception as exc:
            latency_ms = elapsed_ms(start_time)

            incr(
                "model_load_failure_count",
                service=SERVICE_NAME,
                model_key=self.model_key,
                model_id=self.model_id,
                error_type=type(exc).__name__,
            )

            log_event(
                "model_load_failed",
                service=SERVICE_NAME,
                model_key=self.model_key,
                model_id=self.model_id,
                status="error",
                error_type=type(exc).__name__,
                error=str(exc),
                latency_ms=latency_ms,
            )

            raise

    async def ensure_loaded(self):
        if self.model_id in CausalLMAdapter._loaded_models:
            return

        if self.model_id not in CausalLMAdapter._load_locks:
            CausalLMAdapter._load_locks[self.model_id] = asyncio.Lock()

        lock = CausalLMAdapter._load_locks[self.model_id]

        async with lock:
            # Re-check after acquiring the lock. Another request may
            # have already loaded the model while we were waiting.
            if self.model_id in CausalLMAdapter._loaded_models:
                return

            print(f"[LOADING] {self.model_id} loading for the first time...")
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._load_sync)
            print(f"[LOADED] {self.model_id} ready")

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        start_time = time.perf_counter()

        try:
            log_event(
                "model_generation_started",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="info",
            )

            await self.ensure_loaded()
            print(f"[GENERATE] Starting generation for {self.model_id}")

            prompt = self.format_messages(model_input.messages)
            print(f"[PROMPT] {prompt[:200]}...")

            print("[TOKENIZING] Tokenizing prompt...")
            inputs = self.tokenizer(prompt, return_tensors="pt")
            inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
            print(f"[TOKENIZED] Input shape: {inputs['input_ids'].shape}")

            input_tokens = inputs["input_ids"].shape[-1]

            print("[GENERATING] Calling model.generate()...")
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=model_input.max_new_tokens,
                    temperature=model_input.temperature,
                    do_sample=True,
                    pad_token_id=self.tokenizer.eos_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                )

            print(f"[GENERATED] Output shape: {outputs.shape}")

            generated_tokens = outputs[0][input_tokens:]
            output_tokens = generated_tokens.shape[-1]

            print("[DECODING] Decoding tokens...")
            answer = self.tokenizer.decode(
                generated_tokens,
                skip_special_tokens=True,
            ).strip()
            print(f"[DECODED] Answer length: {len(answer)}")

            latency_ms = elapsed_ms(start_time)

            observe_latency(
                "model_generation_latency_ms",
                latency_ms,
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                model_id=self.model_id,
                result="success",
            )

            log_event(
                "model_generation_completed",
                service=SERVICE_NAME,
                request_id=model_input.request_id,
                model_key=model_input.model_key,
                model_id=self.model_id,
                status="success",
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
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
                finish_reason="complete",
            )

        except Exception as exc:
            print(f"[GENERATE ERROR] {str(exc)}")
            print(traceback.format_exc())

            latency_ms = elapsed_ms(start_time)

            incr(
                "model_generation_failure_count",
                service=SERVICE_NAME,
                model_key=model_input.model_key,
                model_id=self.model_id,
                error_type=type(exc).__name__,
            )

            log_event(
                "model_generation_failed",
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
            
# # Preload the default model at model-service startup.
# if __name__ != "__main__":
#     import os

class VLLMAdapter:
    """Adapter that calls a remote vLLM OpenAI-compatible API."""

    def __init__(self, model_key: str, config: dict):
        self.model_key = model_key
        self.model_id = config["model_id"]
        self.base_url = config.get("base_url", "http://localhost:8000")

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        import httpx
        import time

        start_time = time.perf_counter()

        messages = [
            {"role": msg.role, "content": msg.content}
            for msg in model_input.messages
        ]

        payload = {
            "model": self.model_id,
            "messages": messages,
            "max_tokens": model_input.max_new_tokens,
            "temperature": model_input.temperature,
        }

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    f"{self.base_url}/v1/chat/completions",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()

            choice = data["choices"][0]
            usage = data.get("usage", {})
            latency_ms = (time.perf_counter() - start_time) * 1000

            return ModelOutput(
                text=choice["message"]["content"],
                model_key=self.model_key,
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
                latency_ms=latency_ms,
                status="success",
                error=None,
                finish_reason=choice.get("finish_reason"),
            )

        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return ModelOutput(
                text="",
                model_key=self.model_key,
                input_tokens=0,
                output_tokens=0,
                latency_ms=latency_ms,
                status="error",
                error=str(e),
                finish_reason="error",
            )


# Load default model when module is imported (server startup)
if __name__ != "__main__":
    import os
    
    DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "qwen-2.5-1.5b")
    
    MODELS = {
        "llama-3.2-1b-instruct": {
            "display_name": "Llama 3.2 1B Instruct",
            "model_id": "meta-llama/Llama-3.2-1B-Instruct",
        },
        "llama-3.2-3b": {
            "display_name": "Llama 3.2 3B",
            "model_id": "meta-llama/Llama-3.2-3B",
            "adapter": "vllm",
        },
        "qwen-2.5-1.5b": {
            "display_name": "Qwen 2.5 1.5B Instruct",
            "model_id": "Qwen/Qwen2.5-1.5B-Instruct",
        },
        "gemma-3-4b": {
            "display_name": "Gemma 3 4B",
            "model_id": "google/gemma-3-4b",
        },
    }
    
    if DEFAULT_MODEL in MODELS and MODELS[DEFAULT_MODEL].get("adapter") != "vllm":
        print(f"[STARTUP] Loading default model {DEFAULT_MODEL}...")
        adapter = CausalLMAdapter(DEFAULT_MODEL, MODELS[DEFAULT_MODEL])
        adapter._load_sync()
        print(f"[STARTUP] {DEFAULT_MODEL} ready")
    elif DEFAULT_MODEL in MODELS:
        print(f"[STARTUP] {DEFAULT_MODEL} uses vLLM adapter, no local loading needed")
