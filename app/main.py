from fastapi import Depends, FastAPI, Request
from fastapi.responses import RedirectResponse
from urllib.parse import quote
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.core.config import templates
from app.database import Base, engine, get_db
from app.init_db import init_db
from app.models import Group
from app.core.auth import NotAuthenticated, password_configured, require_admin
from app.routers import auth as auth_router, groups, participants, draws

# Docs interativas desativadas: o app é uma área de organizador.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(NotAuthenticated)
def redirect_to_login(request: Request, exc: NotAuthenticated):
    target = "/"
    if request.method == "GET":
        target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    return RedirectResponse(url=f"/login?next={quote(target, safe='/')}", status_code=303)

Base.metadata.create_all(bind=engine)

app.include_router(auth_router.router, tags=["auth"])
app.include_router(
    groups.router,
    prefix="/groups",
    tags=["groups"],
    dependencies=[Depends(require_admin)],
)
app.include_router(
    participants.router,
    prefix="/participants",
    tags=["participants"],
    dependencies=[Depends(require_admin)],
)
app.include_router(draws.router, prefix="/draws", tags=["draws"])

app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.on_event("startup")
def on_startup():
    init_db()
    if not password_configured():
        print("AVISO: ADMIN_PASSWORD não configurada; o login do organizador está bloqueado.")


@app.get("/")
def home(
    request: Request,
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    groups = db.query(Group).all()

    return templates.TemplateResponse(
        "index.html", {"request": request, "groups": groups}
    )
