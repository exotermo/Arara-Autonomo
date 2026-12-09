# Cloudflare Zero Trust: Pombo e Arara

Estado: autenticação Access para chamadas Arara → Pombo implementada e testada localmente com cabeçalhos fictícios; **Access e OAuth do Pombo e WEBHOOK_TEST de retorno foram validados pelo usuário; aprovação completa pelo WhatsApp ainda não foi validada**. O Pombo permanece no servidor e a API Arara no computador. Não alterar o SSH existente.

## Etapa 1: API do Pombo

Sugestão de hostname dedicado `pombo-api.xandehome.api.br` (confirmar disponibilidade no painel). Primeiro criar aplicação Access **self-hosted**, política **Service Auth** com token próprio e salvar Client ID/Client Secret em cofre; não usar Allow Everyone nem Bypass. Consultar [service tokens](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/). O Access é adicional ao OAuth2 do Pombo. Evitar publicar rota antes da proteção, validar política antes da exposição e testar negação sem token.

No servidor, conferir a rede existente sem exibir segredos:

```bash
docker network inspect messager-interface_messaging_publish --format '{{range .Containers}}{{.Name}} {{end}}'
docker inspect cloudflared --format '{{range $name, $net := .NetworkSettings.Networks}}{{$name}} {{end}}'
```

Se `cloudflared` ainda não estiver conectado, `docker network connect messager-interface_messaging_publish cloudflared` acrescenta a rede ao contêiner sem remover `cloudflared_net`; a associação manual não é persistente se o contêiner for recriado. Para persistir, adicionar a rede existente como `external` no compose do cloudflared, sem recriar a rede nem alterar a configuração original. Antes de reiniciar ou recriar, manter SSH de contingência e revisar o compose. Não modificar regras de firewall sem diagnóstico: acesso entre contêineres pela rede não exige porta nova no INPUT do host, embora regras FORWARD possam bloquear o tráfego. O conector terá acesso à rede compartilhada: revisar membros e risco.

Em Cloudflare Networking → Tunnels → MaquiavelDoPaloma → Routes → Add route → Published application, com o Access já configurado, mapear `pombo-api-maquiavel.xandehome.api.br` para `http://messaging-core:8090`. O destino é resolvido dentro do contêiner cloudflared, não no loopback do host. O usuário confirmou a rota e o acesso autenticado.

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

O callback Pombo → Arara é uma direção separada: o conector no servidor não torna o `127.0.0.1:8085` do PC acessível. É necessário conector/roteamento protegido até o Arara ou implantar o Arara junto ao servidor. A versão Pombo `5f82b0f` adiciona credenciais de Access criptografadas por webhook; o usuário confirmou a implantação e um WEBHOOK_TEST real com HTTP 202. Manter HMAC, identificação do remetente e validação de estado. Não desabilitar Access para compensar essa lacuna. O Arara aceita `WEBHOOK_TEST` v2 apenas depois de validar assinatura HMAC, timestamp, tenant e integração; registra `TESTED` sem modificar aprovações. A aprovação real de ponta a ponta continua pendente.

- [x] Usuário validou Access negado sem credenciais e API acessível com token.
- [x] Usuário validou OAuth e identidade da integração reais sem enviar mensagens.
- [ ] Persistir associação de rede de modo revisado e verificar DNS após reinício.
- [ ] Implantar painel HTTPS protegido e conferir sessão, CORS, CSP, cookies e convite.
- [ ] Definir localização e transporte do callback; testar HMAC e acesso negado.
- [ ] Testar aprovações reais quando houver contato autorizado diferente do número conectado.

## Protótipo de painel na mesma origem

Uma imagem alternativa foi construída localmente a partir do commit Pombo `11337b6`, com `VITE_MESSAGING_CORE_URL` vazio e [Nginx versionado](../../infra/pombo/dashboard.nginx.conf): `/api/` e `/v3/api-docs` são encaminhados ao `messaging-core` na rede Docker. A API e o painel passam a compartilhar a origem HTTPS do dashboard, evitando chamadas do navegador entre dois subdomínios e mantendo service tokens fora do navegador. O core ainda vê HTTP entre Nginx e core com a configuração padrão `forward-headers-strategy=none`: inclua explicitamente a origem HTTPS do dashboard em `MESSAGING_CORS_ALLOWED_ORIGINS` para evitar `403 Invalid CORS request`. Não habilite confiança irrestrita em headers encaminhados sem rever proxies confiáveis. A rota de API para o Arara permanece separada e protegida por Service Auth. O Nginx foi validado e um teste local devolveu `/healthz` OK e HTTP 401 da API sem credenciais. Teste local com POST e Origin HTTPS reproduziu HTTP 403 `Invalid CORS request` quando a origem não constava na lista permitida; é necessário validar a configuração no servidor e o login completo. Ainda faltam teste dos cookies, CF Access e reinício de rede no servidor.

