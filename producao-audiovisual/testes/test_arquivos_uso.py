"""Worker: guardar o vídeo final na conta e registrar o render; gateway: custo do Claude (marco 068/069)."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent / "worker"))
sys.path.insert(0, str(AQUI.parent / "gateway"))

import gateway_cena as G  # noqa: E402
import worker as W  # noqa: E402


class ApiStub:
    def __init__(self, itens=(), erro=None):
        self.itens, self.erro, self.enviados, self.usos = list(itens), erro, [], []
    def para_guardar(self, limite=10): return self.itens
    def enviar_arquivo(self, pid, caminho, sha, tamanho):
        if self.erro: raise self.erro
        self.enviados.append((pid, Path(caminho).name, sha, tamanho)); return {"replayed": False, "bytes": tamanho}
    def uso(self, pid, evento): self.usos.append((pid, evento))
    def _req(self, metodo, rota, corpo=None, tempo_limite=None): self.usos.append((rota, corpo)); return {"replayed": False}


def preparar(tmp, conteudo=b"v" * 1000):
    video = Path(tmp) / "saida" / "video.mp4"; video.parent.mkdir(parents=True)
    video.write_bytes(conteudo)
    pasta = Path(tmp) / "p1-v2"; pasta.mkdir()
    (pasta / "resultado_enviado.json").write_text(json.dumps({"artefatos": {"video": {"caminho": str(video), "sha256": hashlib.sha256(conteudo).hexdigest()}}}))
    return video


class Guardar(unittest.TestCase):
    def test_envia_o_final_inteiro_com_o_sha_aprovado(self):
        with tempfile.TemporaryDirectory() as t:
            preparar(t); api = ApiStub([{"id": "p1", "version": 2}]); logs = []
            W.guardar_arquivos(api, t, logs.append)
            self.assertEqual(api.enviados, [("p1", "video.mp4", hashlib.sha256(b"v" * 1000).hexdigest(), 1000)])
            self.assertIn("guardado", logs[-1])

    def test_sem_resultado_local_nao_faz_nada(self):
        with tempfile.TemporaryDirectory() as t:
            api = ApiStub([{"id": "outro", "version": 1}]); W.guardar_arquivos(api, t, lambda m: None); self.assertEqual(api.enviados, [])

    def test_cota_estourada_avisa_e_nao_quebra(self):
        with tempfile.TemporaryDirectory() as t:
            preparar(t); logs = []
            W.guardar_arquivos(ApiStub([{"id": "p1", "version": 2}], erro=W.ErroApi(413, "x")), t, logs.append)
            self.assertTrue(any("cota" in l for l in logs))

    def test_render_vira_evento_gpu_sem_custo_na_gpu_local(self):
        api = ApiStub(); W.registrar_render(api, "p1", "lease-9", 123.456, "concluido")
        pid, ev = api.usos[0]
        self.assertEqual((pid, ev["kind"], ev["unidade"], ev["quantidade"], ev["custoUsd"], ev["chave"]), ("p1", "GPU", "segundos", 123.5, 0.0, "render-lease-9"))

    def test_falha_de_uso_nao_derruba(self):
        class Quebra(ApiStub):
            def uso(self, *a): raise OSError("api fora")
        logs = []; W.registrar_render(Quebra(), "p1", "l", 1, "concluido", logs.append); self.assertTrue(logs)


class UsoClaude(unittest.TestCase):
    def test_custo_e_turnos_da_tentativa(self):
        api = ApiStub()
        G.registrar_uso_claude(api, "p1", {"num_turns": 7, "total_cost_usd": 0.8123456789, "segundos": 91.2, "modelUsage": {"claude-sonnet-5-5": {}},
                                           "usage": {"input_tokens": 100, "output_tokens": 50}}, 1)
        rota, ev = api.usos[0]
        self.assertTrue(rota.endswith("/p1/usage")); self.assertEqual((ev["kind"], ev["quantidade"], ev["custoUsd"]), ("CLAUDE", 7, 0.812346))
        self.assertEqual(ev["meta"]["modelos"], ["claude-sonnet-5-5"]); self.assertEqual(ev["meta"]["tokens_saida"], 50)

    def test_resumo_vazio_e_api_fora_nao_derrubam(self):
        api = ApiStub(); G.registrar_uso_claude(api, "p1", {}, 2); self.assertEqual(api.usos[0][1]["custoUsd"], 0.0)
        class Quebra(ApiStub):
            def _req(self, *a, **k): raise OSError("fora")
        logs = []; G.registrar_uso_claude(Quebra(), "p1", {}, 1, logs.append); self.assertTrue(logs)


if __name__ == "__main__":
    unittest.main()
