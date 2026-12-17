"""Worker audiovisual: consulta a API local do Arara, reserva um pacote de produção aprovado,
roda a esteira (esteira/executar.py) e devolve o resultado. Nunca publica nada.

Mesmo padrão do worker de pesquisa: só biblioteca padrão, API em http://127.0.0.1:8085,
token em ARARA_API_TOKEN (≥ 32 caracteres) enviado como Bearer.

Endpoints (PROPOSTOS ao Codex — ver contrato/CONTRATO.md §API e CONTEXTO_CODEX.md):
  GET  /api/v1/production-packages?status=APPROVED&limit=1
  POST /api/v1/production-packages/{id}/claim       {"workerId", "leaseSeconds"}  -> 200 {lease + package} | 409
  POST /api/v1/production-packages/{id}/heartbeat   {"leaseId"}                   -> 200 | 409 (lease perdido)
  POST /api/v1/production-packages/{id}/result      {"leaseId", "result"}         -> 200 (idempotente por chave)

Uso:
  ARARA_API_TOKEN=... python3 producao-audiovisual/worker/worker.py --uma-vez
  ARARA_API_TOKEN=... python3 producao-audiovisual/worker/worker.py --intervalo 60
"""
import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PRODUCAO = AQUI.parent
sys.path.insert(0, str(PRODUCAO / "esteira"))
import caminhos  # noqa: E402
import edl as m_edl  # noqa: E402
import editar as m_editar  # noqa: E402
import midia as m_midia  # noqa: E402
import montagem as m_montagem  # noqa: E402
import progresso as m_progresso  # noqa: E402

RAIZ = caminhos.RAIZ
EXECUTAR = PRODUCAO / "esteira" / "executar.py"
API_PADRAO = "http://127.0.0.1:8085"
LEASE_S = 1800


class ErroApi(Exception):
    def __init__(self, status, corpo):
        super().__init__(f"HTTP {status}: {str(corpo)[:300]}")
        self.status, self.corpo = status, corpo


