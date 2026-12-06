import os
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates
from typing import ClassVar

from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    DATABASE_URL:ClassVar[str] = os.getenv("DATABASE_URL")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()


def public_base_url(request) -> str:
    """URL pública do app: PUBLIC_BASE_URL, depois RENDER_EXTERNAL_URL
    (definida automaticamente pelo Render) e, por fim, a do request."""
    url = (
        os.getenv("PUBLIC_BASE_URL")
        or os.getenv("RENDER_EXTERNAL_URL")
        or str(request.base_url)
    )
    return url.rstrip("/")


class CompatTemplates(Jinja2Templates):
    """Aceita TemplateResponse("x.html", {"request": request, ...}) (formato
    antigo) e o formato novo do Starlette (request como primeiro argumento)."""

    def TemplateResponse(self, *args, **kwargs):
        if args and isinstance(args[0], str):
            name = args[0]
            context = args[1] if len(args) > 1 else kwargs.pop("context", {})
            request = context.get("request")
            rest = args[2:]
            return super().TemplateResponse(request, name, context, *rest, **kwargs)
        return super().TemplateResponse(*args, **kwargs)


templates = CompatTemplates(directory="app/templates")
