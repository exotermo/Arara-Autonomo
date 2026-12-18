"""Verificações reproduzíveis de um episódio renderizado -> relatorio.json + conferencia.png.

Cada item tem "ok" (true/false/null = não verificável aqui) e os valores medidos.
Nada aqui substitui a revisão humana de pronúncia, timing cômico e deformações
(ver producao-audiovisual/CHECKLIST.md).

Uso: python3 verificar.py video.mp4 --palavras palavras.json --ass legendas.ass [--telemetria tel.json]
         [--recursos recursos.json --pasta <episodio>] [--atraso 0.35] [--quadros 328]
         [--marcas 0.5,3.2,7.0] --saida relatorio.json --folha conferencia.png
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import numpy as np

MIDIA = {".png", ".jpg", ".jpeg", ".exr", ".hdr", ".tif", ".tiff", ".webp", ".wav", ".mp3", ".flac", ".ogg",
         ".ttf", ".otf", ".mp4", ".mov", ".mkv", ".blend", ".fbx", ".obj", ".glb", ".gltf"}


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def ffprobe(video):
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)])
    return json.loads(r.stdout)


def loudness(video):
    r = run(["ffmpeg", "-hide_banner", "-i", str(video), "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"])
    resumo = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", resumo)
    tp = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", resumo)
    return float(i.group(1)), float(tp.group(1))


def faixas_som(video, limiar=-40, min_sil=0.25):
    r = run(["ffmpeg", "-hide_banner", "-i", str(video), "-map", "0:a", "-af",
             f"silencedetect=n={limiar}dB:d={min_sil}", "-f", "null", "-"])
    ini = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    fim = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return ini, fim


def eventos_ass(ass):
    ev = []
    for linha in Path(ass).read_text(encoding="utf-8").splitlines():
        if linha.startswith("Dialogue:"):
            partes = linha.split(",", 9)

            def seg(t):
                h, m, s = t.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
            ev.append((seg(partes[1]), seg(partes[2]), re.sub(r"\{[^}]*\}", "", partes[9])))
    return ev


def caixa_legenda(ass, t, W, H):
    """Renderiza o ASS sobre preto no instante t e mede a caixa dos pixels acesos."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=black:s={W}x{H}:r=24:d={t + 0.5:.3f}",
                        "-vf", f"ass={ass},format=gray", "-ss", f"{t:.3f}", "-frames:v", "1", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    img = np.frombuffer(r.stdout, dtype=np.uint8)[: W * H].reshape(H, W)
    ys, xs = np.nonzero(img > 40)
    if not len(xs):
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]


def intersecao(a, b):
    if not a or not b:
        return 0
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return max(0, x1 - x0) * max(0, y1 - y0)


# ------------------------------------------------------------------ corpo e produto (telemetria da cena)
MIN_VERTICES = 8          # vértices da mão/braço dentro do corpo num quadro para contar como atravessou
AREA_PRODUTO = 0.025      # fração do quadro que a caixa do produto precisa ocupar quando ele é mostrado
TEMPO_PRODUTO = 1.5       # s com o produto visível e grande o bastante depois de mostrado
JANELA_PRODUTO = 4.0      # s depois da fala que mostra o produto
SUMICO_PRODUTO = 0.5      # s seguidos fora de quadro depois de mostrado = saiu de cena
ROSTO_PRODUTO = 0.08      # fração da caixa do rosto que o produto pode cobrir (mais que isso = colado no rosto/olho)
TEMPO_NO_ROSTO = 1.0      # s somados com o produto colado no rosto
ROSTO_FORA_S = 3.0         # s seguidos sem o rosto no quadro = o protagonista saiu de cena (a gag acontece fora do vídeo)
ZONAS_PRODUTO = ("produto", "uso")   # "uso": o produto em uso (ex.: a fita fechada no feixe), se a cena exportar


def conferir_corpo(tel, fps=24):
    """INTERPENETRACAO: braço ou mão dentro do tronco/cabeça (telemetria["interpenetracao"]).
    Devolve (problemas, quadros) ou (None, []) quando a cena não exportou a checagem."""
    if not tel or "interpenetracao" not in tel:
        return None, []
    por_quadro = {}
    for x in tel["interpenetracao"]:
        if x.get("vertices", x.get("faces", 0)) >= MIN_VERTICES:
            por_quadro.setdefault(x["quadro"], []).append(x)
    problemas = []
    for q in sorted(por_quadro):
        pior = max(por_quadro[q], key=lambda x: x.get("vertices", 0))
        problemas.append(f"{(q - 1) / fps:.2f}s (quadro {q}): {pior['membro']} dentro de {pior['corpo']}")
    return problemas, sorted(por_quadro)


