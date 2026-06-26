import time
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

from websocket_service.schemas import ModelInput, ModelOutput, ChatMessage


class CausalLMAdapter:
    """
    Adapter for text-generation models that work with:
    AutoTokenizer + AutoModelForCausalLM + model.generate()

    This should work for models like Qwen and Llama.
    """

    def __init__(self, model_key: str, config: dict):
        self.model_key = model_key
        self.config = config
        self.model_id = config["model_id"]

        self.tokenizer = None
        self.model = None

    def format_messages(self, messages: list[ChatMessage]) -> str:
        """
        Converts chat-style messages into one prompt string.

        Later, this can be replaced with tokenizer.apply_chat_template()
        for models that support it.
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

    def load(self):
        """
        Loads the tokenizer and model only once.
        """
        if self.model is not None and self.tokenizer is not None:
            return

        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)

        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            torch_dtype=torch.float32,
            low_cpu_mem_usage=True,
        )

        self.model.eval()

    async def generate(self, model_input: ModelInput) -> ModelOutput:
        start_time = time.perf_counter()

        try:
            self.load()

            prompt = self.format_messages(model_input.messages)

            inputs = self.tokenizer(prompt, return_tensors="pt")
            input_tokens = inputs["input_ids"].shape[-1]

            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=model_input.max_new_tokens,
                    temperature=model_input.temperature,
                    do_sample=True,
                    pad_token_id=self.tokenizer.eos_token_id,
                )

            generated_tokens = outputs[0][input_tokens:]
            output_tokens = generated_tokens.shape[-1]

            answer = self.tokenizer.decode(
                generated_tokens,
                skip_special_tokens=True,
            ).strip()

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