# Model Service Contract

## Purpose

The `model-service` owns model generation. It exposes a stable HTTP interface so the WebSocket service does not directly load model weights or import local model code.


## Service Responsibilities

```text
model-service owns:
- model loading
- model adapter selection
- /generate endpoint
- token counting when available
- generation latency measurement
- controlled model errors
```

```text
model-service does not own:
- WebSocket connections
- user/session/chat persistence
- PostgreSQL writes
- TAPIS login/user resolution
```

## Endpoints

### `GET /health`

Returns health status.

Response:

```json
{
  "status": "ok",
  "service": "model-service"
}
```

### `POST /generate`

Generates a model response.

Request:

```json
{
  "model": "qwen-2.5-1.5b",
  "messages": [
    {
      "role": "user",
      "content": "How do I improve soil pH?"
    }
  ],
  "temperature": 0.7,
  "max_new_tokens": 200
}
```

Response:

```json
{
  "text": "Generated answer...",
  "model": "qwen-2.5-1.5b",
  "input_tokens": 45,
  "output_tokens": 110,
  "latency_ms": 1350
}
```

### Optional: `GET /models`

Returns available model keys.

Response:

```json
{
  "default_model": "qwen-2.5-1.5b",
  "models": [
    {
      "key": "qwen-2.5-1.5b",
      "enabled": true,
      "description": "Qwen 2.5 1.5B Instruct"
    }
  ]
}
```

## Message Format

Supported message roles:

```text
system
user
assistant
```

Minimum valid request:

```json
{
  "model": "qwen-2.5-1.5b",
  "messages": [
    {
      "role": "user",
      "content": "Hello"
    }
  ]
}
```

## Model-Agnostic Interface Rule

All model backends should fit this input/output shape, even if their internal loading code differs.

Future adapters may include:

```text
- local Transformers adapter
- vLLM/OpenAI-compatible adapter
- fine-tuned model adapter
- remote HPC model endpoint adapter
```

The WebSocket service should not care which adapter is used.

## Error Codes

| Code | Meaning |
|---|---|
| `UNSUPPORTED_MODEL` | Requested model key is unknown or disabled. |
| `MODEL_LOAD_FAILED` | Model failed to load. |
| `GENERATION_FAILED` | Generation crashed after model loaded. |
| `MODEL_TIMEOUT` | Generation exceeded timeout. |
| `INVALID_MODEL_REQUEST` | Request body failed validation. |

Error response example:

```json
{
  "error_code": "UNSUPPORTED_MODEL",
  "message": "Model key 'gemma-3-4b' is currently disabled."
}
```

## Latency Metrics

The model service should track:

```text
model_load_ms
generation_ms
total_latency_ms
```

At this point, `latency_ms` should be returned. Later cold-start and warm-response measurements will be split more carefully.
