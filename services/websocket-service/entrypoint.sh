#!/bin/sh

set -e

exec uvicorn websocket_service.main:app --host 0.0.0.0 --port "${PORT:-8000}"