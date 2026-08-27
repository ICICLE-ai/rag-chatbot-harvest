import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from api_service.api.health import router as health_router
from api_service.api.users import router as users_router
from api_service.api.chats import router as chats_router
from api_service.api.messages import router as messages_router
from api_service.db.database import create_db_and_tables
from api_service.api.preferences import router as preferences_router
from api_service.api.usage import router as usage_router
from api_service.api.auth_routes import router as auth_router
from api_service.config import load_tapis_config, APP_SECRET
from api_service.instrumentation import get_metrics
from api_service.api.context_builder import router as context_router
from api_service.api.documents import router as documents_router
from api_service.api.rag import router as rag_router
from api_service.api.models import router as models_router


FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:8081")
from api_service.instrumentation import metrics_snapshot

app = FastAPI(title="Extension Bot API Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.tapis = load_tapis_config()
app.state.app_secret = APP_SECRET

app.add_middleware(
    SessionMiddleware,
    secret_key=APP_SECRET,
    same_site="lax",
    https_only=False,
    max_age=14 * 24 * 3600,
)


@app.get("/metrics-lite")
def metrics_lite():
    return metrics_snapshot()

@app.on_event("startup")
def on_startup():
    create_db_and_tables()

@app.get("/metrics-lite")
def metrics_lite():
    return get_metrics()

app.include_router(health_router)
app.include_router(users_router)
app.include_router(chats_router)
app.include_router(messages_router)
app.include_router(preferences_router)
app.include_router(usage_router)
app.include_router(auth_router)
app.include_router(context_router)
app.include_router(documents_router)
app.include_router(rag_router)
app.include_router(models_router)