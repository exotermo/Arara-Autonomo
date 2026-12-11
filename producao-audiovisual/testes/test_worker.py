"""Worker audiovisual contra a API falsa (sem Blender: a esteira é trocada por um script de mentira).

python3 -m unittest discover -s producao-audiovisual/testes -v
"""
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent / "worker"))

import api_falsa  # noqa: E402
import worker  # noqa: E402

TOKEN = "x" * 40
CENA = "experimentos/episodio-01-cabo-curto/cena.py"


def pacote(cena=CENA):
    return {"versao_contrato": "0.2", "id": "teste-worker", "versao": 3, "visual": {"cena": cena},
            "narracao": {"texto": "oi"}, "saida": {"diretorio": "ignorado"}}


ESTEIRA_OK = """
import json, sys, time
from pathlib import Path
pk = json.load(open(sys.argv[1]))
time.sleep(float(__import__("os").environ.get("ESPERA", "0")))
s = Path(pk["saida"]["diretorio"]); s.mkdir(parents=True, exist_ok=True)
(s / "resultado.json").write_text(json.dumps({"versao_contrato": "0.2", "pacote_id": pk["id"],
    "pacote_versao": pk["versao"], "status": "parcial", "etapas": [], "artefatos": {}, "erros": [],
    "args": sys.argv[2:], "cena": pk["visual"]["cena"]}))
"""
ESTEIRA_CONCLUIDA = """
import hashlib, json, sys
from pathlib import Path
pk = json.load(open(sys.argv[1]))
s = Path(pk["saida"]["diretorio"]); s.mkdir(parents=True, exist_ok=True)
previa = s / "previa.mp4"; previa.write_bytes(b"mp4 de mentira " * 100)
(s / "resultado.json").write_text(json.dumps({"versao_contrato": "0.2", "pacote_id": pk["id"],
    "pacote_versao": pk["versao"], "status": "concluido", "etapas": [], "erros": [],
    "artefatos": {"previa": {"caminho": str(previa), "tipo": "video/mp4", "bytes": previa.stat().st_size,
                             "sha256": hashlib.sha256(previa.read_bytes()).hexdigest()},
                  "video": {"caminho": str(s / "final.mp4"), "tipo": "video/mp4", "bytes": 11,
                            "sha256": hashlib.sha256(b"video final").hexdigest()}}}))
(s / "final.mp4").write_bytes(b"video final")
"""
ESTEIRA_QUEBRA = "import sys; print('explodiu de propósito'); sys.exit(3)\n"


