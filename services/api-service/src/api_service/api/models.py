import os
from fastapi import APIRouter, HTTPException
import httpx

router = APIRouter()

MODEL_SERVICE_URL = os.getenv("MODEL_SERVICE_URL", "http://localhost:8002")


@router.get("/models")
async def list_models():
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{MODEL_SERVICE_URL}/models")
            response.raise_for_status()
            return response.json()
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Model service unavailable: {e}")