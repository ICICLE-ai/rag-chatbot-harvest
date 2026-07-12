import time
import asyncio
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

from model_service.schemas import ModelInput, ModelOutput, ChatMessage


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

    async def ensure_loaded(self):
        
        if self.model_id in CausalLMAdapter._loaded_models:
            return

        if self.model_id not in CausalLMAdapter._load_locks:
            CausalLMAdapter._load_locks[self.model_id] = asyncio.Lock()

        lock = CausalLMAdapter._load_locks[self.model_id]

        async with lock:
            # Re-check after acquiring the lock - another request may
            # have already finished loading while we were waiting.
            if self.model_id in CausalLMAdapter._loaded_models:
                return

            print(f"[LOADING] {self.model_id} loading for the first time...")
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._load_sync)
            print(f"[LOADED] {self.model_id} ready")

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        start_time = time.perf_counter()

        try:
            await self.ensure_loaded()
            print(f"[GENERATE] Starting generation for {self.model_id}")

            prompt = self.format_messages(model_input.messages)
            print(f"[PROMPT] {prompt[:200]}...")

            print(f"[TOKENIZING] Tokenizing prompt...")
            inputs = self.tokenizer(prompt, return_tensors="pt")
            inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
            print(f"[TOKENIZED] Input shape: {inputs['input_ids'].shape}")

            input_tokens = inputs["input_ids"].shape[-1]

            print(f"[GENERATING] Calling model.generate()...")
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

            print(f"[DECODING] Decoding tokens...")
            answer = self.tokenizer.decode(
                generated_tokens,
                skip_special_tokens=True,
            ).strip()
            print(f"[DECODED] Answer length: {len(answer)}")

            latency_ms = (time.perf_counter() - start_time) * 1000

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

        except Exception as e:
            print(f"[GENERATE ERROR] {str(e)}")
            import traceback
            print(traceback.format_exc())

            latency_ms = (time.perf_counter() - start_time) * 1000

            return ModelOutput(
                text="",
                model_key=model_input.model_key,
                model_id=self.model_id,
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
    
    if DEFAULT_MODEL in MODELS:
        print(f"[STARTUP] Loading default model {DEFAULT_MODEL}...")
        adapter = CausalLMAdapter(DEFAULT_MODEL, MODELS[DEFAULT_MODEL])
        adapter._load_sync()
        print(f"[STARTUP] {DEFAULT_MODEL} ready")