# Prompt para o Codex: landing page da Arara

Cole o bloco abaixo no Codex. Decisões do usuário em 14/12/2026: reembolso total por atraso ou vídeo reprovado,
marca provisória "Arara", três frentes na landing com selo de status. Contexto em [produto.md](produto.md).
Antes de publicar, os textos de privacidade, termos e reembolso precisam de revisão jurídica.

# Tarefa: landing page da Arara (SaaS de vídeos 3D para afiliados Shopee)

Você é o responsável pela LANDING PAGE. Construa uma página estática, rápida e acessível, em português do Brasil.
Entregue em uma pasta nova `landing/` na raiz do repositório (não toque em `web/`, `api/` nem `producao-audiovisual/`).

## 1. Contexto do produto
Arara cria vídeos curtos em animação 3D (personagem, cena, voz e legenda) para quem vende como afiliado, em
especial afiliados da Shopee. O cliente manda a ideia ou o roteiro; recebe o vídeo vertical 9:16 de até 3 minutos.
Todo o acompanhamento e as aprovações acontecem no WhatsApp, com barra de progresso, e o cliente vê uma prévia
antes de receber o arquivo final. Preço do vídeo avulso: R$ 120 (até 3 min). Prazo: até 24 h após o roteiro aprovado.

Três frentes, cada uma com selo de status (use exatamente estes selos):
1. **Vídeo 3D por roteiro** (selo: "Lista de espera"; será "Disponível" quando o lançamento for liberado). Você
   envia o roteiro ou a ideia, escolhe um preset de animação e recebe o vídeo. R$ 120 por vídeo de até 3 min.
2. **Vídeo 3D com link de venda e postagem** (selo: "Em breve"). O vídeo já sai ligado ao seu link de afiliado e é
   postado nas redes que você conectar.
3. **IA que escolhe os itens da semana** (selo: "Em breve"). Busca produtos em alta no Google Trends e no YouTube,
   gera os links e programa as postagens, com você aprovando no WhatsApp.
Não apresente nenhuma funcionalidade como disponível se o selo for "Em breve". Cada frente tem um botão
"Entrar na lista de espera" (formulário com nome, e-mail, WhatsApp opcional e a frente de interesse).

Diferenciais a destacar:
- **Presets de animação:** modelos reutilizáveis de cena, personagem e câmera; o vídeo sai mais rápido, mais barato
  e consistente, e o cliente pode escolher um preset em vez de começar do zero.
- **Transparência total pelo WhatsApp:** cada etapa (roteiro, cena, render, prévia) chega com a barra de progresso
  (exemplo real: "🎬 ▓▓▓▓▓▓▓░░░ 66% · Render (quadro 312/624) · Fios em greve"). O cliente aprova ou rejeita
  respondendo APROVAR ou REJEITAR. Nada é publicado sem aprovação.
- **Fluxo do jeito do cliente:** só vídeo, vídeo com link, ou o pacote completo (itens, links, vídeo e postagem).

## 2. Seções da página (nesta ordem)
1. Hero: promessa em uma frase, subtítulo, botão "Quero meu vídeo" (leva à lista de espera) e vídeo de demonstração.
2. Como funciona (5 passos): pedido, aprovação do roteiro no WhatsApp, produção com barra de progresso, prévia,
   entrega.
3. As três frentes (cartões com selo de status).
4. Presets de animação (o que são e por que baratear e acelerar).
5. Preço: "R$ 120 por vídeo de até 3 minutos", o que está incluído (2 rodadas de ajuste, prévia, legenda em SRT,
   formato 9:16), prazo de 24 h e as formas de pagamento (seção 4).
