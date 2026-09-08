# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

## [2026.09.08] (Amrithaa)

### Added
- Added a 50-question agricultural prompt benchmark test against the production RAG pipeline using the deployed Llama 3.2 3B vLLM model, achieving 50/50 successful responses.

## [2026.08.22] (Amrithaa)

### Added
- Added a vLLM-backed inference path using the OpenAI-compatible Chat Completions API.
- Added `VLLMAdapter` to preserve the existing `ModelInput` / `ModelOutput` contract while routing inference to a dedicated vLLM service.
- Added `MODEL_BACKEND` configuration to switch between `huggingface` and `vllm` inference without modifying upstream API or WebSocket services.
- Added a dedicated GPU-backed `vllm-service` Kubernetes Deployment and ClusterIP Service.
- Added configurable `VLLM_BASE_URL` for internal Kubernetes service-to-service inference.
- Added vLLM health, model discovery, and generation validation through `/health`, `/v1/models`, and `/v1/chat/completions`.

### Updated
- Updated `model-service` from a GPU-hosted inference process into a lightweight CPU orchestration layer that delegates inference to `vllm-service`.
- Moved GPU ownership exclusively to `vllm-service`, avoiding duplicate GPU allocation between model orchestration and inference.
- Removed eager Hugging Face model preloading from `adapters.py`; Hugging Face models now load lazily only when the Hugging Face backend is selected.
- Updated Hugging Face imports to load lazily so `MODEL_BACKEND=vllm` does not import PyTorch or Transformers.
- Updated Kubernetes resource requests for `model-service` to use CPU/RAM only while retaining one GPU for `vllm-service`.
- Preserved the existing Hugging Face inference backend as a configurable fallback.
- Fixed an OOM crash loop caused by the CPU-only `model-service` inadvertently preloading the Hugging Face model.

### Validated
- Validated vLLM health and model availability from within the NRP Kubernetes cluster.
- Validated direct OpenAI-compatible inference against `Qwen/Qwen2.5-1.5B-Instruct`.
- Validated that the vLLM model-service path does not import PyTorch, Transformers, or the Hugging Face adapter.
- Validated local `model-service -> VLLMAdapter -> NRP vLLM -> GPU` inference at approximately **941 ms** for a 100-token response.
- Validated the complete public production path:
  `Frontend -> WebSocket -> model-service -> VLLMAdapter -> vllm-service -> GPU -> WebSocket -> Frontend`.
- Validated production vLLM inference at approximately **2.24 seconds** for a 366-token response.
- Validated successful persistence of user and assistant messages after vLLM inference.
- Completed the infrastructure, deployment, authentication, persistence, GPU serving, and inference-serving milestone for the chatbot.

| Metric                 | Hugging Face |         vLLM |          Improvement |
| ---------------------- | -----------: | -----------: | -------------------: |
| p50 latency            |       5.523s |       1.787s |      **67.6% lower** |
| p95 latency            |       5.632s |       1.900s |      **66.3% lower** |
| mean latency           |       4.982s |       1.712s |      **65.6% lower** |
| mean output throughput |  45.89 tok/s | 136.46 tok/s | **~3.0× throughput** |


## [2026.08.21] (Amrithaa)

### Added
- Added NRP Kubernetes deployment for `api-service`, `websocket-service`, `model-service`, and `frontend` under the `sailab-extension-bot` namespace with public NRP ingress routes for the frontend, API, and WebSocket services.
- Added Kubernetes Secrets for `DATABASE_URL`, `TAPIS_CLIENT_KEY`, and `APP_SECRET`, GPU resource requests/limits and model startup/readiness/liveness probes for `model-service` and production frontend build configuration using the public NRP API and WebSocket endpoints.

### Updated
- Fix: updated the API OAuth callback flow to use `FRONTEND_URL` instead of a hardcoded localhost redirect.
- Updated the Tapis OAuth callback URL to the deployed NRP API endpoint.
- Updated frontend API calls to use `EXPO_PUBLIC_API_BASE_URL` instead of hardcoded `http://localhost:8000` values.
- Updated the API message persistence path to correctly assign `sequence_number` when saving messages.
- Updated GHCR images and Kubernetes image tags for the corrected API and frontend builds.
- Updated Kubernetes manifests to use the external Tapis PostgreSQL database rather than deploying PostgreSQL inside the cluster.

