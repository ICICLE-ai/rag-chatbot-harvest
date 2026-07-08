from typing import Optional
import time
from fastapi import APIRouter
from pydantic import BaseModel

from model_service.llm import get_model_response
from model_service.schemas import ChatMessage, ModelInput
from model_service.context_builder import build_context


router = APIRouter(tags=["generation"])


class GenerationConfig(BaseModel):
    max_new_tokens: int = 80
    temperature: float = 0.7


class GenerateRequest(BaseModel):
    request_id: str
    model_key: str
    chat_id: Optional[int] = None
    current_message: str
    system_prompt: str = "You are a helpful agricultural extension chatbot."
    generation_config: Optional[GenerationConfig] = None


class UsageInfo(BaseModel):
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


class GenerateResponse(BaseModel):
    request_id: str
    model_key: str
    text: str
    status: str
    usage: UsageInfo
    latency_ms: Optional[float] = None
    error: Optional[str] = None


@router.post("/generate", response_model=GenerateResponse)
async def generate(payload: GenerateRequest):
    start_time = time.perf_counter()

    try:
        generation_config = payload.generation_config or GenerationConfig()

        messages = await build_context(
            chat_id=payload.chat_id,
            current_message=payload.current_message,
            model_key=payload.model_key,
            system_prompt=payload.system_prompt,
            token_budget=2000,
        )

        model_input = ModelInput(
            model_key=payload.model_key,
            messages=messages,
            max_new_tokens=generation_config.max_new_tokens,
            temperature=generation_config.temperature,
            request_id=payload.request_id,
        )

        model_output = await get_model_response(model_input)

        response_latency_ms = model_output.latency_ms
        if response_latency_ms is None:
            response_latency_ms = (time.perf_counter() - start_time) * 1000

        return GenerateResponse(
            request_id=payload.request_id,
            model_key=model_output.model_key,
            text=model_output.text,
            status=model_output.status,
            usage=UsageInfo(
                input_tokens=model_output.input_tokens or 0,
                output_tokens=model_output.output_tokens or 0,
            ),
            latency_ms=response_latency_ms,
            error=model_output.error,
        )

    except Exception as e:
        latency_ms = (time.perf_counter() - start_time) * 1000

        return GenerateResponse(
            request_id=payload.request_id,
            model_key=payload.model_key,
            text="",
            status="error",
            usage=UsageInfo(input_tokens=0, output_tokens=0),
            latency_ms=latency_ms,
            error=str(e),
        )