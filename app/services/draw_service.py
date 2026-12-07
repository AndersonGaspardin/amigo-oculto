import random

from sqlalchemy.orm import Session

from app.models import Participant, Draw, Restriction


class DrawImpossible(Exception):
    """Não existe sorteio válido com as restrições atuais."""


def solve_draw(ids, forbidden, tries=300):
    """Devolve {giver_id: receiver_id} sem auto-sorteio e sem pares proibidos.

    `forbidden` é um conjunto de pares (giver, receiver) já nos dois sentidos.
    Usa emparelhamento (caminhos aumentantes) com ordem aleatória: acha uma
    solução quando existe e detecta quando é impossível. Prefere resultados
    sem trocas diretas (A tira B e B tira A) quando o grupo tem mais de 2.
    """
    ids = list(ids)
    options = {g: [r for r in ids if r != g and (g, r) not in forbidden] for g in ids}

    def attempt():
        match = {}  # receiver -> giver

        def assign(giver, seen):
            cands = options[giver][:]
            random.shuffle(cands)
            for r in cands:
                if r in seen:
                    continue
                seen.add(r)
                if r not in match or assign(match[r], seen):
                    match[r] = giver
                    return True
            return False

        order = ids[:]
        random.shuffle(order)
        for g in order:
            if not assign(g, set()):
                return None
        return {g: r for r, g in match.items()}

    fallback = None
    for _ in range(tries):
        result = attempt()
        if result is None:
            raise DrawImpossible()
        if len(ids) <= 2 or not any(result.get(r) == g for g, r in result.items()):
            return result
        fallback = fallback or result
    return fallback


def perform_draw(group_id: int, db: Session):
    participants = db.query(Participant).filter(Participant.group_id == group_id).all()

    if len(participants) < 2:
        raise DrawImpossible("É necessário pelo menos 2 participantes.")

    forbidden = set()
    for r in db.query(Restriction).filter(Restriction.group_id == group_id).all():
        forbidden.add((r.a_id, r.b_id))
        forbidden.add((r.b_id, r.a_id))

    result = solve_draw([p.id for p in participants], forbidden)

    for giver_id, receiver_id in result.items():
        db.add(Draw(group_id=group_id, giver_id=giver_id, receiver_id=receiver_id))
    db.commit()