### Validated
- Validated Tapis OAuth login and callback handling through the public NRP deployment.
- Validated API, WebSocket, and model-service health from inside the NRP cluster.
- Validated authenticated WebSocket connections and user resolution through Tapis.
- Validated chat creation, message persistence, chat history, and assistant response persistence against the remote PostgreSQL database.
- Validated GPU-backed Qwen 2.5 1.5B inference on NRP.
- Validated the full public end-to-end request path from browser → frontend → WebSocket → API/database → GPU model-service → browser.
- Validated a production inference latency of approximately **3.83 seconds** for a 277-token response.
- Validated that the deployed frontend now uses the NRP API and WebSocket endpoints instead of localhost.

## [2026.08.20] (Amrithaa)

### Added

* Added/updated Kubernetes manifests for independently deployed `api-service`, `websocket-service`, `model-service`, and `frontend` workloads with corresponding `ClusterIP` Services.
* Added Kubernetes health probes and resource requests/limits for application services.
* Added GPU resource requests/limits and `/dev/shm` memory volume configuration for `model-service`.
* Added NRP deployment namespace `sailab-extension-bot` and configured the local `nautilus` kubectl context to use it by default.
* Added `api-service-secret` in the NRP namespace containing `DATABASE_URL`, `TAPIS_CLIENT_KEY`, and `APP_SECRET`.
* Drafted public NRP Ingress routing for frontend, API, and WebSocket services while keeping `model-service` internal-only.
* Selected public NRP hosts:
  * `extension-bot.nrp-nautilus.io` → frontend
  * `extension-bot-api.nrp-nautilus.io` → API
  * `extension-bot-ws.nrp-nautilus.io` → WebSocket
* Added planned public frontend build configuration using the NRP API and secure WebSocket endpoints.
* Deployed `api-service`, `websocket-service`, and GPU-backed `model-service` to the NRP/Nautilus cluster.
* Successfully scheduled and started the model-service GPU pod on NRP.

### Updated

* Updated API deployment configuration to use the external Tapis PostgreSQL database through a Kubernetes Secret instead of deploying PostgreSQL inside Kubernetes.
* Kept PostgreSQL outside the application Kubernetes manifests per mentor guidance.
* Updated internal service routing to use Kubernetes DNS:
  * WebSocket → `http://api-service:8000`
  * WebSocket → `http://model-service:8002`
* Updated API runtime deployment URLs for NRP:
  * `APP_BASE_URL=https://extension-bot-api.nrp-nautilus.io`
  * `TAPIS_CALLBACK_URL=https://extension-bot-api.nrp-nautilus.io/auth/callback`
  * `FRONTEND_URL=https://extension-bot.nrp-nautilus.io`
* Prepared frontend production configuration for:
  * `EXPO_PUBLIC_API_BASE_URL=https://extension-bot-api.nrp-nautilus.io`
  * `EXPO_PUBLIC_WS_BASE_URL=wss://extension-bot-ws.nrp-nautilus.io/ws/chat`
* Rebuilt and pushed the updated API image to GHCR with an immutable Git-SHA tag and multi-architecture (`linux/amd64`, `linux/arm64`) support.
* Verified existing GHCR images/architectures before rebuilding to avoid unnecessary image builds.
* Merged the NRP kubeconfig with the existing Docker Desktop kubeconfig instead of overwriting local Kubernetes configuration.

### Validated

* Completed a full local end-to-end chat test after the database connection fix.
* Verified the WebSocket lifecycle, user and assistant messages persistenc, Qwen 2.5 1.5B model generatation , API startup, database initialization, `/health`, `/auth/me`, OAuth redirect, and Tapis token exchange on Docker Desktop.
* Verified the NRP API, WebSocket and model-service deployment pods is reachable through Kubernetes and deployed on NRP.

## [2026.08.06] (Amrithaa)

### Added
* Added separate API-service and model-service timeout counters, separate from other service errors.

## [2026.07.08] (Amrithaa)

