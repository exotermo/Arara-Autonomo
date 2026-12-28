"""Profundidade e movimento do ator 2.5D: com a arte conferida, monta o ator25d.json (o que o motor de cena vai ler), renderiza a
prévia no Blender (EEVEE) e junta os quadros em MP4 e numa folha de contato para o dono aprovar."""
import json
import os
import shutil
import subprocess
from pathlib import Path

from . import figura
from .contrato import ESCONDIDOS_NO_INICIO, PAPEIS, ROSTO, TELA

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
SCRIPT = AQUI / "profundidade_blender.py"
QUADROS = 96   # 4 s a 24 quadros por segundo; o laço volta ao começo


def especificacao(nome, prontas, caixas):
    """ator25d.json: camadas na ordem de fundo para frente, com profundidade, pivô, quem segue quem e o movimento de cada papel."""
    camadas = []
    for c in prontas:
        papel = c["papel"]
        box = caixas[papel]
        pivo = c["pivo"] if c.get("pivo") else [round((box[0] + box[2]) / 2), round((box[1] + box[3]) / 2)]
        camadas.append({
            "papel": papel, "arquivo": f"camada-{papel}.png", "z": PAPEIS[papel][0], "pivo": pivo,
            "pai": "cabeca" if papel in ROSTO else None, "escondido_no_inicio": papel in ESCONDIDOS_NO_INICIO,
            "movimento": {"corpo": "respira (estica e encolhe 1,4%)", "cabeca": "inclina 2,6° e sobe e desce no pescoço",
                          "braco_tras": "balança 5° no ombro", "braco_frente": "balança 5° no ombro, em fase com o outro",
                          "olhos": "alterna com olhos_fechados (pisca)", "olhos_fechados": "alterna com olhos (pisca)",
                          "boca": "alterna com boca_aberta (fala)", "boca_aberta": "alterna com boca (fala)"}.get(papel, "parado"),
        })
    return {"versao": 1, "tipo": "ator25d", "personagem": nome, "tela": TELA, "unidade_mundo": 2.0,
            "camera": {"lente_mm": 70, "distancia": 4.0, "arco_graus": 8},
            "animacao": {"quadros": QUADROS, "fps": 24, "piscar_em": 0.40, "falar_de_a": [0.57, 0.93]},
            "camadas": camadas}


def _ocio():
    if os.environ.get("BLENDER_OCIO"):
        return os.environ["BLENDER_OCIO"]
    sh = RAIZ / "producao-audiovisual" / "blender" / "ocio.sh"
    r = subprocess.run([str(sh)], capture_output=True, text=True, timeout=60)
    return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""


def _ffmpeg_h264():
    exe = shutil.which("ffmpeg") or "ffmpeg"
    cod = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return exe, ("libx264" if " libx264 " in cod else "libopenh264")


def montar(trabalho, nome, prontas, caixas, res=540, tempo=900, log=print):
    """Devolve {"spec", "previa", "contato", "camadas"} (caminhos). `prontas` vem de rasterizar(); `caixas` de conferir()."""
    trabalho = Path(trabalho)
    saida = trabalho / "saida"
    saida.mkdir(exist_ok=True)
    for c in prontas:
        shutil.copyfile(c["png"], saida / f"camada-{c['papel']}.png")
    spec = especificacao(nome, prontas, caixas)
    figura.medir(saida, spec)   # caixa de cada camada e a figura inteira: o motor de cena usa para a altura e o rosto
    (saida / "ator25d.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    quadros = trabalho / "quadros"
    shutil.rmtree(quadros, ignore_errors=True)
    env = {**os.environ, "BLENDER_OCIO": _ocio()}
    log("  Blender: montando as camadas e renderizando a prévia")
    try:
        r = subprocess.run([shutil.which("blender") or "blender", "-b", "--factory-startup", "--python", str(SCRIPT), "--",
                            "--pasta", str(saida), "--out", str(quadros), "--res", str(res), "--frames", str(QUADROS)],
                           capture_output=True, text=True, timeout=tempo, env=env)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"O Blender passou de {tempo // 60} min na prévia") from None
    if "PROFUNDIDADE_OK" not in r.stdout:
        raise RuntimeError("O Blender não terminou a prévia: " + (r.stderr or r.stdout)[-600:].strip())
    ff, cod = _ffmpeg_h264()
    previa = saida / "previa.mp4"
    subprocess.run([ff, "-v", "error", "-y", "-framerate", "24", "-i", str(quadros / "quadro-%03d.png"), "-c:v", cod, "-pix_fmt", "yuv420p",
                    "-b:v", "1800k", "-movflags", "+faststart", str(previa)], check=True, timeout=300)
    pisca, fala = int(QUADROS * 0.40) + 1, int(QUADROS * 0.57) + 1
    escolhidos = [1, pisca, fala, QUADROS // 2 + 1]
    contato = saida / "contato.png"
    magick = shutil.which("magick")
    base = [magick, "montage"] if magick else [shutil.which("montage") or "montage"]
    subprocess.run(base + [str(quadros / f"quadro-{f:03d}.png") for f in escolhidos] + ["-tile", "2x2", "-geometry", "400x400+4+4", "-background", "#d9dee7", "-colors", "192", "-dither", "None", str(contato)],
                   check=True, timeout=120)
    shutil.rmtree(quadros, ignore_errors=True)   # o disco está apertado: só ficam a prévia e a folha
    return {"spec": saida / "ator25d.json", "previa": previa, "contato": contato, "camadas": [saida / f"camada-{c['papel']}.png" for c in prontas]}
