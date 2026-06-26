# WebSocket Event Contract

## Purpose

This contract defines how the frontend communicates with `websocket-service` during a chat session.

The WebSocket service owns real-time chat orchestration. It should not directly own database persistence or model inference. Instead, it should:

```text
1. Accept validated client messages.
2. Resolve/create users through api-service.
3. Create/reuse chat sessions through api-service.
4. Save user messages through api-service.
5. Send status events to the frontend.
6. Call model-service for generation.
7. Save assistant responses through api-service.
8. Return final response events to the frontend.
```

## WebSocket Endpoint

```text
/ws/chat
```

Local development example:

```text
ws://localhost:<websocket-port>/ws/chat
```

Production should use secure WebSockets:

```text
wss://<production-domain>/ws/chat
```

## Client → Server Events

### 1. `chat_message`

Sent by the frontend when the user sends a message.

```json
{
  "type": "chat_message",
  "username": "tapis_username",
  "chat_id": null,
  "client_message_id": "local-123",
  "model": "qwen-2.5-1.5b",
  "message": "How do I improve soil pH?"
}
```

Field meanings:

| Field | Type | Required | Notes |
|---|---:|---:|---|
| `type` | string | yes | Must be `chat_message`. |
| `username` | string | yes | TAPIS username for Phase 7. Later this may come from verified auth context. |
| `chat_id` | string/null | yes | `null` means create a new chat session. |
| `client_message_id` | string | yes | Temporary frontend ID used for optimistic UI updates. |
| `model` | string | yes | Selected model key. |
| `message` | string | yes | User message content. |

## Server → Client Events

### 1. `server_ack`

Sent after the backend validates the request and saves the user message.

```json
{
  "type": "server_ack",
  "chat_id": "uuid",
  "user_message_id": "uuid",
  "sequence_number": 1,
  "client_message_id": "local-123"
}
```

Purpose:

```text
Frontend can replace its temporary local message with the server-confirmed message.
```

### 2. `state`

Sent when the backend enters a meaningful processing state.

```json
{
  "type": "state",
  "state": "loading_model",
  "chat_id": "uuid",
  "message": "Loading selected model..."
}
```

Allowed states for Phase 7:

| State | Meaning |
|---|---|
| `received` | Message received and validation started. |
| `loading_model` | Model service/model is being prepared or called. |
| `thinking` | Model generation is in progress. |
| `complete` | Request finished successfully. |
| `error` | Controlled failure occurred. |
| `disconnected` | WebSocket connection ended. |

Keep this state list small. Do not add extra states unless the frontend needs them or they improve debugging.

### 3. `bot_response`

Sent when the assistant response has been generated and saved.

```json
{
  "type": "bot_response",
  "chat_id": "uuid",
  "assistant_message_id": "uuid",
  "sequence_number": 2,
  "message": "Generated answer...",
  "model_key": "qwen-2.5-1.5b",
  "latency_ms": 1200,
  "input_tokens": 45,
  "output_tokens": 110
}
```

### 4. `error`

Sent when a controlled failure occurs.

```json
{
  "type": "error",
  "error_code": "MODEL_SERVICE_UNAVAILABLE",
  "message": "The model service is temporarily unavailable. Please try again.",
  "chat_id": "uuid",
  "client_message_id": "local-123"
}
```

## Error Codes

| Code | Meaning |
|---|---|
| `INVALID_MESSAGE` | Incoming WebSocket payload failed validation. |
| `USER_RESOLUTION_FAILED` | TAPIS username could not be resolved/created. |
| `CHAT_NOT_FOUND` | Provided `chat_id` does not exist or does not belong to user. |
| `MESSAGE_SAVE_FAILED` | User or assistant message could not be saved. |
| `MODEL_SERVICE_UNAVAILABLE` | WebSocket service cannot reach model service. |
| `MODEL_TIMEOUT` | Model generation took too long. |
| `UNSUPPORTED_MODEL` | Requested model is not enabled. |
| `INTERNAL_ERROR` | Unexpected backend failure. |

## Expected Happy Path

```text
client sends chat_message
websocket-service sends server_ack
websocket-service sends state: loading_model
websocket-service sends state: thinking
websocket-service sends bot_response
```

## Reconnect Behavior

On reconnect, the frontend should fetch missed messages through the API service using:

```text
GET /chats/{chat_id}/messages?after_sequence=<last_known_sequence>
```

The WebSocket service does not need to replay all history itself.