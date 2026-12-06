"""Autenticação do organizador: senha única (ADMIN_PASSWORD) + cookie assinado.

- Sem ADMIN_PASSWORD configurada, ninguém consegue entrar (falha fechada).
- O cookie é assinado com HMAC; trocar a senha invalida todas as sessões.
- Os links secretos dos participantes (/draws/result/<token>) continuam públicos.
"""
import hashlib
import hmac
import os
import time
from typing import Dict, List

from fastapi import Request

COOKIE_NAME = "admin_session"
SESSION_SECONDS = 7 * 24 * 3600  # 7 dias

# limite de tentativas de login (em memória; o Render roda 1 worker)
WINDOW_SECONDS = 600
MAX_FAILS_PER_CLIENT = 5
MAX_FAILS_GLOBAL = 50
_failures: Dict[str, List[float]] = {}


class NotAuthenticated(Exception):
    pass


def _password() -> str:
    return os.getenv("ADMIN_PASSWORD") or ""


def password_configured() -> bool:
    return bool(_password())


def _secret() -> bytes:
    explicit = os.getenv("SESSION_SECRET")
    if explicit:
        return explicit.encode()
    return hashlib.sha256(b"amigo-oculto-session:" + _password().encode()).digest()


def _sign(payload: str) -> str:
    return hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()


def check_password(candidate: str) -> bool:
    password = _password()
    return bool(password) and hmac.compare_digest(
        candidate.encode(), password.encode()
    )


def create_session_token() -> str:
    expires = str(int(time.time()) + SESSION_SECONDS)
    return f"{expires}.{_sign(expires)}"


def verify_session_token(token: str) -> bool:
    if not password_configured():
        return False
    try:
        expires, signature = token.split(".", 1)
        expires_at = int(expires)
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(
        signature.encode(), _sign(expires).encode()
    ) and expires_at > time.time()


def is_admin(request: Request) -> bool:
    return verify_session_token(request.cookies.get(COOKIE_NAME, ""))


def require_admin(request: Request):
    if not is_admin(request):
        raise NotAuthenticated()


def is_https(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto.split(",")[0].strip() == "https"


def safe_next(next_url: str) -> str:
    """Só aceita caminhos internos (evita open redirect)."""
    if next_url and next_url.startswith("/") and not next_url.startswith("//") \
            and "\\" not in next_url:
        return next_url
    return "/"


# ---------- limite de tentativas ----------
def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "?"


def _recent(key: str) -> List[float]:
    cutoff = time.time() - WINDOW_SECONDS
    recent = [t for t in _failures.get(key, []) if t > cutoff]
    _failures[key] = recent
    return recent


def too_many_attempts(key: str) -> bool:
    return (
        len(_recent(key)) >= MAX_FAILS_PER_CLIENT
        or len(_recent("__all__")) >= MAX_FAILS_GLOBAL
    )


def register_failure(key: str):
    now = time.time()
    _recent(key).append(now)
    _recent("__all__").append(now)


def clear_failures(key: str):
    _failures.pop(key, None)
