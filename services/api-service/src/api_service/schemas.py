from typing import Literal, Optional

from pydantic import BaseModel
from datetime import datetime


class UserCreate(BaseModel):
    username: str


class ChatSessionCreate(BaseModel):
    user_id: int
    selected_model: str = "qwen-2.5-1.5b"
    title: str = "New Chat"


class MessageCreate(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    status: str = "complete"
    model_key: Optional[str] = None
    request_id: Optional[str] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    latency_ms: Optional[float] = None       

class UserRead(BaseModel):
    id: int
    username: str
    created_at: datetime


class ChatSessionRead(BaseModel):
    id: int
    user_id: int
    title: str
    selected_model: str
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    id: int
    chat_id: int
    sequence_number: int
    role: Literal["user", "assistant", "system"]
    content: str
    status: str
    model_key: Optional[str] = None
    request_id: Optional[str] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    latency_ms: Optional[float] = None
    created_at: datetime   