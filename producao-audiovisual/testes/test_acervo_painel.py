"""O acervo que a API serve (api/src/main/resources/acervo/acervo.json) acompanha o catálogo da esteira e as miniaturas."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


class AcervoDoPainel(unittest.TestCase):
    def test_json_da_api_em_dia(self):
        r = subprocess.run([sys.executable, str(RAIZ / "producao-audiovisual/ferramentas/exportar_acervo.py"), "--conferir"],
                           stdout=subprocess.PIPE, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_cada_miniatura_existe(self):
        d = json.loads((RAIZ / "api/src/main/resources/acervo/acervo.json").read_text(encoding="utf-8"))
        thumbs = [x["thumb"] for k in ("modelos", "cenarios", "bonecos") for x in d[k]]
        thumbs += [v["thumb"] for b in d["bonecos"] for v in b["variacoes"]]
        faltando = [t for t in thumbs if not (RAIZ / "web/public" / t.lstrip("/")).exists()]
        self.assertEqual(faltando, [], "rode ferramentas/miniaturas_acervo.py no Blender")


if __name__ == "__main__":
    unittest.main()
