import { useEffect, useState } from 'react'
import { api, type VideoTikTok } from '../api'

export function VideosTikTok() {
  const [rodada, atualizar] = useState(0)
  const [conta, definirConta] = useState<string | null>(null)
  const [videos, definirVideos] = useState<VideoTikTok[]>()
  const [erro, falhar] = useState('')

  useEffect(() => {
    let ativo = true
    async function carregar() {
      const painel = await api.tiktok()
      if (!ativo) return
      if (!painel.conectado) {
        definirConta('')
        return
      }
      definirConta(painel.conta)
      const { items } = await api.videosTikTok()
      if (ativo) definirVideos(items)
    }
    carregar().catch(e => { if (ativo) falhar(e.message) })
    return () => { ativo = false }
  }, [rodada])

  return <section>
    <header className="pagina-topo">
      <div>
        <a className="sobretitulo" href="#/arquivos">← Arquivos</a>
        <h1>Meus vídeos no TikTok</h1>
        {conta && <p className="lide">Vídeos públicos de <b>{conta}</b></p>}
      </div>
    </header>
    {erro ? <div className="bloco">
      <p className="erro" role="alert">{erro}</p>
      <button className="botao" onClick={() => { falhar(''); atualizar(n => n + 1) }}>Tentar de novo</button>
    </div> : conta === '' ? <a className="botao" href="#/integracoes">Conecte o TikTok</a>
      : !videos ? <p role="status">Carregando vídeos do TikTok…</p>
      : videos.length === 0 ? <p className="bloco vazio">Nenhum vídeo público nesta conta</p>
      : <ul className="arquivos">
        {videos.map(video => <li className="arquivo video-tiktok" key={video.id}>
          {video.capa ? <img src={video.capa} alt="" loading="lazy" />
            : <span className="arquivo-ico" aria-hidden="true">🎬</span>}
          <div>
            <time className="nota" dateTime={video.publicadoEm}>{new Date(video.publicadoEm).toLocaleDateString('pt-BR')}</time>
            <h2>{video.titulo || 'Vídeo sem título'}</h2>
            <dl>
              {Object.entries({
                Visualizações: video.views, Curtidas: video.curtidas,
                Comentários: video.comentarios, Compartilhamentos: video.compartilhamentos,
              }).map(([nome, valor]) => <div key={nome}>
                <dt className="nota">{nome}</dt>
                <dd>{valor.toLocaleString('pt-BR')}</dd>
              </div>)}
            </dl>
            {video.url && <a href={video.url} target="_blank" rel="noopener noreferrer">Abrir no TikTok</a>}
          </div>
        </li>)}
      </ul>}
  </section>
}