class Api:
    def __init__(self, base, token, tempo_limite=15):
        if len(token or "") < 32:
            raise ValueError("ARARA_API_TOKEN ausente ou inválido (mínimo de 32 caracteres)")
        self.base, self.token, self.tempo_limite = base.rstrip("/"), token, tempo_limite

    def _req(self, metodo, rota, corpo=None, chave=None, binario=None, tempo_limite=None):
        cab = {"Authorization": "Bearer " + self.token, "Accept": "application/json"}
        dados = None
        if corpo is not None:
            dados = json.dumps(corpo, ensure_ascii=False).encode()
            cab["Content-Type"] = "application/json"
        if binario is not None:
            dados, cab["Content-Type"] = binario
        if chave:
            cab["Idempotency-Key"] = chave
        req = urllib.request.Request(self.base + rota, data=dados, headers=cab, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=tempo_limite or self.tempo_limite) as r:
                txt = r.read().decode() or "null"
                return json.loads(txt)
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")
            try:
                txt = json.loads(txt)
            except ValueError:
                pass
            raise ErroApi(e.code, txt) from None

    def aprovados(self, limite=1):
        r = self._req("GET", f"/api/v1/production-packages?status=APPROVED&limit={limite}")
        return r.get("items", []) if isinstance(r, dict) else []

    def reservar(self, pid, worker_id, lease_s=LEASE_S):
        return self._req("POST", f"/api/v1/production-packages/{pid}/claim",
                         {"workerId": worker_id, "leaseSeconds": lease_s}, chave=f"claim-{pid}-{worker_id}")

    def renovar(self, pid, lease_id):
        return self._req("POST", f"/api/v1/production-packages/{pid}/heartbeat", {"leaseId": lease_id})

    def progresso(self, pid, corpo):
        """Barra de progresso no WhatsApp (a API deduplica e limita); curto: não pode segurar o render."""
        return self._req("POST", f"/api/v1/production-packages/{pid}/progress", corpo, tempo_limite=5)

    def entregar(self, pid, lease_id, resultado, chave):
        return self._req("POST", f"/api/v1/production-packages/{pid}/result",
                         {"leaseId": lease_id, "result": resultado}, chave=chave)


    def enviar_previa(self, pid, conteudo):
        """A API guarda a prévia e abre o pedido de aprovação VIDEO; repetir o mesmo arquivo é seguro."""
        return self._req("PUT", f"/api/v1/production-packages/{pid}/preview", binario=(conteudo, "video/mp4"),
                         tempo_limite=120)


    def enviar_marca(self, pid, conteudo):
        """Cópia com marca d'água da prévia, para a página pública; repetir é seguro."""
        return self._req("PUT", f"/api/v1/production-packages/{pid}/preview-marca", binario=(conteudo, "video/mp4"), tempo_limite=120)

    def editor_proximo(self, worker_id):
        """Próximo job de edição (EDL sobre a placa); None se não há."""
        from urllib.parse import quote
        return self._req("POST", f"/api/v1/editor/jobs/next?worker={quote(worker_id)}", {})

    def editor_video(self, job_id, conteudo):
        return self._req("PUT", f"/api/v1/editor/jobs/{job_id}/video", binario=(conteudo, "video/mp4"), tempo_limite=120)

    def editor_arquivo(self, job_id, caminho, sha, tamanho):
        """Vídeo montado em qualidade total para Arquivos do dono, em streaming."""
        with open(caminho, "rb") as f:
            req = urllib.request.Request(self.base + f"/api/v1/editor/jobs/{job_id}/final-file?sha256={sha}", data=f, method="PUT",
                                         headers={"Authorization": "Bearer " + self.token, "Content-Type": "video/mp4",
                                                  "Content-Length": str(tamanho), "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    return json.loads(r.read().decode() or "null")
            except urllib.error.HTTPError as e:
                raise ErroApi(e.code, e.read().decode(errors="replace")) from None

    def editor_resultado(self, job_id, ok, erro=None, tamanho=None):
        return self._req("POST", f"/api/v1/editor/jobs/{job_id}/result", {"ok": ok, "erro": erro, "bytes": tamanho})

    def editor_midia(self, package_id, corpo):
        return self._req("PUT", f"/api/v1/editor/midia/{package_id}", corpo)

    def editor_amostra(self, tipo, ident, caminho, sha, tamanho):
        """Amostra de áudio para a prévia do editor (streaming, SHA-256 conferido)."""
        ctype = "audio/mpeg" if tipo == "musica" else "audio/wav"
        with open(caminho, "rb") as f:
            req = urllib.request.Request(self.base + f"/api/v1/editor/amostras/{tipo}/{ident}?sha256={sha}", data=f, method="PUT",
                                         headers={"Authorization": "Bearer " + self.token, "Content-Type": ctype,
                                                  "Content-Length": str(tamanho), "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.loads(r.read().decode() or "null")
            except urllib.error.HTTPError as e:
                raise ErroApi(e.code, e.read().decode(errors="replace")) from None

    def editor_catalogo(self, catalogo):
        return self._req("PUT", "/api/v1/editor/catalogo", catalogo)

    def entregas(self, limite=10):
        r = self._req("GET", f"/api/v1/production-packages?status=DELIVERY&limit={limite}")
        return r.get("items", []) if isinstance(r, dict) else []

    def enviar_final(self, pid, conteudo, caminho):
        from urllib.parse import quote
        return self._req("PUT", f"/api/v1/production-packages/{pid}/final?path={quote(caminho)}",
                         binario=(conteudo, "video/mp4"), tempo_limite=180)

    def final_local(self, pid, caminho, sha, tamanho):
        return self._req("POST", f"/api/v1/production-packages/{pid}/final-local",
                         {"path": caminho, "sha256": sha, "bytes": tamanho})

    def para_guardar(self, limite=10):
        r = self._req("GET", f"/api/v1/production-packages?status=ARQUIVO&limit={limite}")
        return r.get("items", []) if isinstance(r, dict) else []

    def enviar_arquivo(self, pid, caminho, sha, tamanho):
        """Vídeo final inteiro para a conta do dono, em streaming (não carrega o arquivo na memória)."""
        with open(caminho, "rb") as f:
            req = urllib.request.Request(self.base + f"/api/v1/production-packages/{pid}/final-file?sha256={sha}", data=f, method="PUT",
                                         headers={"Authorization": "Bearer " + self.token, "Content-Type": "video/mp4",
                                                  "Content-Length": str(tamanho), "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    return json.loads(r.read().decode() or "null")
            except urllib.error.HTTPError as e:
                raise ErroApi(e.code, e.read().decode(errors="replace")) from None

    def uso(self, pid, evento):
        """Custo/uso por pacote; nunca derruba o trabalho (quem chama ignora falha)."""
        return self._req("POST", f"/api/v1/production-packages/{pid}/usage", evento, tempo_limite=5)


FINAL_MAX_BYTES = 14_000_000   # limite da API e do anexo no Pombo


def com_tentativas(fn, tentativas=4, espera=2.0, log=print):
    """Repete em erro de rede ou 5xx (com a mesma chave de idempotência); 4xx não se repete."""
    for n in range(1, tentativas + 1):
        try:
            return fn()
        except ErroApi as e:
            if e.status < 500 or n == tentativas:
                raise
            log(f"  tentativa {n} falhou ({e}); de novo em {espera * n:.0f} s")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if n == tentativas:
                raise
            log(f"  tentativa {n} falhou ({e}); de novo em {espera * n:.0f} s")
        time.sleep(espera * n)


def _dentro(base, p):
    try:
        p.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def preparar_pacote(pacote, pasta):
    """Grava o pacote recebido em <pasta>/pacote.json. Caminhos relativos do pacote (visual.cena,
    narracao.arquivo) são relativos à RAIZ do repositório e precisam ficar em experimentos/ (o
    worker só roda cenas versionadas no repositório). A saída vai para <pasta>/saida."""
    pk = json.loads(json.dumps(pacote))
    exp = RAIZ / "experimentos"
    cena = Path(pk.get("visual", {}).get("cena", ""))
    cena = cena if cena.is_absolute() else RAIZ / cena
    if not (cena.suffix == ".py" and cena.is_file() and _dentro(exp, cena)):
        raise ValueError(f"CENA_FORA_DO_REPOSITORIO: {pk.get('visual', {}).get('cena')!r} (precisa existir em experimentos/)")
    esperado = pk["visual"].pop("cena_sha256", None)
    if esperado and hashlib.sha256(cena.read_bytes()).hexdigest() != esperado:
        # A API libera o pacote com o hash da cena registrado pelo Claude; outra cena não roda.
        raise ValueError(f"CENA_ALTERADA: {pk['visual']['cena']!r} difere do hash registrado na API")
    pk["visual"]["cena"] = str(cena.resolve())
    arq = pk.get("narracao", {}).get("arquivo")
    if arq:
        a = Path(arq) if Path(arq).is_absolute() else RAIZ / arq
        if not (a.is_file() and _dentro(exp, a)):
            raise ValueError(f"NARRACAO_FORA_DO_REPOSITORIO: {arq!r}")
        pk["narracao"]["arquivo"] = str(a.resolve())
    mu = (pk.get("audio") or {}).get("musica")
    if mu and mu.get("arquivo"):
        m = Path(mu["arquivo"]) if Path(mu["arquivo"]).is_absolute() else RAIZ / mu["arquivo"]
        if not (m.is_file() and _dentro(exp, m)):
            raise ValueError(f"MUSICA_FORA_DO_REPOSITORIO: {mu['arquivo']!r}")
        mu["arquivo"] = str(m.resolve())
    pk.setdefault("saida", {})["diretorio"] = str((pasta / "saida").resolve())
    rec = cena.parent / "recursos.json"
    pasta.mkdir(parents=True, exist_ok=True)
    if rec.exists():
        (pasta / "recursos.json").write_text(rec.read_text(encoding="utf-8"), encoding="utf-8")
    (pasta / "pacote.json").write_text(json.dumps(pk, ensure_ascii=False, indent=1), encoding="utf-8")
    return pasta / "pacote.json", Path(pk["saida"]["diretorio"])


def titulo_curto(pacote):
    """Título do episódio (ou o apelido) para as mensagens de progresso."""
    r = pacote.get("roteiro") or {}
    ap = r.get("apelido")
    return str(r.get("titulo") or (ap.get("nome") if isinstance(ap, dict) else ap) or "")[:60]


def resultado_falha(pid, versao, codigo, mensagem):
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {"versao_contrato": "0.2", "pacote_id": pid, "pacote_versao": versao, "status": "falhou", "inicio": agora,
            "fim": agora, "etapas": [], "artefatos": {}, "erros": [{"etapa": "worker", "codigo": codigo,
                                                                    "mensagem": mensagem[:2000]}]}


class Batimento(threading.Thread):
    """Renova o lease a cada `periodo` s enquanto a esteira roda; marca `perdido` se a API disser 409/404."""

    def __init__(self, api, pid, lease_id, periodo, log):
        super().__init__(daemon=True)
        self.api, self.pid, self.lease_id, self.periodo, self.log = api, pid, lease_id, periodo, log
        self.parar, self.perdido, self.batidas = threading.Event(), False, 0

    def run(self):
        while not self.parar.wait(self.periodo):
            try:
                self.api.renovar(self.pid, self.lease_id)
                self.batidas += 1
            except ErroApi as e:
                if e.status in (404, 409, 410):
                    self.perdido = True
                    self.log(f"  lease perdido ({e}); a esteira será interrompida")
                    return
                self.log(f"  heartbeat falhou ({e}); tento de novo no próximo ciclo")
            except Exception as e:  # rede: tenta no próximo ciclo
                self.log(f"  heartbeat falhou ({e}); tento de novo no próximo ciclo")


def processar(api, item, args, log=print):
    pid = item["id"]
    try:
        reserva = api.reservar(pid, args.worker_id, args.lease)
    except ErroApi as e:
        if e.status == 409:
            log(f"{pid}: já reservado por outro worker")
            return "ocupado"
        raise
    inicio_render = time.time()
    lease_id = reserva["leaseId"]
    pacote = reserva["package"]
    versao = int(reserva.get("version") or pacote.get("versao") or 1)
    pasta = Path(args.trabalho).expanduser() / f"{pid}-v{versao}"
    chave = f"result-{pid}-v{versao}-{lease_id}"
    log(f"{pid} v{versao}: reservado (lease {lease_id}); pasta {pasta}")
    pasta.mkdir(parents=True, exist_ok=True)
    titulo = titulo_curto(pacote)
    batimento = Batimento(api, pid, lease_id, max(1.0, args.lease / 3), log)
    batimento.start()
    try:
        try:
            pacote_json, saida = preparar_pacote(pacote, pasta)
            (saida / m_progresso.ARQUIVO).unlink(missing_ok=True)
            repasse = m_progresso.Repassador(saida, lambda corpo: api.progresso(pid, corpo), titulo, log)
        except ValueError as e:
            resultado = resultado_falha(pid, versao, str(e).split(":")[0], str(e))
        else:
            cmd = [sys.executable, str(EXECUTAR), str(pacote_json), *args.executar_args]
            log("  " + " ".join(cmd))
            try:
                with open(pasta / "esteira.log", "w", encoding="utf-8") as lg:
                    proc = subprocess.Popen(cmd, stdout=lg, stderr=subprocess.STDOUT, cwd=str(RAIZ))
                    inicio = time.time()
                    while proc.poll() is None:
                        repasse.verificar()
                        if batimento.perdido or time.time() - inicio > args.tempo_limite:
                            proc.kill()
                            proc.wait()
                            break
                        time.sleep(1)
            except OSError as e:
                proc = None
                log(f"  não consegui iniciar a esteira: {e}")
            res_arq = saida / "resultado.json"
            if batimento.perdido:
                resultado = resultado_falha(pid, versao, "LEASE_PERDIDO", "a API retirou a reserva durante o render")
            elif proc is not None and proc.returncode is not None and proc.returncode < 0:
                resultado = resultado_falha(pid, versao, "TEMPO_ESGOTADO", f"esteira passou de {args.tempo_limite} s")
            elif res_arq.exists():
                resultado = json.loads(res_arq.read_text(encoding="utf-8"))
            else:
                cauda = (pasta / "esteira.log").read_text(encoding="utf-8", errors="replace")[-1500:] \
                    if (pasta / "esteira.log").exists() else ""
                resultado = resultado_falha(pid, versao, "SEM_RESULTADO", cauda or "esteira não gerou resultado.json")
    finally:
        batimento.parar.set()
        batimento.join(timeout=5)
    (pasta / "resultado_enviado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    if batimento.perdido:
        log(f"{pid}: lease perdido; resultado guardado só localmente")
        return "lease_perdido"
    com_tentativas(lambda: api.entregar(pid, lease_id, resultado, chave), log=log)
    log(f"{pid}: resultado entregue ({resultado['status']}, {batimento.batidas} heartbeats)")
    registrar_render(api, pid, lease_id, time.time() - inicio_render, resultado["status"], log)
    if resultado["status"] == "concluido":
        enviar_previa(api, pid, pasta, resultado, log)
    return resultado["status"]


def enviar_previa(api, pid, pasta, resultado, log=print):
    """Depois do resultado aceito, manda a prévia (mesmo SHA-256 do artefato). Uma marca local evita reenvio;
    se a API estiver fora, o próximo ciclo tenta de novo (pendentes_previa)."""
    marca = pasta / "previa_enviada.json"
    if marca.exists():
        return True
    art = (resultado.get("artefatos") or {}).get("previa")
    if not art:
        log(f"{pid}: resultado sem prévia; nada a enviar")
        return False
    conteudo = Path(art["caminho"]).read_bytes()
    if hashlib.sha256(conteudo).hexdigest() != art["sha256"]:
        log(f"{pid}: prévia mudou depois do resultado; não enviada")
        return False
    try:
        r = com_tentativas(lambda: api.enviar_previa(pid, conteudo), log=log)
    except ErroApi as e:
        log(f"{pid}: API recusou a prévia ({e.status})")
        if 400 <= e.status < 500 and e.status not in (408, 429):
            # Recusa definitiva (ex.: projeto mudou de versão): registra e não tenta de novo.
            marca.write_text(json.dumps({"recusada": e.status, "corpo": str(e.corpo)[:300]}, ensure_ascii=False),
                             encoding="utf-8")
        return False
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        log(f"{pid}: prévia não enviada ({e}); tento de novo no próximo ciclo")
        return False
    marca.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    log(f"{pid}: prévia enviada ({len(conteudo)} bytes); aprovação {r.get('approvalId')}")
    enviar_marca(api, pid, pasta, Path(art["caminho"]), log)
    return True


def com_marca_dagua(origem, destino, texto="ARARA · PRÉVIA", max_bytes=12_000_000):
    """Cópia da prévia para a página pública: marca d'água repetida no meio e embaixo, na mesma resolução 360x640."""
    fonte = next((f for f in ("/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
                              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                              "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf") if Path(f).exists()), None)
    base = f"text='{texto}':fontcolor=white@0.55:borderw=2:bordercolor=black@0.5" + (f":fontfile={fonte}" if fonte else "")
    filtro = (f"drawtext={base}:fontsize=34:x=(w-text_w)/2:y=h*0.30,drawtext={base}:fontsize=34:x=(w-text_w)/2:y=h*0.62,"
              f"drawtext={base}:fontsize=22:x=(w-text_w)/2:y=h-text_h-18")
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    video = ["-c:v", "libx264", "-preset", "medium", "-crf", "30"] if "libx264" in enc else ["-c:v", "libopenh264", "-b:v", "700k"]   # como a prévia: sem libx264 usa o OpenH264
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(origem), "-vf", filtro, *video, "-pix_fmt", "yuv420p",
                    "-c:a", "copy", "-movflags", "+faststart", str(destino)], check=True)
    tamanho = Path(destino).stat().st_size
    if tamanho > max_bytes:
        raise RuntimeError(f"prévia marcada com {tamanho} bytes passa do limite")
    return tamanho


def enviar_marca(api, pid, pasta, previa, log=print):
    """Envia a cópia com marca d'água (só ela aparece na página pública do visitante). Falha aqui não atrapalha a aprovação."""
    ok = pasta / "marca_enviada.json"
    if ok.exists():
        return True
    try:
        destino = pasta / "previa_marca.mp4"
        com_marca_dagua(previa, destino)
        r = com_tentativas(lambda: api.enviar_marca(pid, destino.read_bytes()), log=log)
    except (subprocess.CalledProcessError, RuntimeError, OSError, ErroApi, urllib.error.URLError, TimeoutError, ConnectionError) as e:
        log(f"{pid}: prévia com marca d'água não enviada ({e}); tento no próximo ciclo")
        return False
    ok.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    log(f"{pid}: prévia com marca d'água enviada")
    return True


def pendentes_previa(api, trabalho, log=print):
    for res in sorted(Path(trabalho).expanduser().glob("*/resultado_enviado.json")):
        pasta = res.parent
        resultado = json.loads(res.read_text(encoding="utf-8"))
        if (pasta / "previa_enviada.json").exists():
            art = (resultado.get("artefatos") or {}).get("previa")
            if art and Path(art["caminho"]).exists() and not (pasta / "marca_enviada.json").exists() and not json.loads((pasta / "previa_enviada.json").read_text(encoding="utf-8")).get("recusada"):
                enviar_marca(api, pasta.name.rsplit("-v", 1)[0], pasta, Path(art["caminho"]), log)
            continue
        if resultado.get("status") == "concluido" and (resultado.get("artefatos") or {}).get("previa"):
            enviar_previa(api, pasta.name.rsplit("-v", 1)[0], pasta, resultado, log)   # pasta = <id na API>-v<versão>


def registrar_render(api, pid, lease_id, segundos, status, log=print):
    """Tempo de render para o painel de uso. Custo = segundos × ARARA_GPU_USD_HORA (0 na GPU local)."""
    try:
        usd_hora = float(os.environ.get("ARARA_GPU_USD_HORA", "0") or 0)
        api.uso(pid, {"fonte": "render", "chave": f"render-{lease_id}", "kind": "GPU", "quantidade": round(segundos, 1), "unidade": "segundos",
                      "custoUsd": round(segundos / 3600 * usd_hora, 6), "meta": {"status": status}})
    except Exception as e:  # noqa: BLE001
        log(f"{pid}: uso do render não registrado ({e})")


def guardar_arquivos(api, trabalho, log=print):
    """Guarda na conta do dono o vídeo final aprovado e entregue (streaming). Sem espaço na cota (413), tenta de novo no
    próximo ciclo, depois que o usuário liberar espaço em Arquivos; o original segue no disco desta máquina."""
    for item in com_tentativas(lambda: api.para_guardar(), log=log):
        pid, versao = item["id"], item["version"]
        res = Path(trabalho).expanduser() / f"{pid}-v{versao}" / "resultado_enviado.json"
        if not res.exists():
            continue
        art = (json.loads(res.read_text(encoding="utf-8")).get("artefatos") or {}).get("video")
        caminho = Path(art["caminho"]) if art else None
        if not caminho or not caminho.is_file() or caminho.stat().st_size > 1 << 30:
            continue
        try:
            r = api.enviar_arquivo(pid, caminho, art["sha256"], caminho.stat().st_size)
            log(f"{pid}: vídeo final guardado na conta ({'já estava' if r.get('replayed') else str(r.get('bytes')) + ' bytes'})")
        except ErroApi as e:
            log(f"{pid}: vídeo não guardado na conta (HTTP {e.status})" + (": sem espaço na cota; libere espaço em Arquivos" if e.status == 413 else ""))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            log(f"{pid}: guardar na conta adiado ({e})")


def entregar_finais(api, trabalho, log=print):
    """Vídeo aprovado pelo operador: envia o arquivo final (mesmo SHA-256 do resultado) para a API mandar
    pelo WhatsApp. Acima do limite, só o caminho vai no aviso. A API ignora repetição do mesmo arquivo."""
    for item in com_tentativas(lambda: api.entregas(), log=log):
        pid, versao = item["id"], item["version"]
        res = Path(trabalho).expanduser() / f"{pid}-v{versao}" / "resultado_enviado.json"
        if not res.exists():
            log(f"{pid}: vídeo aprovado, mas o resultado não está nesta máquina; entrega fica para quem renderizou")
            continue
        art = (json.loads(res.read_text(encoding="utf-8")).get("artefatos") or {}).get("video")
        caminho = Path(art["caminho"]) if art else None
        if not caminho or not caminho.is_file():
            log(f"{pid}: arquivo final não encontrado ({art and art.get('caminho')})")
            continue
        conteudo = caminho.read_bytes()
        sha = hashlib.sha256(conteudo).hexdigest()
        if sha != art["sha256"]:
            log(f"{pid}: vídeo final mudou depois da aprovação; não entregue")
            continue
        try:
            if len(conteudo) <= FINAL_MAX_BYTES:
                r = com_tentativas(lambda: api.enviar_final(pid, conteudo, str(caminho)), log=log)
            else:
                r = com_tentativas(lambda: api.final_local(pid, str(caminho), sha, len(conteudo)), log=log)
        except ErroApi as e:
            log(f"{pid}: API recusou a entrega do vídeo final ({e.status})")
            continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            log(f"{pid}: entrega do vídeo final adiada ({e})")
            continue
        log(f"{pid}: vídeo final enviado para entrega ({len(conteudo)} bytes, anexo={r.get('attached')})")


MUSICAS_PADRAO = PRODUCAO / "acervo" / "musica"


def pasta_musicas():
    return Path(os.environ.get("ARARA_MUSICA_DIR") or MUSICAS_PADRAO)


def catalogo_editor():
    """Metadados do que o editor oferece: músicas licenciadas da pasta curada e os efeitos sintetizados."""
    faixas = m_editar.catalogo_musica(pasta_musicas())
    return {"musicas": [{k: f.get(k) for k in ("id", "nome", "bpm", "duracao_s", "licenca", "fonte")} for f in faixas.values()],
            "efeitos": [{"id": e} for e in m_edl.EFEITOS]}


def publicar_midia(api, trabalho, log=print):
    """Legendas, fala e forma de onda de cada pacote com placa, uma vez por pacote (marcador `midia_enviada.json`)."""
    n = 0
    for saida in sorted(Path(trabalho).expanduser().glob("*-v*/saida")):
        marca = saida / "midia_enviada.json"
        if marca.exists() or not (saida / "placa.mov").is_file():
            continue
        pid = saida.parent.name.rsplit("-v", 1)[0]
        try:
            pk = json.loads((saida.parent / "pacote.json").read_text(encoding="utf-8"))
            api.editor_midia(pid, m_midia.montar(saida, pk))
            marca.write_text(json.dumps({"em": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
            n += 1
        except Exception as e:  # um pacote com arquivo faltando não trava os outros
            log(f"mídia do editor ({pid}): {e}")
    return n


AMOSTRA_S = 90   # os vídeos têm até 60 s; a prévia toca no máximo isto de cada música


def publicar_amostras(api, trabalho, log=print):
    """Amostras leves (música: mp3 mono 64 kbps dos primeiros 90 s; efeitos: wav curto) para o editor tocar no navegador.
    Só reenvia o que mudou (estado em `amostras_enviadas.json`)."""
    import tempfile
    base = Path(trabalho).expanduser()
    estado_arq = base / "amostras_enviadas.json"
    estado = json.loads(estado_arq.read_text()) if estado_arq.is_file() else {}
    n = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        trabalhos = []
        for f in m_editar.catalogo_musica(pasta_musicas()).values():
            origem = Path(f["caminho"])
            st = origem.stat()
            trabalhos.append(("musica", f["id"], f"{st.st_size}-{int(st.st_mtime)}", origem))
        for e in m_edl.EFEITOS:
            trabalhos.append(("efeito", e, "v1", None))
        for tipo, ident, versao, origem in trabalhos:
            chave = f"{tipo}:{ident}"
            if estado.get(chave) == versao:
                continue
            try:
                saida = tmp / f"{tipo}-{ident}.{'mp3' if tipo == 'musica' else 'wav'}"
                if tipo == "musica":
                    subprocess.run(["nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-t", str(AMOSTRA_S), "-i", str(origem), "-vn", "-ac", "1", "-ar", "32000",
                                    "-b:a", "64k", str(saida)], check=True, timeout=120)
                else:
                    import audio as m_audio
                    m_audio.gravar_wav(saida, m_audio.sfx(ident, semente=1))
                dados = saida.read_bytes()
                api.editor_amostra(tipo, ident, saida, hashlib.sha256(dados).hexdigest(), len(dados))
                estado[chave] = versao
                n += 1
            except Exception as ex:  # uma faixa ruim não impede as outras
                log(f"amostra {chave}: {ex}")
    if n:
        base.mkdir(parents=True, exist_ok=True)
        estado_arq.write_text(json.dumps(estado), encoding="utf-8")
    return n


def trocas_de_legenda(saida, edl):
    """Itens `legenda_texto` da EDL viram (ini, fim, texto) usando os mesmos blocos que o painel mostra."""
    itens = [i for i in edl["itens"] if i["tipo"] == "legenda_texto"]
    if not itens:
        return []
    arq = Path(saida) / "legendas_eventos.json"
    blocos = m_midia.blocos_legenda(json.loads(arq.read_text(encoding="utf-8"))) if arq.is_file() else []
    return [(blocos[i["bloco"]]["ini"], blocos[i["bloco"]]["fim"], i["texto"]) for i in itens if i["bloco"] < len(blocos)]


def pasta_da_placa(trabalho, package_id):
    """Pasta de saída mais recente do pacote que tem placa.mov."""
    cand = sorted(Path(trabalho).expanduser().glob(f"{package_id}-v*/saida"), key=lambda q: q.stat().st_mtime, reverse=True)
    return next((c for c in cand if (c / "placa.mov").is_file()), None)


def processar_edicao(api, job, trabalho, log=print):
    """Monta a EDL sobre a placa (só ffmpeg: segundos, sem IA nem Blender) e devolve o vídeo em 360p ao painel."""
    jid = job["jobId"]
    try:
        saida = pasta_da_placa(trabalho, job["packageId"])
        if not saida:
            raise RuntimeError("SEM_PLACA: a placa deste vídeo não está nesta máquina (apagada ou produzida antes do editor)")
        pk = json.loads((saida.parent / "pacote.json").read_text(encoding="utf-8"))
        v = pk["visual"]
        faixas = set(m_editar.catalogo_musica(pasta_musicas()))
        edl = m_edl.validar(job["edl"], float(job["duracao"]), faixas=faixas)
        destino = saida / f"editado-{job['hash'][:12]}.mp4"
        t0 = time.time()
        trocas = trocas_de_legenda(saida, edl)
        reg = m_editar.editar(saida / "placa.mov", saida / "trilha.wav", saida / "legendas.ass", edl, destino,
                              float(job["duracao"]), v["fps"], v["resolucao"][0], v["resolucao"][1], pasta_musicas(),
                              pk.get("audio", {}).get("lufs", -16.0), trocas)
        pre = saida / f"editado-{job['hash'][:12]}_previa.mp4"
        m_montagem.previa(destino, pre)
        api.editor_video(jid, pre.read_bytes())
        sha = hashlib.sha256(destino.read_bytes()).hexdigest()
        try:
            api.editor_arquivo(jid, destino, sha, destino.stat().st_size)
        except ErroApi as e:
            raise RuntimeError(f"não consegui guardar o vídeo em Arquivos ({e.status}): {str(e.corpo)[:200]}") from None
        api.editor_resultado(jid, True, None, destino.stat().st_size)
        log(f"edição {jid}: pronta em {time.time() - t0:.1f} s ({reg['duracao_s']} s de vídeo, {destino.name})")
        # só as 3 edições mais recentes ficam em disco
        antigos = sorted(saida.glob("editado-*.mp4"), key=lambda q: q.stat().st_mtime, reverse=True)[6:]
        for q in antigos:
            q.unlink(missing_ok=True)
    except Exception as e:
        log(f"edição {jid}: falhou ({e})")
        try:
            api.editor_resultado(jid, False, str(e)[:400])
        except Exception as e2:
            log(f"edição {jid}: não consegui informar a falha ({e2})")


def ciclo_edicao(api, args, log=print):
    """Um job de edição por vez (e nunca em paralelo com outro do mesmo worker). Devolve True se processou algum."""
    job = api.editor_proximo(args.worker_id + "-editor")
    if not job:
        return False
    processar_edicao(api, job, args.trabalho, log)
    return True


class FilaEdicao(threading.Thread):
    """Fila de edição própria: um ajuste de segundos nunca espera os ~17 min de um render."""

    def __init__(self, api, args, log=print, intervalo=4.0):
        super().__init__(daemon=True)
        self.api, self.args, self.log, self.intervalo = api, args, log, intervalo
        self.parar, self._catalogo_em, self._midia_em, self._amostras_em = threading.Event(), 0.0, 0.0, 0.0

    def run(self):
        while not self.parar.is_set():
            try:
                if time.time() - self._catalogo_em > 300:
                    self.api.editor_catalogo(catalogo_editor())
                    self._catalogo_em = time.time()
                if time.time() - self._amostras_em > 600:
                    publicar_amostras(self.api, self.args.trabalho, self.log)
                    self._amostras_em = time.time()
                if time.time() - self._midia_em > 60:
                    publicar_midia(self.api, self.args.trabalho, self.log)
                    self._midia_em = time.time()
                if ciclo_edicao(self.api, self.args, self.log):
                    continue
            except Exception as e:
                self.log(f"fila de edição: {e}")
            self.parar.wait(self.intervalo)


def ciclo(api, args, log=print):
    pendentes_previa(api, args.trabalho, log)
    entregar_finais(api, args.trabalho, log)
    guardar_arquivos(api, args.trabalho, log)
    itens = com_tentativas(lambda: api.aprovados(1), log=log)
    if not itens:
        log("nenhum pacote aprovado")
        return None
    return processar(api, itens[0], args, log)


def argumentos(argv=None):
    ap = argparse.ArgumentParser(description="Worker audiovisual do Arara (consulta a API; nunca publica)")
    ap.add_argument("--api", default=os.environ.get("ARARA_API_URL", API_PADRAO))
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument("--uma-vez", action="store_true", help="um ciclo e sai")
    modo.add_argument("--intervalo", type=float, default=60.0, help="segundos entre consultas (modo contínuo)")
    ap.add_argument("--trabalho", default=os.environ.get("ARARA_PRODUCAO_DIR", "~/arara-producao"))
    ap.add_argument("--lease", type=int, default=LEASE_S, help="segundos de reserva pedidos à API")
    ap.add_argument("--tempo-limite", type=float, default=4 * 3600, help="segundos máximos da esteira")
    ap.add_argument("--worker-id", default=f"audiovisual-{socket.gethostname()}-{os.getpid()}")
    ap.add_argument("executar_args", nargs="*", help="repasse para executar.py depois de --, ex.: -- --teste")
    return ap.parse_args(argv)


def main(argv=None):
    args = argumentos(argv)
    try:
        api = Api(args.api, os.environ.get("ARARA_API_TOKEN", ""))
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    if args.uma_vez:
        try:
            api.editor_catalogo(catalogo_editor())
            while ciclo_edicao(api, args):
                pass
        except Exception as e:
            print(f"edição: {e}", file=sys.stderr)
        st = ciclo(api, args)
        return 1 if st == "falhou" else 0
    print(f"worker {args.worker_id}: consultando {args.api} a cada {args.intervalo:.0f} s (Ctrl+C para sair)")
    FilaEdicao(api, args).start()
    while True:
        try:
            ciclo(api, args)
        except KeyboardInterrupt:
            return 0
        except Exception as e:  # nunca derruba o loop por um erro de rede/API
            print(f"erro no ciclo: {e}", file=sys.stderr)
        try:
            time.sleep(args.intervalo)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    sys.exit(main())
