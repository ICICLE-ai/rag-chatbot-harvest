from typing import Literal, Optional
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ModelInput(BaseModel):
    model_key: str
    messages: list[ChatMessage]
    max_new_tokens: int = 40
    temperature: float = 0.7
    request_id: str


class ModelOutput(BaseModel):
    text: str
    model_key: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    status: Literal["success", "error"]
    error: Optional[str] = None

    # Extra fields that are useful, but do not reduce your required interface
    model_id: Optional[str] = None
    finish_reason: Optional[str] = None