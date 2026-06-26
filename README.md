# rag-chatbot-harvest
Rag based chatbot : (Digital harvest pod)

The backend is split into two services:

* `api-service`: REST API for users, chats, messages, preferences, usage summaries, and PostgreSQL persistence.
* `websocket-service`: WebSocket chat service for real-time chatbot communication and model responses.

---

## Start Docker PostgreSQL

From the project root:

```bash
docker run --name rag-chatbot-postgres \
  -e POSTGRES_USER=chatbot \
  -e POSTGRES_PASSWORD=chatbot_dev \
  -e POSTGRES_DB=chatbot_db \
  -p 5432:5432 \
  -d postgres:16
```

If the container already exists, start it with:

```bash
docker start rag-chatbot-postgres
```

Check that it is running:

```bash
docker ps
```

---

## Connect DBeaver

Create a new PostgreSQL connection in DBeaver using:

```text
Host: localhost
Port: 5432
Database: chatbot_db
Username: chatbot
Password: chatbot_dev
```

After running the API service, refresh DBeaver to view the tables.

---

## Run API Service on Port 8001

```bash
cd services/api-service
source ../../.venv/bin/activate
PYTHONPATH=src ./entrypoint.sh
```

Health check:

```text
http://127.0.0.1:8001/health
```

API docs:

```text
http://127.0.0.1:8001/docs
```

---

## Run WebSocket Service on Port 8000

Open a second terminal:

```bash
cd services/websocket-service
source ../../.venv/bin/activate
PYTHONPATH=src API_SERVICE_URL=http://127.0.0.1:8001 ./entrypoint.sh
```

Health check:

```text
http://127.0.0.1:8000/health
```

Models endpoint:

```text
http://127.0.0.1:8000/models
```

---

## Run WebSocket Test Client

Make sure PostgreSQL, the API service, and the WebSocket service are running first.

Open a third terminal:

```bash
cd services/websocket-service
source ../../.venv/bin/activate
PYTHONPATH=src python src/websocket_service/test_client.py
```

The test client sends a WebSocket chat message, receives backend state events, gets a model response, and saves the user/assistant messages through the API service into PostgreSQL.
