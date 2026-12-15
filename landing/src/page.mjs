import {config as c} from './config.ts'

const steps = [
  ['Faça o pedido','Envie a ideia ou o roteiro e escolha um preset de animação.'],
  ['Aprove o roteiro','Confira o texto pelo WhatsApp e peça mudanças antes de aprovar.'],
  ['Veja o progresso','Acompanhe a montagem da cena e a renderização pela barra no WhatsApp.'],
  ['Confira a prévia','Assista, peça ajustes se precisar e aprove a versão que vai receber.'],
  ['Receba o vídeo','Baixe o arquivo vertical e a legenda em SRT. Agora é com você!']
]
const descriptions = {
  roteiro:'Você manda a ideia ou o roteiro, escolhe um preset e recebe o vídeo. R$ 120 por vídeo de até 3 minutos.',
  postagem:'Vamos vincular seu link de afiliado ao vídeo e publicar nas redes que você conectar, com sua aprovação.',
  itens:'A IA vai buscar produtos em alta no Google Trends e no YouTube, gerar links e programar as postagens dos vídeos. Você vai aprovar tudo pelo WhatsApp.'
}
const questions = [
  ['Preciso ter conta Shopee?', 'Para pedir só o vídeo, não. Para usar links de afiliado, você precisa participar do programa da plataforma escolhida.'],
  ['Vocês postam por mim?', 'A postagem está prevista para as duas opções marcadas “Em breve”. No vídeo por roteiro, você publica.'],
  ['De quem é o vídeo?', 'Você recebe o arquivo para publicar. A titularidade e os limites de uso dos modelos serão detalhados nos termos antes da abertura dos pedidos.'],
  ['Posso mudar o roteiro?', 'Sim, peça alterações pelo WhatsApp antes de aprovar. Uma mudança de ideia depois da aprovação precisa ser combinada com a equipe.'],
  ['O que acontece se eu não gostar?', 'Indique o que mudar na prévia. Você tem até duas rodadas de ajuste. O reembolso integral cobre os casos descritos na garantia, sem limitar seus direitos legais.'],
  ['Meus dados estão seguros?', 'Restringimos o acesso aos dados do pedido. As autorizações de redes serão criptografadas. Veja os prazos de exclusão na política de privacidade.'],
  ['Preciso aparecer ou gravar a voz?', 'Não. A produção inclui personagem 3D e narração.'],
  ['Quando começa o prazo de 24 horas?', 'Quando você aprova o roteiro pelo WhatsApp. O pedido entra na fila após a confirmação do pagamento.'],
  ['Quanto custa entrar na lista?', 'Nada. O cadastro é para receber o aviso de lançamento. O pagamento só acontece ao fazer um pedido.'],
  ['O que é um arquivo SRT?', 'É um arquivo de texto que indica quando cada frase da legenda aparece e desaparece. Você pode importá-lo em um editor compatível.'],
  ['Posso enviar só uma ideia?', 'Sim. Conte qual é o produto e o que quer destacar. Você confere o roteiro antes de começar a produção.']
]
const brand = `<a class="brand" href="#inicio"><img src="/icon.svg" alt="" width="38" height="38">${c.name}</a>`
const contact = `<a href="mailto:${c.privacy}">${c.privacy}</a>`
const wait = (key='roteiro', label='Entrar na lista de espera') =>
  `<button class="btn" data-service="${key}">${label}</button>`
const entries = Object.entries(c.services)
const title = `${c.name} | Vídeos 3D para afiliados`
const description = 'Transforme sua ideia em um vídeo vertical com personagem 3D, voz e legenda. Aprove pelo WhatsApp. R$ 120 por vídeo de até 3 minutos.'