6. Transparência e garantia (seção 3).
7. Privacidade e LGPD (seção 5).
8. Perguntas frequentes (mínimo 10, incluindo: "Preciso ter conta Shopee?", "Vocês postam por mim?", "De quem é o
   vídeo?", "Posso mudar o roteiro?", "O que acontece se eu não gostar?", "Meus dados estão seguros?").
9. Rodapé: termos de uso, política de privacidade, política de reembolso, contato do encarregado de dados, aviso
   "Arara não é afiliada nem tem vínculo com a Shopee, TikTok, YouTube ou Meta".

## 3. Garantia e reembolso (texto obrigatório e honesto)
Reembolso **total** nos casos objetivos abaixo, sem burocracia, pelo mesmo meio de pagamento:
- o vídeo não é entregue em até 24 h após a aprovação do roteiro;
- o vídeo reprova na nossa verificação automática de qualidade;
- o vídeo diverge do roteiro que você aprovou.
Incluídas até 2 rodadas de ajuste. Explique em linguagem simples que o cliente aprova a prévia antes do arquivo
final. NÃO prometa "satisfação garantida em qualquer caso". O texto final da política é rascunho: marque com um
comentário `<!-- REVISAR COM ADVOGADO -->`.

## 4. Pagamento
Mercado Pago: Pix e cartão. Pré-pago: o pedido só entra na fila depois da confirmação do pagamento. Mostre o valor
final antes de pagar, informe que o recibo é enviado por e-mail e que o reembolso volta pelo mesmo meio. Não coloque
campos de cartão na landing: o pagamento acontece no checkout do Mercado Pago (você apenas aponta o botão para
`/pedido`, que será construído depois).

## 5. LGPD e proteção de dados (seção de destaque, linguagem clara)
Explique, sem jargão, e de forma verdadeira:
- **Quais dados coletamos:** nome, e-mail, WhatsApp, roteiros e ideias, vídeos gerados e, nas frentes 2 e 3, as
  autorizações das redes (tokens), quando o cliente conectar Google/YouTube, TikTok ou Instagram.
- **Para quê (finalidade):** produzir e entregar o vídeo, atender por WhatsApp, cobrar e emitir recibo, cumprir lei.
- **Minimização:** só pedimos o necessário; pedimos permissões mínimas às redes e o cliente revoga a qualquer momento.
- **Retenção:** vídeos e roteiros são apagados em 90 dias após a entrega (configurável por constante).
- **Compartilhamento:** com operadores que processam o pedido (IA de texto, hospedagem de vídeo, GPU de render,
  pagamento), citados por categoria, e menção de transferência internacional com salvaguardas.
- **Direitos do titular (art. 18):** acesso, correção, exclusão, portabilidade, revogação do consentimento; canal:
  e-mail do encarregado (use `privacidade@DOMINIO`, placeholder).
- **Segurança:** tokens criptografados, acesso restrito, nunca vendemos dados, o conteúdo do cliente não treina modelos
  (afirme só se confirmado; se não, omita e deixe um TODO).
- **Cookies:** a página não usa rastreadores antes do consentimento. Sem analytics de terceiros no primeiro deploy.
Marque a política completa como rascunho com `<!-- REVISAR COM ADVOGADO -->`. Não escreva "em conformidade com a LGPD"
como afirmação absoluta.

## 6. Regras de conteúdo e marca
- Nome "Arara" é provisório: concentre nome, domínio, e-mails e links em um único `landing/src/config.ts`.
- NÃO inventar depoimentos, números de clientes, avaliações, "mais de X vídeos" nem logotipos de terceiros.
- NÃO prometer ganho financeiro do afiliado.
- NÃO usar a marca, o logo ou as cores da Shopee. Mencione-a só em texto, com o aviso de não vínculo.
- O vídeo de demonstração será fornecido em `landing/public/demo.mp4`; enquanto não existir, use um placeholder.
  Você NÃO cria, edita nem renderiza animações ou vídeos (isso é exclusivo da esteira do Claude).
- Tom: direto, bem-humorado, sem exagero. Pode usar o personagem 3D como mascote só com imagens fornecidas.

## 7. Requisitos técnicos
- Site estático (Vite + React + TypeScript, ou HTML/CSS puro se preferir leveza), `npm run build` gera `dist/`.
- Mobile first (a maioria virá do celular), responsivo, Lighthouse ≥ 90 em desempenho, acessibilidade e SEO.
- Acessibilidade: contraste AA, foco visível, `prefers-reduced-motion`, rótulos de formulário, texto alternativo.
- SEO: `<title>`, descrição, Open Graph, `lang="pt-BR"`, `sitemap.xml`, `robots.txt`.
- Formulário da lista de espera: `POST /api/v1/waitlist` com `{nome, email, whatsapp?, frente, consentimento}` e
  caixa de consentimento obrigatória com link para a política. A rota ainda NÃO existe: isole a chamada em
  `landing/src/waitlist.ts` e, se a API não responder, mostre mensagem amigável sem perder o que foi digitado.
  Não grave nada em localStorage. Proteja contra bots (campo honeypot).
- Sem segredos no repositório, sem arquivos `.env` versionados, sem scripts de terceiros.
- Sem vídeos, áudios ou modelos pesados no Git (`*.mp4` já é ignorado); documente onde colocar o `demo.mp4`.
- Testes: ao menos um teste do formulário (validação e consentimento) e um do `config.ts`.

## 8. Entrega
Commits pequenos e assinados, em branch `feature/landing` a partir de `feature/conteudo-v2`. Descreva no README da
pasta como rodar, onde editar textos e onde ficam os pontos "REVISAR COM ADVOGADO" e os TODOs. Não faça push em
`main` nem publique o site.