### Updated
* Removed reliance on hidden .env-only config for reviewable deployment settings. Secrets are referenced through Kubernetes Secret keys instead of being hardcoded.
* Updated Docker Compose and root Dockerfile to build tagged local images for API, WebSocket, model-service, and frontend (new).
* Fixed WebSocket/model response handling so latency_ms is always initialized safely and stale timeout/error paths no longer break generation responses.

## [2026.06.26] (Amrithaa)

### Added

* Added a dedicated `model-service` for separated model inference.
* Added `GET /health` endpoint for the model service.
* Added `POST /generate` endpoint for model generation requests.
* Added model-service schemas for model input/output handling.
* Added model-service adapter and LLM inference logic.
* Added WebSocket-side `model_client` to call the model service over HTTP.
* Added `MODEL_SERVICE_URL` environment configuration for routing generation requests from the WebSocket service to the model service.

### Updated

* Updated the WebSocket service so it no longer directly owns model inference.
* Updated the WebSocket generation flow to call the model service instead of importing the local LLM module.
* Moved model inference responsibility into the model-service layer.
* Updated Docker Compose to include the new model-service gateway in the backend stack.

### Validated

* `model-service` health endpoint works.
* `/generate` requests directs to model service.
* Docker exposes the model service successfully.
* Separated generation flow works through:
    *  WebSocket service → model service → model response
* Model inference is now separated behind a dedicated model-service gateway.

## [2026.06.25] (Amrithaa)

### Validated
Verified local end-to-end flow: frontend login, chat creation, WebSocket connection, model response, and persisted chat history.

## [2026.07.07] (Amrithaa)

### Added

* Added `env_file: .env` support for `api-service` so local Tapis OAuth config loads correctly in Docker.
* Added `.dockerignore` rules to keep frontend/generated files out of Docker build context.

### Updated

* Fixed API chat/user routes returning 500s by correcting SQLModel CRUD query handling.
* Updated local frontend/API/WebSocket envs for Docker ports `18000` and `18001`.
* Removed unnecessary `torch` and `transformers` dependencies from `websocket-service`.
* Fixed WebSocket model error handling so `latency_ms` is always a valid number.

## [2026.07.01] (Amrithaa)

### Added
* Added end-to-end latency in the WebSocket route
* ⁠Added a tiny `instrumentation.py` helper to each service
* ⁠Added end-to-end latency in the WebSocket route
* Added DB read vs DB write failures in API service + logged
* ⁠Add model load failure logging and model generation failure logging in model service
* /metrics-lite endpoint to each service for local testing

## [2026.06.26] (Amrithaa)

### Added

* Added initial Kubernetes deployment for Postgres, API service, WebSocket service, and model service and internal service-to-service communication.
* Configured Kubernetes environment variables for API database access, WebSocket API/model routing, and service ports.
* Added local Kubernetes support using Docker Desktop Kubernetes and locally built Docker images.
* Added temporary Kubernetes-based Postgres storage for local testing.
* Added separate design contracts for existing backend services, including specifications for error-handling, and frontend-backend shapes.  
* Added a dedicated `model-service` for separated model inference.
* Added `GET /health` endpoint for the model service.
* Added `POST /generate` endpoint for model generation requests.
* Added model-service schemas for model input/output handling.
* Added model-service adapter and LLM inference logic.
* Added WebSocket-side `model_client` to call the model service over HTTP.
* Added `MODEL_SERVICE_URL` environment configuration for routing generation requests from the WebSocket service to the model service.

### Updated

* Updated the WebSocket service so it no longer directly owns model inference.
* Updated the WebSocket generation flow to call the model service instead of importing the local LLM module.
* Moved model inference responsibility into the model-service layer.
* Updated Docker Compose to include the new model-service gateway in the backend stack.
* Updated Docker Compose ports to avoid conflicts with local development services.

### Validated

* Postgres runs successfully in Kubernetes.
* API, model and websocket service starts successfully in Kubernetes 
* Local Docker images can be loaded into the Kubernetes node runtime.
* Kubernetes services can replace Docker Compose networking for the separated backend architecture.
* `model-service` health endpoint works.
* `/generate` requests directs to model service.
* Docker exposes the model service successfully.
* Separated generation flow works through:
    *  WebSocket service → model service → model response
