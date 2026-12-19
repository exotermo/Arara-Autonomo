"""Teste opt-in do Acervo (marco 111): catálogo do sistema, envio de .glb/.png/.svg com checagem, limites, isolamento,
miniatura do 3D pelo serviço do host (Blender de verdade, se instalado) e exclusão.

Na raiz do repositório: python3 api/tests/acervo_lifecycle.py   (Docker, Java 21, porta 18097 livre; Blender opcional)
"""
import json, os, shutil, struct, subprocess, sys, tempfile, urllib.error, urllib.request, uuid, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auth_lifecycle as A
import radar_lifecycle as R

A.NAME = 'arara-acervo-test-' + uuid.uuid4().hex[:10]
A.PORT = 18097
A.BASE = f'http://127.0.0.1:{A.PORT}'
PASTA = tempfile.mkdtemp(prefix='arara-acervo-arquivos-')
A.EXTRA_ENV = {'ARARA_FILES_DIR': PASTA}
http, sql = A.http, A.sql


def cubo_glb(lado=0.3):
    """GLB válido de um cubo (8 vértices, 12 triângulos), em metros."""
    h = lado / 2
    v = [(x, y, z) for x in (-h, h) for y in (0, lado) for z in (-h, h)]
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    pos = b''.join(struct.pack('<3f', *p) for p in v); idx = b''.join(struct.pack('<3H', *t) for t in f)
    idx += b'\0' * ((4 - len(idx) % 4) % 4)
    g = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'cubo'}],
         'meshes': [{'primitives': [{'attributes': {'POSITION': 0}, 'indices': 1}]}],
         'buffers': [{'byteLength': len(pos) + len(idx)}],
         'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': len(pos), 'target': 34962},
                         {'buffer': 0, 'byteOffset': len(pos), 'byteLength': 36 * 2, 'target': 34963}],
         'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 8, 'type': 'VEC3', 'min': [-h, 0, -h], 'max': [h, lado, h]},
                       {'bufferView': 1, 'componentType': 5123, 'count': 36, 'type': 'SCALAR'}]}
    js = json.dumps(g).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
    binario = pos + idx
    total = 12 + 8 + len(js) + 8 + len(binario)
    return struct.pack('<III', 0x46546C67, 2, total) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(binario), 0x004E4942) + binario


def png(w=64, h=64, alfa=True):
    tipo, bpp = (6, 4) if alfa else (2, 3)
    linhas = b''.join(b'\0' + b'\x80' * (w * bpp) for _ in range(h))
    def bloco(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + bloco(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, tipo, 0, 0, 0)) + bloco(b'IDAT', zlib.compress(linhas)) + bloco(b'IEND', b'')


