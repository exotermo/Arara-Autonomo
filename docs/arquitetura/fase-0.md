# Fase 0 — fundação do ambiente

Atualizado em 07/12/2026. Este arquivo registra o que foi verificado e o que falta; não representa uma VM já criada.

## Verificado

- CPU Xeon E5-2650 v4 com VT-x; módulos `kvm` e `kvm_intel` carregados. `/dev/kvm` visível no host. Isso ainda não comprova uma VM funcional.
- GPU Radeon RX 580 2048SP no host, usada na renderização da v3; `/dev/dri/renderD128` visível. GPU continua no host; VM inicial não recebe GPU.
- 31 GiB RAM e cerca de 40 GiB livres na partição `/` no momento da verificação; valores variam. Trabalhar com disco virtual pequeno e monitorar antes de baixar imagens ou renderizar.
- Java 21.0.12 Temurin já instalado no SDKMAN; Java 17 segue como padrão do usuário. `.sdkmanrc` fixa a escolha deste projeto sem alterar a versão global. Para ativar no shell, use `sdk env` na raiz caso SDKMAN esteja carregado; confirme com `java -version` e `mvn -version`.
- Maven, Python, Podman, Docker, Blender e FFmpeg presentes. QEMU, virsh, virt-install e virt-manager não estavam no PATH. O comando `docker compose ps` não conseguiu acessar o socket no sandbox; isso não comprova que o daemon esteja parado no host.
- O repositório ainda não possui commit nem remoto. Mídia de referência, saídas, modelos e ambientes Python estão ignorados pelo Git. Não foi criada conta/repositório remoto nem publicada mídia.
- Há alterações locais em `~/projects/pombo-correio/whatsapp-sidecar/src/inboundFilter.ts` e seu teste; preservá-las.

Execute `./scripts/verificar-ambiente.sh` no host para atualizar o diagnóstico. O script não instala, inicia nem altera serviços; resultados dentro de sandbox podem diferir dos do host.

## Pendente: pacotes de virtualização

No Fedora, é possível instalar a pilha QEMU/KVM e libvirt pelo gerenciador oficial. Esta etapa exige senha administrativa e não foi executada. No terminal do host:

```bash
sudo dnf install qemu-kvm libvirt virt-install virt-manager
```

Revise os pacotes e espaço antes de confirmar. Depois verifique `virsh --version`, `virt-install --version`, `qemu-system-x86_64 --version` e o serviço libvirt disponível no host. A criação e configuração da rede da VM dependem de examinar a instalação efetiva; não presumir que uma rede NAT existente seja privada ou esteja pronta para produção. Ver [Fedora Developer Portal](https://developer.fedoraproject.org/tools/virtualization/installing-libvirt-and-virt-install-on-fedora-linux.html).

## VM proposta, ainda não criada

- KVM/QEMU, Linux convidado atualizado, 4 vCPUs, 6–8 GiB de RAM e disco limitado após conferir o espaço disponível. Alocar disco conforme necessidade e evitar supercomprometer a partição quase cheia.
- Pesquisa em rede NAT e filtragem de saída a implementar e testar; não compartilhar HOME, pastas, clipboard, dispositivos, sessões ou credenciais de publicação.
- Troca inicial por dados estruturados e autenticados; downloads permanecem em quarentena, não são automaticamente abertos no host. VM não garante isolamento absoluto.
- Escolher imagem oficial e validar checksum/assinatura conforme instruções do fornecedor antes de instalar. Criar snapshot e backup após configuração e testar restauração. Nenhuma imagem foi baixada.
- Testes de aceite: guest sem acesso aos diretórios pessoais ou credenciais, rede e separação de serviços verificadas, desligamento/reinício e restore, GPU ainda funcional no host para Blender.

## Decisões e próximos passos

- [ ] Definir programa afiliado e nicho do piloto.
- [ ] Identificar qual Lumi e como poderá ser integrado.
- [ ] Definir nome/visibilidade do repositório; configurar identidade Git sem inferir nome ou e-mail. Ferramenta `gh` não foi encontrada; autenticação SSH não cria repositórios por si só.
- [ ] Instalar ferramentas de virtualização e verificar serviço libvirt; depois escolher imagem e criar VM.
- [ ] Definir acesso PostgreSQL separado do Pombo e versão; ainda não instalado/configurado para este projeto.
- [ ] Fazer backup do estado útil do projeto e testar restauração antes de depender dele.

Detalhes e testes de fase posteriores: [planejamento](planejamento.md) e [implantação](implantacao.md).

## Atualização após instalação

- Usuário confirmou Java 21 ativo com `sdk env` e instalou QEMU/KVM, libvirt, virt-install e virt-manager. Verificados no host: virsh 12.0.0, virt-install 5.1.0 e QEMU 10.2.2.
- `qemu:///session` respondeu e não listou VMs. O modo de sistema não respondeu porque o socket `virtqemud-sock` não estava disponível; não foi habilitado serviço de sistema nem alterada rede global.
- A ISO existente `~/Downloads/debian-13.5.0-amd64-netinst.iso` tem SHA-256 `95838884f5ea6c82421dfe6baaa5a639dbbe6756c1e380f9fe7a7cb0c1949d2a`, coincidente com o [catálogo independente linux.wtf](https://linux.wtf/distributions/debian?history_page=1), que relata conferência contra fonte oficial. A assinatura oficial não foi verificada diretamente; a imagem é antiga e deverá receber atualizações após instalação.
- `lsblk` mostrou apenas `/dev/sda` e sua partição Fedora montada; outros HDs citados não estavam visíveis na consulta. Aguardando escolha de diretório para o disco da VM. Não formatar, particionar ou montar discos sem identificá-los.
