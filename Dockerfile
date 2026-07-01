FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src
ENV PORT=8000

WORKDIR /app

ARG SERVICE_DIR
ARG APP_MODULE=api_service.main:app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY ${SERVICE_DIR}/ /app/

RUN uv sync --frozen

ENV APP_MODULE=${APP_MODULE}

EXPOSE 8000
EXPOSE 8001

CMD ["sh", "-c", "uv run uvicorn ${APP_MODULE} --host 0.0.0.0 --port ${PORT}"]