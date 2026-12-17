import { Esqueleto } from '../componentes/Basicos'
import { useEffect, useState } from 'react'
import { api, type DemoNicho, type DemoProduto, type DemoVideo } from '../api'

const BRL = (n: number | null) => n == null ? '—' : n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const PARTES: [keyof DemoProduto['partes'], string, number][] = [['demanda', 'Demanda', 30], ['provaSocial', 'Prova social', 25], ['preco', 'Preço', 15], ['video', 'Cabe em vídeo 3D', 20]]

/** Vitrine pública: o visitante vê o resultado antes de pagar. Vídeos de exemplo e uma amostra do Radar (3 produtos reais). */
export function Demo() {
  const [videos, setVideos] = useState<DemoVideo[] | null>(null)
  const [nichos, setNichos] = useState<DemoNicho[]>([])
  const [nicho, setNicho] = useState('')
  const [amostra, setAmostra] = useState<{ items: DemoProduto[]; total: number } | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    api.demoVideos().then(setVideos).catch(() => setVideos([]))
    api.demoNichos().then((n) => { setNichos(n); setNicho((x) => x || n[0]?.slug || '') }).catch((e: Error) => setErro(e.message))
  }, [])
  useEffect(() => {
    if (!nicho) return
    setAmostra(null); setErro(null)
    api.demoRadar(nicho).then(setAmostra).catch((e: Error) => setErro(e.message))
  }, [nicho])

  return (
    <main className="auth comprar demo">
      <h1>Veja antes de pagar</h1>
      <p className="lide">Assista a vídeos feitos pelo Arara, veja a IA escolher produtos de um nicho e peça a prévia do seu produto. Você só paga depois de ver o resultado.</p>

      <section className="bloco" aria-labelledby="demo-videos">
        <h2 id="demo-videos">1. O vídeo 3D</h2>
        {videos === null && <Esqueleto n={1} />}
        {videos?.length === 0 && <p className="nota">Os vídeos de exemplo entram aqui em breve. Enquanto isso, peça a prévia do seu produto abaixo.</p>}
        <div className="demo-videos">
          {(videos ?? []).map((v) => (
            <figure key={v.arquivo}>
              <video controls preload="metadata" playsInline src={`/api/v1/public/demo/videos/${v.arquivo}`} aria-label={v.titulo} />
              <figcaption>{v.titulo}</figcaption>
            </figure>
          ))}
        </div>
      </section>

      <section className="bloco" aria-labelledby="demo-radar">
        <h2 id="demo-radar">2. A IA escolhendo produtos</h2>
        <p className="nota">Escolha um nicho e veja 3 produtos reais que o Radar encontrou, com o porquê de cada nota. Quem assina vê a lista completa e recebe o link de afiliado.</p>
        <label>Nicho
          <select value={nicho} onChange={(e) => setNicho(e.target.value)}>
            {nichos.map((n) => <option key={n.slug} value={n.slug}>{n.nome}</option>)}
          </select>
        </label>
        {erro && <p className="erro" role="alert">{erro}</p>}
        {!amostra && !erro && nicho && <p className="nota">Buscando…</p>}
        <div className="demo-produtos">
          {(amostra?.items ?? []).map((p) => (
            <article key={p.nome} className="produto">
              <div className="produto-img">{p.imagemUrl ? <img src={p.imagemUrl} alt="" loading="lazy" referrerPolicy="no-referrer" /> : <span aria-hidden="true">📦</span>}
                <span className="score" aria-label={`Pontuação ${p.score} de 100`}>{Math.round(p.score)}</span></div>
              <div className="produto-corpo">
                <h3 title={p.nome}>{p.nome}</h3>
                <p className="produto-nums"><b>{BRL(p.preco)}</b>{p.avaliacao != null && <span>★ {p.avaliacao.toLocaleString('pt-BR')}</span>}</p>
                <ul className="porque-lista">{PARTES.map(([k, nome, max]) => <li key={k}><span>{nome}</span><i><b style={{ width: `${Math.min(100, (p.partes[k] / max) * 100)}%` }} /></i><em>{p.partes[k]}/{max}</em></li>)}</ul>
              </div>
            </article>
          ))}
        </div>
        {amostra && <p className="nota">Mostrando 3 de {amostra.total.toLocaleString('pt-BR')} produtos deste nicho.</p>}
      </section>

      <section className="bloco" aria-labelledby="demo-cta">
        <h2 id="demo-cta">3. Seu produto</h2>
        <p>Conte o que você vende e receba uma prévia gratuita em vídeo, com marca d’água. Gostou? Aí você paga por Pix e libera o vídeo final.</p>
        <p><a className="botao primario" href="#/previa">Pedir minha prévia grátis</a> <a className="botao" href="#/comprar">Ver planos e preços</a></p>
      </section>
    </main>
  )
}