export function page(demo, captions) {
return `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}</title>
<meta name="description" content="${description}">
<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="website">
<meta property="og:locale" content="pt_BR">
<meta property="og:url" content="${c.origin}/">
<meta property="og:image" content="${c.origin}/claquete.svg">
<meta property="og:image:alt" content="Claquete violeta da ${c.name}">
<link rel="canonical" href="${c.origin}/">
<link rel="icon" href="/icon.svg">
<link rel="preload" href="/jakarta.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">
<script type="module" src="/form.js"></script>
</head>
<body id="inicio">
<a class="skip" href="#principal">Ir ao conteúdo</a>
<header><div class="wrap">${brand}
<nav aria-label="Principal"><a href="#como">Como funciona</a><a href="#opcoes">Soluções</a><a href="#preco">Preço</a><a href="#faq">Dúvidas</a></nav>
${wait('roteiro','Lista de espera')}</div></header>
<main id="principal">
<section class="hero wrap">
<div>
<span class="tag"><i></i> Para afiliados da Shopee</span>
<h1>Sua ideia vira<br> um <em>vídeo 3D.</em></h1>
<p>Mande a ideia ou o roteiro. Receba um vídeo vertical com personagem, voz e legenda. Você acompanha e aprova tudo pelo WhatsApp.</p>
${wait('roteiro','Quero meu vídeo')}
<small>${c.launched?'Disponível':'Lista de espera'} · R$ 120 por vídeo de até 3 min</small>
</div>
<div class="stage">
<div class="orbit"></div><div class="orbit"></div>
${demo ? `<video controls playsinline preload="metadata" aria-label="Demonstração da ${c.name}" src="${c.demo}">${captions?`<track default kind="captions" label="Português" srclang="pt-BR" src="${c.captions}">`:''}</video>` :
`<div class="poster"><span>DEMO</span><img src="/claquete.svg" alt="Claquete violeta" width="320" height="320"><strong>Demonstração em breve</strong></div>
<b class="format">9 : 16</b><b class="voice" aria-hidden="true">▂▅▇▃▆█▅▂</b>
<div class="progress"><strong>Produção 3D</strong>66%<div></div></div>`}
</div>
</section>
<section id="como"><div class="wrap">
<h2>Como funciona</h2>
<ol>${steps.map(([name,text])=>`<li><h3>${name}</h3><p>${text}</p></li>`).join('')}</ol>
</div></section>
<section id="opcoes" class="wrap">
<h2>Até onde a gente vai com você?</h2>
<p>Escolha só o vídeo, inclua a postagem ou deixe até a pesquisa dos produtos por nossa conta quando o pacote completo chegar.</p>
<div class="cards">${entries.map(([key,name],i)=>`<article>
<span class="tag">${i?'Em breve':c.launched?'Disponível':'Lista de espera'}</span>
<h3>${name}</h3><p>${descriptions[key]}</p>${wait(key)}</article>`).join('')}</div>
</section>
<section class="dark"><div class="wrap split">
<div><h2>Presets de animação</h2><p>Um preset é um modelo que combina cena, personagem e câmera. Escolha o visual e a gente adapta a história ao seu produto.</p></div>
<p>Imagine uma bancada de cozinha. Hoje, o personagem apresenta uma cafeteira. Amanhã, um mixer. Reaproveitar o cenário e os enquadramentos reduz o tempo e o custo da produção e mantém o estilo dos seus vídeos.</p>
</div></section>
<section class="wrap split" id="preco">
<div><h2>R$ 120 por vídeo de até 3 minutos</h2>
<p>Vídeo 3D por roteiro, entregue em até 24 h após a aprovação do roteiro.</p>
<ul><li>Personagem, cena e voz</li><li>Vídeo vertical 9:16 e legenda em SRT</li><li>Prévia e até 2 rodadas de ajuste</li></ul></div>
<article><h3>Pix ou cartão via Mercado Pago</h3>
<p>O pagamento é antecipado. Você vê o valor final antes de pagar no checkout do Mercado Pago. O pedido só entra na fila após a confirmação do pagamento. O recibo chega por e-mail.</p>
${c.launched?`<a class="btn" href="${c.order}">Fazer pedido</a>`:wait()}</article>
</section>
<!-- REVISAR COM ADVOGADO -->
<section id="garantia"><div class="wrap split">
<div><h2>Você dá o sinal verde</h2>
<p>No WhatsApp, cada etapa tem uma barra de progresso, do roteiro à cena, ao render e à prévia. Veja um exemplo.</p>
<blockquote>🎬 ▓▓▓▓▓▓▓░░░ 66% · Render (quadro 312/624) · Fios em greve</blockquote>
<p>Responda <b>APROVAR</b> ou <b>REJEITAR</b>. Você aprova a prévia antes do arquivo final e pode pedir até 2 rodadas de ajuste. Nada é publicado sem sua aprovação.</p></div>
<div><h3>Garantia e política de reembolso</h3>
<p>Devolvemos o valor total, sem burocracia, pelo mesmo meio de pagamento se ocorrer qualquer um destes casos.</p>
<ul><li>O vídeo não for entregue em até 24 h após a aprovação do roteiro.</li>
<li>O vídeo reprovar na nossa verificação automática de qualidade.</li>
<li>O vídeo divergir do roteiro que você aprovou.</li></ul>
<p>Para solicitar, fale com a equipe no WhatsApp do pedido.</p></div>
</div></section>
<!-- REVISAR COM ADVOGADO -->
<!-- TODO: confirmar condições dos fornecedores sobre uso de conteúdo em treinamento. -->
<section class="wrap" id="privacidade">
<h2>Privacidade e LGPD</h2>
<p>Política de privacidade da ${c.name} · Encarregado de dados em ${contact}</p>
<div class="privacy">
<div><h3>O que pedimos e por quê</h3>
<p>Na lista, usamos nome, e-mail, opção de interesse e WhatsApp opcional para avisar sobre o lançamento com seu consentimento. Você pode sair pelo e-mail do encarregado.</p>
<p>No pedido, usamos seus contatos, ideias, roteiros e vídeos gerados para produzir e entregar o vídeo, atender pelo WhatsApp, cobrar, emitir recibo e cumprir obrigações legais.</p>
<h3>Acesso e segurança</h3>
<p>Só pedimos o necessário. O acesso é restrito e nunca vendemos dados. Nas futuras opções com postagem, ao conectar Google/YouTube, TikTok ou Instagram, pediremos permissões mínimas. As chaves de autorização (tokens) serão criptografadas. Você poderá revogar o acesso a qualquer momento.</p></div>
<div><h3>Prazo e compartilhamento</h3>
<p>Apagamos vídeos e roteiros ${c.retentionDays} dias após a entrega. Compartilhamos apenas o necessário com fornecedores de IA de texto, hospedagem de vídeo, processamento gráfico (GPU) para renderização e pagamento. Pode haver transferência internacional com salvaguardas para proteger os dados.</p>
<h3>Seus direitos</h3>
<p>Escreva para ${contact} para pedir acesso, correção, exclusão ou portabilidade dos dados e revogar seu consentimento, conforme o <a href="${c.law}">art. 18 da LGPD</a>.</p>
<h3>Cookies</h3><p>Esta página não usa cookies de rastreamento nem ferramentas de análise de terceiros.</p></div></div>
</section>
<section id="faq"><div class="wrap">
<h2>Perguntas frequentes</h2>
${questions.map(([q,a])=>`<details><summary>${q}</summary><p>${a}</p></details>`).join('')}
</div></section>
</main>
<footer class="dark"><div class="wrap">
${brand}
<nav aria-label="Políticas"><a href="#termos">Termos de uso</a><a href="#privacidade">Política de privacidade</a><a href="#garantia">Política de reembolso</a></nav>
<!-- REVISAR COM ADVOGADO -->
<div id="termos"><h3>Termos de uso</h3>
<p>A inscrição é gratuita e não cria um pedido. Envie apenas materiais que tenha autorização para usar. Antes de contratar, confira preço, prazo e política de reembolso. Cabe a você revisar o conteúdo e seguir as regras das plataformas onde publicar.</p></div>
<p>Encarregado de dados · ${contact}</p>
<p>${c.name} não é afiliada nem tem vínculo com a Shopee, TikTok, YouTube ou Meta</p>
</div></footer>
<dialog aria-labelledby="titulo"><button aria-label="Fechar" class="close">×</button>
<h2 id="titulo">Lista de espera</h2>
<form method="post"><fieldset>
<label>Nome<input name="nome" required autocomplete="name" maxlength="120"></label>
<label>E-mail<input type="email" name="email" required autocomplete="email" maxlength="254"></label>
<label>WhatsApp (opcional)<input name="whatsapp" type="tel" autocomplete="tel" maxlength="24"></label>
<label>Tenho interesse em<select name="frente" required>${entries.map(([key,name])=>`<option value="${key}">${name}</option>`).join('')}</select></label>
<label hidden>Site<input name="site" tabindex="-1" autocomplete="off"></label>
<label class="check"><input type="checkbox" name="consentimento" required><span>Autorizo o uso dos meus dados para receber o aviso de lançamento conforme a <a href="#privacidade" target="_blank" rel="noopener">política de privacidade (nova aba)</a>.</span></label>
<button class="btn">Entrar na lista de espera</button>
</fieldset><output aria-live="polite"></output></form></dialog>
</body></html>`
}
