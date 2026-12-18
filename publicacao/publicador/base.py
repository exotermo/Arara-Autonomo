"""Contrato dos adaptadores de publicação.

Um adaptador recebe um Envio e devolve Resultado (publicado ou ensaiado) ou levanta:
- PrecisaHumano: login, 2FA, CAPTCHA, verificação ou aviso de política. Nada foi enviado.
- Falhou: erro antes do envio final. Nada foi publicado; o operador pode mandar repetir.
- Desconhecido: caiu depois do envio final. Pode ter publicado; nunca repetir sem reconciliar.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional


class PrecisaHumano(RuntimeError):
    pass


class Falhou(RuntimeError):
    pass


class Desconhecido(RuntimeError):
    pass


@dataclass
class Envio:
    id: str
    destino: str
    ensaio: bool
    visibilidade: str               # PRIVATE | UNLISTED | PUBLIC
    titulo: str
    texto: str
    video: Path
    thumb_vertical: Optional[Path]
    thumb_horizontal: Optional[Path]
    pasta: Path                     # screenshots e registros locais (nunca enviados)
    marcar: Callable[[Optional[str]], None] = field(default=lambda ref=None: None)  # renova lease + grava referência
    # marco 110: token curto da conta do dono do vídeo ("google", "tiktok", "meta"); None = o dono não ligou (usa a do operador, se houver)
    credencial: Callable[[str], Optional[dict]] = field(default=lambda slug: None)


@dataclass
class Resultado:
    status: str                     # publicado | ensaiado | assistido (o cliente posta no app e confirma o link)
    remote_id: Optional[str] = None
    url: Optional[str] = None
    nota: Optional[str] = None
