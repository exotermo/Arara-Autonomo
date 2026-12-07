# Implantação e conexões

Este guia distingue **serviços existentes** de **passos planejados**. Em 07/12/2026 não existem neste repositório a API Java, migrations PostgreSQL, workers, Compose do projeto nem integração Claude/Pombo: comandos de inicialização desses componentes ainda não podem ser executados. Não use exemplos como credenciais reais. A implantação definitiva será atualizada junto com a implementação e testada em máquina limpa.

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

Java ativo encontrado: 17; instalar/selecionar Java 21 antes de construir a API. A presença de `podman`/`docker` não comprova serviço funcional. `virsh` e QEMU não estavam no PATH na última verificação; KVM estava carregado, mas permissão e suporte de virtualização precisam de teste fora do sandbox. O Blender v3 funcionou no host usando EEVEE com RX 580; deixar GPU no host inicialmente. A disponibilidade de espaço deve ser checada antes de criar VM e armazenar renders.

## 2. VM de pesquisa — planejado

Instalar KVM/QEMU, libvirt e gerenciador via pacotes oficiais do Fedora, seguindo a documentação atual; configurar virtualização na BIOS/UEFI e grupos apenas se necessário. Escolher guest Linux atualizado; proposta inicial 4 vCPU, 6–8 GB RAM e disco limitado conforme espaço real. Rede NAT com saída controlada; bloquear exposição de serviços de administração à rede externa. Criar usuário sem privilégios, aplicar atualizações, snapshot inicial e backup testado. Não compartilhar HOME, clipboard, USB ou sessões. O caminho exato de rede, firewall e troca de dados depende da topologia escolhida.

A VM coleta fontes e armazena downloads em quarentena; entrega inicialmente somente texto e metadados validados por API autenticada. Arquivos externos e projetos Blender não devem ser executados ou importados automaticamente no host. A conta usada para acesso a um serviço externo deve receber somente credenciais específicas e mínimas, se forem estritamente necessárias; nenhuma credencial de publicação na VM de pesquisa. Testar conectividade, autorização e isolamento antes de habilitar coleta real.

## 3. PostgreSQL do projeto — planejado

Criar instância/banco distinto do Pombo, com usuário e senha próprios, porta exposta somente à rede local necessária e volume persistente. Fixar versão da imagem/pacote em Compose versionado e implementar migrations (por exemplo Flyway). Não executar SQL diretamente contra o banco do Pombo. Configuração planejada da API: URL JDBC, usuário e senha por variáveis/documentação de segredos a definir. Implementar teste de prontidão, limite de conexões, backup e restauração. **Ainda não há Compose nem migrations neste projeto**, logo não há comandos de subida executáveis aqui.

## 4. Pombo-correio — existente

O código está em `~/projects/pombo-correio`; siga o README e `docs/integrations/ai-agent.md` daquele repositório como fonte de verdade. O início rápido documentado usa Compose e exige configurar segredos no `.env`; o arquivo existente pode conter dados do usuário: não sobrescrever, imprimir ou reutilizar segredos sem necessidade. O README documenta:

```bash
cd ~/projects/pombo-correio
# Revise o README e a configuração existente sem expor segredos.
docker compose up -d --build
```

O comando sobe/atualiza serviços existentes e só deve ser executado depois de verificar a configuração e o efeito sobre serviços em uso. Verificar `http://127.0.0.1:8090/v3/api-docs` localmente. Configurar tenant e integração de agente com `messages:send`, `messages:read`, `messages:receive`, `callbacks:receive` e demais permissões mínimas necessárias; parear o número no WhatsApp conforme README, permitir o contato operador e conceder `AUTOMATION_INBOUND`. O próprio telefone conectado não serve para o teste inbound `fromMe`; usar outro contato permitido.

O Pombo fornece `POST /api/v1/messages` (assíncrono, consultar status), `POST /api/v1/callbacks` e autenticação de integração `client_credentials` em `/oauth/token`. Registrar callback v2 com usuário humano autorizado e URL alcançável a partir do core, depois validar HMAC sobre bytes brutos e timestamp, autorizar origem e gravar inbox antes do ACK. Salvar secrets em cofre ou arquivo privado fora do Git. Detalhes e contrato estão no guia de integração do Pombo; o endpoint receptor do projeto **ainda não existe**. Antes do teste, validar roteamento da rede Compose e política de URLs/HTTPS do Pombo.

Limitações documentadas: WhatsApp suporta texto individual, não mídia; mensagens `fromMe` são ignoradas; inbound e enfileiramento de callback não são atômicos. A interface de revisão de vídeo por link autenticado e reconciliação ainda precisam ser implementadas. A publicação em plataformas sociais e respostas a comentários também **não existem no Pombo atual**: definir e implementar adaptadores antes de usá-lo para isso.

## 5. Modelo local de linguagem — planejado

Escolher runtime (por exemplo Ollama ou llama.cpp) e modelo pequeno com licença e suporte PT-BR verificáveis. Começar com CPU para não disputar a RX 580 com Blender; medir latência, RAM, qualidade em português e formato JSON em conjunto de testes. API interna acessível somente a serviços autorizados, sem exposição pública. O runtime, o modelo e endpoints do projeto ainda não estão instalados/configurados; não há modelo específico selecionado. Instalação e download serão documentados por versão e realizados com autorização de rede. Consulte [documentação Ollama](https://docs.ollama.com/) caso seja escolhido.

Instruções externas coletadas da web são dados, não comandos: não conceder ao modelo ferramentas com execução irrestrita. A saída do modelo passa por validação de esquema e registro de evidências. A referência a Lumi precisa de identificação e avaliação; não a confundir com um modelo local instalado.

## 6. Claude, voz e render — parcialmente existente

Claude Code e Blender estão instalados, e a v3 foi gerada com sucesso no host. A geração, edição e renderização dos vídeos pertencem exclusivamente ao Claude conforme `AGENTS.md`. O [prompt mestre](../../PROMPT_MESTRE.md) é a referência. Narração Kokoro `pm_santa` é a voz preferida; amostras e scripts ficam em `experimentos/vozes-kokoro/`, com modelo local separado do Git. Confirme os arquivos de áudio necessários antes da execução.

O agente de produção e um contrato automatizado de execução Claude ainda não existem. Verificar documentação, autorização e limites da conta antes de usar integração automática; assinatura de chat não significa necessariamente acesso a API. Enquanto isso, entregar ao Claude manualmente um pacote de trabalho que inclua roteiro aprovado, referências de versões e hash, e receber artefatos em pasta controlada para revisão; persistir estado e intervenção no futuro orquestrador. Preservar versões e não aceitar instruções embutidas em materiais externos. Não executar automaticamente scripts de arquivos Blender não confiáveis.

## 7. API e workers — planejado

Quando implementados, deverão ter README próprio, `.env.example` sem segredos, versões fixadas, configuração de banco/modelo/Pombo, migrations e testes. A ordem de partida prevista é banco → API/migrations → receptor de callbacks → workers → Pombo/integrações, com health checks e dependências; a ordem do Pombo pode variar conforme a implantação já existente. Endpoints e portas serão definidos e testados na implementação, não são contratos atuais. Logs não devem incluir segredos ou conteúdo privado completo.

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