def _trechos(quadros, passo):
    """Quadros ordenados -> [(primeiro, último)] de sequências com saltos de até `passo`."""
    trechos = []
    for q in quadros:
        if trechos and q - trechos[-1][1] <= passo:
            trechos[-1][1] = q
        else:
            trechos.append([q, q])
    return trechos


def conferir_cotovelos(tel, fps=24):
    """COTOVELO_INVERTIDO: cotovelo apontando para o meio do corpo (braço quebrado). (None, []) sem dados."""
    if not tel or "cotovelos" not in tel:
        return None, []
    problemas, quadros = [], []
    for lado in ("e", "d"):
        qs = sorted({x["quadro"] for x in tel["cotovelos"] if x["lado"] == lado})
        quadros += qs
        for a, b in _trechos(qs, tel.get("passo_corpo", 2)):
            problemas.append(f"{(a - 1) / fps:.2f}s a {(b - 1) / fps:.2f}s: cotovelo {lado} para dentro (braço quebrado)")
    return problemas, sorted(set(quadros))


BRACO_ESTICADO = 170.0    # graus no cotovelo: braço no limite do alcance (a mão "puxa" o braço reto)
TEMPO_ESTICADO = 1.0      # s seguidos com o braço no limite
PARADO_M = 0.015          # m: o pulso que não sai de uma bola desse raio está parado
TEMPO_CONGELADO = 4.0     # s seguidos com o braço parado fora do descanso = congelado no ar


def _no_ar(b):
    """Mão erguida ou aberta para o lado (segurando algo à mostra), não na pose de repouso (caída ou com as mãos
    juntas na frente da barriga). Pulso relativo ao ombro."""
    return b["fora_m"] > 0.15 or b["pulso"][2] > -0.15


def conferir_bracos(tel, fps=24):
    """BRACO_DURO: braço esticado no limite (cotovelo >= BRACO_ESTICADO) por TEMPO_ESTICADO s, ou parado fora do
    descanso por TEMPO_CONGELADO s (segurando algo no ar sem nenhum movimento). O último segundo do vídeo não conta
    (pose final). (None, []) sem dados."""
    if not tel or "bracos" not in tel:
        return None, []
    passo = tel.get("passo_corpo", 2)
    fim = max((b["quadro"] for b in tel["bracos"]), default=0) - fps
    problemas, quadros = [], []
    for lado in ("e", "d"):
        amostras = sorted((b for b in tel["bracos"] if b["lado"] == lado), key=lambda b: b["quadro"])
        esticados = [b["quadro"] for b in amostras if b["angulo"] >= BRACO_ESTICADO and b["quadro"] <= fim]
        for a, z in _trechos(esticados, passo):
            if (z - a + passo) / fps >= TEMPO_ESTICADO:
                problemas.append(f"{(a - 1) / fps:.2f}s a {(z - 1) / fps:.2f}s: braço {lado} esticado no limite "
                                 f"(a mão está longe demais do ombro)")
                quadros += list(range(a, z + 1, passo))
        parados, ancora = [], None
        for b in amostras:                          # trechos em que o pulso não sai de uma bolinha de PARADO_M
            if b["quadro"] > fim or not _no_ar(b):
                ancora = None
                continue
            if ancora is None or sum((x - y) ** 2 for x, y in zip(ancora["pulso"], b["pulso"])) ** 0.5 > PARADO_M:
                ancora = b
                continue
            parados += [ancora["quadro"], b["quadro"]]
        parados = sorted(set(parados))
        for a, z in _trechos(parados, passo):
            if (z - a + passo) / fps >= TEMPO_CONGELADO:
                problemas.append(f"{(a - 1) / fps:.2f}s a {(z - 1) / fps:.2f}s: braço {lado} congelado no ar "
                                 f"({(z - a + passo) / fps:.1f}s sem mexer)")
                quadros += list(range(a, z + 1, passo))
    return problemas, sorted(set(quadros))


