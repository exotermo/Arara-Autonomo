"""Pré-condições administrativas; não substitui confirmação da plataforma."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Eligibility:
    ready: bool
    reasons: tuple[str, ...]

def evaluate(program: str, *, account_approved: bool, identity_verified: bool,
             terms_confirmed: bool, automation_authorized: bool, followers: int | None = None) -> Eligibility:
    if program not in {'shopee', 'tiktok_shop'}:
        raise ValueError('Programa desconhecido')
    if any(type(value) is not bool for value in (account_approved, identity_verified, terms_confirmed, automation_authorized)):
        raise ValueError('As confirmações devem ser booleanas')
    if followers is not None and (type(followers) is not int or followers < 0):
        raise ValueError('Número de seguidores inválido')
    reasons = []
    if not account_approved: reasons.append('Conta ainda não aprovada')
    if not identity_verified: reasons.append('Identidade ainda não verificada quando exigida')
    if not terms_confirmed: reasons.append('Regras e canais ainda não confirmados')
    if not automation_authorized: reasons.append('Automação ainda não autorizada')
    if program == 'tiktok_shop' and (followers is None or followers < 1000):
        reasons.append('Verificar requisito atual de seguidores: referência inicial 1000')
    return Eligibility(not reasons, tuple(reasons))
