from typing import Literal, Optional
from pydantic import BaseModel, Field

class IncomingChatMessage(BaseModel):
    type: Literal["user_message"] = "user_message"
    request_id: str
    chat_id: Optional[int] = None
    message: str
    model_key: str
    max_new_tokens: int = 512
    temperature: float = 0.7


class ServerAckEvent(BaseModel):
    type: Literal["server_ack"] = "server_ack"
    request_id: str
    status: Literal["received"] = "received"
    message: str = "Message received."


class StateEvent(BaseModel):
    type: Literal["state"] = "state"
    request_id: str
    state: Literal["loading_model", "thinking", "ready"]
    message: str


class BotResponseEvent(BaseModel):
    type: Literal["bot_response"] = "bot_response"
    request_id: str
    status: Literal["success"]
    message: str
    model_key: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    error: Optional[str] = None
    chat_id: Optional[int] = None
    user_message_id: Optional[int] = None
    assistant_message_id: Optional[int] = None
    title: Optional[str] = None


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    request_id: str
    status: Literal["error"] = "error"
    message: str
    model_key: Optional[str] = None
    latency_ms: Optional[float] = None
    error: Optional[str] = None
    chat_id: Optional[int] = None
    error_code: Optional[str] = None


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ModelInput(BaseModel):
    model_key: str
    messages: list[ChatMessage]
    max_new_tokens: int = 512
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

    # Extra fields that are useful
    model_id: Optional[str] = None
    finish_reason: Optional[str] = None