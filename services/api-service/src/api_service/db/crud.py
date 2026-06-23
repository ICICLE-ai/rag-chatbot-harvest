from typing import Optional

from sqlmodel import Session, select

from api_service.db.models import User, ChatSession, Message, UserPreference
from datetime import timezone, datetime


def create_user(session: Session, username: str) -> User:
    user = User(username=username)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def create_chat_session(
    session: Session,
    user_id: int,
    selected_model: str,
    title: str = "New Chat",
) -> ChatSession:
    chat = ChatSession(
        user_id=user_id,
        selected_model=selected_model,
        title=title,
    )
    session.add(chat)
    session.commit()
    session.refresh(chat)
    return chat


def get_next_sequence_number(session: Session, chat_id: int) -> int:
    statement = (
        select(Message)
        .where(Message.chat_id == chat_id)
        .order_by(Message.sequence_number.desc())
    )

    last_message = session.exec(statement).first()

    if last_message is None:
        return 1

    return last_message.sequence_number + 1


def create_message(
    session: Session,
    chat_id: int,
    role: str,
    content: str,
    model_key: Optional[str] = None,
    request_id: Optional[str] = None,
    status: str = "complete",
    input_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
    latency_ms: Optional[float] = None,
) -> Message:
    sequence_number = get_next_sequence_number(session, chat_id)

    message = Message(
        chat_id=chat_id,
        sequence_number=sequence_number,
        role=role,
        content=content,
        model_key=model_key,
        request_id=request_id,
        status=status,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
    )

    session.add(message)
    session.commit()
    session.refresh(message)
    return message


def get_messages(
    session: Session,
    chat_id: int,
    limit: int = 50,
    before_sequence: Optional[int] = None,
    after_sequence: Optional[int] = None,
) -> list[Message]:
    statement = select(Message).where(Message.chat_id == chat_id)

    if before_sequence is not None:
        statement = statement.where(Message.sequence_number < before_sequence)

    if after_sequence is not None:
        statement = statement.where(Message.sequence_number > after_sequence)

    statement = statement.order_by(Message.sequence_number.asc()).limit(limit)

    return list(session.exec(statement).all())

def get_user(session: Session, user_id: int) -> User | None:
    statement = select(User).where(User.id == user_id)
    return session.exec(statement).first()


def get_chat_session(session: Session, chat_id: int) -> ChatSession | None:
    statement = select(ChatSession).where(ChatSession.id == chat_id)
    return session.exec(statement).first()


def get_user_chat_sessions(session: Session, user_id: int) -> list[ChatSession]:
    statement = (
        select(ChatSession)
        .where(ChatSession.user_id == user_id)
        .order_by(ChatSession.updated_at.desc())
    )

    return list(session.exec(statement).all())

def get_user_preference(
    session: Session,
    user_id: int,
) -> UserPreference | None:
    statement = select(UserPreference).where(UserPreference.user_id == user_id)
    return session.exec(statement).first()


def create_user_preference(
    session: Session,
    user_id: int,
) -> UserPreference:
    preference = UserPreference(user_id=user_id)

    session.add(preference)
    session.commit()
    session.refresh(preference)
    return preference


def update_user_preference(
    session: Session,
    user_id: int,
    theme: str | None = None,
    font_size: str | None = None,
    high_contrast: bool | None = None,
    reduced_motion: bool | None = None,
    screen_reader_mode: bool | None = None,
    language: str | None = None,
) -> UserPreference:
    preference = get_user_preference(session, user_id)

    if preference is None:
        preference = create_user_preference(session, user_id)

    if theme is not None:
        preference.theme = theme

    if font_size is not None:
        preference.font_size = font_size

    if high_contrast is not None:
        preference.high_contrast = high_contrast

    if reduced_motion is not None:
        preference.reduced_motion = reduced_motion

    if screen_reader_mode is not None:
        preference.screen_reader_mode = screen_reader_mode

    if language is not None:
        preference.language = language

    preference.updated_at = datetime.now(timezone.utc)

    session.add(preference)
    session.commit()
    session.refresh(preference)
    return preference

def get_chat_usage_summary(session: Session, chat_id: int) -> dict:
    statement = (
        select(Message)
        .where(Message.chat_id == chat_id)
        .order_by(Message.sequence_number.asc())
    )

    messages = list(session.exec(statement).all())

    input_tokens = sum(message.input_tokens or 0 for message in messages)
    output_tokens = sum(message.output_tokens or 0 for message in messages)

    latencies = [
        message.latency_ms
        for message in messages
        if message.latency_ms is not None
    ]

    average_latency_ms = None
    if latencies:
        average_latency_ms = sum(latencies) / len(latencies)

    assistant_message_count = sum(
        1 for message in messages if message.role == "assistant"
    )

    return {
        "chat_id": chat_id,
        "message_count": len(messages),
        "assistant_message_count": assistant_message_count,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "average_latency_ms": average_latency_ms,
    }