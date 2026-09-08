from typing import Literal, Optional
from pydantic import BaseModel
from datetime import datetime


class UserCreate(BaseModel):
    username: str


class ChatSessionCreate(BaseModel):
    user_id: int
    selected_model: str = "llama-3.2-3b"
    title: str = "New Chat"


class ChatSessionUpdate(BaseModel):
    title: str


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
    role: Literal["user", "assistant", "system"]
    content: str
    status: str
    model_key: Optional[str] = None
    request_id: Optional[str] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    latency_ms: Optional[float] = None
    created_at: datetime


class UserPreferenceUpdate(BaseModel):
    theme: Optional[Literal["light", "dark", "system"]] = None
    font_size: Optional[Literal["small", "medium", "large"]] = None
    high_contrast: Optional[bool] = None
    reduced_motion: Optional[bool] = None
    screen_reader_mode: Optional[bool] = None
    language: Optional[str] = None


class UserPreferenceRead(BaseModel):
    id: int
    user_id: int
    theme: str
    font_size: str
    high_contrast: bool
    reduced_motion: bool
    screen_reader_mode: bool
    language: str
    created_at: datetime
    updated_at: datetime


class ChatUsageRead(BaseModel):
    chat_id: int
    message_count: int
    assistant_message_count: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    average_latency_ms: Optional[float] = None
