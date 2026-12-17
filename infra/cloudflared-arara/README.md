# Arara · publicação do painel pelo túnel

Use o túnel dedicado do PC que já atende o [callback do Pombo](../../docs/arquitetura/cloudflare-pombo.md). Acrescente uma rota para um hostname exclusivo do painel. Preserve o hostname, o destino HTTP em `127.0.0.1:18085` e a política Access do callback. O conector usa a rede do host e a configuração remota. Não publique as portas 8085 ou 18085, não abra portas no roteador e não use um hostname curinga.

## 1. Preparar o PC

Na raiz do repositório, substitua `<DOMINIO_DO_PAINEL>` pelo nome DNS completo em todos os passos. No arquivo local de ambiente da raiz, ajuste estas linhas. Preserve outras origens necessárias para desenvolvimento.

```dotenv
ARARA_PUBLIC_URL=https://<DOMINIO_DO_PAINEL>
ARARA_ALLOWED_ORIGINS=https://<DOMINIO_DO_PAINEL>,https://127.0.0.1:8443,http://127.0.0.1:5173,http://localhost:5173
ARARA_COOKIE_SECURE=true
```

Use a URL sem barra final, porta ou fragmento. Em desenvolvimento só local, mantenha a URL pública vazia. A opção de cookie seguro exige HTTPS para o painel.

```bash
dominio='<DOMINIO_DO_PAINEL>'
infra/edge/gerar-certificados.sh "$dominio" --renovar
openssl verify -CAfile infra/edge/certs/ca.crt -verify_hostname "$dominio" infra/edge/certs/servidor.crt
docker compose -p arara-dev up -d --no-deps --wait api
docker compose -p arara-dev up -d --no-deps --force-recreate --wait edge
curl -fsSI --cacert infra/edge/certs/ca.crt --resolve "$dominio:8443:127.0.0.1" "https://$dominio:8443/"
```

A renovação conserva a CA local e reemite o certificado do servidor com o domínio, localhost e 127.0.0.1. Recrie a borda após a troca dos arquivos. A API precisa receber a nova URL para gerar links e avisar o Mercado Pago. O banco deve estar ativo.

O Compose do conector monta **somente o certificado público da CA** em `/etc/cloudflared/arara-ca.crt`. Aplique a nova montagem antes de cadastrar a rota. No primeiro uso, recriar o único conector pode interromper brevemente o callback. Faça isso em janela tranquila, confira que voltou a Healthy e mantenha as rotas existentes. Não troque credenciais, não mostre a configuração expandida e não monte a pasta de chaves.

```bash
docker compose -f infra/cloudflared-arara/compose.yaml up -d --no-deps cloudflared
docker compose -f infra/cloudflared-arara/compose.yaml ps
```

## 2. Cloudflare

