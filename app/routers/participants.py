import secrets

from fastapi import APIRouter, Depends, Form,Request
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Participant, Group, Draw
from app.core.config import templates  # assume que templates foi movido para core.config


router = APIRouter()


@router.post("/add/{group_id}", response_class=HTMLResponse)
def add_participant(
    group_id: int,
    request: Request,
    name: str = Form(...),
    suggestion: str = Form(None),
    db: Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        return templates.TemplateResponse(
            "not_found.html",
            {"request": request, "message": "Grupo não encontrado"}
        )

    if not group.active:
        return _error(request, "Este grupo está desativado.", 409)

    token = secrets.token_urlsafe(32)

    participant = Participant(
        name=name,
        suggestion=suggestion,
        secret_token=token,
        group_id=group_id
    )

    db.add(participant)
    db.commit()
    db.refresh(participant)

    return templates.TemplateResponse(
        "participant_added.html",
        {
            "request": request,
            "participant": participant,
            "group": group
        }
    )



def _error(request: Request, message: str, status_code: int = 400):
    response = templates.TemplateResponse(
        "not_found.html", {"request": request, "message": message}
    )
    response.status_code = status_code
    return response


# ---------- EDITAR PARTICIPANTE ----------
@router.get("/{participant_id}/edit", response_class=HTMLResponse)
def edit_participant_form(
    participant_id: int, request: Request, db: Session = Depends(get_db)
):
    participant = db.query(Participant).filter(Participant.id == participant_id).first()
    if not participant:
        return _error(request, "Participante não encontrado.", 404)

    return templates.TemplateResponse(
        "participant_edit.html",
        {"request": request, "participant": participant, "group": participant.group},
    )


@router.post("/{participant_id}/edit")
def edit_participant(
    participant_id: int,
    request: Request,
    name: str = Form(...),
    suggestion: str = Form(None),
    db: Session = Depends(get_db),
):
    participant = db.query(Participant).filter(Participant.id == participant_id).first()
    if not participant:
        return _error(request, "Participante não encontrado.", 404)

    if not participant.group.active:
        return _error(request, "Este grupo está desativado.", 409)

    name = name.strip()
    if not name:
        return _error(request, "O nome não pode ficar vazio.", 400)

    # O sorteio usa IDs, então editar nome/sugestão é seguro mesmo após o sorteio.
    participant.name = name
    participant.suggestion = (suggestion or "").strip() or None
    db.commit()

    return RedirectResponse(url=f"/groups/{participant.group_id}", status_code=303)


# ---------- REMOVER PARTICIPANTE ----------
@router.post("/{participant_id}/delete")
def delete_participant(
    participant_id: int, request: Request, db: Session = Depends(get_db)
):
    participant = db.query(Participant).filter(Participant.id == participant_id).first()
    if not participant:
        return _error(request, "Participante não encontrado.", 404)

    if not participant.group.active:
        return _error(request, "Este grupo está desativado.", 409)

    group_id = participant.group_id
    draw_exists = db.query(Draw).filter(Draw.group_id == group_id).first() is not None
    if draw_exists:
        return _error(
            request,
            "Não é possível remover participantes depois do sorteio, "
            "pois isso quebraria os pares já definidos.",
            409,
        )

    db.delete(participant)
    db.commit()

    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)
