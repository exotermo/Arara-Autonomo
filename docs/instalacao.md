# Instalação e configuração inicial

Guia para montar o Arara do zero num host Linux (referência: Fedora com RX 580). O caminho de execução está em [fluxo atual](arquitetura/fluxo-atual.mmd), e o que está pronto ou pendente, em [visão](visao.md).

> **Segredos:** nada deste guia vai para o Git ou para conversas. Arquivos de credencial ficam com `chmod 600`, e diretórios de perfil, com `700`. Os exemplos mostram só os **nomes** das variáveis.

## 1. Pré-requisitos

| Ferramenta | Uso | Conferir |
|---|---|---|
| Docker + Compose | PostgreSQL, API e proxy de callback | `docker compose version` |
| Java 21 + Maven (SDKMAN) | build e testes da API fora do Docker | `sdk env` na raiz, `mvn -version` |
| Python 3.12+ | workers (pesquisa, roteiro, esteira, publicação) | `python3 --version` |
| Blender 5.2 | cena 3D, render EEVEE, quadros do kit | `blender --version` |
| FFmpeg com libass | montagem e legendas | `ffmpeg -filters \| grep ass` |
| llama.cpp (`llama-server`) | Lumi 4B local | [Lumi](arquitetura/lumi.md) |
| CLI `claude` | gateway de cena (`claude -p`) | `claude --version` |
| CLI `codex` | thumbnails do kit | `codex --version` |

O script `scripts/verificar-ambiente.sh` confere boa parte disso sem alterar o sistema.

## 2. Banco e API

```bash
cp .env.example .env && chmod 600 .env      # preencha os valores; não comite
docker compose -p arara-dev --profile callback up -d --build
curl -sS http://127.0.0.1:8085/healthz
```

**Variáveis do `.env`:**
- **Banco e API:** `ARARA_DATABASE_PASSWORD`, `ARARA_API_TOKEN` (gere com `openssl rand -hex 32`).
- **Callback do Pombo:** `POMBO_WEBHOOK_SECRET`, `POMBO_TENANT_ID`, `POMBO_INTEGRATION_ID`, `POMBO_CHANNEL_ID`, `POMBO_OPERATOR_CONTACT_ID`.
- **Envio pelo Pombo:**
  - `ARARA_POMBO_OUTBOUND_ENABLED`, que fica desligado até validar;
  - `POMBO_BASE_URL`, `POMBO_CLIENT_ID`, `POMBO_CLIENT_SECRET`, `POMBO_OPERATOR_PHONE`;
  - `POMBO_CF_ACCESS_CLIENT_ID` e `POMBO_CF_ACCESS_CLIENT_SECRET`.

**Para mandar mensagens de verdade**, reconstrua a API com o envio ligado:
```bash
ARARA_POMBO_OUTBOUND_ENABLED=true docker compose -p arara-dev --profile callback up -d --build api
```

**Cuidados:**
- Nunca use `down -v` nos dados reais.
- Faça backup antes de migrações: `docker compose -p arara-dev exec -T postgres pg_dump -U arara -Fc arara > ~/arara-backups/arara-$(date +%F).dump`.
- Detalhes das rotas estão no [README da API](../api/README.md).

## 3. Pombo (WhatsApp) e túnel

- **Pombo:** é um serviço separado (`~/projects/pombo-correio`). Siga o README dele.
- **Túnel e callback:** a ligação Arara ↔ Pombo usa Cloudflare Zero Trust, com o callback assinado por HMAC. O passo a passo está em [Cloudflare e Pombo](arquitetura/cloudflare-pombo.md) e em [implantação](arquitetura/implantacao.md).
- **Comandos no WhatsApp:** o operador responde `APROVAR <uuid>` ou `REJEITAR <uuid>`.
- **Mídia:** o Pombo envia só `video/mp4` como mídia. Os outros tipos, como as thumbs PNG, chegam como documento.

## 4. Lumi local (tendências, roteiro e textos do kit)

```bash
read -rsp 'Token local (32+ caracteres): ' LUMI_API_TOKEN; echo; export LUMI_API_TOKEN
LUMI_CTX=8192 ./scripts/iniciar-lumi.sh       # 127.0.0.1:8088, só loopback
```

O agente de roteiro precisa de `LUMI_CTX=8192`. Os clientes leem `LUMI_URL` e `LUMI_API_TOKEN`. Mais detalhes em [Lumi](arquitetura/lumi.md).

## 5. Pesquisa e agente de roteiro

```bash
python3 -m pip install -r worker-pesquisa/requirements.txt   # num venv próprio, se preferir
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.roteiro --uma-vez
```

Ambos usam `ARARA_API_TOKEN` e `ARARA_API_URL`, cujo padrão é `http://127.0.0.1:8085`. Mais detalhes em [agente de roteiro](arquitetura/agente-roteiro.md) e [pesquisa](arquitetura/pesquisa-afiliados.md).

## 6. Produção audiovisual (host com GPU)

