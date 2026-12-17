"""Motor de edição (marco 093): placa 3D + trilha + legendas + EDL -> MP4 final, só com ffmpeg, sem IA e sem Blender.

Função quase pura: o mesmo conjunto de entradas e a mesma EDL dão o mesmo vídeo. Roda em segundos, com `nice` e poucos
threads, para nunca competir com o render. Nada que o usuário escreve entra no filtro do ffmpeg: números vêm validados
(`edl.validar`), o texto de `texto` vai para um arquivo (`textfile`) e a música vem de um catálogo com licença.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio as m_audio  # noqa: E402
import edl as m_edl  # noqa: E402
import montagem as m_montagem  # noqa: E402

FONTES = ("/usr/share/fonts/google-noto/NotoSans-Black.ttf", "/usr/share/fonts/noto/NotoSans-Black.ttf",
          "/usr/share/fonts/truetype/noto/NotoSans-Black.ttf", "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
THREADS = "2"
SR = m_audio.SR


class ErroEdicao(RuntimeError):
    pass


def fonte():
    for f in FONTES:
        if Path(f).is_file():
            return f
    raise ErroEdicao("nenhuma fonte encontrada para o texto")


def catalogo_musica(pasta):
    """Faixas utilizáveis: constam em catalogo.json, têm licença registrada e o arquivo existe."""
    pasta = Path(pasta)
    cat = pasta / "catalogo.json"
    if not cat.is_file():
        return {}
    out = {}
    for f in json.loads(cat.read_text(encoding="utf-8")).get("faixas", []):
        arq = pasta / str(f.get("arquivo", ""))
        if re.match(r"^[a-z0-9][a-z0-9_-]{0,59}$", str(f.get("id", ""))) and f.get("licenca") and arq.is_file() \
                and arq.resolve().is_relative_to(pasta.resolve()):
            out[f["id"]] = {**f, "caminho": str(arq)}
    return out


def _ass_tempo(t):
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _ass_segundos(txt):
    h, m, s = txt.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def ass_com_textos(texto, trocas):
    """Troca o texto de blocos de legenda. `trocas`: [(ini, fim, texto)] no tempo original. As falas do bloco viram uma só
    (o destaque palavra a palavra se perde no trecho editado; estilo e posição são os da primeira fala do bloco)."""
    linhas = texto.splitlines()
    for ini, fim, novo in sorted(trocas):
        modelo, restantes = None, []
        for ln in linhas:
            if ln.startswith("Dialogue:"):
                campos = ln.split(",", 9)
                if ini - 0.02 <= _ass_segundos(campos[1]) < fim - 0.001:
                    modelo = modelo or campos
                    continue
            restantes.append(ln)
        if modelo:
            modelo[1], modelo[2] = _ass_tempo(ini), _ass_tempo(fim)
            modelo[9] = novo.replace("\n", "\\N")
            restantes.append(",".join(modelo))
        linhas = restantes
    return "\n".join(linhas) + "\n"


def ass_remapeado(texto, seg):
    """Reescreve os tempos das falas para a linha do tempo editada; falas inteiras dentro de cortes somem."""
    saida = []
    for ln in texto.splitlines():
        if not ln.startswith("Dialogue:"):
            saida.append(ln)
            continue
        campos = ln.split(",", 9)
        iv = m_edl.mapear_intervalo(_ass_segundos(campos[1]), _ass_segundos(campos[2]), seg)
        if iv:
            campos[1], campos[2] = _ass_tempo(iv[0]), _ass_tempo(iv[1])
            saida.append(",".join(campos))
    return "\n".join(saida) + "\n"


def _clip(a, b, d=0.25):
    """Rampa suave 0..1 entre a e b (editados): sobe e desce em até `d` s."""
    d = min(d, (b - a) / 2)
    return f"clip(min((t-{a:.4f})/{d:.4f},({b:.4f}-t)/{d:.4f}),0,1)"


def filtro_video(edl, seg, largura, altura, fps, tem_legenda, fonte_arq, textos):
    """Cadeia de vídeo: cortes/velocidade -> câmera (zoom e tremida) -> flash -> texto -> legendas."""
    partes, rotulos = [], []
    for i, (a, b, f) in enumerate(seg):
        partes.append(f"[0:v]trim=start={a:.4f}:end={b:.4f},setpts=(PTS-STARTPTS)/{f:.4f}[v{i}]")
        rotulos.append(f"[v{i}]")
    partes.append(f"{''.join(rotulos)}concat=n={len(seg)}:v=1:a=0,fps={fps}[base]")
    cadeia = []
    zoom, sx, sy = ["1"], [], []
    for it in edl["itens"]:
        if it["tipo"] == "zoom" and (iv := m_edl.mapear_intervalo(it["de"], it["ate"], seg)):
            zoom.append(f"{it['intensidade'] - 1:.4f}*{_clip(*iv)}")
        elif it["tipo"] == "tremida" and (iv := m_edl.mapear_intervalo(it["de"], it["ate"], seg)):
            w, amp = f"between(t,{iv[0]:.4f},{iv[1]:.4f})", 3 + it["forca"] * 2.2
            zoom.append(f"{0.012 * it['forca'] + 0.02:.4f}*{w}")
            sx.append(f"{amp:.2f}*sin(t*61)*{w}")
            sy.append(f"{amp:.2f}*cos(t*47)*{w}")
    if len(zoom) > 1:
        z = "(" + "+".join(zoom) + ")"
        cadeia.append(f"scale=w='trunc(iw*{z}/2)*2':h='trunc(ih*{z}/2)*2':eval=frame")
        cadeia.append(f"crop=w={largura}:h={altura}:x='(iw-{largura})/2+({'+'.join(sx) or '0'})':"
                      f"y='(ih-{altura})/2+({'+'.join(sy) or '0'})'")
    for it in edl["itens"]:
        if it["tipo"] == "flash" and (t := m_edl.mapear(it["em"], seg)) is not None:
            cadeia.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.85:t=fill:enable='between(t,{t:.4f},{t + it['dur']:.4f})'")
    for k, it in enumerate(i for i in edl["itens"] if i["tipo"] == "texto"):
        iv = m_edl.mapear_intervalo(it["de"], it["ate"], seg)
        if not iv:
            continue
        textos[f"txt_{k}.txt"] = it["texto"]
        cadeia.append(f"drawtext=fontfile={fonte_arq}:textfile=txt_{k}.txt:expansion=none:fontsize={int(it['tamanho'])}:fontcolor=white:"
                      f"borderw=7:bordercolor=0x141414:x=(w-text_w)/2:y=h*{m_edl.POSICOES[it['pos']]}-text_h/2:"
                      f"enable='between(t,{iv[0]:.4f},{iv[1]:.4f})'")
    if tem_legenda:
        cadeia.append("ass=legendas_edit.ass")
    cadeia.append("format=yuv420p")
    partes.append("[base]" + ",".join(cadeia) + "[v]")
    return ";".join(partes)


def filtro_audio(edl, seg, n_sfx, indice_musica, musica, dur_saida, entrada_voz=1):
    """Voz editada + efeitos + música com ducking. `n_sfx`: lista (indice_entrada, tempo_editado, ganho_db)."""
    partes, rot = [], []
    for i, (a, b, f) in enumerate(seg):
        atempo = f",atempo={f:.4f}" if abs(f - 1) > 1e-6 else ""
        partes.append(f"[{entrada_voz}:a]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS{atempo}[a{i}]")
        rot.append(f"[a{i}]")
    partes.append(f"{''.join(rot)}concat=n={len(seg)}:v=0:a=1,aformat=channel_layouts=stereo[voz]")
    mix = ["[voz]"]
    for k, (idx, t, g) in enumerate(n_sfx):
        ms = int(round(t * 1000))
        partes.append(f"[{idx}:a]aformat=channel_layouts=stereo,volume={g:.2f}dB,adelay={ms}|{ms}[x{k}]")
        mix.append(f"[x{k}]")
    if musica is not None:
        ini, fim, ganho, ducking = musica
        dur = fim - ini
        fade_i, fade_o = min(0.5, dur / 4), min(1.0, dur / 4)
        ms = int(round(ini * 1000))
        partes.append(f"[{indice_musica}:a]aresample={SR},aformat=channel_layouts=stereo,volume={ganho:.2f}dB,"
                      f"atrim=0:{dur:.4f},asetpts=PTS-STARTPTS,afade=t=in:d={fade_i:.3f},"
                      f"afade=t=out:st={max(0.0, dur - fade_o):.3f}:d={fade_o:.3f},adelay={ms}|{ms}[m]")
        if ducking:
            partes.append("[voz]asplit=2[vz][sc]")
            partes.append("[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[md]")
            mix[0] = "[vz]"
            mix.append("[md]")
        else:
            mix.append("[m]")
    partes.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{dur_saida:.4f},"
                  f"aresample={SR}[a]")
    return ";".join(partes)


def editar(placa, trilha, ass, edl, saida, duracao, fps=24, largura=720, altura=1280, musicas_dir=None, lufs=-16.0, trocas_legenda=()):  # trocas_legenda: [(ini, fim, texto)] no tempo original
    """Gera `saida` (mp4). `edl` já validada. Devolve um registro do que foi feito."""
    placa, trilha, saida = Path(placa), Path(trilha), Path(saida)
    if not placa.is_file() or not trilha.is_file():
        raise ErroEdicao("placa ou trilha ausentes")
    seg = m_edl.segmentos(edl, duracao)
    if not seg:
        raise ErroEdicao("a EDL não deixa nenhum trecho do vídeo")
    dur_saida = m_edl.duracao_editada(seg)
    ligada = next((i["ligada"] for i in edl["itens"] if i["tipo"] == "legenda_estilo"), True)
    tem_legenda = bool(ligada and ass and Path(ass).is_file())
    faixas = catalogo_musica(musicas_dir) if musicas_dir else {}
    musica = None
    item_musica = next((i for i in edl["itens"] if i["tipo"] == "musica"), None)
    if item_musica:
        faixa = faixas.get(item_musica["faixa"])
        if not faixa:
            raise ErroEdicao(f"música '{item_musica['faixa']}' não está no catálogo com licença")
        iv = m_edl.mapear_intervalo(item_musica["inicio"], item_musica["fim"] or duracao, seg)
        if iv:
            musica = (iv[0], iv[1], item_musica["ganho_db"], item_musica["ducking"], faixa["caminho"])
    registro = {"duracao_s": round(dur_saida, 3), "segmentos": len(seg), "itens": len(edl["itens"]),
                "musica": item_musica["faixa"] if musica else None}
    with tempfile.TemporaryDirectory(prefix="editar-") as tmp:
        tmp = Path(tmp)
        textos, sfx_in, entradas = {}, [], ["-i", str(placa.resolve()), "-i", str(trilha.resolve())]
        # entradas: 0 = placa (vídeo), 1 = trilha (voz), 2.. = efeitos e, por último, a música
        for k, it in enumerate(i for i in edl["itens"] if i["tipo"] == "sfx"):
            t = m_edl.mapear(it["em"], seg)
            if t is None:
                continue
            arq = tmp / f"sfx_{k}.wav"
            m_audio.gravar_wav(arq, m_audio.sfx(it["efeito"], semente=k))
            entradas += ["-i", str(arq)]
            sfx_in.append((2 + len(sfx_in), t, it["ganho_db"]))
        idx_musica = 2 + len(sfx_in)
        if musica:
            entradas += ["-stream_loop", "-1", "-i", musica[4]]
        fv = filtro_video(edl, seg, largura, altura, fps, tem_legenda, fonte(), textos)
        fa = filtro_audio(edl, seg, sfx_in, idx_musica, musica[:4] if musica else None, dur_saida)
        for nome, txt in textos.items():
            (tmp / nome).write_text(txt, encoding="utf-8")
        if tem_legenda:
            ass_txt = Path(ass).read_text(encoding="utf-8")
            if trocas_legenda:
                ass_txt = ass_com_textos(ass_txt, trocas_legenda)
            (tmp / "legendas_edit.ass").write_text(ass_remapeado(ass_txt, seg), encoding="utf-8")
        mix = tmp / "mix.wav"
        # 1) áudio: mistura e loudness (duas passadas, como a trilha original)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", THREADS, *entradas, "-filter_complex", fa, "-map", "[a]",
                        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(mix)], check=True, preexec_fn=_baixa_prioridade)
        final_wav = tmp / "final.wav"
        registro["loudness"] = m_audio.loudnorm(mix, final_wav, lufs)
        # 2) vídeo + áudio final
        saida.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-v", "error", "-y", "-threads", THREADS, "-i", str(placa.resolve()), "-i", str(final_wav),
               "-filter_complex", fv, "-map", "[v]", "-map", "1:a", *m_montagem.encoder_h264(), "-pix_fmt", "yuv420p",
               "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000", "-t", f"{dur_saida:.4f}",
               "-movflags", "+faststart", str(saida.resolve())]
        subprocess.run(cmd, check=True, cwd=tmp, preexec_fn=_baixa_prioridade)
    return registro


def _baixa_prioridade():
    try:
        os.nice(10)
    except OSError:
        pass