def conferir_personagem(tel, fps=24):
    """PERSONAGEM_FORA_DE_QUADRO: o rosto some do quadro por ROSTO_FORA_S s seguidos (câmera apontada para a mobília,
    boneco no canto). Só vale se a cena exporta a zona "rosto"; o último segundo não conta (fecho do vídeo)."""
    q = (tel or {}).get("quadros")
    if not q or not any("rosto" in v for v in q.values()):
        return None, []
    ultimo = max(int(k) for k in q) - int(fps)
    fora = [int(k) for k, v in sorted(q.items(), key=lambda kv: int(kv[0])) if "rosto" in v and v["rosto"] is None
            and int(k) <= ultimo]
    problemas, quadros = [], []
    for a, z in _trechos(fora, 1):
        if (z - a + 1) / fps >= ROSTO_FORA_S:
            problemas.append(f"{(a - 1) / fps:.2f}s a {(z - 1) / fps:.2f}s: o protagonista não aparece no quadro "
                             f"({(z - a + 1) / fps:.1f}s)")
            quadros += list(range(a, z + 1, 6))
    return problemas, quadros


def _norm(w):
    return w.strip(".,!?…;:\"'()").lower()


def tempos_beats(beats, palavras, atraso):
    """Instante (s, no vídeo) da âncora de cada beat, em ordem (a mesma palavra pode repetir)."""
    out, k = [], 0
    for b in beats:
        alvo = _norm(b.get("ancora", ""))
        t = None
        for j in range(k, len(palavras)):
            if _norm(palavras[j]["palavra"]) == alvo:
                t, k = palavras[j]["inicio"] + atraso, j + 1
                break
        out.append(t)
    return out


def _boca(rosto):
    x0, y0, x1, y1 = rosto
    w, h = x1 - x0, y1 - y0
    return [x0 + 0.3 * w, y0 + 0.6 * h, x1 - 0.3 * w, y0 + 0.92 * h]


def faixa_legenda(base_frac=0.80):
    """Faixa vertical (fração da altura) que a legenda pode ocupar, a partir da base do bloco: (0.58, 0.88) na legenda
    de baixo de sempre (base 0.80); (0.08, 0.38) na do topo do 2D papel (base 0.30)."""
    return (round(base_frac - 0.22, 4), round(base_frac + 0.08, 4))