* Model inference is now separated behind a dedicated model-service gateway.


## [2026.06.25] (Amrithaa)

## Added

* Removed Python cache files from Git tracking
* Added WebSocket-side handling for messages with `chat_id = null`.
* Added API client logic to create a new chat session through `POST /chats`.
* Reused the returned `chat_id` when saving the user and assistant messages. New chat flows return a real `chat_id` so follow-up messages can stay under the same conversation.
* Added Docker support for the existing backend stack.
* Added Docker Compose for:
  * `postgres`
  * `api-service`
  * `websocket-service`
* Added Docker environment configuration for service startup.
* Added container networking between backend services.
* Added Docker-based Postgres setup with persistent volume support.
* Added Docker Compose health dependency handling for Postgres startup.
* Added host port mappings for local Docker testing.
* Added `.dockerignore` rules to avoid copying unnecessary local files and virtual environments into service images.

### Updated

* Removed Python cache files from Git tracking
* Updated backend services to run through Docker using Python 3.13.
* Updated API service configuration to read `DATABASE_URL` from the environment.
* Updated WebSocket service configuration to read `API_SERVICE_URL` from the environment.
* Updated service-to-service communication so:
  * `api-service` connects to Postgres using the Docker hostname `postgres`
  * `websocket-service` connects to the API service using `http://api-service:8000`
* Updated dependency files so required runtime packages are available inside containers.

### Validated

* Docker builds the API and WebSocket service images successfully.
* Postgres starts successfully through Docker Compose.
* API and WebSocket service starts successfully in Docker.
* `/health` works for the API & WebSocket service.
* WebSocket test client can connect to the containerized WebSocket service and return a model response in the Dockerized backend setup.

## [2026.06.23] (Amrithaa)

### Added

* Added Pydantic schemas for incoming WebSocket chat messages and outgoing WebSocket events, including `server_ack`, `state`, `bot_response`, and `error`.
* Added a standardized WebSocket message protocol with structured request validation, backend state events, and cleaner error responses.
* Restructured the backend into separate `api-service` and `websocket-service` projects.
* Added `/health` endpoints for both backend services.
* Added a database schema plan under `docs`.
* Added PostgreSQL-backed API support for users, chat sessions, messages, user UI preferences, and chat usage summaries.
* Added request and response schemas for the API service so routes use JSON request bodies and clean Swagger response models.
* Added read endpoints for retrieving users, user chat sessions, specific chat sessions, and chat messages.
* Added validation for missing users/chats and conflicting pagination parameters.
* Added user UI/UX preference support, including theme, font size, high contrast mode, reduced motion, screen reader mode, and language.
* Added chat usage summary support using stored token and latency metadata.
* Connected the WebSocket chat flow to the persistence API so user and assistant messages are saved through the API service.
* Added backend run instructions for Docker PostgreSQL, DBeaver, the API service, the WebSocket service, and the WebSocket test client.

### Updated

* Refactored `/ws/chat` to use typed WebSocket event schemas instead of scattered raw JSON dictionaries.
* Updated WebSocket response flow to follow `server_ack -> loading_model -> thinking -> bot_response/error`.
* Updated model input construction to use validated incoming WebSocket message data.
* Moved the model-agnostic WebSocket pipeline into the new `websocket-service` structure.
* Updated the API service to own database persistence, CRUD endpoints, user preferences, and usage summaries.
* Updated the WebSocket service to call the API service for persistence instead of directly accessing the database.
* Stopped tracking local environment files and added environment example files for service configuration.

### Validated

* WebSocket events are returned successfully through the test client.
* WebSocket disconnect handling remains intact.
* Local PostgreSQL runs through Docker and connects through DBeaver.
* The API service can create and persist users, chat sessions, messages, and user preferences.
* Saved rows appear correctly in DBeaver.
* Message retrieval works with sequence ordering and pagination parameters.
* Swagger displays clean request and response schemas instead of generic string responses.
* Missing users/chats return `404` responses and conflicting pagination parameters return a `400` response.
* WebSocket service saves both user messages and assistant responses through the API service.
* `bot_response` includes persisted message IDs after model generation.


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
