# Frontend / Backend Integration Contract

## Purpose

This contract gives frontend the expected backend integration behavior.

It covers:

```text
TAPIS username handling
chat creation/reuse
WebSocket events
chat history retrieval
connection states
error behavior
preferences
```

## Start New Chat

Frontend sends:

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

Backend behavior:

```text
1. Ensure user exists.
2. Create new chat.
3. Save user message.
4. Return server_ack with new chat_id.
5. Generate response.
6. Save assistant message.
7. Return bot_response.
```

## Continue Existing Chat

Frontend sends:

```json
{
  "type": "chat_message",
  "username": "tapis_username",
  "chat_id": "existing-chat-uuid",
  "client_message_id": "local-456",
  "model": "qwen-2.5-1.5b",
  "message": "What about for soybeans?"
}
```

Backend behavior:

```text
Use existing chat_id.
Do not create duplicate chat.
Append user and assistant messages with increasing sequence_number.
```

## Expected WebSocket Event Sequence

```text
chat_message
  ↓
server_ack
  ↓
state: loading_model
  ↓
state: thinking
  ↓
bot_response
```

## Frontend Display Rules

| Backend Event | Frontend Behavior |
|---|---|
| `server_ack` | Replace temporary local message ID with server message ID. |
| `state: loading_model` | Show connection/model loading indicator. |
| `state: thinking` | Show typing/thinking indicator. |
| `bot_response` | Render assistant message and mark request complete. |
| `error` | Show recoverable error message and retry option when possible. |

## Connection Modal Mapping

The frontend connection modal can map backend/backend-adjacent states like this:

```text
Establishing WebSocket → frontend opens socket successfully
Deploying AI model on HPC → backend sends loading_model
Verifying connection → backend/model-service health/generation check succeeds
Connected → backend returns bot_response or ready state
Failed → backend sends error
```


## Recent Chats

For front screen recent chats:

```text
GET /users/{user_id}/chats
```

Expected use:

```text
Display newest/recent chats on the front screen or drawer.
```

## Error Handling Expectations

Frontend should treat these as recoverable unless otherwise noted:

```text
MODEL_SERVICE_UNAVAILABLE
MODEL_TIMEOUT
GENERATION_FAILED
WEBSOCKET_DISCONNECTED
```

Frontend should treat these as requiring user/session correction:

```text
INVALID_USERNAME
AUTH_REQUIRED
CHAT_NOT_FOUND
```

# User Preferences

This defines user UI/UX preferences and model preferences stored by the backend.

The API service owns persisted preferences. The frontend reads and applies them.

## Ownership

```text
api-service owns:
- preference storage
- preference validation
- default preference creation
```

```text
frontend owns:
- applying theme/font/accessibility settings
- sending updates when user changes settings
```

## Endpoints

```text
GET /users/{user_id}/preferences
PUT /users/{user_id}/preferences
```

## Preference Fields

Recommended initial fields:

| Field | Type | Example | Notes |
|---|---:|---|---|
| `theme` | string | `dark` | `light`, `dark`, or `system`. |
| `font_size` | string | `medium` | `small`, `medium`, `large`. |
| `high_contrast` | boolean | `false` | Helps accessibility. |
| `reduced_motion` | boolean | `false` | Should reduce animations where possible. |
| `screen_reader_mode` | boolean | `false` | Allows UI to adapt for screen reader users. |
| `language` | string | `en` | Initial default can be English. |
| `preferred_model` | string | `qwen-2.5-1.5b` | Default model selected for new chats. |

## Response Example

```json
{
  "user_id": "uuid",
  "theme": "dark",
  "font_size": "medium",
  "high_contrast": false,
  "reduced_motion": false,
  "screen_reader_mode": false,
  "language": "en",
  "preferred_model": "qwen-2.5-1.5b",
  "updated_at": "2026-06-26T00:00:00Z"
}
```

## Update Example

```json
{
  "theme": "system",
  "font_size": "large",
  "high_contrast": true,
  "reduced_motion": true,
  "screen_reader_mode": false,
  "language": "en",
  "preferred_model": "qwen-2.5-1.5b"
}
```

## Default Preferences

When a user is created through `/users/ensure`, the API service may also create default preferences.

Suggested defaults:

```json
{
  "theme": "system",
  "font_size": "medium",
  "high_contrast": false,
  "reduced_motion": false,
  "screen_reader_mode": false,
  "language": "en",
  "preferred_model": "qwen-2.5-1.5b"
}
```

## Accessibility Notes

The frontend should not rely only on color to show connection/model states. Text labels or icons should also indicate success/failure.

The connection modal and error states should be accessible to screen readers.

## Validation Rules

```text
- Unknown theme values should return 400.
- Unknown font_size values should return 400.
- preferred_model should be validated against available models when possible.
- Missing preferences for an existing user should create or return defaults.
```
