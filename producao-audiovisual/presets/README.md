# Presets de animação

Um preset diz **como o episódio é encenado** a partir do roteiro, sem o Claude escrever a cena. O gateway copia o
preset para `preset.json` na pasta da cena e o `gateway/modelo_cena.py` monta tudo por código: cenário, protagonista,
planos de câmera, uma reação em cada fala, produto em uso em close, tremor de câmera e fecho.

| Preset | Encenação | Claude |
|---|---|---|
| `padrao` | susto, sei lá, facepalm, comemorar; tremor leve; produto baixa em 2 s; olha para a câmera | só se o teste reprovar |
| `caos_total` | susto, raiva, facepalm, desmaiar; tremor forte; produto baixa em 1,6 s | só se o teste reprovar |
| `demonstracao_calma` | sei lá e comemorar; câmera firme; produto 3 s em close, maior; fecha comemorando | só se o teste reprovar |
| `claude_livre` | o Claude escreve a cena do zero para o roteiro | sempre |

## Como o custo cai

`claude` define quando o gateway chama o Claude:

- `so_se_falhar` (padrão): o gateway roda o `--teste` da esteira no modelo como está. Se aprovar, a cena está pronta
  sem nenhuma chamada. Se reprovar, o Claude recebe o motivo (`falha_anterior.md`) e ajusta.
- `sempre`: o Claude escreve a cena (como era antes dos presets; mais caro).
- `nunca`: reprovou, falhou; sem Claude.

`cena_registrada.json`, na pasta de trabalho do gateway, guarda `preset` e `claude` (usou ou não) de cada cena, e
`claude-N.json` guarda tokens e custo das chamadas. Dá para somar o custo real por preset.

## Escolha do preset

Painel (assistente "Novo vídeo", passo Formato) → `content_project.brief.preset` → contexto da tarefa de roteiro →
agente de roteiro (`visual.preset` do pacote) → gateway de cena. Sem escolha, vale `padrao`. Nome desconhecido falha
com `PRESET_INVALIDO` na hora de preparar a cena.

## Formato e validação

Veja `presets.py` (docstring): `cenario`, `figurino`, `claude`, `abertura`, `gags` (plano, reações, tremor),
`produto` (`baixa_apos_s`, `ocupacao_close`) e `final`. Todos opcionais; o que falta vem do padrão. Validação sem
Blender: `python3 -m unittest testes.test_presets`. A lista de reações (`REACOES`) é conferida contra o registro do
Blender em `testes/test_blender.py`.

## Câmera nas gags

`gags.plano` aceita `personagem` (padrão): enquadra cabeça e quadril do protagonista onde quer que o cenário o ponha. Os
planos `geral`, `medio` e `close` do cenário miram a mobília e, no escritório, deixavam o protagonista fora de quadro por
mais de 10 s (o teste não pegava; agora `PERSONAGEM_FORA_DE_QUADRO` pega).

## Criar um preset novo

1. Copie `padrao.json`, mude `nome` (minúsculas, números, `-` ou `_`) e os campos que quiser.
2. `python3 -m unittest testes.test_presets` valida o arquivo.
3. Rode o `--teste` da esteira num pacote real com `visual.preset` = nome e confira a folha de contato.
4. Para aparecer no painel, acrescente a linha em `PRESETS` de `web/src/paginas/NovoVideo.tsx` com `pronto: true`.
