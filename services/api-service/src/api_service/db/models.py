from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel, UniqueConstraint


def now_utc():
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str
    created_at: datetime = Field(default_factory=now_utc)


class ChatSession(SQLModel, table=True):
    __tablename__ = "chat_sessions"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    title: str = "New Chat"
    selected_model: str
    created_at: datetime = Field(default_factory=now_utc)
    updated_at: datetime = Field(default_factory=now_utc)


class Message(SQLModel, table=True):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint(
            "chat_id", "request_id", "role",
            name="uq_message_chat_request_role",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    chat_id: int = Field(foreign_key="chat_sessions.id")
    sequence_number: int  
    role: str
    content: str
    status: str = "complete"
    model_key: Optional[str] = None
    request_id: Optional[str] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    latency_ms: Optional[float] = None
    created_at: datetime = Field(default_factory=now_utc)


class UserPreference(SQLModel, table=True):
    __tablename__ = "user_preferences"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)

    theme: str = "system"  # light, dark, system
    font_size: str = "medium"  # small, medium, large
    high_contrast: bool = False
    reduced_motion: bool = False
    screen_reader_mode: bool = False
    language: str = "en"

    created_at: datetime = Field(default_factory=now_utc)
    updated_at: datetime = Field(default_factory=now_utc)

class Document(SQLModel, table=True):
    __tablename__ = "documents"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    filename: str
    filepath: str
    filetype: str
    state: Optional[str] = Field(default=None, max_length=10, index=True)
    embedded: bool = Field(default=False)
    uploaded_at: datetime = Field(default_factory=now_utc)