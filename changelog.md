# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

## [2026.06.22]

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

### Tested

* Confirmed Qwen 2.5 1.5B works through the model-agnostic adapter pipeline.
* Confirmed Llama 3.2 1B Instruct works through the same causal language model adapter.
* Confirmed invalid model keys return controlled error responses instead of crashing the backend.
* Confirmed disabled models return controlled error responses.
* Confirmed WebSocket state flow works with `loading_model -> thinking -> bot_response/error`.
* Qwen 2.5 1.5B first successful run completed with 22 input tokens, 40 output tokens, and 8110.38 ms latency.
* Qwen 2.5 1.5B second run without restarting the server completed with 22 input tokens, 40 output tokens, and 4612.40 ms latency.
* Qwen 2.5 1.5B adapter-based run completed with 17 input tokens, 40 output tokens, and 10549.71 ms latency.
* Qwen 2.5 1.5B second adapter-based run completed with 17 input tokens, 25 output tokens, and 2720.33 ms latency.
* Llama 3.2 1B Instruct first successful run completed with 23 input tokens, 40 output tokens, and 25966.86 ms latency.
* Llama 3.2 1B Instruct second run without restarting the server completed with 23 input tokens, 40 output tokens, and 2559.17 ms latency.
* Invalid model key test returned a controlled error for `fake-key`.
* Disabled Gemma test returned a controlled error for `gemma-3-4b`.

## [2026.06.17]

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