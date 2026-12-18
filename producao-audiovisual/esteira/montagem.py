"""Montagem final: quadros + trilha + legendas -> MP4 H.264/AAC.

Interface única `montar(backend, ...)` para trocar o editor sem mudar a esteira:

- "ffmpeg" (padrão, testado): legendas ASS queimadas com destaque palavra a palavra.
- "filmcraft" (testado com FilmCraft 0.21.1, CLI headless): monta vídeo + áudio + legendas numa
  timeline, exporta H.264/AAC e deixa o projeto .fcproj editável. Legendas:
    destaque="graficos" (padrão): texto nativo do FilmCraft com a palavra falada em amarelo
      (um clipe de texto por intervalo na V2, `legendas_filmcraft.py`);
    destaque="bloco": SRT por bloco, sem destaque (comportamento da 1ª versão).
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

FILMCRAFT_PADRAO = Path.home() / ".local/opt/craft/filmcraft-0.21.1/app/filmcraft-0.21.1-linux-x86_64/bin/filmcraft-cli"


def encoder_h264():
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    if "libx264" in enc:
        return ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high"]
    return ["-c:v", "libopenh264", "-b:v", "6M", "-maxrate", "8M", "-profile:v", "high"]


def montar_ffmpeg(padrao_quadros, trilha, ass, saida, duracao, fps=24, graficos=None):
    """graficos: ASS de gráficos de tela (graficos_ass.py), queimado depois da legenda (fica por cima)."""
    filtro = f"[0:v]ass={ass}" + (f",ass={graficos}" if graficos and Path(graficos).exists() else "") + "[v]"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", str(padrao_quadros),
           "-i", str(trilha), "-filter_complex", filtro, "-map", "[v]", "-map", "1:a",
           *encoder_h264(), "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ac", "2",
           "-ar", "48000", "-t", f"{duracao:.4f}", "-movflags", "+faststart", str(saida)]
    subprocess.run(cmd, check=True)
    return {"backend": "ffmpeg", "comando": " ".join(cmd)}


PREVIA_MAX_BYTES = 12_000_000  # o Pombo aceita ~14 MB por anexo; a API, 14 MB


def previa(video, destino, largura=360, max_bytes=PREVIA_MAX_BYTES):
    """Cópia reduzida do vídeo final para aprovação pelo WhatsApp (9:16, H.264/AAC, faststart).
    Se passar do limite, refaz com bitrate calculado pela duração."""
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    escala = f"scale={largura}:-2:flags=lanczos"
    def codificar(bitrate_k=None):
        if "libx264" in enc:
            v = ["-c:v", "libx264", "-preset", "medium"] + (["-b:v", f"{bitrate_k}k", "-maxrate", f"{bitrate_k}k",
                                                              "-bufsize", f"{2 * bitrate_k}k"] if bitrate_k else ["-crf", "28"])
        else:
            v = ["-c:v", "libopenh264", "-b:v", f"{bitrate_k or 900}k"]
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vf", escala, *v,
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-ac", "2", "-movflags", "+faststart",
                        str(destino)], check=True)
        return Path(destino).stat().st_size
    tamanho, tentativa = codificar(), {"modo": "crf" if "libx264" in enc else "bitrate"}
    if tamanho > max_bytes:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(video)], capture_output=True, text=True, check=True).stdout.strip())
        alvo = max(150, int(max_bytes * 8 * 0.9 / dur / 1000) - 96)
        tamanho, tentativa = codificar(alvo), {"modo": "bitrate", "kbps": alvo}
    if tamanho > max_bytes:
        raise RuntimeError(f"prévia com {tamanho} bytes passa do limite de {max_bytes}")
    return {"bytes": tamanho, "largura": largura, **tentativa}


def filmcraft_disponivel(cli=None):
    cli = Path(cli or os.environ.get("FILMCRAFT_CLI", FILMCRAFT_PADRAO))
    return cli if cli.exists() else None


def montar_filmcraft(padrao_quadros, trilha, srt, saida, duracao, fps=24, largura=720, altura=1280, cli=None,
                     projeto=None, queimar_legendas=True, destaque="bloco", eventos=None, base_frac=0.80):
    """Monta no FilmCraft (headless). Usa um vídeo intermediário MJPEG porque, no teste,
    a sequência de imagens entrou a 30 fps mesmo com a preferência de timebase em 24."""
    cli = filmcraft_disponivel(cli)
    if not cli:
        raise FileNotFoundError("filmcraft-cli não encontrado (ver ferramentas/filmcraft/instalar.sh)")
    saida = Path(saida).resolve()
    projeto = Path(projeto or saida.with_suffix(".fcproj")).resolve()
    inter = saida.with_name(saida.stem + "_intermediario.mov")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(padrao_quadros), "-c:v", "mjpeg",
                    "-q:v", "2", "-pix_fmt", "yuvj420p", str(inter)], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        dados = Path(tmp) / "dados"          # preferências isoladas: não mexe na configuração do usuário
        roteiro = Path(tmp) / "montagem.jsonl"
        linhas = [
            {"id": "file.newSequence", "params": {"name": saida.stem, "width": largura, "height": altura, "fps": fps,
                                                  "sampleRate": 48000}},
            {"id": "file.import", "params": {"paths": [str(inter), str(Path(trilha).resolve())]}},
        ]
        roteiro.write_text("\n".join(json.dumps(x) for x in linhas) + "\n")
        if projeto.exists():
            projeto.unlink()
        r = subprocess.run([str(cli), "--data-dir", str(dados), "--save-as", str(projeto), "--compact", "run",
                            str(roteiro)], capture_output=True, text=True, check=True)
        itens = []
        for ln in r.stdout.splitlines():
            res = json.loads(ln)
            if res.get("id") == "file.import":
                itens = res["result"]["items"]
        if len(itens) != 2:
            raise RuntimeError(f"FilmCraft: import inesperado: {r.stdout}")
        seq2 = [{"id": "timeline.place", "params": {"item": itens[0], "track": "V1", "seconds": 0, "insert": False}},
                {"id": "timeline.place", "params": {"item": itens[1], "track": "A1", "seconds": 0, "insert": False}}]
        usar_graficos = destaque == "graficos" and eventos
        if srt and not usar_graficos:
            seq2.append({"id": "captions.import", "params": {"path": str(Path(srt).resolve()), "language": "pt-BR"}})
            seq2.append({"id": "captions.setStyle", "params": {"track": "C1", "font": "Noto Sans", "fontStyle": "Black",
                                                               "size": 60, "color": "#ffffff", "outline": 5,
                                                               "outlineColor": "#141414", "background": False,
                                                               "anchor": "bottom", "margin": 0.2, "align": "center"}})
        roteiro.write_text("\n".join(json.dumps(x) for x in seq2) + "\n")
        subprocess.run([str(cli), "--data-dir", str(dados), "--project", str(projeto), "--save", "--compact", "run",
                        str(roteiro)], capture_output=True, text=True, check=True)
        legendas_info = {"modo": "bloco" if srt else "nenhuma"}
        if usar_graficos:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import legendas_filmcraft
            legendas_info = legendas_filmcraft.aplicar(cli, dados, projeto, eventos, largura, altura, base_frac,
                                                          fps=fps)
        exp = {"path": str(saida), "format": "h264", "audioCodec": "aac",
               "burnCaptions": bool(srt and queimar_legendas and not usar_graficos),
               "bitrateMode": "crf", "crf": 18, "range": "custom", "startSeconds": 0, "endSeconds": duracao,
               "wait": True}
        r = subprocess.run([str(cli), "--data-dir", str(dados), "--project", str(projeto), "--compact", "exec",
                            "file.exportMedia", json.dumps(exp)], capture_output=True, text=True, check=True)
    return {"backend": "filmcraft", "cli": str(cli), "projeto": str(projeto), "intermediario": str(inter),
            "legendas": legendas_info, "exportacao": json.loads(r.stdout)}


def montar(backend, **kw):
    if backend == "ffmpeg":
        return montar_ffmpeg(kw["padrao_quadros"], kw["trilha"], kw["ass"], kw["saida"], kw["duracao"], kw.get("fps", 24),
                             kw.get("graficos"))
    if backend == "filmcraft":
        return montar_filmcraft(kw["padrao_quadros"], kw["trilha"], kw.get("srt"), kw["saida"], kw["duracao"],
                                kw.get("fps", 24), kw.get("largura", 720), kw.get("altura", 1280), kw.get("cli"),
                                kw.get("projeto"), destaque=kw.get("destaque", "bloco"), eventos=kw.get("eventos"),
                                base_frac=kw.get("base_frac", 0.80))
    raise ValueError(f"backend de montagem desconhecido: {backend}")


def gravar_placa(padrao_quadros, destino, fps=24):
    """Vídeo 3D sem áudio nem legenda, em MJPEG (quase sem perda, rápido de cortar). É a base do editor."""
    destino = Path(destino)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps), "-i",
                    str(padrao_quadros), "-an", "-c:v", "mjpeg", "-q:v", "2", "-pix_fmt", "yuvj420p", str(destino)],
                   check=True)
    return {"arquivo": destino.name, "bytes": destino.stat().st_size}


def limpar_quadros(pasta):
    if Path(pasta).exists():
        shutil.rmtree(pasta)
