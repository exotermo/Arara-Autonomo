"""Executa um pacote de episódio de ponta a ponta e grava resultado.json.

Etapas: narracao -> trilha -> legendas -> teste (quadros) -> render -> montagem -> verificacao.

  python3 producao-audiovisual/esteira/executar.py experimentos/episodio-01-cabo-curto/pacote.json
  python3 .../executar.py pacote.json --teste            # só quadros de teste + folha de conferência
  python3 .../executar.py pacote.json --etapas verificacao  # refaz só uma etapa (reaproveita o resto)

Saída (contrato proposto v0.1): <saida>/resultado.json com status, etapas, artefatos (caminho + SHA-256),
metadados e erros. Não publica, não envia mensagens e não chama serviços pagos.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import audio as m_audio  # noqa: E402
import graficos_ass as m_graficos  # noqa: E402
import caminhos  # noqa: E402
import legendas as m_legendas  # noqa: E402
import montagem as m_montagem  # noqa: E402
import movimento as m_movimento  # noqa: E402
import pacote as m_pacote  # noqa: E402
import progresso as m_progresso  # noqa: E402
import verificar as m_verificar  # noqa: E402

RAIZ = AQUI.parents[1]
PY_KOKORO = caminhos.py_kokoro()
OCIO_SH = RAIZ / "producao-audiovisual/blender/ocio.sh"
ETAPAS = ["narracao", "trilha", "legendas", "teste", "render", "montagem", "verificacao"]


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


class Execucao:
    def __init__(self, pk, saida):
        self.pk, self.saida = pk, saida
        self.res = {"versao_contrato": m_pacote.VERSAO_CONTRATO, "pacote_id": pk["id"], "pacote_versao": pk["versao"],
                    "status": "em_andamento", "inicio": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "etapas": [], "artefatos": {}, "metadados": {}, "erros": []}

    def etapa(self, nome, fn):
        t = time.time()
        reg = {"nome": nome, "status": "ok"}
        try:
            reg["detalhes"] = fn() or {}
        except Exception as e:  # registra e interrompe
            reg["status"] = "falhou"
            codigo = getattr(e, "codigo", type(e).__name__)
            msg = str(e)
            if isinstance(e, subprocess.CalledProcessError):
                msg += "\n" + ((e.stderr or "") if isinstance(e.stderr, str) else "")[-1500:]
            self.res["erros"].append({"etapa": nome, "codigo": codigo, "mensagem": msg[-2000:],
                                      "rastro": traceback.format_exc()[-1500:]})
            raise
        finally:
            reg["duracao_s"] = round(time.time() - t, 2)
            self.res["etapas"].append(reg)
            self.gravar()
        return reg["detalhes"]

    def artefato(self, nome, caminho, tipo):
        if Path(caminho).exists():
            self.res["artefatos"][nome] = {"caminho": str(Path(caminho).resolve()), "tipo": tipo,
                                           "bytes": Path(caminho).stat().st_size, "sha256": sha256(caminho)}

    def gravar(self):
        Path(self.saida, "resultado.json").write_text(json.dumps(self.res, ensure_ascii=False, indent=1))


def blender(cena, args_extra, env, ao_progredir=None, periodo=3.0):
    """Roda a cena no Blender. ao_progredir() é chamada a cada `periodo` s enquanto ele roda (progresso do render)."""
    import tempfile
    cmd = ["blender", "-b", "--factory-startup", "--python", str(cena), "--", *args_extra]
    with tempfile.TemporaryFile("w+") as fo, tempfile.TemporaryFile("w+") as fe:
        proc = subprocess.Popen(cmd, stdout=fo, stderr=fe, text=True, env=env, cwd=str(Path(cena).parent))
        while True:
            try:
                proc.wait(timeout=periodo)
                break
            except subprocess.TimeoutExpired:
                if ao_progredir:
                    ao_progredir()
        fo.seek(0)
        fe.seek(0)
        r = subprocess.CompletedProcess(cmd, proc.returncode, fo.read(), fe.read())
    erros = [ln for ln in (r.stdout + r.stderr).splitlines() if "Traceback" in ln or "Error" in ln and "OpenColorIO" not in ln]
    if r.returncode != 0 or any("Traceback" in e for e in erros):
        raise RuntimeError("Blender falhou:\n" + "\n".join((r.stdout + r.stderr).splitlines()[-40:]))
    total = [ln.split("=")[1] for ln in r.stdout.splitlines() if ln.startswith("TOTAL_QUADROS=")]
    return int(total[-1]) if total else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pacote")
    ap.add_argument("--teste", action="store_true", help="só quadros de teste")
    ap.add_argument("--etapas", default="", help="lista separada por vírgulas (padrão: todas)")
    a = ap.parse_args()

    pk = m_pacote.carregar(a.pacote)
    saida = m_pacote.caminho(pk, pk["saida"]["diretorio"])
    saida.mkdir(parents=True, exist_ok=True)
    ex = Execucao(pk, saida)
    escolhidas = [e for e in a.etapas.split(",") if e] or (ETAPAS[:4] if a.teste else
                                                           [e for e in ETAPAS if e != "teste"])
    v, leg, aud, n = pk["visual"], pk["legendas"], pk["audio"], pk["narracao"]
    # O pacote que chega da API não traz o estilo de legenda do preset (o do gateway traz): o preset.json ao lado da cena manda,
    # como no gateway, para a posição da legenda casar com o enquadramento da cena (2D papel e 2.5D: legenda no topo).
    arq_preset = Path(m_pacote.caminho(pk, v["cena"])).parent / "preset.json"
    if not leg.get("estilo") and arq_preset.exists():
        sys.path.insert(0, str(AQUI.parent / "presets"))
        import presets as m_presets_leg
        spec_leg = json.loads(arq_preset.read_text(encoding="utf-8"))
        if spec_leg.get("motor") not in (None, "3d_cartoon"):
            leg["estilo"] = m_presets_leg.completo(spec_leg)["legendas"]
            leg["base_frac"] = {"topo": 0.30, "meio": 0.62, "baixo": 0.80}[leg["estilo"]["posicao"]]
    faixa = m_verificar.faixa_legenda(leg["base_frac"])     # (0.58, 0.88) na legenda de baixo de sempre
    wav, palavras_json = saida / "narracao.wav", saida / "palavras.json"
    trilha, ass, srt = saida / "trilha.wav", saida / "legendas.ass", saida / "legendas.srt"
    graficos_ass = saida / "graficos.ass"
    eventos_json = saida / "legendas_eventos.json"
    mp4 = saida / f"{pk['id']}.mp4"
    previa_mp4 = saida / f"{pk['id']}_previa.mp4"
    blend = saida / f"{pk['id']}.blend"
    quadros = saida / "frames"
    tel = saida / "telemetria.json"
    cena = m_pacote.caminho(pk, v["cena"])
    env = dict(os.environ)
    env["BLENDER_OCIO"] = subprocess.run([str(OCIO_SH)], capture_output=True, text=True, check=True).stdout.strip()

    def duracao():
        d = json.loads(palavras_json.read_text())["duracao"]
        total = round((v["atraso"] + d + v["cauda"]) * v["fps"])
        return total, total / v["fps"]

    def e_narracao():
        texto = " ".join(pk["roteiro"]["texto_narracao"].split())
        fl = m_pacote.falas(pk)
        if fl is not None:   # contrato 0.3: cada fala com a voz de quem fala
            arq = saida / "falas.json"
            arq.write_text(json.dumps(fl, ensure_ascii=False, indent=1), encoding="utf-8")
            fonte = ["--falas-arquivo", str(arq)]
        else:
            fonte = ["--texto", texto]
        cmd = [str(PY_KOKORO), "-I", str(AQUI / "narracao.py"), *fonte, "--voz", n["voz"],
               "--velocidade", str(n["velocidade"]), "--lang", n["idioma"], "--pronuncia",
               json.dumps(n["pronuncia"], ensure_ascii=False), "--pausas", json.dumps(n.get("pausas", [])), "--wav", str(wav), "--palavras", str(palavras_json)]
        if n["motor"] == "arquivo":
            cmd += ["--conferir", str(m_pacote.caminho(pk, n["arquivo"]))]
        r = subprocess.run(cmd, capture_output=True, text=True, check=True)
        d = json.loads(palavras_json.read_text())
        return {"duracao_fala_s": d["duracao"], "palavras": len(d["palavras"]), "fonemas": d["fonemas"],
                "log": r.stdout.splitlines()[-3:]}

    def e_trilha():
        _, dur = duracao()
        reg = m_audio.construir(palavras_json, trilha, dur, v["atraso"], pk["censura"]["palavras"], aud["efeitos"],
                                aud["estouro"], aud["lufs"], aud.get("ganho_voz_db", 0.0), pk["censura"].get("bipe"),
                                musica())
        return reg

    def musica():
        """audio.musica é opcional; o arquivo precisa constar em recursos.json (licença conferida)."""
        mu = aud.get("musica")
        if not mu:
            return None
        arq = m_pacote.caminho(pk, mu["arquivo"])
        if not arq.is_file():
            raise m_pacote.ErroPacote("MUSICA_INEXISTENTE", mu["arquivo"])
        rec = Path(pk["_base"]) / "recursos.json"
        if not rec.exists() or arq.name not in rec.read_text(encoding="utf-8"):
            raise m_pacote.ErroPacote("MUSICA_SEM_LICENCA", f"{arq.name} não consta em recursos.json")
        return {**mu, "arquivo": str(arq)}

    def preset_da_cena():
        """Preset completo (com os padrões do motor) do preset.json ao lado da cena; None sem o arquivo."""
        arq = Path(cena).parent / "preset.json"
        if not arq.exists():
            return None
        sys.path.insert(0, str(AQUI.parent / "presets"))
        import presets as m_presets
        return m_presets.completo(json.loads(arq.read_text(encoding="utf-8")))

    def e_legendas():
        _, dur = duracao()
        d = json.loads(palavras_json.read_text())
        estilo = leg.get("estilo")             # estilo do preset v2 (ex.: 2D papel: topo, 3 palavras, caixa)
        blocos = leg.get("blocos") or (m_legendas.blocos_por_palavras(d["palavras"], estilo["palavras_por_bloco"])
                                       if estilo else None)
        texto_ass, info = m_legendas.gerar(d["palavras"], v["atraso"], dur, v["resolucao"][0],
                                           pk["censura"]["palavras"], blocos, leg["max_car"], leg["fonte"],
                                           leg["base_frac"], rotulos=m_pacote.rotulos(pk), estilo=estilo)
        ass.write_text(texto_ass, encoding="utf-8")
        # gráficos de tela do preset (explicativo, quiz): arquivo à parte, por cima da legenda na montagem
        preset = preset_da_cena()
        txt_g = m_graficos.gerar(preset, pk, d["palavras"], v["atraso"], dur, v["resolucao"][0], v["resolucao"][1],
                                 leg["fonte"]) if preset and preset.get("motor") != "2d_papel" else None
        if txt_g:
            graficos_ass.write_text(txt_g, encoding="utf-8")
            info["graficos"] = txt_g.count("Dialogue:")
        elif graficos_ass.exists():
            graficos_ass.unlink()
        srt.write_text(m_legendas.srt(d["palavras"], v["atraso"], pk["censura"]["palavras"], blocos,
                                      leg["max_car"]), encoding="utf-8")
        eventos_json.write_text(json.dumps(m_legendas.eventos_destaque(
            d["palavras"], v["atraso"], dur, pk["censura"]["palavras"], blocos, leg["max_car"]),
            ensure_ascii=False, indent=1), encoding="utf-8")
        return info

    def e_teste():
        total, _ = duracao()
        qs = v.get("quadros_teste") or [max(1, round(total * k / 11)) for k in range(12)]
        if not v.get("quadros_teste"):        # + o produto sendo mostrado (0,3 s e 1,2 s depois da âncora)
            bts = pk["roteiro"].get("beats", [])
            pal = json.loads(palavras_json.read_text())["palavras"]
            for b, t in zip(bts, m_verificar.tempos_beats(bts, pal, v["atraso"])):
                if b.get("mostra_produto") and t is not None:
                    qs += [min(total, round((t + d) * v["fps"]) + 1) for d in (0.3, 1.2)]
            qs = sorted(set(qs))[:18]
        pasta = saida / "teste"
        m_montagem.limpar_quadros(pasta)      # sobras de um teste anterior entravam na folha (glob *.png)
        blender(cena, ["--palavras", str(palavras_json), "--atraso", str(v["atraso"]), "--cauda", str(v["cauda"]),
                       "--out", str(pasta), "--res", str(v["resolucao"][0]), "--samples", str(max(16, v["amostras"] // 2)),
                       "--frames", ",".join(map(str, qs))], env)
        folha = saida / "folha_teste.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", str(pasta / "*.png"), "-vf",
                        f"scale=240:-1,tile={min(6, len(qs))}x{(len(qs) + 5) // 6}", "-frames:v", "1", str(folha)],
                       check=True)
        ex.artefato("folha_teste", folha, "image/png")
        # Legenda x rosto/produto já no teste (a verificação final reprova o mesmo caso depois de ~13 min de render).
        tel_teste = saida / "telemetria_teste.json"
        blender(cena, ["--palavras", str(palavras_json), "--atraso", str(v["atraso"]), "--cauda", str(v["cauda"]),
                       "--res", str(v["resolucao"][0]), "--no-render", "--telemetria", str(tel_teste)], env)
        det = {"quadros": qs}
        if ass.exists() and tel_teste.exists():
            problemas, _ = m_verificar.conferir_legendas(ass, json.loads(tel_teste.read_text()), v["resolucao"][0],
                                                         v["resolucao"][1], v["fps"], faixa)
            det["legendas_problemas"] = problemas[:20]
            if problemas:
                raise m_pacote.ErroPacote("LEGENDA_COBRE_ZONA", "; ".join(problemas[:8]) +
                                          f" (afaste rosto e produto da faixa da legenda, {faixa[0]:.0%} a {faixa[1]:.0%} da altura)")
        if tel_teste.exists():
            dados_tel = json.loads(tel_teste.read_text())
            corpo, _ = m_verificar.conferir_corpo(dados_tel, v["fps"])
            det["corpo_problemas"] = (corpo or [])[:20]
            if corpo:
                raise m_pacote.ErroPacote("INTERPENETRACAO", "; ".join(corpo[:8]) + (
                    f" ({len(corpo)} quadros; a mão/braço atravessa o corpo: afaste p.alvo() do tronco e da cabeça, "
                    "não use livre=True, e para mostrar o produto use H.mostrar_produto)"))
            cot, _ = m_verificar.conferir_cotovelos(dados_tel, v["fps"])
            det["cotovelos_problemas"] = (cot or [])[:20]
            if cot:
                raise m_pacote.ErroPacote("COTOVELO_INVERTIDO", "; ".join(cot[:6]) + (
                    " (o cotovelo aponta para o meio do corpo e o braço parece quebrado: tire o alvo da mão de trás do "
                    "corpo ou do outro lado do peito, ou mova p.polo para fora e para trás)"))
            duro, _ = m_verificar.conferir_bracos(dados_tel, v["fps"])
            det["bracos_problemas"] = (duro or [])[:20]
            if duro:
                raise m_pacote.ErroPacote("BRACO_DURO", "; ".join(duro[:6]) + (
                    " (braço esticado: traga p.alvo() para mais perto do ombro, até ~0,55 m; braço congelado: depois de "
                    "mostrar, chame H.baixar_produto e dê um gesto ou balanço com p.alvo() a cada 2-3 s)"))
            fora, _ = m_verificar.conferir_personagem(dados_tel, v["fps"])
            det["personagem_problemas"] = (fora or [])[:20]
            if fora:
                raise m_pacote.ErroPacote("PERSONAGEM_FORA_DE_QUADRO", "; ".join(fora[:6]) + (
                    " (a câmera aponta para a mobília e o protagonista sai de quadro: nas gags use o plano que "
                    "enquadra o corpo, cam.close_produto(seg, [cabeca, cabeca - (0, 0, 0.9)], direcao=cam_pos - cabeca))"))
            parado, det_mov = m_movimento.conferir(dados_tel, pk["roteiro"].get("beats", []),
                                                   json.loads(palavras_json.read_text())["palavras"], v["atraso"],
                                                   fps=v["fps"])
            det["movimento"] = det_mov
            if parado:
                raise m_pacote.ErroPacote("CORPO_PARADO", "; ".join(parado[:6]) + (
                    " (o roteiro pede o corpo se deslocando: use a ação da biblioteca que move raiz e pernas, como "
                    "V.Bicicleta(objs['bike'], p).pedalar(...) ou L.andar(...); pose parada ou só a raiz deslizando não serve)"))
            prod, det_prod = m_verificar.conferir_produto(
                dados_tel, pk["roteiro"].get("beats", []), json.loads(palavras_json.read_text())["palavras"],
                v["atraso"], v["fps"], v["resolucao"][0], v["resolucao"][1], faixa)
            det["produto"] = det_prod
            if prod:
                raise m_pacote.ErroPacote("PRODUTO_ILEGIVEL", "; ".join(prod[:6]) + (
                    " (na fala com mostra_produto: produto grande, de frente para a câmera, longe da boca e "
                    "em quadro até o fim)"))
        return det

    def e_render():
        total, _ = duracao()
        extra = ["--palavras", str(palavras_json), "--atraso", str(v["atraso"]), "--cauda", str(v["cauda"]),
                 "--res", str(v["resolucao"][0]), "--samples", str(v["amostras"])]
        # 1) .blend + telemetria (sem render), 2) quadros
        blender(cena, extra + ["--no-render", "--blend", str(blend), "--telemetria", str(tel)], env)
        m_montagem.limpar_quadros(quadros)
        t = time.time()

        def renderizados():
            k = len(list(quadros.glob("*.png")))
            m_progresso.gravar(saida, "render", k / max(1, total), f"quadro {k}/{total}")
        blender(cena, extra + ["--out", str(quadros)], env, ao_progredir=renderizados)
        n_q = len(list(quadros.glob("*.png")))
        if n_q != total:
            raise RuntimeError(f"{n_q} quadros renderizados, esperado {total}")
        ex.artefato("blend", blend, "application/x-blender")
        return {"quadros": n_q, "segundos_por_quadro": round((time.time() - t) / n_q, 2)}

    def e_montagem():
        total, dur = duracao()
        destaque = pk["montagem"].get("destaque_filmcraft", "graficos")
        eventos = json.loads(eventos_json.read_text()) if eventos_json.exists() else None
        det = m_montagem.montar(pk["montagem"]["backend"], padrao_quadros=quadros / "%04d.png", trilha=trilha, ass=ass,
                                graficos=graficos_ass,
                                srt=srt, saida=mp4, duracao=dur, fps=v["fps"], largura=v["resolucao"][0],
                                altura=v["resolucao"][1], destaque=destaque, eventos=eventos, base_frac=leg["base_frac"])
        if pk["montagem"].get("projeto_filmcraft") and m_montagem.filmcraft_disponivel():
            extra = m_montagem.montar_filmcraft(quadros / "%04d.png", trilha, srt, saida / f"{pk['id']}_filmcraft.mp4",
                                                dur, v["fps"], v["resolucao"][0], v["resolucao"][1],
                                                projeto=saida / f"{pk['id']}.fcproj", destaque=destaque,
                                                eventos=eventos, base_frac=leg["base_frac"])
            det["filmcraft"] = extra
            Path(extra["intermediario"]).unlink(missing_ok=True)
        if pk["saida"].get("manter_placa", True):
            # A "placa" é o vídeo 3D sem áudio nem legenda; com ela o editor remonta em segundos, sem novo render.
            det["placa"] = m_montagem.gravar_placa(quadros / "%04d.png", saida / "placa.mov", v["fps"])
        if not pk["saida"].get("manter_quadros"):
            m_montagem.limpar_quadros(quadros)
            det["quadros_apagados"] = True
        # Prévia para aprovação: cópia reduzida do MESMO vídeo final.
        det["previa"] = m_montagem.previa(mp4, previa_mp4)
        return det

    def e_verificacao():
        total, dur = duracao()
        rec = Path(pk["_base"]) / "recursos.json"
        marcas = [b["t"] for b in pk["roteiro"].get("beats", []) if "t" in b]
        rel = m_verificar.verificar(mp4, palavras_json, ass, v["atraso"], tel if tel.exists() else None,
                                    rec if rec.exists() else None, pk["_base"], total, v["resolucao"][0],
                                    v["resolucao"][1], v["fps"], aud["lufs"], marcas, saida / "conferencia.png",
                                    faixa_segura=faixa, beats=pk["roteiro"].get("beats", []))
        (saida / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1))
        it = rel["itens"]
        ex.res["metadados"] = {"duracao_s": it["duracao"]["video_s"], "resolucao": it["video"]["resolucao"],
                               "fps": it["video"]["fps"], "quadros": it["quadros"]["medido"],
                               "lufs": it["loudness"]["lufs"], "pico_dbtp": it["loudness"]["pico_verdadeiro_dbtp"],
                               "codec_video": it["video"]["codec"], "codec_audio": it["audio"]["codec"]}
        if previa_mp4.exists():
            ex.res["metadados"]["previa_bytes"] = previa_mp4.stat().st_size
        if not rel["aprovado"]:
            falhas = [k for k, x in it.items() if x.get("ok") is False]
            detalhes = [f"{k}: " + "; ".join(it[k].get("problemas", [])[:5]) for k in falhas if it[k].get("problemas")]
            raise m_pacote.ErroPacote("VERIFICACAO_REPROVADA", ", ".join(falhas) + (" — " + " | ".join(detalhes) if detalhes else ""))
        return {"aprovado": rel["aprovado"], "itens": {k: x.get("ok") for k, x in it.items()}}

    fns = {"narracao": e_narracao, "trilha": e_trilha, "legendas": e_legendas, "teste": e_teste, "render": e_render,
           "montagem": e_montagem, "verificacao": e_verificacao}
    try:
        for e in escolhidas:
            if not a.teste:
                m_progresso.gravar(saida, e, 0.0)
            ex.etapa(e, fns[e])
        ex.res["status"] = "concluido" if "verificacao" in escolhidas else "parcial"
    except Exception:
        ex.res["status"] = "falhou"
    finally:
        for nome, cam, tipo in (("video", mp4, "video/mp4"), ("previa", previa_mp4, "video/mp4"), ("narracao", wav, "audio/wav"), ("trilha", trilha, "audio/wav"),
                                ("palavras", palavras_json, "application/json"), ("legendas_ass", ass, "text/x-ass"),
                                ("legendas_srt", srt, "application/x-subrip"), ("blend", blend, "application/x-blender"),
                                ("telemetria", tel, "application/json"), ("conferencia", saida / "conferencia.png", "image/png"),
                                ("relatorio", saida / "relatorio.json", "application/json"),
                                ("projeto_filmcraft", saida / f"{pk['id']}.fcproj", "application/json")):
            ex.artefato(nome, cam, tipo)
        ex.res["fim"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        ex.gravar()
    print(json.dumps({"status": ex.res["status"], "erros": [e["codigo"] + ": " + e["mensagem"][:300] for e in ex.res["erros"]],
                      "resultado": str(saida / "resultado.json")}, ensure_ascii=False, indent=1))
    sys.exit(0 if ex.res["status"] in ("concluido", "parcial") else 1)


if __name__ == "__main__":
    main()
