# Failure Modes Contract

## Purpose

This contract defines expected behavior when parts of the backend fail. The goal is to avoid silent crashes and give the frontend useful error states.


## Failure: API Service Unavailable

Detected by:

```text
websocket-service
```

Likely cause:

```text
api-service is down, wrong API_SERVICE_URL, network issue
```

Frontend event:

```json
{
  "type": "error",
  "error_code": "API_SERVICE_UNAVAILABLE",
  "message": "The chat service is temporarily unavailable. Please try again."
}
```

Persistence behavior:

```text
User message cannot be saved.
No model call should be made because chat/session state cannot be persisted.
```

Retry:

```text
Yes. User can retry after service recovers.
```

## Failure: PostgreSQL Down

Detected by:

```text
api-service
```

Frontend event through WebSocket:

```json
{
  "type": "error",
  "error_code": "DATABASE_UNAVAILABLE",
  "message": "Chat history is temporarily unavailable. Please try again."
}
```

Persistence behavior:

```text
No reliable write is possible.
Do not pretend message was saved.
```

Retry:

```text
Yes.
```

## Failure: Model Service Unavailable

Detected by:

```text
websocket-service model_client
```

Frontend event:

```json
{
  "type": "error",
  "error_code": "MODEL_SERVICE_UNAVAILABLE",
  "message": "The selected model is temporarily unavailable. Please try again."
}
```

Persistence behavior:

```text
User message should already be saved if API service worked.
Assistant message may be omitted or saved with status = error.
```

Retry:

```text
Yes.
```

## Failure: Unsupported Model

Detected by:

```text
model-service or websocket-service validation
```

Frontend event:

```json
{
  "type": "error",
  "error_code": "UNSUPPORTED_MODEL",
  "message": "The selected model is not currently available."
}
```

Persistence behavior:

```text
If detected before saving user message, do not create a message.
If detected after saving user message, preserve user message and allow retry with another model.
```

Retry:

```text
Yes, with a supported model.
```

## Failure: WebSocket Disconnect Mid-Response

Detected by:

```text
websocket-service
```

Persistence behavior:

```text
If user message was already saved, keep it.
If assistant generation completes after disconnect, save assistant response if possible.
Frontend should retrieve missed messages after reconnect using after_sequence.
```

Retry:

```text
Frontend should reconnect and sync with API service.
```

## Failure: Message Save Succeeds but Model Generation Fails

Detected by:

```text
websocket-service
```

Frontend event:

```json
{
  "type": "error",
  "error_code": "GENERATION_FAILED",
  "message": "The model could not generate a response. Please try again."
}
```

Persistence behavior:

```text
User message remains saved.
Assistant response is not saved or is saved with status = error.
```

Retry:

```text
Yes.
```

## Failure: Model Generation Succeeds but Assistant Save Fails

Detected by:

```text
websocket-service
```

Frontend event:

```json
{
  "type": "error",
  "error_code": "ASSISTANT_SAVE_FAILED",
  "message": "A response was generated but could not be saved. Please try again."
}
```

Persistence behavior:

```text
User message saved.
Assistant message not reliably persisted.
```

Retry:

```text
Yes, but avoid duplicate user messages if client retries.
```

## Failure: Invalid Username

Detected by:

```text
api-service /users/ensure
```

Frontend event:

```json
{
  "type": "error",
  "error_code": "INVALID_USERNAME",
  "message": "Unable to verify the current user."
}
```

Persistence behavior:

```text
No chat or message should be created.
```

Retry:

```text
User may need to log in again.
```
## TODO Failure: Model timeout 
If model hangs, the request blocks indefinitely without a recovery or failure report. Need Aashi's input here as she handled this.

## Logging Minimums

Every controlled error should log:

```text
request_id
username or user_id if available
chat_id if available
service where error occurred
error_code
short internal error message
```

Do not log secrets, tokens, or full sensitive auth headers.
