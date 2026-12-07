# Plano inicial

## Objetivo e validação

Produzir vídeos originais curtos sobre problemas comuns, com humor leve, solução demonstrável e link de afiliado identificado. A meta de R$ 1.400 até o fim do mês é aspiracional, não uma previsão. Receita estimada = visualizações × taxa de clique × taxa de compra × comissão líquida por venda. Acompanhar também custos, cancelamentos e prazo de pagamento das comissões; vendas registradas podem não virar dinheiro disponível no mesmo mês. Priorizar 1 nicho, 1 programa afiliado e YouTube inicialmente; publicar alguns pilotos e medir retenção, cliques e vendas antes de ampliar.

## Fluxo

Pesquisa com fontes e data → proposta de tema, produto, comissão e evidências → aprovação → roteiro e checagem factual → aprovação → cenas e montagem preliminar → aprovação → render final, título, descrição, thumbnail e link identificado → aprovação explícita de publicação → publicação e métricas. Comentários: obter contexto → rascunho → aprovação humana → responder. Cada aprovação deve estar vinculada à versão exata, autor autorizado, prazo e decisão; alteração relevante exige nova aprovação. Ações externas precisam de idempotência, histórico e tratamento de falhas.

## Tecnologia e orçamento

Java 21 para API, orquestração, aprovações e persistência; Python para automação de navegador, processamento de mídia e experimentos de IA; PostgreSQL como banco do projeto desde o protótipo. Comunicação entre componentes por contratos explícitos; manter o pombo-correio como serviço separado. A instalação e as versões efetivas ainda precisam ser verificadas.

Custo informado: R$ 200 por mês com GPT/Codex e Claude, tratado como despesa fixa atual, não como saldo disponível para APIs. Assinaturas não garantem acesso à API nem cobertura de geração de vídeo. Custos adicionais de API, nuvem, armazenamento e infraestrutura exigem orçamento próprio; não contratar nem gerar cobrança adicional sem combinar.

## Componentes

1. Orquestrador com máquina de estados persistente, fila de tarefas, tentativas limitadas, gastos e auditoria; provedores de IA substituíveis e limites financeiros.
2. Pesquisa e catálogo: fontes rastreáveis, tendências datadas, produtos e links obtidos por meios autorizados, com disponibilidade e regras de cada programa.
3. Aprovação: pombo-correio para mensagens WhatsApp e callbacks. Seu README documenta POST /api/v1/messages e callbacks assinados; validar corpo bruto, timestamp e deduplicar eventos. Verificar remetente autorizado, correlação e expiração. A compatibilidade de mídia deve ser confirmada no contrato e em testes; prever links privados de revisão.
4. Produção: roteiros estruturados em cenas, gerador visual intercambiável, narração licenciada, montagem determinística com FFmpeg e legendas; revisão humana e armazenamento de versões. Avaliar filmcraft antes de integrá-lo.
5. Publicação: adaptadores em Python controlando o navegador, com revisão e aprovação humana antes de qualquer publicação; começar pelo YouTube. Utilizar perfis isolados e sessão autorizada; não contornar CAPTCHA, autenticação ou restrições de acesso. Verificar termos de cada plataforma e viabilidade de automação antes de ativar cada conector. Interfaces mudam: registrar falhas e confirmação de publicação, evitar reenvios e permitir retomada manual. Login, 2FA e desafios ficam com a pessoa. O pombo-correio entrega notificações de aprovação; não foi identificado como publicador de redes.
6. Biblioteca de referências: URL, criador, origem, datas, licença, autorização, restrições, finalidade, hash e vínculo a cada projeto. Registrar não concede direitos. Baixar somente conteúdo próprio ou autorizado e conforme as regras da plataforma. Armazenar mídias fora do Git.
7. Métricas por vídeo e por link: impressões, visualizações, retenção, cliques, pedidos, comissão confirmada e custos; distinguir estimativa de pagamento recebido.

## Ambiente

Usar VM dedicada com KVM/QEMU e rede controlada para arquivos e ferramentas não confiáveis. Evitar pastas compartilhadas, clipboard, USB passthrough e montagem automática; sem segredos do host dentro da VM. Manter host e VM atualizados, conta sem privilégios e backups. Uma VM reduz exposição, mas não garante isolamento absoluto; mídia deve atravessar uma área de quarentena com verificação e privilégios mínimos. Rede de saída é necessária para pesquisa e APIs; aplicar regras por serviço. Não executar conteúdo baixado. Separar a VM de processamento dos serviços com credenciais quando possível.

O host tem 32 GB de RAM, RX 580 2048SP e espaço livre estimado de cerca de 46 GB. Começar com VM pequena e armazenamento monitorado. A viabilidade de aceleração e modelos locais depende de VRAM, drivers e compatibilidade específica; gerar vídeo 3D por IA pode exigir nuvem ou tempos elevados. FFmpeg e cenas 3D simples são um caminho inicial para testar sem depender de geração de vídeo completa.

## Entregas em ordem

- Confirmar canal, programa de afiliados, orçamento, nicho e disponibilidade para aprovações.
- Preparar repositório privado e ignorar segredos, vídeos, quadros e artefatos grandes; não publicar mídia de referência.
- Criar modelo de dados e máquina de estados com PostgreSQL para protótipo, incluindo aprovação versionada e auditoria.
- Integrar WhatsApp em ambiente de teste e validar aprovação, rejeição, expiração e callbacks repetidos.
- Criar pipeline de piloto: briefing manual, roteiro, cenas simples, FFmpeg, descrição e aprovação.
- Integrar publicação YouTube pelo navegador após conferir permissões e condições de uso; medir um ciclo completo antes de escalar.
- Adicionar provedores de tendências, afiliados, geração de vídeo, comentários e outras plataformas conforme viabilidade.

## Pendências

Faltam programa afiliado, país/mercado, conta de publicação, nicho, limite para gastos adicionais de IA, e escolha de visibilidade do repositório. Não assumir que links são clicáveis ou que thumbnails podem ser enviadas da mesma maneira em todas as plataformas. Divulgar claramente o vínculo afiliado e cumprir as regras das plataformas e dos programas.
