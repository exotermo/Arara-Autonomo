# Cloudflare Zero Trust: Pombo e Arara

Estado: autenticação Access para chamadas Arara → Pombo implementada e testada localmente com cabeçalhos fictícios; **túnel, políticas, OAuth real e callback de retorno ainda não foram validados**. O Pombo permanece no servidor e a API Arara no computador. Não alterar o SSH existente.

## Etapa 1: API do Pombo

Sugestão de hostname dedicado `pombo-api.xandehome.api.br` (confirmar disponibilidade no painel). Primeiro criar aplicação Access **self-hosted**, política **Service Auth** com token próprio e salvar Client ID/Client Secret em cofre; não usar Allow Everyone nem Bypass. Consultar [service tokens](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/). O Access é adicional ao OAuth2 do Pombo. Evitar publicar rota antes da proteção, validar política antes da exposição e testar negação sem token.

No servidor, conferir a rede existente sem exibir segredos:

```bash
docker network inspect messager-interface_messaging_publish --format '{{range .Containers}}{{.Name}} {{end}}'
docker inspect cloudflared --format '{{range $name, $net := .NetworkSettings.Networks}}{{$name}} {{end}}'
```

Se `cloudflared` ainda não estiver conectado, `docker network connect messager-interface_messaging_publish cloudflared` acrescenta a rede ao contêiner sem remover `cloudflared_net`; a associação manual não é persistente se o contêiner for recriado. Para persistir, adicionar a rede existente como `external` no compose do cloudflared, sem recriar a rede nem alterar a configuração original. Antes de reiniciar ou recriar, manter SSH de contingência e revisar o compose. Não modificar regras de firewall sem diagnóstico: acesso entre contêineres pela rede não exige porta nova no INPUT do host, embora regras FORWARD possam bloquear o tráfego. O conector terá acesso à rede compartilhada: revisar membros e risco.

Em Cloudflare Networking → Tunnels → MaquiavelDoPaloma → Routes → Add route → Published application, com o Access já configurado, mapear `pombo-api.xandehome.api.br` para `http://messaging-core:8090`. O destino é resolvido dentro do contêiner cloudflared, não no loopback do host. Validar DNS, portas e rede; esta rota ainda não está criada.

No terminal de teste privado: ler os dois valores sem eco, exportar apenas no processo local e chamar HTTPS. Esperar negação sem Access e 200 para `/actuator/health` com Access. Não copiar respostas autenticadas contendo dados ou credenciais para conversas.

```bash
read -rsp 'Cloudflare Access client ID: ' POMBO_CF_ACCESS_CLIENT_ID; echo
read -rsp 'Cloudflare Access client secret: ' POMBO_CF_ACCESS_CLIENT_SECRET; echo
export POMBO_CF_ACCESS_CLIENT_ID POMBO_CF_ACCESS_CLIENT_SECRET
curl -sS -o /dev/null -w 'Sem token: HTTP %{http_code}\n' https://pombo-api.xandehome.api.br/actuator/health
curl -sS -o /dev/null -w 'Com token: HTTP %{http_code}\n' \
  -H "CF-Access-Client-Id: $POMBO_CF_ACCESS_CLIENT_ID" \
  -H "CF-Access-Client-Secret: $POMBO_CF_ACCESS_CLIENT_SECRET" \
  https://pombo-api.xandehome.api.br/actuator/health
```

Uma resposta 302 pode ser a página de login do Access; não conta como acesso negado validado sem verificar o destino. Nunca imprimir cabeçalhos de autorização. O teste não comprova funcionamento OAuth ou envio. O Arara aceita os campos `POMBO_CF_ACCESS_CLIENT_ID` e `POMBO_CF_ACCESS_CLIENT_SECRET` opcionalmente juntos, somente para `POMBO_BASE_URL` HTTPS; envia-os em OAuth e mensagens, além do OAuth próprio do Pombo. O worker permanece desligado por padrão.

## Painel e retorno

O painel construído atualmente usa `http://127.0.0.1:18090` no navegador e funciona pelo túnel SSH. Não publicar essa imagem como dashboard remoto: a URL aponta para o computador do visitante. Precisamos definir origem HTTPS, reconstruir o painel e configurar CSP, CORS, cookies seguros, URL de convite e Access humano; preferir mesma origem via proxy com rotas limitadas, evitando expor token de serviço ao navegador. Preservar o acesso atual até validar o novo.

O callback Pombo → Arara é uma direção separada: o conector no servidor não torna o `127.0.0.1:8085` do PC acessível. É necessário conector/roteamento protegido até o Arara ou implantar o Arara junto ao servidor. O emissor de callback do Pombo atual não adiciona cabeçalhos de Access; precisa de adaptação segura específica por destino ou outra solução autenticada. Manter HMAC, identificação do remetente e validação de estado. Não desabilitar Access para compensar essa lacuna. O Pombo envia evento de teste `WEBHOOK_TEST`, mas o Arara atual aceita somente `MESSAGE_RECEIVED`; teste genérico pode ser recusado até implementar teste compatível.

- [ ] Provisionar Access e rota API com política de máquina; testar sem e com credenciais.
- [ ] Testar OAuth e autorização reais sem enviar mensagens; validar a integração do Pombo.
- [ ] Persistir associação de rede de modo revisado e verificar DNS após reinício.
- [ ] Implantar painel HTTPS protegido e conferir sessão, CORS, CSP, cookies e convite.
- [ ] Definir localização e transporte do callback; testar HMAC e acesso negado.
- [ ] Testar aprovações reais quando houver contato autorizado diferente do número conectado.