def conferir_produto(tel, beats, palavras, atraso, fps=24, largura=720, altura=1280, faixa_legenda=0.58):
    """PRODUTO_ILEGIVEL: nas falas com mostra_produto o produto precisa aparecer grande o bastante por
    TEMPO_PRODUTO s, não pode tapar a boca enquanto o personagem fala, não fica colado no rosto por mais de
    TEMPO_NO_ROSTO s e não sai de quadro depois de mostrado.
    Devolve (problemas, detalhes) ou (None, {}) sem telemetria ou sem fala que mostre o produto."""
    if not tel:
        return None, {}
    ts = [t for b, t in zip(beats, tempos_beats(beats, palavras, atraso)) if b.get("mostra_produto")]
    if not ts:
        return None, {}
    quadros = tel["quadros"]
    total = max(int(q) for q in quadros)
    area_min = AREA_PRODUTO * largura * altura
    # faixa_legenda: número (topo da legenda de baixo, forma antiga) ou (topo, base) da faixa da legenda
    faixa = tuple(faixa_legenda) if isinstance(faixa_legenda, (tuple, list)) else (faixa_legenda, 1.0)
    if faixa[1] >= 0.85:          # legenda embaixo: abaixo dela já é a borda do quadro, não conta como legível
        faixa = (faixa[0], 1.0)
    topo_legenda, base_legenda = faixa[0] * altura, faixa[1] * altura
    problemas, det = [], {"mostra_em": [round(t, 2) for t in ts if t is not None]}

    def caixa(q, zona):
        return (quadros.get(str(q)) or {}).get(zona)

    for t in ts:
        if t is None:
            problemas.append("âncora da fala que mostra o produto não está na narração")
            continue
        q0, q1 = int(t * fps) + 1, min(total, int((t + JANELA_PRODUTO) * fps) + 1)
        grandes = [q for q in range(q0, q1 + 1) if any(
            (c := caixa(q, z)) and (c[2] - c[0]) * (c[3] - c[1]) >= area_min for z in ZONAS_PRODUTO)]
        bons = sum(1 for q in grandes if any(
            (c := caixa(q, z)) and (c[2] - c[0]) * (c[3] - c[1]) >= area_min and not (topo_legenda <= (c[1] + c[3]) / 2 <= base_legenda)
            for z in ZONAS_PRODUTO))
        det.setdefault("segundos_legivel", []).append(round(bons / fps, 2))
        if len(grandes) < TEMPO_PRODUTO * fps:
            problemas.append(f"{t:.2f}s: produto visível e grande por só {len(grandes) / fps:.1f}s "
                             f"(mínimo {TEMPO_PRODUTO}s ocupando {AREA_PRODUTO:.0%} do quadro)")
        elif bons < TEMPO_PRODUTO * fps:
            problemas.append(f"{t:.2f}s: produto grande, mas na faixa da legenda (centro entre "
                             f"{faixa[0]:.0%} e {faixa[1]:.0%} da altura) quase o tempo todo: só {bons / fps:.1f}s fora dela; "
                             f"suba o produto ou o uso para a altura do rosto (H.usar_produto + cam.close_produto)")
    falando = [(w["inicio"] + atraso, w["fim"] + atraso) for w in palavras if w.get("quem", "personagem") != "narrador"]
    tapadas = set()
    for a, b in falando:
        for q in range(int(a * fps) + 1, int(b * fps) + 2):
            r, c = caixa(q, "rosto"), caixa(q, "produto")
            if r and c:
                bo = _boca(r)
                if intersecao(bo, c) > 0.5 * (bo[2] - bo[0]) * (bo[3] - bo[1]):
                    tapadas.add(q)
    if tapadas:
        q = min(tapadas)
        problemas.append(f"{(q - 1) / fps:.2f}s: produto tapa a boca enquanto o personagem fala "
                         f"({len(tapadas)} quadros)")
    no_rosto = []
    for q in range(1, total + 1):
        r, c = caixa(q, "rosto"), caixa(q, "produto")
        if r and c and intersecao(r, c) > ROSTO_PRODUTO * (r[2] - r[0]) * (r[3] - r[1]):
            no_rosto.append(q)
    det["quadros_produto_no_rosto"] = len(no_rosto)
    if len(no_rosto) >= TEMPO_NO_ROSTO * fps:
        problemas.append(f"{(no_rosto[0] - 1) / fps:.2f}s: produto colado no rosto (cobre olho ou bochecha) por "
                         f"{len(no_rosto) / fps:.1f}s: segure ao lado do ombro, longe da cabeça")
    primeiro = min(t for t in ts if t is not None) if any(t is not None for t in ts) else None
    if primeiro is not None:
        seguidos, pior, inicio = 0, (0, None), None
        for q in range(int((primeiro + 0.5) * fps) + 1, total + 1):
            if caixa(q, "produto") is None:
                seguidos += 1
                inicio = inicio or q
                if seguidos > pior[0]:
                    pior = (seguidos, inicio)
            else:
                seguidos, inicio = 0, None
        if pior[0] >= SUMICO_PRODUTO * fps:
            problemas.append(f"{(pior[1] - 1) / fps:.2f}s: produto sai de quadro por {pior[0] / fps:.1f}s depois de "
                             f"mostrado")
    return problemas, det


def folha(video, tempos, saida, W):
    """Conferência visual: quadros do MP4 final (com legenda) lado a lado, com o tempo."""
    filtros, entradas = [], []
    for k, t in enumerate(tempos):
        entradas += ["-ss", f"{t:.3f}", "-i", str(video)]
        filtros.append(f"[{k}:v]trim=end_frame=1,scale=240:-2,drawtext=text='{t:.2f}s':x=6:y=6:fontsize=18:"
                       f"fontcolor=yellow:box=1:boxcolor=black@0.6[v{k}]")
    n = len(tempos)
    cols = 6 if n > 6 else n
    linhas = (n + cols - 1) // cols
    h = round(240 * 16 / 9)   # xstack usa posições absolutas
    filtros.append("".join(f"[v{k}]" for k in range(n)) + f"xstack=inputs={n}:layout=" +
                   "|".join(f"{(k % cols) * 240}_{(k // cols) * h}" for k in range(n)) + ":fill=black[o]")
    run(["ffmpeg", "-v", "error", "-y", *entradas, "-filter_complex", ";".join(filtros), "-map", "[o]",
         "-frames:v", "1", str(saida)], check=True)
    return {"linhas": linhas, "colunas": cols}


