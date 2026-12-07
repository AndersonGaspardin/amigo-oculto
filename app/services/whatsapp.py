import re
from typing import Optional
from urllib.parse import quote


def normalize_phone(raw: Optional[str]) -> Optional[str]:
    """Devolve só dígitos com DDI (ex.: 5511912345678) ou None se vazio.

    - 10 ou 11 dígitos  -> número brasileiro sem DDI: prefixa 55
    - 12 ou 13 com 55   -> já tem DDI do Brasil
    - 8 a 15 dígitos    -> aceito como número internacional (E.164)
    Levanta ValueError se não parecer um telefone.
    """
    digits = re.sub(r"\D", "", raw or "").lstrip("0")
    if not digits:
        return None
    if len(digits) in (10, 11):
        return "55" + digits
    if 8 <= len(digits) <= 15:
        return digits
    raise ValueError("Telefone inválido. Use DDD + número, ex.: (11) 91234-5678.")


def _bold(text: str) -> str:
    """Negrito do WhatsApp (*texto*). Asteriscos do próprio texto são removidos
    para não quebrar a formatação."""
    return f"*{text.replace('*', '').strip()}*"


def build_message(name: str, group_name: str, result_url: str) -> str:
    return (
        f"Olá, {_bold(name)}! 🎁\n"
        f"O sorteio do {_bold("amigo oculto " + group_name)} foi realizado.\n"
        f"Veja quem você tirou neste link secreto (não compartilhe):\n"
        f"{result_url}"
    )


def build_whatsapp_url(phone: Optional[str], message: str) -> str:
    """Link click-to-chat do WhatsApp. Sem telefone, abre o seletor de contatos."""
    target = phone or ""
    return f"https://wa.me/{target}?text={quote(message)}"
