# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

## [2026.06.23] (Amrithaa)

### Added

* Added Pydantic schemas for incoming WebSocket chat messages.
* Added Pydantic schemas for outgoing WebSocket events, including `server_ack`, `state`, `bot_response`, and `error`.
* Added a standardized WebSocket message protocol for chat requests and backend responses.
* Added `server_ack` responses to confirm when a client message is received.
* Added structured error responses for invalid WebSocket request formats and unexpected backend errors.

### Updated

* Refactored `/ws/chat` to use typed WebSocket event schemas instead of scattered raw JSON dictionaries.
* Updated WebSocket response flow to follow `server_ack -> loading_model -> thinking -> bot_response/error`.
* Updated model input construction to use validated incoming WebSocket message data.
* Improved backend readability by separating WebSocket protocol structure from model inference logic.

### Validated

* Structured WebSocket events are returned successfully through the test client.
* WebSocket disconnect handling remains intact.


## [2026.06.22] (Amrithaa)

### Added

* Added a `/models` endpoint to expose available model options and the default model.
* Added model configuration objects instead of a plain string-based model dictionary.
* Added standardized model request and response schemas, including `ModelInput`, `ModelOutput`, and `ChatMessage`.
* Added a model-agnostic backend pipeline using a registry and adapter-based structure.
* Added a causal language model adapter for Hugging Face text-generation models using `AutoTokenizer`, `AutoModelForCausalLM`, and `model.generate()`.
* Added backend state events over WebSocket, including `loading_model`, `thinking`, `bot_response`, and `error`.
* Added token count reporting for model inputs and outputs.
* Added latency reporting for model responses.
* Added clean error handling for unsupported and disabled model keys.

### Updated

* Refactored direct model inference logic into a registry and adapter-based pipeline.
* Separated model-specific loading and generation logic from the FastAPI WebSocket layer.
* Updated the backend flow from direct message-to-model inference to `WebSocket request -> ModelInput -> model registry -> adapter selection -> ModelOutput -> WebSocket response`.
* Set Qwen 2.5 1.5B as the current default working model.
* Confirmed Llama 3.2 1B Instruct works through the same causal language model adapter.
* Kept Gemma disabled for now because it may require a separate adapter or loading strategy.
* Preserved local Transformers-based inference while preparing the backend structure for future vLLM or Kubernetes-managed model serving.

### Validated

* Qwen 2.5 1.5B works through the model-agnostic adapter pipeline.
* Llama 3.2 1B Instruct works through the same causal language model adapter.
* Ivalid model keys return controlled error responses instead of crashing the backend.
* Disabled models return controlled error responses.
* WebSocket state flow works with `loading_model -> thinking -> bot_response/error`.

## [2026.06.17] (Amrithaa)

### Added

* Implemented the initial backend for chatbot communication with mock responses.
* Added FastAPI WebSocket communication.
* Added request and response message handling.
* Added initial Hugging Face Transformers integration for basic LLM-generated chatbot responses.
* Added a test client for validating backend communication and model inference.
* Expanded backend requirements for model inference support.

### Updated

* Replaced mock response handling with initial model-generated response handling.
* Updated test message behavior for validating the WebSocket and model inference path.
* Prepared the backend for future replacement of direct Transformers inference with vLLM-based serving.