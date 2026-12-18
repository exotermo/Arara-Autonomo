# Integrar o Arara com n8n, Zapier, Make e scripts

O Arara tem duas portas para automação, e as duas funcionam com qualquer ferramenta que fale HTTP:

1. **API aberta** (você chama o Arara): criar vídeo, listar projetos, baixar o vídeo final, aprovar produtos do Radar.
2. **Webhooks** (o Arara chama você): avisos assinados quando algo acontece.

Tudo se configura em **Integrações > Automação e API**. Exige plano ativo. Especificação OpenAPI: `GET /api/v1/open/openapi.yaml` (pública).

## 1. API aberta

Crie uma chave em Integrações > Automação e API. Ela começa com `ak_`, **aparece uma única vez** (guarde no cofre da sua ferramenta) e pode ser revogada num clique. Escolha só os escopos que precisa:

| Escopo | Libera | Exige a frente |
|---|---|---|
| `projects:read` | listar e ver projetos | Vídeo 3D |
| `projects:write` | criar projeto de vídeo (gasta 1 crédito se o plano for por vídeo) | Vídeo 3D |
| `files:read` | baixar o vídeo final | Vídeo 3D |
| `events:read` | consultar eventos por cursor | Vídeo 3D |
| `radar:read` | listar produtos do Radar | Radar |
| `radar:write` | aprovar ou descartar produtos | Radar |

```bash
curl -s https://SEU-DOMINIO/api/v1/open/me -H "Authorization: Bearer ak_SUA_CHAVE"
curl -s https://SEU-DOMINIO/api/v1/open/projects -H "Authorization: Bearer ak_SUA_CHAVE" \
  -H "Content-Type: application/json" -d '{"produto":"Organizador de cabos","uso":"prender os cabos atrás da mesa","ideia":"os cabos fazem greve","tom":"caotico","formato":"9:16","duracao":30,"preset":"padrao"}'
```

Regras: a chave só vale nesta API (não abre o painel), age sempre como o seu usuário, mesmo que a conta seja de administrador, e só enxerga o que é seu. Limite de 60 pedidos por minuto por chave (`429` com `Retry-After`). `401` = chave inválida, revogada, vencida ou conta desativada; `403` = falta escopo ou o plano não inclui o recurso.

Sem webhook? `GET /events?after=<cursor>` devolve os eventos novos dos seus projetos e o próximo cursor.

## 2. Webhooks

Documentação navegável (Swagger) da API aberta e destes eventos: `/api/docs`.

Cadastre um endereço **HTTPS público** e escolha os eventos. O segredo de assinatura (`whsec_…`) aparece uma única vez. Use "Enviar teste" para ver chegando.

| Evento | Quando |
|---|---|
| `project.created` | projeto criado |
| `project.status_changed` | qualquer mudança de etapa (`data.status`, `data.previous`) |
| `script.approval_requested` | roteiro aguardando a sua aprovação |
| `video.ready` | prévia do vídeo pronta para você aprovar |
| `video.approved` / `video.rejected` | decisão sobre o vídeo |
| `production.finished` / `production.failed` | fim da produção do vídeo |
| `radar.product.approved` | você aprovou um produto do Radar |
| `plan.activated` | um plano seu foi ativado |
| `publication.published` | vídeo publicado numa rede (`data.destination`, `data.url`) |
| `publication.assisted` | postagem que espera você: Kwai, ou rascunho do TikTok na caixa do app |
| `daily.summary` | resumo do dia (hora escolhida em Integrações → Avisos; só em dia com novidade) |
| `webhook.test` | botão de teste |

Corpo (JSON): `{"id":123,"type":"video.ready","createdAt":"…","projectId":"…","data":{…}}`. **Só ids e status**: nenhum conteúdo privado viaja. Busque o resto pela API aberta usando `projectId`.

Cabeçalhos: `Arara-Event-Id` (use para ignorar repetições), `Arara-Signature: t=<unix>,v1=<hmac>`.

**Confira a assinatura**: `v1 = HMAC-SHA256(segredo, "<t>.<corpo bruto>")` em hexadecimal; recuse se `t` tiver mais de 5 minutos.

```js
// Node
const crypto = require('crypto');
function confere(segredo, cabecalho, corpoBruto) {
  const t = /t=(\d+)/.exec(cabecalho)?.[1], v1 = /v1=([a-f0-9]+)/.exec(cabecalho)?.[1];
  if (!t || !v1 || Math.abs(Date.now() / 1000 - Number(t)) > 300) return false;
  const esperado = crypto.createHmac('sha256', segredo).update(`${t}.${corpoBruto}`).digest('hex');
  return v1.length === esperado.length && crypto.timingSafeEqual(Buffer.from(v1), Buffer.from(esperado));
}
```

```python
# Python
import hmac, hashlib, re, time
def confere(segredo, cabecalho, corpo_bruto):
    t = re.search(r't=(\d+)', cabecalho); v1 = re.search(r'v1=([a-f0-9]+)', cabecalho)
    if not t or not v1 or abs(time.time() - int(t.group(1))) > 300: return False
    esperado = hmac.new(segredo.encode(), f'{t.group(1)}.{corpo_bruto}'.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(v1.group(1), esperado)
```

**Entrega:** resposta `2xx` conta como recebido. Se falhar, repetimos depois de 1 min, 5 min, 30 min, 2 h e 12 h (6 tentativas). Depois de 5 entregas seguidas falhando, ou de uma resposta `410`, o webhook é **desativado** (você vê o motivo e reativa com um clique). Eventos ficam 14 dias.

**Segurança do endereço:** só HTTPS com certificado válido; endereços que apontam para redes internas (localhost, 10.x, 192.168.x, 169.254.x…) são recusados, e conferimos de novo a cada envio. Para n8n em casa, exponha-o por um túnel HTTPS (Cloudflare Tunnel, por exemplo).

## 3. Modelos para o n8n

Em `docs/integracoes/n8n/`. No n8n: **Workflows > Importar de arquivo**.

| Arquivo | Faz |
|---|---|
| `1-video-pronto-telegram.json` | avisa no Telegram quando o vídeo fica pronto |
| `2-radar-aprovado-planilha.json` | produto aprovado no Radar vira linha no Google Sheets |
| `3-planilha-cria-video.json` | cada linha nova da planilha vira um projeto de vídeo |
| `4-video-aprovado-discord.json` | avisa no Discord quando um vídeo é aprovado |

Antes de ativar: crie a credencial **Header Auth** com `Authorization` = `Bearer ak_SUA_CHAVE` e escolha-a nos nós "HTTP Request"; troque `SEU-DOMINIO` pelo seu endereço; cole o `whsec_…` no nó "Verificar assinatura" (esse nó precisa de `NODE_FUNCTION_ALLOW_BUILTIN=crypto` no n8n) e copie a URL de produção do nó Webhook para o cadastro do webhook no Arara. Os mesmos fluxos servem de base para Zapier e Make (módulos "Webhooks" e "HTTP").
