# model-service/src/model_service/adapters.py

import time
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

from model_service.schemas import ModelInput, ModelOutput, ChatMessage


class CausalLMAdapter:

    _loaded_models: dict = {}
    _loaded_tokenizers: dict = {}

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

    def load(self):
        if self.model_id in CausalLMAdapter._loaded_models:
            return

        print(f"[LOADING] {self.model_id} loading for the first time...")

        tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            torch_dtype=torch.float32,
            low_cpu_mem_usage=True,
        )
        model.eval()

        CausalLMAdapter._loaded_tokenizers[self.model_id] = tokenizer
        CausalLMAdapter._loaded_models[self.model_id] = model

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        start_time = time.perf_counter()

        try:
            self.load()
            print(f"[GENERATE] Starting generation for {self.model_id}")

            prompt = self.format_messages(model_input.messages)
            print(f"[PROMPT] {prompt[:200]}...")

            print(f"[TOKENIZING] Tokenizing prompt...")
            inputs = self.tokenizer(prompt, return_tensors="pt")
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
                    eos_token_id=self.tokenizer.eos_token_id,  # stop at end of response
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