from fastapi import FastAPI
from model_service.api.health import router as health_router
from model_service.api.generate import router as generate_router
from model_service.instrumentation import metrics_snapshot
from model_service.llm import MODELS, DEFAULT_MODEL

app = FastAPI(title="Model Service")

@app.get("/metrics-lite")
def metrics_lite():
    return metrics_snapshot()

@app.get("/models")
def list_models():
    return {
        "default_model": DEFAULT_MODEL,
        "models": {
            key: {"display_name": config["display_name"], "enabled": config.get("enabled", True)}
            for key, config in MODELS.items()
        },
    }

app.include_router(health_router)
app.include_router(generate_router)