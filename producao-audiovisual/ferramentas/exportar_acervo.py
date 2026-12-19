"""Gera `api/src/main/resources/acervo/acervo.json`: o acervo do sistema que a API serve em GET /api/v1/dashboard/acervo.

Lê o catálogo da esteira (blender/acervo/catalogo.json), os cenários 2D e os motores do schema dos presets. Sem bpy.
As miniaturas (`thumb`) são de ferramentas/miniaturas_acervo.py, em web/public/acervo/. Rode depois de mudar o acervo:

  python3 producao-audiovisual/ferramentas/exportar_acervo.py [--conferir]
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AV = RAIZ / "producao-audiovisual"
DESTINO = RAIZ / "api" / "src" / "main" / "resources" / "acervo" / "acervo.json"
sys.path.insert(0, str(AV / "blender"))

from estudio2d.nomes import CENARIOS as CENARIOS_2D  # noqa: E402

CATEGORIAS = {"banheiro": "Banheiro", "cozinha": "Cozinha", "decoracao": "Decoração", "eletronicos": "Eletrônicos",
              "escritorio": "Escritório", "estar": "Sala de estar", "garagem": "Garagem", "moveis": "Móveis",
              "parque": "Parque", "textil": "Têxteis", "utensilios": "Utensílios", "outros": "Outros"}
NOMES = {"tv": "TV", "box_chuveiro": "Box com chuveiro", "vaso_sanitario": "Vaso sanitário", "escova_dentes": "Escova de dentes",
         "gabinete_pia": "Gabinete da pia", "armario_aereo": "Armário aéreo", "fogao": "Fogão", "micro_ondas": "Micro-ondas",
         "pia_bancada": "Pia com bancada", "pilha_livros": "Pilha de livros", "cabo_enrolado": "Cabo enrolado",
         "cadeira_escritorio": "Cadeira de escritório", "luminaria_mesa": "Luminária de mesa", "teclado_mouse": "Teclado e mouse",
         "mesa_centro": "Mesa de centro", "sofa": "Sofá", "bancada_ferramentas": "Bancada de ferramentas",
         "estante_caixas": "Estante com caixas", "galao": "Galão", "criado_mudo": "Criado-mudo", "arvore": "Árvore",
         "banco_praca": "Banco de praça", "xicara": "Xícara", "armario": "Armário"}
CENARIOS_NOMES = {"banheiro": "Banheiro", "cozinha": "Cozinha", "escritorio": "Escritório", "garagem": "Garagem",
                  "parque": "Parque", "quarto": "Quarto", "sala": "Sala", "fachada": "Fachada"}
DESCRICAO_2D = {"quarto": "Quarto de papel: cama, criado-mudo com abajur, calendário e quadro na parede.",
                "cozinha": "Cozinha de papel: armário, bancada com fruteira e geladeira.",
                "fachada": "Fachada de casa de papel: telhado, janela, porta e um ninho no beiral."}
FIGURINOS = {"moletom": "Moletom", "pijama": "Pijama", "camiseta_bermuda": "Camiseta e bermuda", "social": "Social",
             "+avental": "Avental"}


def nome_bonito(slug):
    if slug in NOMES:
        return NOMES[slug]
    t = slug.replace("_", " ")
    return t[:1].upper() + t[1:]


def montar():
    cat = json.loads((AV / "blender" / "acervo" / "catalogo.json").read_text(encoding="utf-8"))
    schema = json.loads((AV / "presets" / "schema.json").read_text(encoding="utf-8"))
    motores = {m: v for m, v in schema["x-motores"].items() if isinstance(v, dict) and v.get("pronto")}
    m3d = [m for m in motores if m != "2d_papel"]
    modelos = []
    for a in sorted(cat["ativos"], key=lambda a: (a["categoria"], a["nome"])):
        if a["categoria"] == "comodo":
            continue
        d = a.get("medido") or a["dims"]
        modelos.append({"id": "sistema:" + a["nome"], "slug": a["nome"], "nome": nome_bonito(a["nome"]),
                        "categoria": a["categoria"], "descricao": a["descricao"], "tipo": "3d", "origem": "sistema",
                        "motores": m3d, "thumb": f"/acervo/objetos/{a['nome']}.webp", "dims": [round(x, 2) for x in d]})
    cenarios = []
    for c in cat["cenarios"]:
        cenarios.append({"slug": c["nome"], "nome": CENARIOS_NOMES.get(c["nome"], nome_bonito(c["nome"])),
                         "descricao": c["descricao"], "tipo": "3d",
                         "motores": [m for m in m3d if c["nome"] in motores[m].get("cenarios", [])],
                         "thumb": f"/acervo/cenarios/{c['nome']}.webp", "planos": sorted(c.get("planos") or [])})
    for n in CENARIOS_2D:
        cenarios.append({"slug": "2d_" + n, "nome": CENARIOS_NOMES[n] + " (papel)", "descricao": DESCRICAO_2D[n], "tipo": "2d",
                         "motores": ["2d_papel"], "thumb": f"/acervo/cenarios/2d_{n}.webp"})
    variacoes = []
    for f, v in cat["figurinos"].items():
        slug = "avental" if f == "+avental" else f
        variacoes.append({"slug": slug, "nome": FIGURINOS.get(f, nome_bonito(f)), "descricao": v["descricao"],
                          "thumb": f"/acervo/bonecos/protagonista_{slug}.webp"})
    bonecos = [
        {"slug": "protagonista", "nome": "Protagonista 3D", "tipo": "3d", "motores": m3d, "thumb": "/acervo/bonecos/protagonista.webp",
         "descricao": "O boneco fixo da série: sem nome, cabelo castanho, expressivo. O figurino muda por preset ou por cenário.",
         "variacoes": variacoes},
        {"slug": "boneco_papel", "nome": "Boneco de papel 2D", "tipo": "2d", "motores": ["2d_papel"],
         "thumb": "/acervo/bonecos/boneco_papel.webp",
         "descricao": "Recorte chapado com contorno, no estilo dos vídeos explicativos em papel. As cores mudam em cada preset.",
         "variacoes": [], "cores": {"pele": "#e0a77a", "cabelo": "#3b2a20", "roupa": "#4f7fbf", "calca": "#34405a"}},
    ]
    usadas = sorted({m["categoria"] for m in modelos} | {"outros"}, key=lambda c: (c == "outros", CATEGORIAS.get(c, c)))
    categorias = [{"slug": c, "nome": CATEGORIAS.get(c, nome_bonito(c))} for c in usadas]
    return {"bonecos": bonecos, "cenarios": cenarios, "modelos": modelos, "categorias": categorias}


def texto():
    return json.dumps(montar(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    if "--conferir" in sys.argv:
        ok = DESTINO.exists() and DESTINO.read_text(encoding="utf-8") == texto()
        print("acervo.json em dia" if ok else "acervo.json desatualizado: rode exportar_acervo.py")
        sys.exit(0 if ok else 1)
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(texto(), encoding="utf-8")
    d = montar()
    print(f"{DESTINO.relative_to(RAIZ)}: {len(d['modelos'])} objetos, {len(d['cenarios'])} cenários, {len(d['bonecos'])} bonecos")
