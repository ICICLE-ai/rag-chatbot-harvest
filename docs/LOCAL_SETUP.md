# Local setup

This runs the whole chatbot on your machine, either with Docker or from the terminal. It needs an NRP API key and a Tapis client for login. Steps 1 to 7 use Docker. The last section shows how to run the services from the terminal.

You need Git and an NRP LLM key from [https://nrp.ai/llmtoken](https://nrp.ai/llmtoken). To run everything in containers, you also need Docker Desktop. Open it first and wait for "Engine running", otherwise every `docker` command fails. To run the services from the terminal instead, you need uv and Python 3.13, and a Postgres database (a container or a local install). Python 3 is also used for the test script at the end.

## 1. Get the code

```bash
git clone https://github.com/ICICLE-ai/rag-chatbot-harvest.git
cd rag-chatbot-harvest
git checkout main
```

## 2. Make a Tapis client

Login goes through Tapis OAuth and everyone makes their own client. Log in at https://icicleai.tapis.io, get a token, and create a client with `POST https://icicleai.tapis.io/v3/oauth2/clients` (token in an `X-Tapis-Token` header). Call it something like `harvest-chatbot-local`. Then `GET` the same path and copy the client key.

## 3. Write `.env`

In the repo root, create `.env` (it's git-ignored):

```
DATABASE_PASSWORD=<anything, only used by the local database>
APP_SECRET=<any random string>
TAPIS_CLIENT_ID=harvest-chatbot-local
TAPIS_CLIENT_KEY=<client key from step 2>
NRP_API_KEY=<key from nrp.ai/llmtoken>
```

`openssl rand -hex 20` makes a random string on Mac and Linux. No quotes, no spaces around `=`, no trailing comma. A comma left on the end of the NRP key gave us a 403 once.

## 4. Write `compose.override.yaml` (only if needed)

Only needed if api-service exits with a connection error to the hosted database. In that case, create `compose.override.yaml` next to `compose.yaml` with a local Postgres. Don't commit this file.

```yaml
services:
  postgres:
    image: postgres:16
    container_name: harvest-postgres
    environment:
      POSTGRES_USER: harvest
      POSTGRES_PASSWORD: ${DATABASE_PASSWORD}
      POSTGRES_DB: harvest_db
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U harvest -d harvest_db"]
      interval: 5s
      retries: 10
  api-service:
    environment:
      DATABASE_URL: postgresql://harvest:${DATABASE_PASSWORD}@postgres:5432/harvest_db
      TAPIS_CLIENT_ID: ${TAPIS_CLIENT_ID}
    depends_on:
      postgres:
        condition: service_healthy
  model-service:
    environment:
      DEFAULT_MODEL: nrp-gemma-small
      NRP_API_KEY: ${NRP_API_KEY}
      MODEL_ALIASES: '{"qwen-2.5-1.5b": "nrp-gemma-small"}'
      API_SERVICE_URL: http://api-service:8000
  websocket-service:
    environment:
      DEFAULT_MODEL: nrp-gemma-small
volumes:
  postgres_data:
```

## 5. Start it

```bash
docker compose up --build -d
docker compose ps
```

The first build takes a few minutes. After that all five containers should be Up and Postgres should say healthy. Host ports are 8081 (frontend), 8000 (api-service), 18001 (websocket-service) and 18002 (model-service).

## 6. Try it

Go to http://localhost:8081, log in, send a message, then send another that depends on the first ("what did I just say?"). If it answers correctly, history works.

## 7. Test model-service

```bash
python3 model_api_test.py --chat-id 1
```

The chat has to exist and have messages, so send a message in the browser first. If you used the override in step 4, you can see which chat ids exist with:

```bash
docker exec harvest-postgres psql -U harvest -d harvest_db -c "select id from chat_sessions order by id;"
```

You want `21/21 checks passed`. With an empty or missing chat the history check fails and the other 20 pass. The script also takes `--base-url`, `--model`, `--alias-from` and `--parallel`.

## Running the services locally from the terminal (optional)

You can also run the three Python services straight from the terminal with uv, without building images. Each service runs in its own terminal, so you can see its logs, and a code change only needs a restart. You still need a Postgres database, either in a container or installed on your machine.

You need [uv](https://docs.astral.sh/uv/) and Python 3.13, which is the version the Docker images use. Stop the Docker stack first (`docker compose down`) so the ports are free.

1. Start Postgres. Use either option; both give the same `DATABASE_URL` in the next step.

Option A, in a container:

```bash
docker run --name harvest-postgres-local \
  -e POSTGRES_USER=harvest \
  -e POSTGRES_PASSWORD=harvest_dev \
  -e POSTGRES_DB=harvest_db \
  -p 5432:5432 -d postgres:16
```

Option B, installed on your machine (Mac with Homebrew):

```bash
brew install postgresql@16
brew services start postgresql@16
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
createuser harvest
createdb -O harvest harvest_db
psql -d harvest_db -c "ALTER USER harvest PASSWORD 'harvest_dev';"
```

Only one Postgres can use port 5432, so don't run both options at once.

2. Look at the `environment:` block of each service in `compose.yaml`. Those are the variables the service needs. Set the same ones in the terminal you start it from, with two changes: use `localhost` where compose uses a service name like `postgres` or `api-service`, and use the real values from your `.env`. For example, api-service needs:

```bash
export DATABASE_URL=postgresql://harvest:harvest_dev@localhost:5432/harvest_db
export TAPIS_CLIENT_ID=harvest-chatbot-local
```

model-service needs `NRP_API_KEY`, `API_SERVICE_URL` (the address api-service listens on) and, if you want it, `DEFAULT_MODEL=nrp-gemma-small`.

3. Start each service in its own terminal, from the repo root. Start api-service first, then model-service, then websocket-service:

```bash
cd services/api-service
uv sync
./entrypoint.sh
```

Repeat in `services/model-service` and `services/websocket-service`. Each service's `entrypoint.sh` shows the exact command it runs, and the first lines of output say which port it is listening on. If a service starts on a different port from the one in `compose.yaml`, update the variable that points at it (for example `API_SERVICE_URL`).

4. Run the frontend with the instructions in `frontend/` (an Expo web app), or keep using the Docker frontend on port 8081.

Check a service is up with `curl http://localhost:<port>/health`. To stop everything, press Ctrl+C in each terminal, then stop the database with `docker stop harvest-postgres-local` (option A) or `brew services stop postgresql@16` (option B).