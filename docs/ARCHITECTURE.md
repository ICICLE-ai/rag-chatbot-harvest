# Architecture

How the chatbot is put together today, how a message moves through it, and where a tool orchestrator could go. The last section is a plan, not something that's running.

## Overview

```mermaid
flowchart LR
    U[User browser] -->|HTTPS| FE[frontend<br/>Expo web, 8081]
    FE -->|Tapis OAuth login| TAPIS[(Tapis)]
    FE -->|WebSocket /ws/chat| WS[websocket-service<br/>18001]
    WS -->|verify token| TAPIS
    WS -->|users, chats, messages| API[api-service<br/>FastAPI, 8000]
    API --> DB[(PostgreSQL)]
    WS -->|POST /generate| MS[model-service<br/>FastAPI, 18002]
    MS -->|GET /chats/id/context| API
    MS -->|OpenAI-compatible API| NRP[(NRP LLMs)]
```

The browser logs in through Tapis and opens a WebSocket to websocket-service, which checks the token, saves each message through api-service and asks model-service for a reply. Only api-service touches the database. model-service keeps no state of its own. Given a chat id it fetches the history, trims it, and calls the model.

## One message

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as websocket-service
    participant T as Tapis
    participant A as api-service
    participant M as model-service
    participant N as NRP LLM

    B->>W: connect with Tapis token
    W->>T: verify token
    T-->>W: user identity
    W->>A: ensure user, save user message
    W->>M: POST /generate (chat_id, message, model_key)
    M->>A: GET /chats/{id}/context
    A-->>M: recent messages
    Note over M: trim history to the token budget
    M->>N: chat completion
    N-->>M: reply and usage
    M-->>W: reply text
    W->>A: save assistant message
    W-->>B: reply
    W->>M: second call to make a chat title
```

The title is a second model call and it finishes before the connection is released, which makes replies feel slower than they are.

## model-service

```mermaid
flowchart TD
    REQ[POST /generate] --> ALIAS[resolve model key<br/>MODEL_ALIASES maps old keys]
    ALIAS --> REG{Model registry<br/>llm.py}
    REG -->|openai_compatible| OAI[OpenAICompatAdapter<br/>NRP]
    REG -->|local models| LOC[vLLM or Hugging Face adapter]
    ALIAS --> CTX[build_context<br/>token_budget.py]
    CTX -->|fetch history| API[api-service]
    CTX --> TRIM[keep newest messages that fit]
    TRIM --> OAI
    OAI --> RES[reply and usage]
```

`llm.py` has one entry per model with its provider id, context window, history budget and output limits. The default is `nrp-gemma-small` (gemma-small, 12B, 262,144-token window). `nrp-gemma` is the 31B model with the same window, and `nrp-gpt-oss` is the 120B model with a 131,072-token window and low reasoning effort. Thinking mode is off for both Gemma models. The old local Llama and Qwen entries are still registered but unused. `GET /models` returns the default and the list, never keys or URLs.

A model forgets everything between requests, so each request has to carry the history. `token_budget.py` fetches up to 50 recent messages, works out a budget for the chosen model (the smaller of its history budget and 90 percent of its window minus the reply allowance), then walks from the newest message backward until the budget is used and puts what it kept back in order. For NRP models it estimates tokens at about 3.5 characters each. The usage numbers in the response come from the model and are exact.

`openai_adapter.py` posts to `{base_url}/chat/completions` with the key from the environment. It raises the output limit to the model's minimum so a reasoning model can't spend everything on thinking, retries three times on 429, 502, 503 and 504, and returns a clear error if a model uses its whole output on reasoning. Error messages never include headers or the key.

## Data

Three tables. `users` holds the Tapis identity. `chat_sessions` has an id, owner, title and creation time. `messages` has the chat id, a request id, the role (`user` or `assistant`), the text and a creation time. A unique constraint on chat id, request id and role keeps the same message from being saved twice.

## Auth and trust

Users log in with Tapis OAuth and websocket-service verifies the token before accepting a connection. api-service and model-service are internal and don't authenticate their callers, and `/generate` doesn't check that the caller owns the chat it names, so their ports shouldn't be reachable from outside. A shared secret between services and an ownership check on `chat_id` would close that. The NRP key lives only in model-service's environment. websocket-service logs the Tapis token in the connection URL, which should be fixed.

## Planned: tool orchestrator

A prototype exists outside this repo and has only run against mocked services. Nothing here is deployed.

The idea is a domain-independent layer that lets an NRP model call tools. Each service would expose its tools through an MCP server and the orchestrator would load them into a registry. Workflow Studio is the first one, so a user can describe a problem in chat and get a pipeline built and run. The cow dataset and the policy regime data could be added the same way.

```mermaid
flowchart TD
    UI[Chat UI] --> WS[websocket-service]
    WS --> ORCH[Tool orchestrator<br/>bounded loop]
    ORCH -->|chat completion with tools| NRP[(NRP LLMs)]
    ORCH --> REG[Tool registry<br/>input validation, risk labels]
    REG -->|MCP| S1[Workflow Studio MCP server]
    REG -->|MCP| S2[Cow dataset tools]
    REG -->|MCP| S3[Policy regime tools]
    ORCH --> GATE[Approval gate<br/>backend only]
    GATE --> UI
    S1 -->|user's Tapis token| WO[workflow-orchestrator API]
    WO --> HPC[(Tapis HPC systems)]
```

In the pipeline flow the user describes the problem, the model searches the step catalog and saves a draft pipeline, and the backend does a dry-run check. The user reviews and approves. The backend then lists the Tapis systems that user can access, the user picks one, and the run starts.

```mermaid
sequenceDiagram
    participant U as User
    participant O as Orchestrator
    participant L as NRP LLM
    participant S as Workflow Studio tools

    U->>O: describe the problem
    O->>L: message and tool list
    L->>O: search_steps, describe_step
    O->>S: look up steps
    L->>O: create_pipeline(steps, connections)
    O->>O: validate steps, ports, types, cycles
    O->>S: save draft, dry-run check
    O-->>U: show saved pipeline
    U->>O: approve (backend action)
    O->>S: list the user's systems
    O-->>U: show systems
    U->>O: choose a system (backend action)
    O->>S: re-run check, start run
    O-->>U: run id and status
```

The prototype validates every tool call against its schema and rejects extra arguments. It checks a pipeline before saving it (steps exist, settings are valid, connected ports have matching types, no loops, at most 25 steps and 60 connections) and caps a run at 12 turns, 24 tool calls and 6,000 characters per tool result. Approval and system choice are recorded by backend code and the model has no tool for either. The run tool takes only a version id, the system has to be one the user was shown, and the dry-run check runs again right before the run starts. The Tapis token stays on the server and never reaches a prompt. A tool that crashes returns a plain error to the model and the loop carries on.

Still missing: registering an MCP server by URL and loading its tools, loading chat history through the same token budget, saving the draft, approval and chosen system per chat (the prototype keeps them in memory), deciding whether this lives inside model-service or as its own service, frontend controls for approving and choosing a system, auth between services, and protection against instructions hidden in tool output.
