# Contrato Arara → esteira audiovisual (v0.1)

## Estado: o que é proposta e o que funciona

| | Situação |
|---|---|
| Formato de entrada `pacote.json` (`pacote.schema.json`) | **Proposto**, mas já é lido e validado por `esteira/pacote.py` |
| Formato de saída `resultado.json` (`resultado.schema.json`) | **Proposto**, mas já é gravado por `esteira/executar.py` |
| Execução local pela linha de comando | **Funciona e foi testada** (episódio 01, de ponta a ponta) |
| Chamada pela API Java, pelo worker ou por fila | **Não existe.** Nada em `api/`, `worker-pesquisa/`, Compose ou infraestrutura foi alterado |
| Aprovação e publicação | **Fora da esteira.** Ela só lê a referência de aprovação e nunca publica nem envia mensagens |
| Validação por JSON Schema completo | **Não é feita.** O validador mínimo em Python cobre os campos obrigatórios e as regras de conteúdo, e o `.schema.json` documenta o resto |

## Como o Arara chamaria (proposta)

1. A frente de aprovação gera o pacote aprovado: roteiro exato, voz, palavras censuradas,
   efeitos e cena visual. Ele vai para uma pasta de trabalho.
2. Um processo local (worker futuro, ou um humano) roda:

   ```bash
   python3 producao-audiovisual/esteira/executar.py <pasta>/pacote.json            # completo
   python3 producao-audiovisual/esteira/executar.py <pasta>/pacote.json --teste    # só quadros de teste
   ```
3. Ao terminar, lê `<saida>/resultado.json`. O código de saída é 0 quando o status fica em
   `concluido` ou `parcial`, e 1 em `falhou`.
4. O vídeo (`artefatos.video`) e a folha de conferência (`artefatos.conferencia`) seguem para a
   revisão humana. A publicação só acontece depois, em outra frente e com autorização.

A esteira é síncrona e de longa duração: o episódio 01 leva cerca de 10 min neste PC (render de 9 min). Um
worker futuro deve rodá-la como processo separado com tempo limite, uma execução por vez
(GPU e disco são o gargalo), e acompanhar `resultado.json`, que é regravado a cada etapa.

## Entrada: `pacote.json`

Esquema comentado: `pacote.schema.json`. Exemplo: `exemplo-pacote.json`. Caso real:
`experimentos/episodio-01-cabo-curto/pacote.json`.

Campos essenciais:
- `id`, `versao`, `versao_contrato: "0.1"`
- `roteiro.texto_narracao`: o texto aprovado, exato. Palavrões só entram se estiverem aqui.
- `visual.cena`: script Blender do episódio. Por enquanto cada episódio tem o seu, montado com a
  biblioteca `blender/estudio`. Um gerador de cena a partir de beats ainda não existe.

Regras que o validador impõe, com o código de erro de cada uma:

| Código | Regra |
|---|---|
| `VOZ_PROIBIDA` | Nenhuma voz da Microsoft ou do Azure |
| `PRODUTO_CAMPO_PROIBIDO` | O pacote não traz preço nem link |
| `AFIRMACAO_SEM_FONTE` | Toda afirmação sobre o produto precisa de fonte |
| `LINK_NO_ROTEIRO` | Nenhum link na narração |
| `FORMATO` | O vídeo é 9:16 |
| `VERSAO_CONTRATO` | A versão do contrato bate |
| `CENA_INEXISTENTE` | O script de cena existe |

## Saída: `resultado.json`

```json
{
 "versao_contrato": "0.1", "pacote_id": "episodio-01-cabo-curto", "pacote_versao": 1,
 "status": "concluido",
 "etapas": [{"nome": "narracao", "status": "ok", "duracao_s": 5.8, "detalhes": {...}}, ...],
 "artefatos": {"video": {"caminho": ".../episodio-01-cabo-curto.mp4", "tipo": "video/mp4",
                          "bytes": 8671075, "sha256": "..."}, "conferencia": {...}, "relatorio": {...}},
 "metadados": {"duracao_s": 13.67, "resolucao": [720, 1280], "fps": 24, "quadros": 328,
               "lufs": -16.0, "pico_dbtp": -5.6, "codec_video": "h264", "codec_audio": "aac"},
 "erros": []
}
```

Em caso de falha, `erros[]` traz `etapa`, `codigo`, `mensagem` e `rastro`, e as etapas
seguintes não rodam. Os artefatos produzidos até ali continuam listados.

Etapas, em ordem: `narracao` → `trilha` → `legendas` → `teste` → `render` → `montagem` →
`verificacao`. A etapa `teste` só roda com `--teste`. Com `--etapas a,b`, só as etapas indicadas
rodam, reaproveitando os arquivos já gerados.

## Próximos passos para virar integração

1. Definir quem grava o pacote aprovado e onde (pasta compartilhada ou volume), sem acoplar à API agora.
2. Um worker audiovisual separado, rodando fora do Compose atual, consome a fila de pacotes
   aprovados e devolve `resultado.json`.
3. Trocar o validador mínimo por `jsonschema`, se a dependência for aceita.
4. Gerar a cena a partir de beats e de uma biblioteca de cenários e objetos, sem script por episódio.
