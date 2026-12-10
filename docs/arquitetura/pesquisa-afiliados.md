# Pesquisa inicial: afiliados e navegador na VM

Pesquisa em 07/12/2026. Escolha proposta, sujeita à aprovação e elegibilidade da conta: **Shopee como primeiro programa de afiliados**, com TikTok e YouTube como possíveis canais de divulgação. TikTok Shop pode ser uma segunda integração quando a conta atender aos requisitos. Um programa de afiliados e uma rede de publicação são escolhas distintas.

## Comparativo

| Ponto | Shopee Afiliados | TikTok Shop criador afiliado |
|---|---|---|
| Entrada | Inscrição gratuita, análise e redes sociais informadas; conferir elegibilidade da conta. A Shopee informa prazo médio de três dias úteis, sem garantia. | Política brasileira consultada exige 18 anos, pelo menos 1.000 seguidores e conta em conformidade; inscrição e verificação. |
| Link | Portal no computador permite converter link e usar Sub_id; produto e comissão dependem da oferta e das regras. | Produtos podem ser marcados no TikTok; a documentação do programa de tráfego externo diz que a geração de links externos ocorre exclusivamente pelo aplicativo. |
| Vídeos | Links personalizados podem ser divulgados nas redes aceitas pelo programa; verificar canais aprovados. | Produto integrado ao vídeo e vitrine dentro do ecossistema; funcionalidades e elegibilidade variam. |
| Tempo até dinheiro | Depende de aprovação, pedidos válidos e prazos de pagamento; não há garantia. | Depende de aprovação, pedidos, liquidação, identidade e prazos. |

Fontes Shopee: [cadastro](https://help.shopee.com.br/portal/10/article/124092-Como-se-inscrever-no-Programa-de-Afiliados-da-Shopee), [gerar links e Sub_id](https://help.shopee.com.br/portal/10/article/128461-Passo-a-Passo-para-Gerar-Seus-Links-de-Afiliado), [programa](https://shopee.com.br/m/afiliados), [termos](https://help.shopee.com.br/portal/10/article/124094-Programa-de-Afiliados-da-Shopee-Termos-e-Condi%C3%A7%C3%B5es). A análise dos termos e recursos disponíveis à conta é obrigatória antes de ativar automação; a documentação do portal não comprova que automação por navegador seja permitida.

Fontes TikTok: [elegibilidade de criadores](https://seller-br.tiktok.com/university/essay?knowledge_id=1396756526679824), [inscrição](https://seller-br.tiktok.com/university/essay?identity=1&knowledge_id=6807244117362448), [links externos](https://seller-br.tiktok.com/university/essay?knowledge_id=3901287218562833), [programa piloto](https://seller-br.tiktok.com/university/essay?knowledge_id=2918995033900817&lang=pt-BR). A política de criador se aplica à permissão de e-commerce; verificar a elegibilidade exata de cada programa no aplicativo.

URLs em descrições/comentários de YouTube Shorts não são clicáveis. O [YouTube](https://support.google.com/youtube/answer/13748639) documenta alternativas como links no perfil e vídeo relacionado; links externos em descrições de vídeos longos dependem de recursos avançados. A disponibilidade de links no TikTok deve ser verificada na conta e nas políticas; não presumir que qualquer link será clicável. A divulgação precisa informar claramente o vínculo de afiliado.

## Navegador do agente

Proposta: Playwright Python com Chromium em VM de pesquisa, priorizando APIs oficiais quando existirem. Um worker recebe tarefas limitadas e estruturadas da API; navega em sites permitidos, captura apenas campos necessários (produto, URL, preço, comissão e data), devolve JSON com evidências; nenhuma página pode decidir quais ferramentas executar. LLM propõe e interpreta dados, mas não tem acesso irrestrito ao shell ou às credenciais. Primeira fase: coleta em fonte de teste/controlada e link manual; integração real apenas após revisar regras da conta e do programa.

A VM de pesquisa deve usar perfil sem credenciais de publicação. Ações autenticadas de afiliado precisam de contexto separado com autorização mínima; o ideal é separar em outra VM/perfil e disponibilizar somente acesso necessário, sem segredos do host ou sessões de redes sociais. Login, MFA e desafios de segurança exigem intervenção humana. Armazenar cookies como segredos, sem Git ou logs; restringir domínios, downloads e recursos; não expor porta de controle do navegador. Snapshot não substitui patching nem backup seguro de credenciais. A VM não elimina todo risco; outputs são não confiáveis e validados antes do host.

Após aprovação A1 do tema: coletar candidatos → enviar candidato ao WhatsApp via Pombo → se aprovado e após validação de permissões, converter URL no portal afiliado → validar domínio/produto/Sub_id e registrar versão → enviar link para aprovação A2. O plano original pode combinar a escolha de produto e link numa única aprovação; se a conversão produzir efeitos ou exigir permissão, pausar antes. Não acessar dados privados de terceiros ou concluir compras.

## IP e proxy

O IP residencial normal é o ponto de partida. Proxy não é requisito de isolamento e não garante segurança, estabilidade, autorização ou ausência de bloqueios. Caso seja necessário por política de rede, privacidade ou observabilidade, usar um proxy confiável e explicitamente autorizado, em endereço estável, com credenciais protegidas e política de acesso; verificar termos do site e privacidade. Não rotacionar identidades para contornar limite, bloqueio, CAPTCHA ou suspensão. Tratar HTTP 429 e `Retry-After` com pausa, limites, backoff e alerta; se houver CAPTCHA ou bloqueio, suspender e pedir intervenção humana.

## Testes antes de produção

- [ ] Conta afiliada aprovada e canais elegíveis; registrar regras e comissão por produto.
- [ ] Teste Playwright em página de laboratório; seletores, limites, interrupção e retomada.
- [ ] Testar VM: sem acesso a HOME, pastas compartilhadas, dados e credenciais do host; rede restrita; snapshots/atualizações.
- [ ] Validar extração e fonte, valores ausentes, produto indisponível, link incorreto e injeção em conteúdo de página.
- [ ] Testar aprovação de produto e link, decisões duplicadas, timeout após criação e reconciliação antes de reenviar.
- [ ] Testar a jornada em uma conta autorizada com baixo volume; parar caso apareçam desafios ou restrições.
- [ ] Avaliar regras de links, identificação comercial, aprovações e capacidades do Pombo antes de publicar.
