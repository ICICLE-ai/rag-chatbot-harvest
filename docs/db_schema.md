## Initial Tables

### users

- id
- username or email placeholder
- created_at

### chat_sessions

- id
- user_id (internal database key)
- username (external TAPIS auth)
- title
- selected_model
- created_at
- updated_at

### messages

- id
- chat_id
- sequence_number
- role: user / assistant / system
- content
- status: pending / complete / error
- model_key
- request_id
- input_tokens
- output_tokens
- latency_ms
- created_at

## Message Ordering

Messages should be ordered by `sequence_number` within each chat session, not only by timestamp.

## Pagination Plan

Cursor-style pagination:

- `before_sequence` for loading older messages
- `after_sequence` for reconnect synchronization
- `limit` for controlling how many messages are returned

## WebSocket Flow

1. Receive and validate incoming WebSocket message.
2. Create or identify chat session.
3. Store user message.
4. Retrieve recent messages as model context.
5. Call model pipeline.
6. Store assistant response.
7. Send assistant response to client.