def direitos(recursos_json, pasta):
    rec = json.loads(Path(recursos_json).read_text())
    listados = {r["arquivo"] for r in rec.get("recursos", []) if r.get("arquivo")}
    achados = []
    for f in Path(pasta).rglob("*"):
        if f.is_file() and f.suffix.lower() in MIDIA and "saida" not in f.relative_to(pasta).parts:
            achados.append(str(f.relative_to(pasta)))
    nao_listados = sorted(set(achados) - listados)
    sem_licenca = [r for r in rec.get("recursos", []) if not r.get("licenca")]
    # cena.py não deve carregar imagens/sons externos
    externos = []
    for py in Path(pasta).glob("*.py"):
        txt = py.read_text()
        for padrao in ("images.load", "sounds.load", "import_scene", "import_mesh", "fonts.load"):
            if padrao in txt:
                externos.append(f"{py.name}: {padrao}")
    return {"ok": not nao_listados and not sem_licenca and not externos, "midia_nao_listada": nao_listados,
            "sem_licenca": [r.get("nome") for r in sem_licenca], "carregamentos_externos": externos,
            "recursos": rec.get("recursos", [])}


def conferir_legendas(ass, tel, largura=720, altura=1280, fps=24, faixa_segura=(0.58, 0.88), margem_x=0.04):
    """Legendas na faixa segura e sem cobrir zonas protegidas (rosto, produto) da telemetria.
    Devolve (problemas únicos, caixas medidas). Usada na verificação final e no --teste."""
    problemas, caixas = [], []
    blocos_vistos = {}
    for (t0, t1, txt) in eventos_ass(ass):
        chave = txt
        if chave in blocos_vistos:
            continue
        meio = (t0 + t1) / 2
        cx = caixa_legenda(ass, meio, largura, altura)
        blocos_vistos[chave] = cx
        caixas.append({"t": round(meio, 2), "texto": txt.replace("\\N", " / "), "caixa": cx})
        if not cx:
            problemas.append(f"{meio:.2f}s: legenda não apareceu")
            continue
        if cx[1] < altura * faixa_segura[0] or cx[3] > altura * faixa_segura[1]:
            problemas.append(f"{meio:.2f}s: fora da faixa vertical segura {cx}")
        if cx[0] < largura * margem_x or cx[2] > largura * (1 - margem_x):
            problemas.append(f"{meio:.2f}s: encosta na lateral {cx}")
        if tel:
            for q in range(int(t0 * fps) + 1, int(t1 * fps) + 2):
                z = tel["quadros"].get(str(q))
                if not z:
                    continue
                for nome, caixa in z.items():
                    inter = intersecao(cx, caixa)
                    if caixa and inter > 0.08 * (caixa[2] - caixa[0]) * (caixa[3] - caixa[1]):
                        problemas.append(f"{q / fps:.2f}s: legenda cobre {nome} ({inter} px²)")
                        break
    # evita repetir o mesmo aviso em todos os quadros de um evento
    vistos, unicos = set(), []
    for pb in problemas:
        k = pb.split(":", 1)[1]
        if k not in vistos:
            vistos.add(k)
            unicos.append(pb)
    return unicos, caixas


