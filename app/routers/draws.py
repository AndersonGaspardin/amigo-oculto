# app/routers/draw.py

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.services.draw_service import perform_draw, DrawImpossible
from app.models import Participant, Draw, Group
from app.core.config import templates
from app.core.auth import require_admin
from app.database import get_db

router = APIRouter()


def _invalid(request: Request):
    """Página exibida quando o grupo do sorteio foi desativado (HTTP 410)."""
    response = templates.TemplateResponse("draw_invalid.html", {"request": request})
    response.status_code = 410
    return response


def _draw_error(request: Request, message: str):
    response = templates.TemplateResponse(
        "not_found.html", {"request": request, "message": message}
    )
    response.status_code = 409
    return response


# ---------- EXECUTAR O SORTEIO ----------
@router.post("/run/{group_id}", dependencies=[Depends(require_admin)])
def run_draw(group_id: int,    request: Request,
 db: Session = Depends(get_db)):
    group = db.query(Group).filter(Group.id == group_id).first()
    if group is not None and not group.active:
        return _invalid(request)
    if db.query(Draw).filter(Draw.group_id == group_id).first() is not None:
        return _draw_error(request, "O sorteio deste grupo já foi realizado.")
    try:
        perform_draw(group_id, db)
    except DrawImpossible as exc:
        return _draw_error(
            request,
            str(exc) or "Não existe sorteio possível com as restrições atuais. "
            "Remova alguma restrição e tente novamente.",
        )
    return templates.TemplateResponse("draw_done.html", {"request": request, "group": Group(id=group_id)})


# ---------- RESULTADO POR ID (APENAS PARA ADM) ----------
@router.get(
    "/participant/{participant_id}",
    response_class=HTMLResponse,
    dependencies=[Depends(require_admin)],
)
def show_result_by_id(
    participant_id: int, request: Request, db: Session = Depends(get_db)
):
    participant = db.query(Participant).filter_by(id=participant_id).first()
    if not participant:
        return HTMLResponse("Participante não encontrado", status_code=404)
    if not participant.group.active:
        return _invalid(request)

    draw = db.query(Draw).filter_by(giver_id=participant.id).first()
    if not draw:
        return HTMLResponse("Sorteio ainda não realizado.", status_code=404)

    assigned = db.query(Participant).filter_by(id=draw.receiver_id).first()

    return templates.TemplateResponse(
        "participant_result.html",
        {
            "request": request,
            "participant": participant,
            "assigned": assigned,
        },
    )


# ---------- RESULTADO VIA TOKEN (PÚBLICO) ----------
@router.get("/result/{token}", response_class=HTMLResponse)
def show_result_by_token(
    token: str, request: Request, db: Session = Depends(get_db)
):
    participant = db.query(Participant).filter_by(secret_token=token).first()

    if not participant:
        return HTMLResponse("Token inválido.", status_code=404)

    if not participant.group.active:
        return _invalid(request)

    draw = db.query(Draw).filter_by(giver_id=participant.id).first()
    if not draw:
        return HTMLResponse("Nenhum sorteio encontrado.", status_code=404)

    receiver = db.query(Participant).filter_by(id=draw.receiver_id).first()

    return templates.TemplateResponse(
        "result.html",
        {
            "request": request,
            "giver": participant,
            "receiver": receiver,
            "group": participant.group,
        },
    )
