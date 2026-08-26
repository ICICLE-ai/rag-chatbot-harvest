# API Service Contract

## Purpose

The `api-service` owns database-backed application state. It is responsible for users, chat sessions, messages, preferences, and usage summaries.

The `api-service` should not own WebSocket connection state and should not directly call the model service.

## Service Responsibilities

```text
api-service owns:
- users
- chat sessions
- messages
- user preferences
- usage summaries
- database CRUD
- request/response schemas for REST APIs
```

```text
api-service does not own:
- WebSocket connection loops
- frontend socket state
- model inference
- Kubernetes pod creation
```

## Identity Rule

For TAPIS login:

```text
username = external TAPIS identity
user_id = internal application/database identity
```

Do not replace `user_id` with `username` across the schema.

The `users.username` column should be unique.

## User Endpoints

### `POST /users/ensure`

Finds an existing user by TAPIS username or creates one if missing.

Request:

```json
{
  "username": "tapis_username"
}
```

Response:

```json
{
  "user_id": "uuid",
  "username": "tapis_username",
  "created": false
}
```

Expected behavior:

| Case | Result |
|---|---|
| Username exists | Return existing user and `created: false`. |
| Username does not exist | Create user and return `created: true`. |
| Duplicate request race | Unique constraint should prevent duplicate users. |

### `GET /users/{user_id}`

Returns user by internal ID.

### `GET /users/by-username/{username}`

Optional helper endpoint. If implemented, define this route before `GET /users/{user_id}` to avoid path conflicts.

### `POST /users`

Creates a user directly. This may remain useful for manual testing, but TAPIS login flow should prefer `/users/ensure`.

## Chat Endpoints

### `POST /chats`

Creates a chat session.

Request:

```json
{
  "user_id": "uuid",
  "title": "New chat",
  "selected_model": "qwen-2.5-1.5b"
}
```

Response:

```json
{
  "chat_id": "uuid",
  "user_id": "uuid",
  "title": "New chat",
  "selected_model": "qwen-2.5-1.5b",
  "created_at": "2026-06-26T00:00:00Z",
  "updated_at": "2026-06-26T00:00:00Z"
}
```

### `GET /users/{user_id}/chats`

Returns a user's chat sessions, newest first.

### `GET /chats/{chat_id}`

Returns a single chat session.

## Message Endpoints

### `POST /messages`

Creates a message.

Request:

```json
{
  "chat_id": "uuid",
  "role": "user",
  "content": "How do I improve soil pH?",
  "model": "qwen-2.5-1.5b",
  "client_message_id": "local-123",
  "status": "complete"
}
```

Response:

```json
{
  "message_id": "uuid",
  "chat_id": "uuid",
  "sequence_number": 1,
  "role": "user",
  "content": "How do I improve soil pH?",
  "status": "complete",
  "created_at": "2026-06-26T00:00:00Z"
}
```

### `GET /chats/{chat_id}/messages`

Retrieves messages for a chat.

Supported query patterns:

```text
GET /chats/{chat_id}/messages?limit=50
GET /chats/{chat_id}/messages?before_sequence=120&limit=50
GET /chats/{chat_id}/messages?after_sequence=42
```

Rules:

```text
- Use sequence_number for ordering.
- Do not allow before_sequence and after_sequence at the same time.
- Return 400 for conflicting pagination parameters.
- Return 404 if chat_id does not exist.
```

## Preferences Endpoints

```text
GET /users/{user_id}/preferences
PUT /users/{user_id}/preferences
```

The preferences contract defines the exact fields.

## Usage Endpoints

```text
POST /usage
GET /chats/{chat_id}/usage
GET /users/{user_id}/usage
```

Usage records should track token and latency metadata when available.

## Standard Error Response

```json
{
  "detail": "Chat not found"
}
```

Recommended HTTP status codes:

| Status | Use |
|---:|---|
| 200 | Successful read/update. |
| 201 | Created successfully. |
| 400 | Invalid request or conflicting query params. |
| 404 | Missing user/chat/message. |
| 409 | Duplicate/conflict, such as username uniqueness issue. |
| 500 | Unexpected backend error. |