1. Em [Networking → Tunnels](https://dash.cloudflare.com/), escolha o túnel dedicado do Arara no PC. Em **Routes → Add route → Published application**, crie uma entrada nova.
2. Em **Hostname**, separe o subdomínio e a zona de `<DOMINIO_DO_PAINEL>`. Deixe **Path** vazio. Selecione **HTTPS** e informe `127.0.0.1:8443` como destino.
3. Em **Additional application settings → TLS**, preencha **Origin Server Name** com `<DOMINIO_DO_PAINEL>` e **CA Pool** com `/etc/cloudflared/arara-ca.crt`. Deixe **Disable TLS certificate verification** desligado. O nome valida o SAN e a CA valida a assinatura. Em **HTTP**, deixe **HTTP Host Header** vazio para preservar o domínio.
4. Clique em **Add route** ou **Save changes**. Confira o registro DNS com proxy do novo hostname. Se não houver redirecionamento HTTPS, use uma regra de redirecionamento 301 limitada ao HTTP desse hostname, preservando caminho e consulta. Não aplique regras globais à zona. Não coloque o webhook atrás de login Access ou desafio interativo.

[Publicação de aplicações](https://developers.cloudflare.com/tunnel/get-started/) e [parâmetros TLS da origem](https://developers.cloudflare.com/tunnel/reference/origin-parameters/).

## 3. Mercado Pago

1. Em **Suas integrações → aplicação do Arara → Webhooks → Configurar notificações**, selecione **URL modo produção** e informe `https://<DOMINIO_DO_PAINEL>/api/v1/public/mercadopago/webhook`.
2. Marque **Pagamentos**, salve e use **Simular**. Guarde a assinatura secreta apenas na configuração privada da API (`ARARA_MP_WEBHOOK_SECRET`). Se alterá-la, recrie a API. Use credenciais e URL de teste separadas para a homologação.
3. Confirme o POST com resposta 200. No Pix, `MercadoPago.java` usa `ARARA_PUBLIC_URL` em `notification_url`. Este fluxo acompanha o pedido no painel e não define `back_urls`. O recebimento de um POST vazio comprova o transporte, não a liquidação de um pagamento.

[Configuração de webhooks do Mercado Pago](https://www.mercadopago.com.br/developers/pt/docs/links-and-debts/additional-content/your-integrations/notifications/webhooks?scope=prod).

## 4. Manutenção mesmo com o PC desligado

[Custom Errors](https://developers.cloudflare.com/rules/custom-errors/) requer plano pago. Na zona do painel, abra **Rules → Overview → Create rule → Custom Error Rule**. Nomeie a regra “Arara indisponível”, selecione **Custom filter expression** e edite a expressão abaixo com o hostname real.

```text
(http.host eq "<DOMINIO_DO_PAINEL>" and http.request.method eq "GET"
 and not starts_with(http.request.uri.path, "/api/")
 and any(http.request.headers["accept"][*] contains "text/html")
 and http.response.code in {502 503 504 520 521 522 523 524 525 526 530})
```

Em **Deliver a custom error response → HTML response**, cole todo o [HTML local](manutencao.html), defina **Response code** como **503** e clique em **Deploy**. A cópia fica na Cloudflare, sem recursos externos. O filtro preserva a API e os POSTs do Mercado Pago. Inclua o 530 para erros de resolução do túnel, como o 1033 quando não há conector saudável. Teste em hostname de homologação com origem inacessível, sem parar o conector compartilhado. Confira separadamente o cenário de túnel offline antes do lançamento.

[Passos para criar a regra](https://developers.cloudflare.com/rules/custom-errors/create-rules/) · [Erro 1033](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1033/).

## 5. Conferência

- A borda usa a rede do host para evitar que o NAT troque o IP do conector pelo gateway Docker. O único listener é 127.0.0.1. Só esse endereço pode informar `CF-Connecting-IP`. O host e processos com acesso ao seu loopback são parte da fronteira de confiança. Não instale outro proxy que repasse cabeçalhos arbitrários para essa porta. Mantenha o cabeçalho de IP original habilitado na Cloudflare.
- Para diagnosticar, rode os comandos abaixo na raiz. Os logs temporários contêm IP, origem, status e limite. Desligue-os ao terminar. Aguarde 30 segundos entre execuções para recompor o limite de login.
- O teste de logout sem sessão usa o mesmo construtor de cookie do login. A borda substitui o protocolo por HTTPS, preserva Host e recria os cabeçalhos de IP. O navegador recebe Secure, HttpOnly e SameSite=Strict. O HSTS só aparece com o hostname público.

```bash
ARARA_EDGE_LOG_IP=1 docker compose -p arara-dev up -d --no-deps --wait edge
scripts/testar-tunel-painel.sh "$dominio"
docker logs --since 1m arara-dev-edge-1 2>&1 | grep '^ip=' | tail -20
ARARA_EDGE_LOG_IP=0 docker compose -p arara-dev up -d --no-deps --wait edge
```

Espere 429 para 192.0.2.11 e 200 para 192.0.2.12. A origem 127.0.0.2 deve aparecer com seu próprio IP. De outra rede, verifique também a publicação, mantendo as rotas restritas em 404.

```bash
curl -fsSI "https://$dominio/"
curl -fsS -H 'Content-Type: application/json' -d '{}' "https://$dominio/api/v1/public/mercadopago/webhook"
for rota in admin/invites pombo/webhook production-packages/x; do
  curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://$dominio/api/v1/$rota"
done
```

Para retirar o painel do ar, exclua apenas a nova rota e o registro DNS correspondente. Preserve o conector e a rota de callback.
