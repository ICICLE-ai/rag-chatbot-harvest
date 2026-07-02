from fastapi import FastAPI
from model_service.api.health import router as health_router
from model_service.api.generate import router as generate_router
from model_service.instrumentation import metrics_snapshot

app = FastAPI(title="Model Service")

@app.get("/metrics-lite")
def metrics_lite():
    return metrics_snapshot()

app.include_router(health_router)
app.include_router(generate_router)