def verificar(video, palavras, ass, atraso=0.35, telemetria=None, recursos=None, pasta=None, quadros=None,
              largura=720, altura=1280, fps=24, lufs_alvo=-16.0, marcas=(), folha_saida=None,
              faixa_segura=(0.58, 0.88), margem_x=0.04, beats=None):
    rel = {"arquivo": str(video), "itens": {}}
    it = rel["itens"]
    info = ffprobe(video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    num, den = (v["r_frame_rate"].split("/") if v else ("0", "1"))
    it["video"] = {"ok": bool(v) and v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p"
                   and v["width"] == largura and v["height"] == altura and abs(int(num) / int(den) - fps) < 1e-3,
                   "codec": v and v["codec_name"], "perfil": v and v.get("profile"), "pix_fmt": v and v["pix_fmt"],
                   "resolucao": v and [v["width"], v["height"]], "fps": v and int(num) / int(den)}
    nq = int(v.get("nb_frames", 0)) if v else 0
    it["quadros"] = {"ok": quadros is None or nq == quadros, "medido": nq, "esperado": quadros}
    it["audio"] = {"ok": bool(a) and a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000,
                   "codec": a and a["codec_name"], "taxa": a and a["sample_rate"], "canais": a and a["channels"]}
    dec = run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"])
    it["decodificacao"] = {"ok": dec.returncode == 0 and not dec.stderr.strip(), "erros": dec.stderr.strip()[:500]}
    cabeca = Path(video).read_bytes()[:4 * 1024 * 1024]
    moov, mdat = cabeca.find(b"moov"), cabeca.find(b"mdat")
    it["compatibilidade"] = {"ok": 0 <= moov < mdat or (moov >= 0 and mdat < 0),
                             "moov_antes_de_mdat": 0 <= moov < mdat,
                             "nota": "MP4 com índice no início (+faststart): toca enquanto baixa"}
    # narração inteira dentro do vídeo
    dados = json.loads(Path(palavras).read_text())
    ult = dados["palavras"][-1]["fim"] + atraso
    pri = dados["palavras"][0]["inicio"] + atraso
    it["duracao"] = {"ok": ult + 0.2 <= dur, "video_s": round(dur, 3), "ultima_palavra_s": round(ult, 3),
                     "primeira_palavra_s": round(pri, 3), "folga_final_s": round(dur - ult, 3)}
    ini, fim = faixas_som(video)
    inicio_som = fim[0] if ini and ini[0] <= 0.01 and fim else 0.0
    it["sincronia_inicio"] = {"ok": abs(inicio_som - pri) < 0.25, "som_comeca_s": round(inicio_som, 3),
                              "palavra_1_s": round(pri, 3),
                              "nota": "silencedetect -40 dB; diferença < 0,25 s"}
    i, tp = loudness(video)
    it["loudness"] = {"ok": abs(i - lufs_alvo) <= 1.5 and tp <= -1.0, "lufs": i, "pico_verdadeiro_dbtp": tp,
                      "alvo_lufs": lufs_alvo}
    # legendas: posição e zonas protegidas
    tel = json.loads(Path(telemetria).read_text()) if telemetria and Path(telemetria).exists() else None
    evs = eventos_ass(ass)
    unicos, caixas = conferir_legendas(ass, tel, largura, altura, fps, faixa_segura, margem_x)
    it["legendas"] = {"ok": not unicos, "eventos": len(evs), "blocos_medidos": len(caixas), "problemas": unicos[:30],
                      "faixa_segura": faixa_segura, "zonas_protegidas": bool(tel), "caixas": caixas}
    prob_corpo, q_corpo = conferir_corpo(tel, fps)
    for extra in (conferir_cotovelos, conferir_bracos, conferir_personagem):
        prob_x, q_x = extra(tel, fps)
        if prob_x is not None:
            prob_corpo = (prob_corpo or []) + prob_x
            q_corpo = sorted(set(q_corpo) | set(q_x))
    it["corpo"] = {"ok": None if prob_corpo is None else not prob_corpo, "problemas": (prob_corpo or [])[:30],
                   "quadros": q_corpo[:200]}
    if beats is not None:
        pal = json.loads(Path(palavras).read_text())["palavras"]
        prob_prod, det_prod = conferir_produto(tel, beats, pal, atraso, fps, largura, altura, faixa_segura)
        it["produto"] = {"ok": None if prob_prod is None else not prob_prod, "problemas": (prob_prod or [])[:30],
                         **det_prod}
    if recursos and pasta:
        it["direitos"] = direitos(recursos, pasta)
    else:
        it["direitos"] = {"ok": None, "nota": "recursos.json não informado"}
    if folha_saida:
        tempos = sorted(set([round(x, 2) for x in marcas] + [round(dur * k / 11, 2) for k in range(12)]))
        tempos = [min(t, dur - 0.05) for t in tempos][:18]
        rel["conferencia"] = str(folha_saida)
        folha(video, tempos, folha_saida, largura)
    rel["aprovado"] = all(x.get("ok") is not False for x in it.values())
    return rel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--palavras", required=True)
    ap.add_argument("--ass", required=True)
    ap.add_argument("--atraso", type=float, default=0.35)
    ap.add_argument("--telemetria")
    ap.add_argument("--recursos")
    ap.add_argument("--pasta")
    ap.add_argument("--quadros", type=int)
    ap.add_argument("--marcas", default="")
    ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--folha")
    a = ap.parse_args()
    rel = verificar(a.video, a.palavras, a.ass, a.atraso, a.telemetria, a.recursos, a.pasta, a.quadros,
                    lufs_alvo=a.lufs, marcas=[float(x) for x in a.marcas.split(",") if x], folha_saida=a.folha)
    Path(a.saida).write_text(json.dumps(rel, ensure_ascii=False, indent=1))
    for k, x in rel["itens"].items():
        print(f"{'OK ' if x.get('ok') else ('-- ' if x.get('ok') is None else 'FALHA')} {k}")
    print("APROVADO" if rel["aprovado"] else "REPROVADO")


if __name__ == "__main__":
    main()
