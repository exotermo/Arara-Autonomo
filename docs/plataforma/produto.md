# Plataforma de vídeos 3D: produto e custos

Rascunho do marco 055 (14/12/2026). Os números marcados **estimativa** serão trocados pelas medições dos marcos 056
(vídeo de 3 min) e 059 (GPU alugada). Ver também [visão](../visao.md) e [fluxo atual](../arquitetura/fluxo-atual.mmd).

## Oferta

- **Público:** quem vende online (afiliados, lojas pequenas, criadores) e quer vídeo curto animado em 3D, com humor,
  sem filmar nem editar.
- **Meta inicial:** 5 vídeos por dia, até 3 min cada, R$ 120 por vídeo.
- **O cliente envia:** produto (nome, foto ou link), ideia ou problema que o produto resolve, tom, personagem/apelido
  (ou deixa a plataforma sugerir), formato (9:16 ou 16:9) e preset de animação (marco 057).
- **O cliente recebe:** roteiro para aprovar no WhatsApp, barra de progresso, prévia para aprovar e o MP4 final com
  SRT. Até 2 rodadas de ajuste (roteiro ou vídeo) incluídas.
- **Prazo:** até 24 h depois do roteiro aprovado.

## Regras de conteúdo

- Sem marcas, logotipos, pessoas reais nem vozes de pessoas reais; o produto é modelado genérico.
- Termos de risco (ofensivos, raciais, de saúde) viram ressalva no roteiro e o cliente decide; pedidos ilegais ou de
  ódio são recusados.
- Afirmações sobre o produto só com fonte (como hoje); o cliente responde pelo que pede para afirmar.
- LGPD: só nome, e-mail e WhatsApp do cliente; vídeos e roteiros apagados 90 dias depois da entrega (configurável);
  termos de uso e política de privacidade na landing.
- **Licenças:** o serviço vendido usa a API da Anthropic com chave de API (termos comerciais), não a assinatura do
  CLI. Assets do acervo só entram no catálogo de clientes se a licença permitir uso comercial por terceiros
  (`producao-audiovisual/TERMOS.md`). Kokoro (Apache 2.0) e Blender (saída livre) permitem.

## Medições de hoje (episódio v11, 32 s, 772 quadros)

| Item | Medido |
|---|---|
| Cena escrita pelo Claude (gateway, 51 turnos) | 24,7 min, **US$ 3,58** (custo equivalente de API informado pelo CLI) |
| Esteira na RX 580 (EEVEE 48 amostras, 720×1280) | 21 min (narração, teste, render, montagem, verificação) |
| Roteiro (Claude escritor + revisor) | não medido; **estimativa** US$ 0,20 a 0,50 |

A partir do marco 054 o gateway grava `usage` e `modelUsage` em `claude-N.json`: dá para separar tokens e modelo.

Preços da API (tabela de 03/11/2026, por milhão de tokens): Opus 5.5 US$ 4 entrada / US$ 20 saída (leitura de cache
US$ 0,20); Sonnet 5.5 US$ 2 / US$ 10 (cache US$ 0,10); Haiku 5.5 US$ 0,10 / US$ 0,50. Num agente como o gateway, a
maior parte da entrada é contexto repetido e cai no preço de cache.

## Custo por vídeo de 3 min

Fator de escala: 180 s ÷ 32 s ≈ 5,6.

| Item | Hoje (Claude escreve a cena toda) | Com presets (marco 057) |
|---|---|---|
| Claude (cena) | **estimativa** US$ 15 a 25 | **meta** US$ 1 a 3 (só ajustes e gags fora do preset) |
| Claude (roteiro de 3 a 5 atos) | **estimativa** US$ 0,50 a 1,50 | igual |
| GPU alugada (render dos atos em paralelo) | **estimativa** 0,5 a 1 h × US$ 0,50 a 1,00/h = US$ 0,25 a 1,00 | igual |
| Armazenamento (R2) e WhatsApp | < US$ 0,10 | igual |
| Taxa de pagamento (Pix/cartão, **a confirmar** no Mercado Pago) | 1% a 5% de R$ 120 = US$ 0,20 a 1,10 | igual |
| **Total** | **US$ 16 a 29** | **US$ 2 a 7** |

R$ 120 ≈ US$ 22. **Sem presets a margem é zero ou negativa; com presets fica entre 70% e 90%.** Por isso a ordem
dos marcos põe presets (057) antes da plataforma web (058).

Preço mínimo para margem de 50%: o dobro do custo total. Hoje seria US$ 32 a 58 (R$ 175 a 315); com presets,
US$ 4 a 14 (R$ 22 a 75). A meta de R$ 120 só se sustenta com presets.

## Capacidade

5 vídeos/dia × ~1 h de GPU = ~5 h de GPU por dia, uma GPU sob demanda basta. O gateway leva ~25 min por ato com o
Claude escrevendo tudo; com presets, alguns minutos. A RX 580 local segue com os vídeos de afiliado.

## A medir

1. Vídeo de 3 min real (marco 056): custo do Claude por ato e tempo de render por ato.
2. Mesmo vídeo com preset (marco 057): custo do Claude só nos ajustes.
3. Render na GPU alugada (marco 059): tempo por quadro comparado com a RX 580, e preço por hora.
4. Taxas reais do meio de pagamento.

## Três frentes (decisão de 14/12/2026)

A landing apresenta as três frentes, cada uma com selo de status; nenhuma funcionalidade inexistente aparece como pronta.

| Frente | Hoje | Falta | Selo |
|---|---|---|---|
| 1. Vídeo 3D por roteiro (R$ 120 até 3 min) | esteira, progresso no WhatsApp, painel | presets (057), 3 min em atos (056), GPU (059), pagamento e contas (058b) | Lista de espera, depois Disponível |
| 2. Vídeo 3D + link de venda + postagem | publicador YouTube e TikTok pausado, só conta própria; link Shopee manual | OAuth do cliente, auditoria das APIs, rótulo de IA e divulgação comercial | Em breve |
| 3. IA que escolhe os itens da semana | pesquisa YouTube/Trends via Lumi, disparo manual | agenda, cotas, multiusuário, produto e link automáticos | Em breve |

Integrações do cliente (Google/YouTube, TikTok, Instagram) exigem aprovação de app em cada plataforma; os prazos ainda
não foram verificados. Os tokens dos clientes são dado sensível: criptografados, escopo mínimo, revogação em um clique.

## Reembolso (decisão de 14/12/2026)

Reembolso total, pelo mesmo meio de pagamento, se: o vídeo não for entregue em até 24 h após a aprovação do roteiro;
o vídeo reprovar na verificação automática; ou divergir do roteiro aprovado. Duas rodadas de ajuste incluídas.
Texto final sujeito a revisão jurídica.

## Planos (hipóteses a testar, sem preço decidido)

Avulso R$ 120 por vídeo (decidido); pacote de 10 vídeos com desconto; assinatura "Radar semanal" (frente 3); assinatura
"Piloto automático" (frentes 2 e 3, só depois das APIs aprovadas). Preço mínimo de cada um = custo medido ÷ 0,5.

R$ 18 mil por mês (120 × 5 × 30) é faturamento bruto: descontam taxa do Mercado Pago, Claude, GPU, armazenamento,
imposto e suporte. Com presets a margem tende a ser alta; sem eles, fica perto de zero.
