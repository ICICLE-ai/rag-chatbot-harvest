from fastapi import FastAPI

from api_service.api.health import router as health_router
from api_service.api.users import router as users_router
from api_service.api.chats import router as chats_router
from api_service.api.messages import router as messages_router
from api_service.db.database import create_db_and_tables
from api_service.api.preferences import router as preferences_router
from api_service.api.usage import router as usage_router

app = FastAPI(title="Extension Bot API Service")


@app.on_event("startup")
def on_startup():
    create_db_and_tables()


app.include_router(health_router)
app.include_router(users_router)
app.include_router(chats_router)
app.include_router(messages_router)
app.include_router(preferences_router)
app.include_router(usage_router)