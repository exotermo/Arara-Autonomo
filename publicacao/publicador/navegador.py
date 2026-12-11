"""Publicação pelo navegador (TikTok Studio, Kwai), dirigida por seletores/<plataforma>.json.

Um roteiro é uma lista de passos; as páginas mudam, então a calibração é feita no JSON, não no código.
Ações: ir, enviar (input de arquivo), preencher, clicar, visibilidade, esperar, publicar (o clique final),
confirmar e url. Um passo com "opcional": true pode faltar.

Regras:
- Login, 2FA e CAPTCHA nunca são automatizados. Qualquer seletor de "humano" visível ou URL de login leva a
  PrecisaHumano. O login é feito pela pessoa com `publicador login <plataforma>`.
- No ensaio, o roteiro para antes de "publicar" e deixa a screenshot de como ficaria.
- Depois do clique em "publicar", qualquer erro é Desconhecido: nunca repetir sem conferir.
- As screenshots ficam só no disco local (pasta do envio).
"""
import json
import re
from urllib.parse import urljoin
from pathlib import Path

from .base import Desconhecido, Falhou, PrecisaHumano, Resultado

SELETORES = Path(__file__).resolve().parent / "seletores"
PERFIS = Path("~/.local/share/arara/perfis").expanduser()
PLATAFORMA = {"TIKTOK": "tiktok", "KWAI": "kwai"}  # YouTube é pela API (youtube.py): o Google recusa login automatizado


def roteiro(plataforma):
    return json.loads((SELETORES / f"{plataforma}.json").read_text(encoding="utf-8"))


def perfil(plataforma):
    p = PERFIS / plataforma
    p.mkdir(parents=True, exist_ok=True)
    PERFIS.chmod(0o700)
    p.chmod(0o700)
    return p


