# Implantação e conexões

Este guia distingue **serviços existentes** de **passos planejados**. Em 10/12/2026 existem API Java, migrations PostgreSQL, Compose, worker e integração Pombo em protótipo. Além dos testes simulados, o usuário confirmou um WEBHOOK_TEST real com HTTP 202; Claude e WhatsApp real ainda não estão integrados de ponta a ponta. Não use exemplos como credenciais reais. A implantação definitiva será atualizada junto com a implementação e testada em máquina limpa.

## 1. Inventário e pré-requisitos

Verificar sem mudar o sistema:

```bash
java -version
mvn -version
python3 --version
podman --version
blender --version
ffmpeg -version
command -v virsh
command -v qemu-system-x86_64
```

Java 21 já está instalado via SDKMAN; rode `sdk env` na raiz para selecioná-lo no shell antes de construir a API. Docker foi usado no teste PostgreSQL. `virsh` e QEMU foram encontrados após a instalação; `qemu:///session` respondeu, mas ainda não foi criada uma VM nem testada a rede ou o isolamento. O Blender v3 funcionou no host usando EEVEE com RX 580; deixar GPU no host inicialmente. A disponibilidade de espaço deve ser checada antes de criar VM e armazenar renders.

## 2. VM de pesquisa — planejado

KVM/QEMU, libvirt e gerenciador já foram instalados; configurar virtualização na BIOS/UEFI e grupos apenas se necessário. Escolher guest Linux atualizado; proposta inicial 4 vCPU, 6–8 GB RAM e disco limitado conforme espaço real. Rede NAT com saída controlada; bloquear exposição de serviços de administração à rede externa. Criar usuário sem privilégios, aplicar atualizações, snapshot inicial e backup testado. Não compartilhar HOME, clipboard, USB ou sessões. O caminho exato de rede, firewall e troca de dados depende da topologia escolhida.

A VM coleta fontes e armazena downloads em quarentena; entrega inicialmente somente texto e metadados validados por API autenticada. Arquivos externos e projetos Blender não devem ser executados ou importados automaticamente no host. A conta usada para acesso a um serviço externo deve receber somente credenciais específicas e mínimas, se forem estritamente necessárias; nenhuma credencial de publicação na VM de pesquisa. Testar conectividade, autorização e isolamento antes de habilitar coleta real.

## 3. PostgreSQL do projeto — protótipo

Há instância de teste separada do Pombo, com porta local e volume próprio, Compose versionado e migrations Flyway. Para uso real, configurar usuário e senha exclusivos e validar backup e restauração. Não executar SQL diretamente contra o banco do Pombo. A API usa URL JDBC, usuário e senha por variáveis de ambiente; falta definir o armazenamento de segredos para produção. A API já verifica o banco em `/healthz`; faltam limites operacionais e backup/restauração do banco Arara. O Compose e as migrations até V8 estão implementados; instruções e restrições do volume de teste estão em [API README](../../api/README.md).

## 4. Pombo-correio — existente

O código está em `~/projects/pombo-correio`; siga o README e `docs/integrations/ai-agent.md` daquele repositório como fonte de verdade. O início rápido documentado usa Compose e exige configurar segredos no `.env`; o arquivo existente pode conter dados do usuário: não sobrescrever, imprimir ou reutilizar segredos sem necessidade. O README documenta:

```bash
cd ~/projects/pombo-correio
# Revise o README e a configuração existente sem expor segredos.
docker compose up -d --build
```

O comando sobe/atualiza serviços existentes e só deve ser executado depois de verificar a configuração e o efeito sobre serviços em uso. Verificar `http://127.0.0.1:8090/v3/api-docs` localmente. Configurar tenant e integração de agente com `messages:send`, `messages:read`, `messages:receive`, `callbacks:receive` e demais permissões mínimas necessárias; parear o número no WhatsApp conforme README, permitir o contato operador e conceder `AUTOMATION_INBOUND`. Para a conversa consigo mesmo, use o sidecar Pombo do commit `8bfb11a` (tag `piloto-aprovacao-chat-proprio-v1`) e defina `WHATSAPP_SELF_APPROVAL_CHANNEL_ID` com o UUID do canal. A opção vem desligada. O operador envia como mensagem de texto separada `APROVAR <UUID>` ou `REJEITAR <UUID>`. O piloto confirmou a aprovação de tema.

O Pombo fornece `POST /api/v1/messages` (assíncrono, consultar status), `POST /api/v1/callbacks` e autenticação de integração `client_credentials` em `/oauth/token`. Registrar callback v2 com usuário humano autorizado e URL alcançável a partir do core, depois validar HMAC sobre bytes brutos e timestamp, autorizar origem e gravar inbox antes do ACK. Salvar secrets em cofre ou arquivo privado fora do Git. Detalhes e contrato estão no guia de integração do Pombo; o endpoint receptor foi validado com eventos simulados e WEBHOOK_TEST real; a aprovação real de tema também foi confirmada. Antes do teste, validar roteamento da rede Compose e política de URLs/HTTPS do Pombo.

Limitações documentadas: WhatsApp suporta texto individual, não mídia; o filtro de mensagens próprias admite comandos de decisão na conversa consigo mesmo apenas no canal configurado; inbound e enfileiramento de callback não são atômicos. A interface de revisão de vídeo por link autenticado e reconciliação ainda precisam ser implementadas. A publicação em plataformas sociais e respostas a comentários também **não existem no Pombo atual**: definir e implementar adaptadores antes de usá-lo para isso.

## 5. Modelo local de linguagem — integrado para testes

O runtime local é o llama.cpp com Lumi 4B quantizado, inicialmente em CPU. A instalação, autenticação, execução e limitações estão em [Lumi local](lumi.md). Antes de produção comercial, confirmar a licença do modelo e implementar retenção e exclusão das evidências.