1. **Voz:** crie o `.venv-kokoro` com `kokoro-onnx` e baixe os modelos para `experimentos/vozes-kokoro/` (fora do Git). A voz padrão é `pm_santa`. Não usar vozes da Microsoft.
2. **Cor:** o Blender 5.2 do Fedora precisa do contorno de cor: `export BLENDER_OCIO=$(producao-audiovisual/blender/ocio.sh)`.
3. **Teste:** rode o teste rápido da esteira e a regressão, conforme o [README da produção](../producao-audiovisual/README.md).
4. **Gateway de cena:** `python3 producao-audiovisual/gateway/gateway_cena.py --uma-vez`. Ele chama `claude -p` com permissões fechadas.
5. **Worker:** `python3 producao-audiovisual/worker/worker.py --uma-vez`.
6. **Tokens:** ficam em `~/.config/arara/cena.env` e `~/.config/arara/audiovisual.env` (0600).

## 7. Kit de publicação e publicador

```bash
python3 -m venv --system-site-packages publicacao/.venv
publicacao/.venv/bin/pip install playwright pillow
publicacao/.venv/bin/playwright install chromium
```

**Kit:** `ARARA_API_TOKEN=… publicacao/.venv/bin/python -m publicacao.kit.kit --uma-vez`. Ele usa Lumi para os textos e Codex para as thumbs.

**Publicador:**
- **YouTube (API oficial):**
  1. Use o projeto Google Cloud "Arara" com a YouTube Data API v3 ativada.
  2. Crie um cliente OAuth "App para computador".
  3. Salve a credencial: `install -D -m 600 client_secret_*.json ~/.config/arara/publicacao/youtube-client.json`.
  4. Autorize: `publicacao/.venv/bin/python -m publicacao.publicador.publicador autorizar youtube`.
  - Os vídeos saem como privados até a auditoria do Google.
  - Para a thumb, o canal precisa estar verificado em youtube.com/verify.
  - Com o app em modo Teste, a autorização vence a cada 7 dias.
  - As páginas do app (início e privacidade) estão no GitHub Pages, na branch `gh-pages`.
- **TikTok (navegador):** rode `publicador login tiktok` e entre pelo **QR code**. O Google recusa o "Continuar com Google" em navegador automatizado.
- **Meta (pendente):** o token de Página vai em `~/.config/arara/publicacao/meta.env` (0600). Depois, `publicador conferir meta` grava os ids.
- **Destinos:** todos começam desligados. O operador liga um de cada vez, em `DRY_RUN`, pela rota `PUT /api/v1/publication-destinations/{code}`.

Mais detalhes em [publicação](arquitetura/publicacao.md).

## 7b. Borda HTTPS (nginx) e acesso externo

O serviço `edge` do `compose.yaml` serve o painel já compilado (sem sourcemap) e repassa à API **só** as rotas de usuário
(`/api/v1/auth`, `/dashboard`, `/me` e a renovação de aprovação). Rotas de serviço (`/api/v1/admin`, produção, escrita do
Radar, Pombo) ficam fora da borda; workers e scripts continuam falando com a API em `127.0.0.1:8085`.

```bash
infra/edge/gerar-certificados.sh [seu-dominio]        # CA local e certificado (pasta infra/edge/certs, fora do Git)
# no .env: ARARA_ALLOWED_ORIGINS=https://127.0.0.1:8443,https://SEU-DOMINIO,http://127.0.0.1:5173   ARARA_COOKIE_SECURE=true
docker compose -p arara-dev up -d --build api edge
scripts/testar-borda.sh                                # cabeçalhos, rotas fechadas, limite de login, TLS
```

Para o navegador confiar no certificado local, importe `infra/edge/certs/ca.crt` como autoridade (só nesta máquina).
Acesso pela internet: no painel Zero Trust da Cloudflare, adicione ao conector já existente (`infra/cloudflared-arara`,
rede do host) um *hostname público* apontando para `https://127.0.0.1:8443` com "No TLS Verify" (o certificado é local); o
HTTPS público é o da Cloudflare. Isso exige um domínio na Cloudflare e é passo humano.

Sobre "ofuscação": o painel sai minificado e sem sourcemap, e a borda não revela rotas nem versões, mas esconder o JS ou os
caminhos não protege nada, porque o navegador sempre mostra as chamadas. A defesa é login com 2FA, frentes por conta, CSRF,
limite de tentativas e rotas de serviço fora da borda.

## 8. Serviços (opcional, só com autorização)

| Unidade | O que faz | Arquivo de ambiente |
|---|---|---|
| `producao-audiovisual/gateway/arara-cena.service` | gateway de cena em laço | `~/.config/arara/cena.env` |
| `producao-audiovisual/worker/arara-audiovisual.service` | worker audiovisual | `~/.config/arara/audiovisual.env` |
| `publicacao/arara-kit.service` | kit de publicação | `~/.config/arara/kit.env` |
| `publicacao/arara-publicador.service` | publicador | `~/.config/arara/publicador.env` |

São unidades `systemd --user`, documentadas e **não instaladas**. Para instalar: `systemctl --user link <arquivo> && systemctl --user enable --now <nome>`.

## 9. Testes

```bash
(cd api && mvn -q test)                                                   # Java (JAVA_HOME = Java 21)
python3 -m unittest discover -s worker-pesquisa/tests
python3 -m unittest discover -s producao-audiovisual/testes               # audiovisual
publicacao/.venv/bin/python -m unittest discover -s publicacao/testes -t .
publicacao/.venv/bin/python api/tests/episode_lifecycle.py
publicacao/.venv/bin/python api/tests/publication_lifecycle.py
```