class Worker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.est = api_falsa.Estado(TOKEN)
        self.srv = api_falsa.criar_servidor(self.est)
        self.api = worker.Api(f"http://127.0.0.1:{self.srv.server_port}", TOKEN)
        self.exec_orig = worker.EXECUTAR
        self.log = []

    def tearDown(self):
        worker.EXECUTAR = self.exec_orig
        self.srv.shutdown()
        self.tmp.cleanup()

    def esteira(self, codigo):
        f = self.dir / "esteira_falsa.py"
        f.write_text(textwrap.dedent(codigo))
        worker.EXECUTAR = f

    def args(self, *extra):
        return worker.argumentos(["--uma-vez", "--trabalho", str(self.dir / "trab"), "--lease", "3", *extra])

    def test_cena_com_hash_registrado(self):
        import hashlib
        cena = worker.RAIZ / "experimentos/episodio-01-cabo-curto/cena.py"
        pk = {"visual": {"cena": "experimentos/episodio-01-cabo-curto/cena.py",
                         "cena_sha256": hashlib.sha256(cena.read_bytes()).hexdigest()}}
        caminho, _ = worker.preparar_pacote(pk, self.dir / "ok")
        self.assertNotIn("cena_sha256", json.loads(caminho.read_text())["visual"])
        pk["visual"]["cena_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "CENA_ALTERADA"):
            worker.preparar_pacote(pk, self.dir / "alterada")

    def test_token_curto(self):
        with self.assertRaises(ValueError):
            worker.Api("http://127.0.0.1:1", "curto")

    def test_sem_pacotes(self):
        self.assertIsNone(worker.ciclo(self.api, self.args(), self.log.append))

    def test_fluxo_completo(self):
        self.esteira(ESTEIRA_OK)
        pid = self.est.adicionar(pacote())
        st = worker.ciclo(self.api, self.args("--", "--teste"), self.log.append)
        self.assertEqual(st, "parcial")
        res = self.est.resultados[pid]
        self.assertEqual(res["args"], ["--teste"])
        self.assertTrue(res["cena"].endswith(CENA))
        self.assertEqual(self.est.pacotes[pid]["status"], "PRODUCED_PARTIAL")
        pasta = self.dir / "trab" / f"{pid}-v3"
        self.assertTrue((pasta / "pacote.json").exists() and (pasta / "resultado_enviado.json").exists())
        self.assertEqual(json.loads((pasta / "pacote.json").read_text())["saida"]["diretorio"], str((pasta / "saida").resolve()))

    def test_heartbeat_durante_render(self):
        import os
        self.esteira(ESTEIRA_OK)
        os.environ["ESPERA"] = "2.5"
        try:
            self.est.adicionar(pacote())
            worker.ciclo(self.api, self.args(), self.log.append)
        finally:
            del os.environ["ESPERA"]
        self.assertGreaterEqual(self.est.heartbeats, 1)

    def test_conflito_409(self):
        self.esteira(ESTEIRA_OK)
        pid = self.est.adicionar(pacote())
        self.est.pacotes[pid]["status"] = "APPROVED"
        item = {"id": pid}
        self.api.reservar(pid, "outro-worker")         # outro worker chegou antes
        self.assertEqual(worker.processar(self.api, item, self.args(), self.log.append), "ocupado")
        self.assertNotIn(pid, self.est.resultados)

    def test_esteira_quebra_vira_falha(self):
        self.esteira(ESTEIRA_QUEBRA)
        pid = self.est.adicionar(pacote())
        self.assertEqual(worker.ciclo(self.api, self.args(), self.log.append), "falhou")
        res = self.est.resultados[pid]
        self.assertEqual(res["erros"][0]["codigo"], "SEM_RESULTADO")
        self.assertIn("explodiu", res["erros"][0]["mensagem"])
        self.assertEqual(self.est.pacotes[pid]["status"], "PRODUCTION_FAILED")

    def test_cena_fora_do_repositorio(self):
        self.esteira(ESTEIRA_OK)
        pid = self.est.adicionar(pacote(cena="/etc/passwd"))
        worker.ciclo(self.api, self.args(), self.log.append)
        self.assertEqual(self.est.resultados[pid]["erros"][0]["codigo"], "CENA_FORA_DO_REPOSITORIO")
        pid2 = self.est.adicionar(pacote(cena="../experimentos/episodio-01-cabo-curto/cena.py"))
        worker.ciclo(self.api, self.args(), self.log.append)
        self.assertEqual(self.est.resultados[pid2]["erros"][0]["codigo"], "CENA_FORA_DO_REPOSITORIO")

    def test_reenvio_idempotente(self):
        self.esteira(ESTEIRA_OK)
        self.est.falhar_result = 1                      # 1º POST /result dá 503
        orig = worker.time.sleep
        worker.time.sleep = lambda s: None
        try:
            pid = self.est.adicionar(pacote())
            worker.ciclo(self.api, self.args(), self.log.append)
        finally:
            worker.time.sleep = orig
        posts = [c for c in self.est.chamadas if c == ("POST", f"/api/v1/production-packages/{pid}/result")]
        self.assertEqual(len(posts), 2)
        self.assertEqual(len([k for k in self.est.chaves if k.startswith("result-")]), 1)
        self.assertEqual(self.est.pacotes[pid]["status"], "PRODUCED_PARTIAL")

    def test_concluido_envia_previa_uma_vez(self):
        self.esteira(ESTEIRA_CONCLUIDA)
        pid = self.est.adicionar(pacote())
        self.assertEqual(worker.ciclo(self.api, self.args(), self.log.append), "concluido")
        self.assertEqual(self.est.previas[pid], b"mp4 de mentira " * 100)
        pasta = self.dir / "trab" / f"{pid}-v3"
        self.assertEqual(json.loads((pasta / "previa_enviada.json").read_text())["approvalId"], "aprov-" + pid)
        n = len([c for c in self.est.chamadas if c[0] == "PUT"])
        worker.ciclo(self.api, self.args(), self.log.append)   # marca local: não reenvia
        self.assertEqual(len([c for c in self.est.chamadas if c[0] == "PUT"]), n)

    def test_api_fora_reenvia_no_proximo_ciclo(self):
        self.esteira(ESTEIRA_CONCLUIDA)
        pid = self.est.adicionar(pacote())
        self.est.falhar_previa = 10                          # todas as tentativas do 1º ciclo falham
        orig = worker.time.sleep
        worker.time.sleep = lambda s: None
        try:
            worker.ciclo(self.api, self.args(), self.log.append)
            self.assertNotIn(pid, self.est.previas)
            self.est.falhar_previa = 0
            worker.ciclo(self.api, self.args(), self.log.append)
        finally:
            worker.time.sleep = orig
        self.assertIn(pid, self.est.previas)

    def test_parcial_nao_envia_previa(self):
        self.esteira(ESTEIRA_OK)
        self.est.adicionar(pacote())
        worker.ciclo(self.api, self.args(), self.log.append)
        self.assertEqual(self.est.previas, {})

    def test_musica_fora_de_experimentos(self):
        pk = pacote()
        pk["audio"] = {"musica": {"arquivo": "/etc/passwd"}}
        with self.assertRaisesRegex(ValueError, "MUSICA_FORA_DO_REPOSITORIO"):
            worker.preparar_pacote(pk, self.dir / "musica")

    def test_video_aprovado_entrega_o_final(self):
        self.esteira(ESTEIRA_CONCLUIDA)
        pid = self.est.adicionar(pacote())
        worker.ciclo(self.api, self.args(), self.log.append)
        self.assertNotIn(pid, self.est.finais)                     # sem aprovação do vídeo, nada é entregue
        self.est.pacotes[pid]["video_aprovado"] = True
        worker.ciclo(self.api, self.args(), self.log.append)
        dados, caminho = self.est.finais[pid]
        self.assertEqual(dados, b"video final")
        self.assertTrue(caminho.endswith("final.mp4"))
        n = len([c for c in self.est.chamadas if c[0] == "PUT" and c[1].endswith("/final")])
        worker.ciclo(self.api, self.args(), self.log.append)       # já entregue: a API não lista mais
        self.assertEqual(len([c for c in self.est.chamadas if c[0] == "PUT" and c[1].endswith("/final")]), n)


if __name__ == "__main__":
    unittest.main()
