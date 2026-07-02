from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, JSONResponse
from .. import tapis_auth_service as svc
from api_service.db.database import get_session
from api_service.db.crud import get_user_by_username, create_user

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

    session_gen = get_session()
    db_session = next(session_gen)
    try:
        user = get_user_by_username(db_session, username)
        if user is None:
            user = create_user(db_session, username)
    finally:
        db_session.close()

    request.session["user_id"] = user.id
    request.session["username"] = username
    request.session["access_token"] = access_token

    # Redirect with token in URL so frontend can store it
    return RedirectResponse(f"http://localhost:8081?token={access_token}&user_id={user.id}", status_code=303)


@router.get("/auth/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/auth/start", status_code=303)


@router.get("/auth/me")
def me(request: Request):
    username = request.session.get("username")
    user_id = request.session.get("user_id")
    if username:
        return JSONResponse({"logged_in": True, "username": username, "user_id": user_id})
    return JSONResponse({"logged_in": False})


@router.get("/auth/token")
def get_token(request: Request):
    access_token = request.session.get("access_token")
    if not access_token:
        return JSONResponse({"token": None}, status_code=401)
    return JSONResponse({"token": access_token})