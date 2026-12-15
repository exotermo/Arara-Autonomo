// Bookmarklet "Enviar para o Arara" (Mercado Livre, Central de afiliados). Roda NO SEU navegador, só quando você clica.
// Rola a página até carregar tudo, junta os cartões visíveis (título, link, texto, preços, imagem) e baixa arquivo arara-ml-<hora>.json.
// Não lê cookies, não envia nada pela rede: só baixa um arquivo local. Depois: radar importar-ml --pasta ~/Downloads
(async () => {
  const titulos = () => document.querySelectorAll('a.poly-component__title');
  let ultimo = -1, parados = 0;
  for (let i = 0; i < 80 && parados < 3; i++) {
    window.scrollTo(0, document.body.scrollHeight);
    await new Promise((r) => setTimeout(r, 1200));
    const n = titulos().length; parados = n === ultimo ? parados + 1 : 0; ultimo = n;
  }
  const cartoes = [];
  for (const a of titulos()) {
    let raiz = a;
    while (raiz.parentElement && raiz.parentElement.querySelectorAll('a.poly-component__title').length === 1) raiz = raiz.parentElement;
    cartoes.push({
      href: a.href, titulo: a.textContent.trim(), txt: raiz.innerText.replace(/\s+/g, ' ').trim().slice(0, 600),
      precos: [...raiz.querySelectorAll('[aria-label]')].map((e) => e.getAttribute('aria-label')).filter((t) => /reais/i.test(t)).slice(0, 6),
      img: (raiz.querySelector('img') || {}).src || null,
    });
  }
  const blob = new Blob([JSON.stringify({ fonte: 'ml-afiliados', cartoes })], { type: 'application/json' });
  const l = document.createElement('a');
  l.href = URL.createObjectURL(blob); l.download = `arara-ml-${new Date().toISOString().replace(/[:.]/g, '-')}.json`;
  document.body.appendChild(l); l.click(); l.remove();
  alert(`Arara: ${cartoes.length} produtos salvos em Downloads.`);
})();
