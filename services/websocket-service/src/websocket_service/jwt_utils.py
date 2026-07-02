import base64
import json


def _decode_jwt_payload(token: str) -> dict:
    parts = token.split(".")
    if len(parts) < 2:
        return {}
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return {}


def username_from_token(access_token: str) -> str:
    claims = _decode_jwt_payload(access_token)
    return str(claims.get("tapis/username") or claims.get("sub", "").split("@")[0])