# ArtCraft Studio e FilmCraft — avaliação prática (2026-12-09)

Fontes consultadas: https://getartcraft.com/, https://getartcraft.com/apps/filmcraft,
https://github.com/storytold/artcraft, https://github.com/storytold/filmcraft (README, LICENSE,
releases, `docs/agents.md`, `docs/control-protocol.md`, `docs/project-files.md`).

## Resumo

| | ArtCraft Studio | FilmCraft |
|---|---|---|
| Função | Geração de imagem/vídeo com modelos de IA | Editor de vídeo não linear (timeline) |
| Versão | 0.41.1 (2026-11-07) | 0.21.1, marcado "In development" |
| Licença do código | MIT / Apache-2.0 | MIT / Apache-2.0 |
| Linux | sim | sim: tarball, AppImage, .deb, .rpm, Flatpak, pacote Arch |
| Roda local? | Não: os modelos são de nuvem (Kling, Veo, Sora…) e exigem conta e créditos | Sim, 100 % local |
| Automação | — (não testado) | **CLI headless + JSONL + MCP: testado e funcionando** |
| Instalado aqui | **não** | sim, em `~/.local/opt/craft/filmcraft-0.21.1/` (224 MB) |
| Usado na esteira | não | backend opcional de montagem (`esteira/montagem.py`) |

**ArtCraft Studio** não foi instalado nem usado. Gerar com ele exige login e créditos pagos, e o
pedido proíbe habilitar serviço pago sem autorização específica. Além disso, os modelos de nuvem
não manteriam o estilo e o personagem da v3. Fica documentado como opção futura, a depender de
aprovação.

## FilmCraft: o que foi testado de verdade

Instalação, reversível e sem sudo:
- `instalar.sh` baixa `filmcraft-0.21.1-linux-x86_64.tar.gz`, confere o SHA-256 com o
  `SHA256SUMS.txt` do release (`899e882e…c91c8`) e extrai em `~/.local/opt/craft/`.
- O `install.sh` do pacote **não** foi executado, então não há atalhos nem desktop entry.
- `desinstalar.sh` apaga a pasta.

O binário `bin/filmcraft-cli` vem no tarball de Linux, embora o site só cite o CLI para macOS.
Todos os testes foram feitos com `--data-dir` próprio, sem mexer nas preferências do usuário.

| Teste | Resultado |
|---|---|
| `--version`, `--help`, `commands`, `describe` | ok; os comandos e parâmetros são autodescritos em JSON |
| `file.newSequence` 720×1280, 24 fps, 48 kHz | ok |
| `file.import` de MOV + WAV | ok; devolve os ids dos itens |
| `timeline.place` (V1 e A1, com deslocamento em segundos) | ok |
| `captions.import` de SRT | ok |
| `captions.setStyle` (fonte, peso, tamanho, cor, contorno, âncora, margem) | ok, confirmado no quadro exportado |
| `file.exportMedia` com H.264 CRF 18 + AAC e legendas queimadas | ok: H.264 High 720×1280 24 fps + AAC 48 kHz; 10,75 s exportados em ~5 s |
| Projeto `.fcproj` salvo (`--save-as`) | ok; dá para abrir na interface para ajuste manual |
| Importar sequência de PNG | **parcial**: entra a 29,97 fps, e a preferência `media.indeterminateTimebase=24` não mudou isso. Contorno: um MOV MJPEG intermediário a 24 fps |
| Legenda ASS ou destaque palavra a palavra (estilo karaokê) | **não existe como legenda**; as legendas são só blocos SRT/VTT com estilo único |
| Destaque palavra a palavra com **gráficos de texto** (`graphics.newText` + `graphics.setCharStyle`), testado em 2026-12-10 | **ok**: um clipe de texto por intervalo na V2, com o bloco branco, contorno escuro e só a palavra falada em `#ffe600`. É texto nativo, editável na timeline. 42 clipes no episódio 01; detalhes em `esteira/legendas_filmcraft.py` |
| Plugin próprio | **não há sistema de plugins**: nada de OFX, efeitos de terceiros ou scripts internos. Um plugin exigiria fork do código Rust (MIT/Apache) e recompilação, e não foi preciso |
| Exportar legenda separada (`captionSidecar` srt/vtt) e `loudnessLufs` | parâmetros existem; não foram testados |
| Interface gráfica | não aberta (sessão sem tela) |
| Ponte com o app aberto (`--bridge`) e servidor MCP (`mcp`) | só documentados; não testados |

A receita testada está em `esteira/montagem.py::montar_filmcraft`. Ela também foi validada com
entrada sintética: 48 quadros, H.264 + AAC, legenda com contorno e sem caixa.

## Decisão

- **Entrega principal: FFmpeg + ASS.** É o caminho mais simples e já aprovado.
- **FilmCraft: agora com o mesmo estilo de legenda.** Desde 2026-12-10, o backend `filmcraft` e o
  projeto editável (`"projeto_filmcraft": true`) saem com o destaque amarelo palavra a palavra
  (`"destaque_filmcraft": "graficos"`, o padrão). As legendas viram gráficos de texto na V2; para
  corrigir uma palavra, basta editar o clipe. `"bloco"` volta à legenda SRT simples.
- Limitação: são cerca de 40 clipes de texto por episódio de 15 s, um por intervalo de fala. Uma
  mudança de estilo geral pede `graphics.set` com `clips: [...]` (um passo de desfazer) ou um
  novo `montar_filmcraft`.
- A interface `montar(backend, ...)` permite trocar de editor sem mudar o resto da esteira.

## Riscos

- O projeto está "In development" e a API de comandos pode mudar entre versões. Por isso a
  esteira fixa a versão 0.21.1 e falha com erro claro quando o CLI não é encontrado.
- O binário é baixado da internet. O hash é conferido, mas não houve auditoria do código. Ele roda
  com as permissões do usuário, sem sudo.
