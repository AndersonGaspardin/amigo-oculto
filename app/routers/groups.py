# app/routers/groups.py
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Group, Participant, Draw, Restriction
from app.core.config import templates  # assume que templates foi movido para core.config

router = APIRouter()

# LISTAR GRUPOS (GET /groups/)
@router.get("/", response_class=HTMLResponse)
def list_groups(request: Request, db: Session = Depends(get_db)):
    groups = db.query(Group).order_by(Group.created_at.desc()).all()
    return templates.TemplateResponse("index.html", {"request": request, "groups": groups})

# CRIAR GRUPO via form (POST /groups/)
@router.post("/", response_class=RedirectResponse)
def create_group(
    request: Request,
    name: str = Form(...),
    price: str = Form(None),
    time: str = Form(None),
    place: str = Form(None),
    db: Session = Depends(get_db),
):
    g = Group(name=name.strip() or "Sem nome", price=price or "", time=time or "", place=place or "")
    db.add(g)
    db.commit()
    db.refresh(g)
    # redireciona para a página do grupo criado
    return RedirectResponse(url=f"/groups/{g.id}", status_code=303)

# VER PÁGINA DO GRUPO (GET /groups/{group_id})
@router.get("/{group_id}", response_class=HTMLResponse)
def group_page(group_id: int, request: Request, db: Session = Depends(get_db)):
    g = db.query(Group).filter(Group.id == group_id).first()
    if not g:
        return templates.TemplateResponse("not_found.html", {"request": request, "message": "Grupo não encontrado."})
    participants = db.query(Participant).filter(Participant.group_id == group_id).order_by(Participant.created_at).all()
    draws_exist = db.query(Draw).filter(Draw.group_id == group_id).first() is not None
    restrictions = db.query(Restriction).filter(Restriction.group_id == group_id).order_by(Restriction.id).all()
    return templates.TemplateResponse("group.html", {"request": request, "group": g, "participants": participants, "draws_exist": draws_exist, "restrictions": restrictions})


def _group_error(request: Request, message: str, status: int):
    response = templates.TemplateResponse("not_found.html", {"request": request, "message": message})
    response.status_code = status
    return response


# ADICIONAR RESTRIÇÃO (POST /groups/{group_id}/restrictions) — vale nos dois sentidos
@router.post("/{group_id}/restrictions")
def add_restriction(
    group_id: int,
    request: Request,
    a_id: int = Form(...),
    b_id: int = Form(...),
    db: Session = Depends(get_db),
):
    g = db.query(Group).filter(Group.id == group_id).first()
    if not g:
        return _group_error(request, "Grupo não encontrado.", 404)
    if not g.active:
        return _group_error(request, "Este grupo está desativado.", 409)
    if db.query(Draw).filter(Draw.group_id == group_id).first():
        return _group_error(request, "O sorteio já foi realizado; não dá mais para criar restrições.", 409)
    if a_id == b_id:
        return _group_error(request, "Escolha duas pessoas diferentes.", 400)
    found = db.query(Participant).filter(
        Participant.group_id == group_id, Participant.id.in_([a_id, b_id])
    ).count()
    if found != 2:
        return _group_error(request, "Participante não encontrado neste grupo.", 400)

    lo, hi = sorted((a_id, b_id))
    exists = db.query(Restriction).filter_by(group_id=group_id, a_id=lo, b_id=hi).first()
    if not exists:
        db.add(Restriction(group_id=group_id, a_id=lo, b_id=hi))
        db.commit()
    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)


# REMOVER RESTRIÇÃO (POST /groups/{group_id}/restrictions/{restriction_id}/delete)
@router.post("/{group_id}/restrictions/{restriction_id}/delete")
def delete_restriction(group_id: int, restriction_id: int, request: Request, db: Session = Depends(get_db)):
    if db.query(Draw).filter(Draw.group_id == group_id).first():
        return _group_error(request, "O sorteio já foi realizado; as restrições não podem mais ser alteradas.", 409)
    db.query(Restriction).filter_by(id=restriction_id, group_id=group_id).delete()
    db.commit()
    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)



# DESATIVAR GRUPO (POST /groups/{group_id}/deactivate)
@router.post("/{group_id}/deactivate")
def deactivate_group(group_id: int, request: Request, db: Session = Depends(get_db)):
    g = db.query(Group).filter(Group.id == group_id).first()
    if not g:
        return templates.TemplateResponse("not_found.html", {"request": request, "message": "Grupo não encontrado."})
    g.active = False
    db.commit()
    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)


# REATIVAR GRUPO (POST /groups/{group_id}/reactivate)
@router.post("/{group_id}/reactivate")
def reactivate_group(group_id: int, request: Request, db: Session = Depends(get_db)):
    g = db.query(Group).filter(Group.id == group_id).first()
    if not g:
        return templates.TemplateResponse("not_found.html", {"request": request, "message": "Grupo não encontrado."})
    g.active = True
    db.commit()
    return RedirectResponse(url=f"/groups/{group_id}", status_code=303)
