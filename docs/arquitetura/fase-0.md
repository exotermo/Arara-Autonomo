# Fase 0 — fundação do ambiente

Atualizado em 09/12/2026. A fase 0 está **parcialmente concluída**. Por decisão do usuário, a criação da VM fica para uma etapa posterior; pesquisas atuais executam no host, sem acesso automatizado a contas Shopee ou TikTok Shop.

## Verificado

- CPU Xeon E5-2650 v4 com VT-x e módulos KVM carregados; `/dev/kvm` visível no host. Isso não comprova funcionamento de uma VM.
- RX 580 2048SP utilizada pelo Blender EEVEE no experimento v3. GPU permanece no host; VM proposta inicialmente sem GPU.
- 31 GiB RAM e cerca de 40 GiB livres em `/` na última medição; o usuário informou outros HDs disponíveis, mas somente `/dev/sda` apareceu em `lsblk` na consulta anterior. Verificar novamente antes de escolher armazenamento; não formatar nem particionar discos existentes.
- Java 21.0.12 Temurin instalado no SDKMAN e ativado pelo usuário com `sdk env`; `.sdkmanrc` seleciona versão no projeto. O Java global pode continuar 17. Maven, Python, Podman, Docker, Blender e FFmpeg disponíveis.
- QEMU/KVM, libvirt, virt-install e virt-manager instalados; `qemu:///session` respondeu e não listou VMs. Socket do modo de sistema não estava disponível na última verificação. Não há VM criada ou isolamento validado.
- Repositório [Arara-Autonomo](https://github.com/exotermo/Arara-Autonomo) criado e conectado via SSH; `main` e `develop` publicadas. Nome e e-mail locais configurados, Gitflow e Dependabot configurados; commits e tags locais assinados e verificados. A exigência de assinaturas no GitHub e o registro da chave como Signing key ainda não foram confirmados. A branch de trabalho pode conter commits ou tags ainda não enviados; consultar `git status -sb` e `git log`.
- Arquivos de mídia, modelos, relatórios e ambientes virtuais estão no `.gitignore`. Não foi testada restauração de backup.
- Banco PostgreSQL separado do Pombo foi criado e testado com credenciais e registros fictícios. O volume de desenvolvimento foi preservado; confira o estado atual dos contêineres antes de operar. Sua senha de inicialização não muda apenas alterando variável de ambiente; consulte [API README](../../api/README.md) antes de reutilizar.
- O usuário confirmou criação da chave YouTube e execução real de consultas; o resultado retornou dados e sem erro. O usuário autorizou uma propriedade GA4 e executou consulta real, também sem erro; os relatórios estavam vazios. Não armazenar credenciais nem o identificador da propriedade no repositório. O token OAuth é temporário e renovação automática não foi implementada.
- O Pombo existe separadamente. Há alterações locais previamente encontradas em `whatsapp-sidecar/src/inboundFilter.ts` e seu teste; preservá-las. O usuário validou WEBHOOK_TEST real com Access e HMAC; aprovações e notificações por WhatsApp real ainda não foram validadas de ponta a ponta.

Execute `./scripts/verificar-ambiente.sh` no host para atualizar o diagnóstico. O script não instala, inicia nem altera serviços; resultados dentro de sandbox podem diferir dos do host.

## Escolhas e pendências

- [x] Escolher Shopee como primeiro programa candidato e TikTok/YouTube como possíveis canais; o usuário informou que começará as contas do zero.
- [ ] Inscrever-se e obter aprovação na Shopee; confirmar regras de automação, comissões e canais aceitos antes de acessar o portal automaticamente ou gerar links. TikTok Shop fica condicionado à elegibilidade e aprovação.
- [x] Escolher nome Arara-Autonomo e criar repositório; configurar assinatura Git local e estrutura Gitflow.
- [ ] Confirmar visibilidade do repositório, Signing key cadastrada, e-mail verificado e regras de commits assinados no GitHub. Dependabot para Maven, pip, Actions e Compose está configurado, sujeito a execução efetiva no GitHub.
- [x] Instalar ferramentas de virtualização e verificar libvirt em modo de usuário.
- [ ] Criar VM e validar isolamento, rede e backup **depois das etapas priorizadas**, conforme solicitação do usuário. Escolher localização do disco e confirmar HD montado.
- [ ] Definir proteção, backup e teste de restauração do PostgreSQL e dos artefatos; os dados de teste não são produção.
- [x] Identificar o Lumi 4B do CEIA/UFG; modelo local quantizado e servidor CPU testados.
- [ ] Confirmar termos de uso comercial e avaliar qualidade, desempenho e segurança antes da produção.
- [ ] Definir e registrar nicho inicial e limites de despesas adicionais. Houve pesquisa de casa, organização e cozinha; isso ainda não é seleção definitiva do nicho.

## VM proposta — adiada

KVM/QEMU, Linux atualizado, rede controlada, conta sem privilégios e sem pastas compartilhadas, clipboard, USB, segredos de publicação ou GPU por padrão. Começar com recursos ajustados ao armazenamento real. Trocar dados por canal autenticado; downloads ficam em quarentena e não são executados automaticamente no host. Testar isolamento, reinício, backup/restauração e GPU do host antes de considerá-la pronta. VM reduz exposição, mas não elimina risco.

A ISO local `~/Downloads/debian-13.5.0-amd64-netinst.iso` teve SHA-256 coincidente com catálogo independente; sua assinatura oficial não foi verificada diretamente. Antes de instalar, conferir fonte, assinatura e atualizações. O modo de sistema libvirt e a rede devem ser configurados apenas após verificar o ambiente existente.

## Próximo passo recomendado

Prioridade atual: confirmar API e proxy no Docker, contato autorizado e teste de aprovação real pelo Pombo. Evidências de pesquisa já podem ser submetidas à API com testes reproduzíveis. Primeiro fortalecer a fila e callbacks (confirmação de entrega, reconciliação, expiração e revisão operacional), e então validar com WhatsApp real em ambiente de teste autorizado. Só depois ligar seleção automática e contas externas. Ver [planejamento](planejamento.md), [marcos](marcos.md) e [implantação](implantacao.md).
