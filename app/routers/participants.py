import secrets

from fastapi import APIRouter, Depends, Form,Request
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Participant, Group, Draw, Restriction
from app.core.config import templates, public_base_url
from app.services.whatsapp import build_message, build_whatsapp_url, normalize_phone


router = APIRouter()


@router.post("/add/{group_id}", response_class=HTMLResponse)
def add_participant(
    group_id: int,
    request: Request,
    name: str = Form(...),
    suggestion: str = Form(None),
    phone: str = Form(None),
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

    try:
        phone_digits = normalize_phone(phone)
    except ValueError as exc:
        return _error(request, str(exc), 400)

    token = secrets.token_urlsafe(32)

    participant = Participant(
        name=name,
        suggestion=suggestion,
        phone=phone_digits,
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
    phone: str = Form(None),
    remove_phone: str = Form(None),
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

    try:
        phone_digits = normalize_phone(phone)
    except ValueError as exc:
        return _error(request, str(exc), 400)

    # O sorteio usa IDs, então editar nome/sugestão é seguro mesmo após o sorteio.
    participant.name = name
    participant.suggestion = (suggestion or "").strip() or None
    # Campo vazio mantém o telefone atual; a caixa "remover" apaga.
    if remove_phone:
        participant.phone = None
    elif phone_digits:
        participant.phone = phone_digits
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

    db.query(Restriction).filter(
        (Restriction.a_id == participant.id) | (Restriction.b_id == participant.id)
    ).delete(synchronize_session=False)
    db.delete(participant)
    db.commit()

    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)


# ---------- ENVIAR LINK DO SORTEIO VIA WHATSAPP ----------
@router.get("/{participant_id}/whatsapp")
def send_via_whatsapp(
    participant_id: int, request: Request, db: Session = Depends(get_db)
):
    """Redireciona para o WhatsApp com a mensagem pronta. O telefone não é
    exposto no HTML da página, só no redirecionamento."""
    participant = db.query(Participant).filter(Participant.id == participant_id).first()
    if not participant:
        return _error(request, "Participante não encontrado.", 404)

    group = participant.group
    if not group.active:
        return _error(request, "Este grupo está desativado.", 409)

    if db.query(Draw).filter(Draw.group_id == group.id).first() is None:
        return _error(request, "Realize o sorteio antes de enviar os links.", 409)

    result_url = f"{public_base_url(request)}/draws/result/{participant.secret_token}"
    message = build_message(participant.name, group.name, result_url)
    return RedirectResponse(
        url=build_whatsapp_url(participant.phone, message), status_code=302
    )
