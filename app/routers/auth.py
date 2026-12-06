import time

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.core import auth
from app.core.config import templates

router = APIRouter()


def _login_page(request: Request, next_url: str, error: str = None, status: int = 200):
    response = templates.TemplateResponse(
        "login.html", {"request": request, "next": next_url, "error": error}
    )
    response.status_code = status
    return response


@router.get("/login")
def login_form(request: Request, next: str = "/"):
    next_url = auth.safe_next(next)
    if auth.is_admin(request):
        return RedirectResponse(url=next_url, status_code=303)
    return _login_page(request, next_url)


@router.post("/login")
def login(request: Request, password: str = Form(""), next: str = Form("/")):
    next_url = auth.safe_next(next)
    key = auth.client_key(request)

    if not auth.password_configured():
        return _login_page(
            request, next_url, "Login indisponível: ADMIN_PASSWORD não configurada.", 503
        )

    if auth.too_many_attempts(key):
        return _login_page(
            request, next_url, "Muitas tentativas. Aguarde alguns minutos.", 429
        )

    if not auth.check_password(password):
        auth.register_failure(key)
        time.sleep(0.5)  # desacelera tentativas em série
        return _login_page(request, next_url, "Senha incorreta.", 401)

    auth.clear_failures(key)
    response = RedirectResponse(url=next_url, status_code=303)
    response.set_cookie(
        auth.COOKIE_NAME,
        auth.create_session_token(),
        max_age=auth.SESSION_SECONDS,
        httponly=True,
        secure=auth.is_https(request),
        samesite="lax",
    )
    return response


@router.post("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(auth.COOKIE_NAME)
    return response