def enviar(cookie, dados, tipo, nome='Meu fone', categoria='eletronicos', direitos=True, cab=None):
    q = urllib.parse.urlencode({'nome': nome, 'categoria': categoria, **({'direitos': 'true'} if direitos else {})})
    h = {'Cookie': 'arara_sessao=' + cookie, 'Content-Type': tipo, 'X-Arara': '1', **(cab or {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(A.BASE + '/api/v1/dashboard/acervo/modelos?' + q, data=dados, headers=h, method='POST'), timeout=60) as r:
            return r.status, json.loads(r.read()), r.headers
    except urllib.error.HTTPError as e:
        corpo = e.read()
        try: return e.code, json.loads(corpo), e.headers
        except ValueError: return e.code, corpo, e.headers
    except urllib.error.URLError as e:          # a API responde 413 pelo Content-Length e fecha antes de ler o corpo
        return 'fechou', str(e), None


def baixar(caminho, cookie=None, bearer=False):
    h = {'Cookie': 'arara_sessao=' + cookie} if cookie else {'Authorization': 'Bearer ' + A.TOKEN}
    try:
        with urllib.request.urlopen(urllib.request.Request(A.BASE + caminho, headers=h), timeout=30) as r: return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read(), e.headers


import urllib.parse  # noqa: E402


def cenario():
    ana = R.sessao('ana@exemplo.com', 'USER'); bia = R.sessao('bia@exemplo.com', 'USER')
    st, d, _ = http('/api/v1/dashboard/acervo', cookie=ana)
    assert st == 200 and len(d['modelos']) == 55 and len(d['cenarios']) == 10 and [b['slug'] for b in d['bonecos']] == ['protagonista', 'boneco_papel'], (st, len(d.get('modelos', [])))
    assert d['limites'] == {'maxModelos': 20, 'usados': 0, 'maxBytes3d': 30 * 1024 * 1024, 'maxBytes2d': 5 * 1024 * 1024}, d['limites']
    assert all(Path('web/public' + m['thumb']).exists() for m in d['modelos'] + d['cenarios'] + d['bonecos']), 'cada thumb do sistema existe em web/public'
    assert all(Path('web/public' + v['thumb']).exists() for b in d['bonecos'] for v in b['variacoes'])
    assert http('/api/v1/dashboard/acervo')[0] == 401
    # recusas que viram 400/413 (nada é guardado)
    assert enviar(ana, cubo_glb(), 'model/gltf-binary', direitos=False)[0] == 400
    assert enviar(ana, cubo_glb(), 'model/gltf-binary', categoria='inventada')[0] == 400
    assert enviar(ana, b'GIF89a nada a ver', 'image/png')[0] == 400
    assert enviar(ana, cubo_glb(), 'application/octet-stream')[0] in (400, 415)
    grande = b'\0' * (5 * 1024 * 1024 + 10)
    assert enviar(ana, grande, 'image/png')[0] in (413, 'fechou')
    assert sql("select count(*) from modelo_cliente") == '0' and not list(Path(PASTA).glob('modelos/*/*')), 'recusa na porta não guarda nada'
    # 2D aprovado fica pronto na hora; PNG sem transparência e SVG com script ficam recusados com motivo
    st, m2, _ = enviar(ana, png(), 'image/png', nome='Selo  Oferta!'); assert st == 201 and m2['modelo']['status'] == 'PRONTO' and m2['modelo']['slug'] == 'meu_selo_oferta', m2
    st, m3, _ = enviar(ana, png(alfa=False), 'image/png', nome='Selo Oferta'); assert st == 201 and m3['modelo']['status'] == 'RECUSADO' and 'transparente' in m3['modelo']['erro'] and m3['modelo']['slug'] == 'meu_selo_oferta_2', m3
    st, m4, _ = enviar(ana, b"<svg xmlns='http://www.w3.org/2000/svg' onload='alert(1)'/>", 'image/svg+xml', nome='Mau'); assert m4['modelo']['status'] == 'RECUSADO', m4
    st, m5, _ = enviar(ana, b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 4 4'><circle r='2' cx='2' cy='2'/></svg>", 'image/svg+xml', nome='Bolinha', categoria='decoracao')
    assert m5['modelo']['status'] == 'PRONTO'
    st, corpo, h = baixar(m5['modelo']['thumb'], cookie=ana)
    assert st == 200 and h['Content-Type'].startswith('image/svg+xml') and 'sandbox' in h['Content-Security-Policy'] and h['X-Content-Type-Options'] == 'nosniff'
    assert baixar(m5['modelo']['thumb'], cookie=bia)[0] == 404, 'miniatura só do dono'
    # 3D: medido e em análise até o serviço do host mandar a miniatura
    st, m1, _ = enviar(ana, cubo_glb(0.3), 'model/gltf-binary', nome='Caixinha'); assert st == 201, m1
    m1 = m1['modelo']; assert m1['status'] == 'ANALISANDO' and m1['thumb'] is None and m1['dims'] == [0.3, 0.3, 0.3] and '12 triângulos' in m1['descricao'], m1
    assert m1['motores'] == ['3d_cartoon', '3d_explicativo', 'lowpoly_quiz']
    # isolamento
    st, db_, _ = http('/api/v1/dashboard/acervo', cookie=bia); assert db_['limites']['usados'] == 0 and all(m['origem'] == 'sistema' for m in db_['modelos'])
    assert http(f"/api/v1/dashboard/acervo/modelos/{m1['id']}", {'nome': 'X de outro', 'categoria': 'cozinha'}, cookie=bia, method='PUT')[0] == 404
    assert http(f"/api/v1/dashboard/acervo/modelos/{m1['id']}", cookie=bia, method='DELETE')[0] == 404
    # rotas do serviço não abrem para cliente
    assert http('/api/v1/acervo/pendentes', cookie=ana)[0] in (401, 403)
    assert [i['id'] for i in http('/api/v1/acervo/pendentes', bearer=True)[1]['items']] == [m1['id']]
    st, d, _ = http(f"/api/v1/dashboard/acervo/modelos/{m1['id']}", {'nome': 'Caixa de presente', 'categoria': 'decoracao'}, cookie=ana, method='PUT')
    assert st == 200 and d['modelo']['nome'] == 'Caixa de presente' and d['modelo']['slug'] == 'meu_caixinha', d
    # serviço de miniaturas com o Blender de verdade (se houver)
    if shutil.which('blender'):
        env = {**os.environ, 'ARARA_API_URL': A.BASE, 'ARARA_API_TOKEN': A.TOKEN}
        ocio = subprocess.run(['producao-audiovisual/blender/ocio.sh'], stdout=subprocess.PIPE, text=True).stdout.strip()
        if ocio: env['BLENDER_OCIO'] = ocio
        r = subprocess.run([sys.executable, 'producao-audiovisual/gateway/miniaturas_modelos.py', '--uma-vez'], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
        assert 'miniatura pronta' in r.stdout, r.stdout[-2000:]
        st, d, _ = http('/api/v1/dashboard/acervo', cookie=ana)
        cx = next(m for m in d['modelos'] if m['id'] == m1['id']); assert cx['status'] == 'PRONTO' and cx['thumb'], cx
        st, corpo, h = baixar(cx['thumb'], cookie=ana); assert st == 200 and corpo[:4] == b'RIFF' and corpo[8:12] == b'WEBP'
        print('  miniatura do .glb renderizada no Blender')
    else:
        print('  (sem Blender: miniatura do .glb não testada)')
    # glb que o Blender não abre vira recusa com motivo pelo serviço; a recusa não repete
    st, m6, _ = enviar(ana, cubo_glb(0.5), 'model/gltf-binary', nome='Outro cubo')
    assert http(f"/api/v1/acervo/modelos/{m6['modelo']['id']}/recusar", {'erro': 'O Blender não conseguiu abrir este .glb'}, bearer=True)[0] == 200
    assert http(f"/api/v1/acervo/modelos/{m6['modelo']['id']}/recusar", {'erro': 'de novo'}, bearer=True)[0] == 409
    # limite de modelos
    sql(f"insert into modelo_cliente(user_id,slug,nome,categoria,tipo,formato,bytes,sha256,caminho,status,direitos_em) "
        f"select id,'meu_extra_'||g,'Extra '||g,'outros','2d','png',1,repeat('a',64),'x','PRONTO',now() from app_user, generate_series(1,14) g where email='ana@exemplo.com'")
    assert enviar(ana, png(), 'image/png', nome='Vigésimo primeiro')[0] == 409
    # apagar remove o arquivo
    caminho = sql(f"select caminho from modelo_cliente where id='{m2['modelo']['id']}'")
    assert Path(PASTA, caminho).exists()
    assert http(f"/api/v1/dashboard/acervo/modelos/{m2['modelo']['id']}", cookie=ana, method='DELETE')[0] == 200
    assert not Path(PASTA, caminho).exists()
    print('OK: acervo do sistema, envio com checagem (glb/png/svg), limites, isolamento, miniatura pelo serviço e exclusão')


R.cenario = cenario
if __name__ == '__main__':
    R.main()
