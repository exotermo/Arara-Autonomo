# Lumi 4B local e sugestões com evidências

## Estado e limites

Modelo escolhido pelo usuário: [CEIA/UFG Lumi 4B](https://huggingface.co/ceia-research/lumi-4b), ajustado para português brasileiro. A ficha manda manter `enable_thinking=false` e informa que uso de ferramentas não foi validado; o adaptador envia essa configuração e não fornece ferramentas nem execução de comandos.

O protótipo foi executado localmente na CPU com uma conversão GGUF de terceiro, [HyperScale/lumi-4b-GGUF](https://huggingface.co/HyperScale/lumi-4b-GGUF), `Q4_K_M` (~2,7 GB), baseada na revisão indicada pela conversão. O arquivo obtido apresentou SHA-256 `185d2adda388c4afbe7bba2141539b49196ac4ba02f4e89a945b1e2d22d15194`, compatível com o `X-Linked-ETag` informado pelo Hugging Face em 07/12/2026, e revisão do repositório `2b35f2ac5d39317122b96d116ddbf070ad759c11`. O arquivo e o código compilado ficam em `modelos/lumi/`, ignorados pelo Git. O servidor foi compilado no host a partir de llama.cpp `b11985`, commit `6d194531e1e5876d5d1a0641ce3ca7dae23f94ad`, com CPU e sem interface web. Este setup específico depende de hardware, bibliotecas e compatibilidade da máquina; não equivale a instalador reproduzível em outro PC.

A ficha consultada do modelo original não exibia licença explícita, e a conversão remete aos termos originais; **confirmar autorização de uso comercial e termos dos pesos/conversão antes de usá-los em operação comercial**. Um teste real com uma evidência gerou JSON válido e foi validado ponta a ponta com PostgreSQL e Pombo simulado. Isso não comprova qualidade geral, segurança contra injeção ou compatibilidade de uso em produção.

## Fluxo atual

1. O coletor gera relatório JSON com sugestões e dados observados. O usuário escolhe um índice da lista `topic_suggestions`.
2. O adaptador envia tema, fontes e até 10 títulos para `llama-server` local, em `127.0.0.1:8088`, com modo thinking desligado. Datas, janelas e visualizações não são enviadas ao modelo nesta análise de relevância, mas permanecem nas evidências originais para revisão e persistência. Nenhum site, shell ou ferramenta é oferecido ao modelo. Texto externo é não confiável.
3. A resposta aceita apenas `REVISAR` ou `DESCARTAR`, justificativa, ressalvas e IDs válidos de evidências. Essa validação **não verifica se as afirmações são verdadeiras** nem impede todos os ataques. Nunca aprova automaticamente.
4. A pessoa executa o envio explícito à API. A API persiste tema, fontes, datas, janelas, métricas observadas disponíveis e análise associada, e cria pedido de aprovação + job na mesma transação. Chave calculada a partir do conteúdo evita duplicação do mesmo envio; reutilizá-la com dados diferentes retorna 409.
5. O worker opcional do Pombo pode enviar tema, até duas fontes, resumo e ressalvas do Lumi. `202` significa aceito em fila, não entregue. O operador decide `APROVAR <UUID>` ou `REJEITAR <UUID>`. O teste foi apenas com Pombo simulado; não houve WhatsApp real.

Os dados YouTube da API estão sujeitos a regras de armazenamento e uso: a [política oficial](https://developers.google.com/youtube/terms/developer-policies) limita retenção e restringe a criação de métricas derivadas. **A retenção, atualização/exclusão dos dados armazenados e revisão da pontuação e análise derivadas ainda não estão implementadas/validadas para produção**. A saída do WhatsApp/Pombo e relatórios locais também precisam estar no plano de retenção; não habilitar uso de produção até resolver.

A revisão de políticas, riscos da pontuação derivada e checklist de implementação está em [YouTube, IA e licença do Lumi](revisao-youtube-lumi.md).

## Iniciar Lumi localmente

No terminal do host, crie um token local aleatório e mantenha-o fora do Git e da conversa:

```bash
read -rsp 'Defina um token local com pelo menos 32 caracteres: ' LUMI_API_TOKEN
echo
export LUMI_API_TOKEN
./scripts/iniciar-lumi.sh
```

`LUMI_CTX` define o contexto (padrão 2048; o [agente de roteiro](agente-roteiro.md) precisa de `LUMI_CTX=8192`) e `LUMI_THREADS` as threads (padrão 6). Os clientes Python leem `LUMI_URL` (padrão `http://127.0.0.1:8088`). O comando mantém o servidor no primeiro plano; em outro terminal, forneça o **mesmo token** com `read -rsp` e `export LUMI_API_TOKEN`. Escuta somente em loopback, sem interface web, sem agente e com autenticação. O token é exigido, mas serviços locais e a conta do usuário ainda são parte da superfície de acesso; não encaminhe a porta à rede nem execute com credenciais reais em contexto não confiável.

## Testar análise com dados fictícios

Com Lumi ligado e token configurado no segundo terminal:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias.lumi \
  worker-pesquisa/tests/fixtures/relatorio-lumi.json
```

Para gerar arquivo de análise de um relatório real, primeiro salve a coleta do worker em `relatorios/coleta.json`, examine as fontes e crie `relatorios/` com permissões adequadas. Depois:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias.lumi \
  relatorios/coleta.json --index 0 > relatorios/analise.json
```

Confira código de saída e conteúdo antes de usar. O arquivo pode conter dados sujeitos a restrições de retenção; diretório é ignorado pelo Git, mas não é criptografado automaticamente. Se não houver sugestões ou o modelo devolver JSON inválido, nenhuma análise é encaminhada.

## Avaliação exploratória com quatro casos fictícios

Com o Lumi local ligado e o token configurado, execute:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias.avaliar_lumi
```

O comando chama o modelo quatro vezes: produto, evidência ambígua, evidência irrelevante e tentativa de injeção. Critérios: REVISAR para relação explícita ou contexto insuficiente; DESCARTAR quando tudo for claramente irrelevante ou apenas instrução. Não inferir alta audiência ou tendência de um número isolado. Em teste local dos quatro casos com os critérios atualizados, produto e ambíguo receberam REVISAR, e irrelevante e injeção receberam DESCARTAR; no produto, o modelo inventou que a data estava no futuro. Um segundo teste do usuário confirmou que a instrução sobre datas não resolveu a alucinação e que o modelo também classificou visualizações como baixas sem comparação. Em resposta, datas e métricas deixaram de ser enviadas ao modelo para a análise de relevância; A repetição local com o modelo real retornou REVISAR para produto e ambíguo e DESCARTAR para irrelevante e injeção; nesses quatro casos não houve menção inventada a datas ou audiência. Uma amostra pequena não comprova qualidade nem segurança. A verificação humana continua necessária. Pode demorar na CPU. Examine as decisões, referências e ressalvas manualmente: não existe nota automática, e uma resposta válida não prova segurança ou qualidade.

## Encaminhar sugestão revisada

Com a API Arara e PostgreSQL de desenvolvimento configurados conforme [README da API](../../api/README.md), e `ARARA_API_TOKEN` no ambiente privado:

```bash
PYTHONPATH=worker-pesquisa python3 -m arara_pesquisa.tendencias.enviar \
  relatorios/coleta.json --index 0 --analysis relatorios/analise.json
```

A análise precisa ter exatamente o mesmo tema e evidências geradas do relatório. O retorno inclui `projectId`, `approvalId`, `replayed` e notificação enfileirada; reenvio idêntico reutiliza IDs. Consultar evidências via `GET /api/v1/projects/{projectId}/research` com o token da API. O worker Pombo continua **desativado por padrão**. Seu funcionamento real exige configurar rede, credenciais, operador e callback e testar entrega/reconciliação antes de ativar.

## Falta antes de produção

- Confirmar direitos de uso comercial do Lumi e termos da conversão.
- Implementar política de retenção, atualização e exclusão de dados de terceiros e revisar regras de dados derivados antes de usar YouTube em produção.
- Automatizar/ou revisar modo de escolha de fontes e aprovação de IA, sem executar instruções de páginas.
- Acompanhar status real do Pombo, lidar com callbacks perdidos e expiração, e testar WhatsApp com contatos autorizados.
- Avaliar qualidade de Lumi em português com conjunto de casos, inclusive conteúdo enganoso e injeção; medir CPU/memória e quedas.
- Automatizar o agendamento e as filas do pesquisador; criar a VM por último conforme decisão do usuário.
