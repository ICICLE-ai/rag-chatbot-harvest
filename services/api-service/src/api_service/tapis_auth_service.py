import base64
import json
import secrets
from urllib.parse import urlencode

import httpx
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

_STATE_SALT = "chatbot-oauth-state"
_STATE_MAX_AGE = 600   # seconds the "state" token stays valid


def _serializer(app_secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(app_secret, salt=_STATE_SALT)


def build_oauth_state(app_secret: str, next_path: str) -> str:
    return _serializer(app_secret).dumps({
        "n": secrets.token_urlsafe(12),
        "next": next_path if next_path.startswith("/") else "/",
    })


def parse_oauth_state(app_secret: str, state: str) -> str:
    try:
        data = _serializer(app_secret).loads(state, max_age=_STATE_MAX_AGE)
    except (BadSignature, SignatureExpired):
        raise ValueError("Invalid or expired OAuth state. Please try again.")
    nxt = data.get("next", "/")
    return nxt if isinstance(nxt, str) and nxt.startswith("/") else "/"


def authorize_url(cfg, state: str) -> str:
    params = {
        "client_id": cfg.client_id,
        "redirect_uri": cfg.callback_url,
        "response_type": "code",
        "state": state,
    }
    return f"{cfg.oauth_base}/authorize?{urlencode(params)}"


def exchange_code_for_token(cfg, code: str) -> dict:
    body = {
        "code": code,
        "redirect_uri": cfg.callback_url,
        "grant_type": "authorization_code",
    }
    auth = base64.b64encode(f"{cfg.client_id}:{cfg.client_key}".encode()).decode()
    headers = {"Content-Type": "application/json", "Authorization": f"Basic {auth}"}
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(f"{cfg.oauth_base}/tokens", json=body, headers=headers)
    if resp.status_code >= 400:
        raise ValueError(f"Token exchange failed ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    if isinstance(data, dict) and "result" in data:
        data = data["result"]
    return data


def refresh_access_token(cfg, refresh_token: str) -> dict:
    """
    Exchanges a refresh token for a brand new access token, without
    needing the user to log in again. Same endpoint as the initial
    code exchange, just a different grant_type.
    """
    body = {
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    auth = base64.b64encode(f"{cfg.client_id}:{cfg.client_key}".encode()).decode()
    headers = {"Content-Type": "application/json", "Authorization": f"Basic {auth}"}
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(f"{cfg.oauth_base}/tokens", json=body, headers=headers)
    if resp.status_code >= 400:
        raise ValueError(f"Token refresh failed ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    if isinstance(data, dict) and "result" in data:
        data = data["result"]
    return data


def _decode_jwt_payload(token: str) -> dict:
    parts = token.split(".")
    if len(parts) < 2:
        return {}
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return {}


def extract_access_token(data) -> str:
    if isinstance(data, str) and data.count(".") >= 2:
        return data
    for key in ("access_token", "accessToken"):
        val = data.get(key) if isinstance(data, dict) else None
        if isinstance(val, str) and val.count(".") >= 2:
            return val
        if isinstance(val, dict):
            nested = val.get("access_token") or val.get("accessToken")
            if isinstance(nested, str) and nested.count(".") >= 2:
                return nested
    raise ValueError("Tapis token response missing access_token")


def extract_refresh_token(data) -> str:
    """
    Pulls the refresh token out of the token exchange response.
    Mirrors extract_access_token's shape-tolerant approach, since
    Tapis nests it under a 'refresh_token' object.
    """
    for key in ("refresh_token", "refreshToken"):
        val = data.get(key) if isinstance(data, dict) else None
        if isinstance(val, str) and val.count(".") >= 2:
            return val
        if isinstance(val, dict):
            nested = val.get("refresh_token") or val.get("refreshToken")
            if isinstance(nested, str) and nested.count(".") >= 2:
                return nested
    raise ValueError("Tapis token response missing refresh_token")


def username_from_token(access_token: str) -> str:
    claims = _decode_jwt_payload(access_token)
    return str(claims.get("tapis/username") or claims.get("sub", "").split("@")[0])