Instruções externas coletadas da web são dados, não comandos: o modelo não recebe ferramentas; sua saída passa por validação e revisão humana.

## 6. Claude, voz e render — parcialmente existente

Claude Code e Blender estão instalados, e a v3 foi gerada com sucesso no host. A geração, edição e renderização dos vídeos pertencem exclusivamente ao Claude conforme `AGENTS.md`. O [prompt mestre](../../PROMPT_MESTRE.md) é a referência. Narração Kokoro `pm_santa` é a voz preferida; amostras e scripts ficam em `experimentos/vozes-kokoro/`, com modelo local separado do Git. Confirme os arquivos de áudio necessários antes da execução.

O worker audiovisual roda no Fedora, fora do Compose, com acesso ao Blender, à GPU e ao Kokoro locais. O contrato 0.2 e a unidade opcional `systemd --user` estão em `producao-audiovisual/` na branch `feature/producao-audiovisual`. Configure o token Bearer do worker em `~/.config/arara/audiovisual.env` com modo 600. A unidade está documentada e sua instalação requer autorização do operador.

Para o piloto, suba a API do marco 031, confirme `GET /healthz` e submeta um roteiro após aprovar o link. Com a decisão humana registrada, execute um ciclo do worker no host. Confira o resultado na resposta da API e os artefatos locais em `~/arara-producao/<id>-v<versão>/saida/`. O worker usa o modelo local de autenticação da API. A validação conjunta desse percurso ainda está pendente. Consulte o [contrato HTTP da API](../../api/README.md#produção-audiovisual-contrato-0102).

## 7. API e workers — protótipo

A API e o worker já têm READMEs, migrations e testes. Há `.env.example` para o Compose; a configuração de produção segura ainda precisa ser definida. A ordem de partida prevista é banco → API/migrations → receptor de callbacks → workers → Pombo/integrações, com health checks e dependências; a ordem do Pombo pode variar conforme a implantação já existente. Endpoints locais e porta 8085 estão descritos no README da API; não exponha essa configuração de desenvolvimento publicamente. Logs não devem incluir segredos ou conteúdo privado completo.

O worker de publicação será acoplado ao Pombo por contrato ainda a definir, com chamadas por pacote imutável aprovado, ID de operação, consulta de status e reconciliação. Browser automation pode ser avaliada por plataforma conforme termos e preferências do usuário; login, MFA e desafios pedem intervenção humana. O adaptador nunca deve reenviar em estado remoto desconhecido sem reconciliação ou revisão.

## 8. Como validar conexões quando implementadas

1. Com a API e o banco saudáveis, criar tema de teste e confirmar gravação e job único.
2. Enviar proposta pelo Pombo para contato autorizado; conferir `QUEUED` e depois `SENT`, sem tratar `202` como entrega.
3. Responder com `APROVAR <id>` de outro número permitido. Confirmar assinatura v2, inbox, autor, versão, decisão única e transição. Repetir o evento e confirmar ausência de duplicação.
4. Enviar rejeição, aprovação expirada, autor não autorizado e assinatura inválida; nenhuma deve fazer o projeto avançar.
5. Simular queda do worker, perda de callback e recuperação; verificar reconciliação e observabilidade.
6. Com provedores simulados, testar pacote de publicação aprovado, falha de rede após envio e confirmação por plataforma, sem publicação real. Publicação real somente depois da aprovação por WhatsApp e validação do conector.

## Referências

- [Fluxo Mermaid](fluxo.mmd) e [plano com checklist](planejamento.md).
- Guia local Pombo: `~/projects/pombo-correio/docs/integrations/ai-agent.md`.
- [Documentação QEMU sobre GPU virtual](https://www.qemu.org/docs/master/system/devices/virtio/virtio-gpu.html).
- [Manual Blender: GPU e Cycles](https://docs.blender.org/manual/en/5.1/render/cycles/gpu_rendering.html).


## Conectividade escolhida: Cloudflare Zero Trust

Decisão do usuário em 08/12/2026: utilizar Cloudflare Zero Trust para conectar o Arara e o Pombo. O servidor MaquiavelDoPaloma já executa um conector cloudflared em rede Docker própria, com rota SSH existente; preservar o túnel, firewall e serviços existentes. O Pombo está no servidor e o Arara inicialmente no computador do usuário.

A conexão deve considerar os dois sentidos: Arara → API Pombo para OAuth e envio; Pombo → callback da API Arara para respostas. O `127.0.0.1` de cada máquina ou contêiner é distinto; um túnel de acesso ao Pombo não publica automaticamente o callback no computador. O túnel dedicado, o proxy local e o Access foram configurados; o usuário confirmou WEBHOOK_TEST real. A aprovação WhatsApp de ponta a ponta continua pendente. Não expor indiscriminadamente banco, dashboard ou webhook.

Para rotas HTTP protegidas pelo Cloudflare Access, avaliar autenticação serviço a serviço por [service tokens](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/) e escopos de menor privilégio. A API Arara suporta cabeçalhos de Cloudflare Access; o Pombo foi atualizado para configurar credenciais Access por callback. Ambos os sentidos foram testados pelo usuário. A proteção Cloudflare não substitui OAuth do Pombo nem HMAC do webhook Arara.

- [x] Preferência Cloudflare Zero Trust registrada; servidor já possui túnel SSH.
- [x] Definir e validar rotas e alcance de rede nos dois sentidos, sem alterar a rota SSH existente.
- [x] Implementar autenticação serviço a serviço e testar acesso permitido e negado; revisar armazenamento e rotação operacional para produção.
- [x] Validar WEBHOOK_TEST assinado ponta a ponta; manter envio desativado fora dos testes controlados enquanto houver pendências operacionais.