class Motor:
    def __init__(self, pagina, rot, envio, log=print):
        self.p, self.rot, self.envio, self.log = pagina, rot, envio, log
        self.n = 0

    def foto(self, nome):
        self.n += 1
        destino = self.envio.pasta / f"{self.n:02d}-{nome}.png"
        try:
            self.p.screenshot(path=str(destino), full_page=False)
        except Exception:  # screenshot nunca derruba a publicação
            pass
        return destino

    def checar_humano(self):
        url = self.p.url or ""
        for padrao in self.rot.get("humano_urls", []):
            if re.search(padrao, url):
                self.foto("precisa-humano")
                raise PrecisaHumano(f"{self.rot['plataforma']}: página de login/verificação ({url.split('?')[0][:120]})")
        for sel in self.rot.get("humano", []):
            try:
                if self.p.locator(sel).first.is_visible(timeout=300):
                    self.foto("precisa-humano")
                    raise PrecisaHumano(f"{self.rot['plataforma']}: pede ação humana ({sel})")
            except PrecisaHumano:
                raise
            except Exception:
                continue

    def arquivo(self, nome):
        caminho = {"video": self.envio.video, "thumb_vertical": self.envio.thumb_vertical,
                   "thumb_horizontal": self.envio.thumb_horizontal}[nome]
        if not caminho or not Path(caminho).is_file():
            raise Falhou(f"arquivo {nome} ausente")
        return str(caminho)

    def passo(self, s):
        acao, tempo = s["acao"], int(s.get("tempo", 30)) * 1000
        loc = self.p.locator(s["seletor"]).first if "seletor" in s else None
        if acao == "ir":
            self.p.goto(s["url"], wait_until="domcontentloaded", timeout=tempo)
        elif acao == "enviar":
            loc.set_input_files(self.arquivo(s["arquivo"]), timeout=tempo)
        elif acao == "preencher":
            valor = self.envio.titulo if s["campo"] == "titulo" else self.envio.texto
            loc.click(timeout=tempo)
            if s.get("limpar", True):
                self.p.keyboard.press("Control+A")
                self.p.keyboard.press("Delete")
            if s.get("modo") == "digitar":
                self.p.keyboard.type(valor, delay=5)
            else:
                loc.fill(valor, timeout=tempo)
        elif acao == "clicar":
            loc.click(timeout=tempo, force=bool(s.get("forcar")))
        elif acao == "visibilidade":
            alvo = s["seletores"].get(self.envio.visibilidade)
            if not alvo:
                raise Falhou(f"{self.rot['plataforma']} não oferece visibilidade {self.envio.visibilidade}")
            self.p.locator(alvo).first.click(timeout=tempo)
        elif acao == "esperar":
            loc.wait_for(state=s.get("estado", "visible"), timeout=tempo)
        else:
            raise Falhou(f"ação desconhecida no roteiro: {acao}")

    def executar(self):
        passos = self.rot["passos"]
        final = next((i for i, s in enumerate(passos) if s["acao"] == "publicar"), None)
        if final is None:
            raise Falhou("roteiro sem passo publicar")
        for s in passos[:final]:
            self.checar_humano()
            try:
                self.passo(s)
            except (PrecisaHumano, Falhou):
                raise
            except Exception as e:
                self.checar_humano()
                self.foto("falhou-" + s["acao"])
                if s.get("opcional"):
                    self.log(f"passo opcional {s['acao']} {s.get('seletor', '')} ignorado ({type(e).__name__})")
                    continue
                raise Falhou(f"passo {s['acao']} {s.get('seletor', s.get('url', ''))}: {str(e).splitlines()[0][:200]}") from None
            self.foto(s["acao"])
        self.checar_humano()
        pronto = self.foto("pronto-para-publicar")
        if self.envio.ensaio:
            return Resultado("ensaiado", None, None, f"ensaio parou antes de publicar; screenshots em {pronto.parent}")
        botao = self.p.locator(passos[final]["seletor"]).first
        try:
            botao.wait_for(state="visible", timeout=int(passos[final].get("tempo", 600)) * 1000)
        except Exception as e:
            self.foto("sem-botao-publicar")
            raise Falhou(f"botão publicar não apareceu: {str(e).splitlines()[0][:200]}") from None
        self.envio.marcar(f"{self.rot['plataforma']}:clicando-publicar")
        try:
            botao.click(timeout=int(passos[final].get("tempo", 600)) * 1000)
        except Exception as e:
            # O clique pode ter acontecido mesmo com erro: daqui em diante o estado remoto é incerto.
            self.foto("publicar-incerto")
            raise Desconhecido(f"clique em publicar sem confirmação: {str(e).splitlines()[0][:200]}") from None
        try:
            remote_url = None
            for s in passos[final + 1:]:
                if s["acao"] == "confirmar":
                    self.p.locator(s["seletor"]).first.wait_for(state="visible", timeout=int(s.get("tempo", 300)) * 1000)
                elif s["acao"] == "url":
                    loc = self.p.locator(s["seletor"]).first
                    loc.wait_for(state="attached", timeout=int(s.get("tempo", 60)) * 1000)
                    bruto = loc.get_attribute(s["atributo"]) if s.get("atributo") else loc.inner_text()
                    if bruto and s.get("atributo") == "href":
                        bruto = urljoin(self.p.url, bruto)  # TikTok Studio usa href relativo (/@conta/video/id)
                    m = re.search(s.get("padrao", r"https://\S+"), bruto or "")
                    remote_url = m.group(0) if m else None
                elif s["acao"] == "clicar":
                    self.p.locator(s["seletor"]).first.click(timeout=int(s.get("tempo", 30)) * 1000)
            self.foto("publicado")
        except Exception as e:
            self.foto("confirmacao-incerta")
            raise Desconhecido(f"publicado sem confirmação visível: {str(e).splitlines()[0][:200]}") from None
        if not remote_url:
            raise Desconhecido("confirmação sem URL do vídeo")
        rid = re.search(self.rot.get("id_da_url", r"([A-Za-z0-9_-]{6,})/?$"), remote_url)
        return Resultado("publicado", rid.group(1) if rid else None, remote_url)


def abrir(plataforma, headless):
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    ctx = pw.chromium.launch_persistent_context(str(perfil(plataforma)), headless=headless, locale="pt-BR",
                                                viewport={"width": 1366, "height": 900}, accept_downloads=False)
    return pw, ctx


def publicar(envio, headless=False, rot=None, log=print):
    plataforma = PLATAFORMA.get(envio.destino)
    if not plataforma:
        raise Falhou(f"destino {envio.destino} não é de navegador")
    rot = rot or roteiro(plataforma)
    pw, ctx = abrir(plataforma, headless)
    try:
        pagina = ctx.pages[0] if ctx.pages else ctx.new_page()
        return Motor(pagina, rot, envio, log).executar()
    finally:
        try:
            ctx.close()
        finally:
            pw.stop()


def login(plataforma):
    """Abre o navegador visível no perfil da plataforma; a pessoa entra e fecha a janela quando terminar."""
    rot = roteiro(plataforma)
    pw, ctx = abrir(plataforma, headless=False)
    try:
        pagina = ctx.pages[0] if ctx.pages else ctx.new_page()
        pagina.goto(rot.get("login", rot["passos"][0].get("url")))
        print(f"Entre na conta de {plataforma} na janela aberta (login e 2FA são seus). Feche a janela ao terminar.")
        ctx.wait_for_event("close", timeout=0)
    finally:
        pw.stop()
