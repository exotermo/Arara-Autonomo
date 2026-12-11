# Agente de tendências — primeiro incremento

Pesquisa oficial baseada em evidências com três fontes:

- Google Trends: feed público **Em alta**, snapshot do momento. Não é histórico de 7/30 dias, não é volume exato nem mede vendas. Sua consulta não exige credencial. A disponibilidade, termos e formato do feed podem mudar. [Google Trends: exportar RSS](https://support.google.com/trends/answer/3076011?hl=pt-BR).
- YouTube Data API: pesquisas para cada palavra em janelas de vídeos **publicados** nos últimos 7 e 30 dias, ordenadas por visualizações totais no momento da coleta. Isso não fornece visualizações ganhas dentro de cada janela e não garante uma lista completa. `mostPopular` é um snapshot de ranking calculado pelo YouTube, não os mais vistos de um período específico. Requer chave própria e API habilitada. [Pesquisa](https://developers.google.com/youtube/data/reference/rest/v3/search/list) · [Ranking](https://developers.google.com/youtube/data/guides/implementation/videos).
- Google Analytics 4: páginas, visualizações e usuários ativos de uma propriedade autorizada, em 7 e 30 dias completos terminando no dia anterior (datas calculadas em UTC). Não informa tendências gerais da internet. Requer property ID e token OAuth válido com permissão. A propriedade GA4 tem fuso próprio e pode ter processamento atrasado, amostragem, thresholding ou outras restrições de qualidade indicadas pela API. [Data API](https://developers.google.com/analytics/devguides/reporting/data/v1).

TikTok Creative Center pode ser consultado manualmente; não foi implementado um coletor comercial. A [TikTok Research API](https://developers.tiktok.com/docs/en/research-api-faq/) não atende usuários comerciais. A [API oficial do Google Trends](https://developers.google.com/search/apis/trends) histórica depende de acesso alpha. Nenhuma fonte de vendas Shopee foi conectada; resultado de pesquisa não prova intenção de compra ou comissão.

## Executar

Na raiz do projeto, com Python 3.11+ (somente biblioteca padrão para tendências):

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias --google-trends
```

Para guardar uma coleta, crie uma pasta privada `relatorios/` ignorada pelo Git e redirecione a saída JSON. O comando abaixo salva mesmo quando alguma fonte falha; confira `errors` e o código de saída antes de usar o resultado:

```bash
mkdir -p relatorios
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias --google-trends > relatorios/coleta-01.json
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias.historico relatorios
```

O histórico conta **dias distintos em que um termo apareceu nos snapshots coletados**, mostra quantos dias foram observados e não reconstrói dados anteriores nem identifica ausência em dias sem coleta. É preciso coletar ao longo do tempo; não confundir com ranking oficial de buscas ou crescimento. Cada relatório deve ser salvo com nome diferente para evitar sobrescrever. O histórico atualmente resume só feed `BR` e lê no máximo 1.000 arquivos de até 5 MB cada; arquivos inválidos são reportados e retornam código 1. Não coloque resultados de histórico na mesma pasta de snapshots. Dados dos relatórios podem ser sensíveis; aplique acesso restrito e política de retenção.

Para YouTube, configure `YOUTUBE_API_KEY` no ambiente de forma privada, habilite a YouTube Data API no projeto Google e consulte, por exemplo:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias --youtube --query 'organização da casa' --query 'utensílios de cozinha' --limit 10
```

A chave é enviada no cabeçalho, sem entrar na URL; não cole chaves em código, terminal compartilhado, repositório ou conversa. A API pode exigir restrições adequadas de chave e tem cota. São feitas duas chamadas `search.list` por termo, até uma chamada `videos.list` por busca não vazia e uma chamada para o ranking; padrão: quatro termos, oito buscas. Confira a [cota vigente](https://developers.google.com/youtube/v3/determine_quota_cost). Paginação, retry automático e coleta histórica de delta de visualizações ainda não estão implementados. A consulta usa até 25 resultados por chamada.

Para GA4, forneça `GA4_PROPERTY_ID` e `GA4_ACCESS_TOKEN` de uma propriedade que você esteja autorizado a consultar e execute:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias --ga4
```

Tokens expiram e exigem renovação por fluxo OAuth seguro; este protótipo não implementa login, renovação ou cofre. Não passe chaves na linha de comando e não registre saídas privadas em logs. Use permissões mínimas.

Podem ser combinados `--google-trends --youtube --ga4`. Termos padrão são casa, organização, cozinha e limpeza; use `--query` repetido para substituí-los, até cinco. Fontes com erro aparecem em `errors`, a saída retorna código 1 e resultados parciais são mantidos. Não existe retry, cache ou agendamento automático.

## Sugestões de temas

`topic_suggestions` ordena apenas termos pesquisados com evidência encontrada. Pontos = até 10 resultados YouTube de 7 dias × 3 + até 10 de 30 dias × 2 + até 5 termos do snapshot Google com correspondência lexical × 10. A pontuação é um **indicador de presença**, não uma métrica de vendas, tendência crescente ou qualidade. Seu uso com dados YouTube exige avaliação de conformidade com a política de métricas derivadas antes de produção: veja [revisão](../docs/arquitetura/revisao-youtube-lumi.md). Buscas de 7 dias também fazem parte da amostra de 30 dias; isso é intencional para sinalizar recência, não contagem independente. A correspondência de palavras pode gerar falsos positivos; revisar contexto, fontes, datas e produto antes de criar projeto. Nenhum tema é aprovado ou enviado ao Pombo automaticamente.

## Próximas integrações

- [x] Integrar Lumi local para interpretar o contexto sem ferramentas; a saída exige revisão humana.
- [ ] Ampliar a avaliação de qualidade e confirmar a licença antes do uso comercial.
- [x] Registrar fontes, timestamps, evidências e análises no PostgreSQL.
- [ ] Implementar retenção, atualização e exclusão conforme termos das APIs.
- [ ] Agendar coletas com limite de cota, tentativas controladas e observabilidade.
- [x] Submeter sugestões selecionadas à API com referências e testar notificação Pombo simulada.
- [ ] Validar o envio e as respostas pelo Pombo real.
- [ ] Conectar dados de TikTok/Shopee por meios autorizados e com conta elegível.
- [x] Validar consultas reais YouTube e GA4 pelo usuário sem compartilhar credenciais; GA4 retornou vazio.
- [ ] Implementar renovação segura das credenciais e testes contínuos com conta de desenvolvimento.

## Filtro por relação com compras

Por padrão, títulos do Google Trends e dos resultados e ranking do YouTube passam por um filtro lexical conservador de produtos e categorias, como casa, cozinha, limpeza, eletrônicos, ferramentas, cuidados pessoais e pets. Cada item aceito traz a categoria e os termos que combinaram; `filtro_compras.fontes` mostra totais de recebidos, mantidos e descartados. Dados de GA4 são páginas da sua propriedade e não passam por esse filtro.

Para auditar o que ficou de fora, use:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias --google-trends --incluir-descartados
```

O filtro usa palavras literais: pode deixar passar assuntos irrelevantes (ex.: uma notícia sobre uma marca ou um produto) e descartar oportunidades válidas sem palavras cadastradas. "água", sozinha, não demonstra produto ou intenção de compra. O agente não interpreta significado, não mede vendas e não gera ideias de produtos a partir de temas ambíguos. Revise antes de usar; é possível substituir as categorias com `--categorias caminho.json` contendo um objeto como `{"cozinha": ["panela", "cafeteira"], "pets": ["racao"]}`. O arquivo não altera o padrão do projeto.

O histórico resume os termos **mantidos pelo filtro** de cada coleta salva; mudanças nas categorias entre coletas afetam a comparação. Para outra análise, preserve e examine os descartados com a opção de auditoria. Se o retorno tiver zero itens, isso apenas indica que nenhum título do snapshot correspondeu ao vocabulário escolhido.

## Contexto e produtos mencionados

Cada resultado mantido recebe `classificacao`: `CONTEXTO_DE_NICHO` quando as palavras indicam apenas um assunto amplo; `PRODUTO_MENCIONADO` quando o título contém um nome do catálogo lexical. A lista `produtos_mencionados` informa o nome normalizado e as palavras encontradas. Por exemplo, "ganchos adesivos para organização" identifica `gancho adesivo`; "organização do quarto" permanece contexto. A expressão "passa o rodo" não é contada como menção ao utensílio `rodo`.

`product_opportunities` agrupa menções do título e conserva suas referências; quando o mesmo vídeo aparece nas janelas de 7 e 30 dias, conta uma referência e mostra ambas as janelas. As visualizações não são somadas. Uma menção pode ser negativa, metafórica, publicitária ou não se referir a um item disponível: nenhum produto, venda, preço, comissão ou elegibilidade foi verificado. Títulos como "esse suporte" não especificam qual suporte; são mantidos apenas como contexto até revisão humana. O catálogo de produtos é separado das categorias configuráveis; modificar `--categorias` não adiciona automaticamente nomes ao catálogo de produtos.

Esta versão usa regras, não IA semântica. A expressão "passa o rodo" é uma exceção literal e pode suprimir uma menção real ao utensílio; existem falsos positivos e negativos. Consulte os itens descartados e revise as referências antes de aprovar um tema ou produto.

## Análise Lumi e encaminhamento

O Lumi 4B do CEIA/UFG foi testado localmente em CPU. Um adaptador gera análise estruturada com IDs de evidências; outro envia sugestão selecionada e análise opcional à API, com idempotência e aprovação humana. Instruções, termos pendentes e limitações em [guia Lumi](../docs/arquitetura/lumi.md). A API e o Pombo foram testados juntos apenas em simulação; a retenção e regras de dados das fontes precisam ser resolvidas antes do uso em produção.