Proteger previamente o hostname de dashboard com política Access humana restrita. Os serviços na rede Docker seguem acessíveis a outros contêineres com acesso à rede; isolamento de origem precisa ser revisado. Configurar `MESSAGING_DASHBOARD_SECURE_COOKIE=true` para HTTPS e avaliar impacto no acesso anterior por HTTP/SSH antes de recriar o core. Atualizar `MESSAGING_DASHBOARD_PUBLIC_URL` para a origem correta para futuros convites; Mailpit continua apenas de teste. Os tokens Access do serviço não vão para a imagem nem para JavaScript no navegador. O callback de teste foi validado; respostas de aprovação reais ainda precisam ser testadas.

### Teste interativo de Access e OAuth

Depois de confirmar o hostname exato e a política **Service Auth**, execute no computador do Arara, substituindo o endereço pelo hostname real:

```bash
python3 scripts/testar-pombo-cloudflare.py https://HOSTNAME_EXATO
```

Informe o par de credenciais Cloudflare e o par OAuth da integração Pombo quando solicitado. O script não segue redirects nem salva tokens; verifica a saúde e consulta `/api/v1/integrations/me`, sem enviar mensagens. Os valores digitados permanecem em memória durante o teste. Confirme que o hostname pertence à sua configuração antes de informar os segredos. Uma resposta 302 sem token precisa ser verificada como login Cloudflare; não é prova isolada de proteção. HTTP 200 na identidade comprova acesso de leitura, não entrega WhatsApp ou callback. Rede e credenciais reais ainda dependem de validação do operador.

O erro Cloudflare 1010 foi observado com o `User-Agent` padrão do Python. O teste e o worker agora se identificam como `Arara-Autonomo/1.0`; é necessário validar na rota real. Se persistir, inspecionar os Security Events e avaliar regra específica, sem desativar Access.


## Túnel separado para callback do Arara

Escolha do usuário: criar túnel dedicado no Fedora, sem compartilhar o token ou configurar o computador como réplica do túnel do servidor. O `cloudflared` do Fedora está em `/usr/local/bin/cloudflared`; não alterar o conector MaquiavelDoPaloma. O hostname sugerido é `arara-callback.xandehome.api.br`. Criar aplicação Access self-hosted para o hostname inteiro, com Service Auth e token próprio para o Pombo, antes de adicionar a rota pública; nunca usar Allow Everyone ou Bypass. O token do túnel e o service token são credenciais distintas.

A rota aponta para `http://127.0.0.1:18085`, onde `python3 scripts/proxy-callback-arara.py` escuta exclusivamente no loopback e encaminha apenas `POST /api/v1/pombo/webhook` para `127.0.0.1:8085`. O proxy não verifica HMAC; a API valida corpo bruto, horário, assinatura e identidades. O proxy não acessa outros hosts e descarta outros cabeçalhos. Teste de unidade cobre rotas e encaminhamento; não equivale a uma auditoria de segurança. O proxy também pode ser iniciado pelo perfil Docker `callback`; API, proxy e túnel precisam permanecer ativos.

Para teste manual, iniciar o proxy no Fedora em um terminal; em outro, executar `read -rsp 'Token do túnel dedicado: ' TUNNEL_TOKEN; echo; export TUNNEL_TOKEN; cloudflared tunnel --no-autoupdate run` e manter o terminal aberto. O token não entra nos argumentos nem no repositório; ambiente do processo continua acessível a processos autorizados do mesmo usuário. O token não deve ser compartilhado. O funcionamento completo depende de API Arara, credenciais e callback Pombo configurados; usar token de service auth próprio para o callback. As mudanças no emissor estão na branch `feature/arara-callback-access` do Pombo (commit `5f82b0f`) e foram implantadas no servidor pelo usuário. O Access é configurado pelo painel por webhook; a configuração global anterior foi removida.

- [x] Proxy de caminho restrito e testes locais.
- [x] Túnel exclusivo no Fedora e Access validados; requisição sem credenciais negada.
- [x] Usuário implantou o Pombo e configurou o service token por webhook.
- [x] Usuário informou entrega real `WEBHOOK_TEST` com HTTP 202 e estado DONE após configurar HMAC, tenant e integração.
- [ ] Testar aprovações reais com contato diferente do número conectado e tratar reconciliação e indisponibilidade.


As imagens `arara-pombo-core:5f82b0f` e `arara-pombo-dashboard:5f82b0f-cf` foram iniciadas em ambiente isolado: a migração 18 concluiu, o painel respondeu e a API exigiu autenticação. O arquivo `/tmp/pombo-atualizacao-5f82b0f.tar.gz` não contém segredos. Antes de atualizar o servidor, preservar backup do banco e das chaves, com plano de restauração; imagens antigas e sessão do WhatsApp devem ser preservadas. Este teste não comprova login real ou entrega do callback.
