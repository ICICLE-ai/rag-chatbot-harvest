from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, JSONResponse
import jwt
from datetime import datetime, timedelta
from ..config import APP_SECRET
from .. import tapis_auth_service as svc
from datetime import datetime, timedelta, timezone


router = APIRouter()


@router.get("/auth/start")
def start_oauth(request: Request, next: str = "/"):
    cfg = request.app.state.tapis
    if not cfg.configured:
        return RedirectResponse("/auth/login", status_code=303)
    state = svc.build_oauth_state(request.app.state.app_secret, next)
    return RedirectResponse(svc.authorize_url(cfg, state), status_code=302)


@router.get("/auth/callback")
def callback(request: Request, code: str = "", state: str = "", error: str = ""):
    cfg = request.app.state.tapis
    if error or not code:
        return RedirectResponse("/auth/login", status_code=303)
    target = svc.parse_oauth_state(request.app.state.app_secret, state)
    token_data = svc.exchange_code_for_token(cfg, code)
    access_token = svc.extract_access_token(token_data)
    username = svc.username_from_token(access_token)
    request.session["user_id"] = username
    request.session["username"] = username
    request.session["access_token"] = access_token
    print(f"DEBUG: Session set with user_id = {request.session.get('user_id')}")
    return RedirectResponse("http://localhost:8081", status_code=303)


@router.get("/auth/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/auth/start", status_code=303)

@router.get("/auth/me")
def me(request: Request):
    username = request.session.get("username")
    if username:
        return JSONResponse({"logged_in": True, "username": username})
    return JSONResponse({"logged_in": False})

@router.get("/auth/token")
def get_token(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return JSONResponse({"token": None}, status_code=401)
    
    token = jwt.encode(
        {
            "user_id": user_id,
            "exp": datetime.now(timezone.utc) + timedelta(hours=1)
        },
        APP_SECRET,
        algorithm="HS256"
    )
    return JSONResponse({"token": token})