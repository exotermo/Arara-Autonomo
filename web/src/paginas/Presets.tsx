import { useEffect, useRef, useState } from 'react'
import { PRESETS, type PresetInfo } from '../presets'
import { transicionar } from '../rota'
import { creditos, useCustoPresets } from '../useCustoPresets'
import './presets.css'

const filtros = ['Todos', '3D', '2D'] as const
type Filtro = typeof filtros[number]

export function filtrarPresets(filtro: Filtro) {
  return PRESETS.filter(p => filtro === 'Todos' || p.estilo === filtro)
}

function Previa({ p }: { p: PresetInfo }) {
  const area = useRef<HTMLDivElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const [visivel, setVisivel] = useState(false)
  const [reduzir, setReduzir] = useState(false)
  const [erro, setErro] = useState(false)
  const [poster, setPoster] = useState(false)
  const [tocando, setTocando] = useState(false)

  useEffect(() => {
    if (!p.exemplo) return
    const media = matchMedia('(prefers-reduced-motion: reduce)')
    const atualizar = () => setReduzir(media.matches)
    atualizar()
    media.addEventListener('change', atualizar)
    const observer = new IntersectionObserver(([entrada]) => setVisivel(entrada.isIntersecting))
    observer.observe(area.current!)
    return () => {
      media.removeEventListener('change', atualizar)
      observer.disconnect()
    }
  }, [p.exemplo])

  const ativo = visivel && !reduzir && !erro && !!p.exemplo
  useEffect(() => {
    if (!ativo) setTocando(false)
  }, [ativo])

  function tocar() {
    void video.current?.play().catch(() => setTocando(false))
  }
  const parar = () => video.current?.pause()

  return (
    <div className="amostra" ref={area}>
      <span aria-hidden="true">{p.emoji}</span>
      {visivel && !erro && p.exemplo && p.poster && (
        <img src={p.poster} alt="" hidden={!poster} onLoad={() => setPoster(true)} onError={() => setPoster(false)} />
      )}
      {ativo && (
        <button type="button" aria-label={`Prévia de ${p.nome}`} aria-pressed={tocando}
          onPointerEnter={e => { if (e.pointerType === 'mouse') tocar() }}
          onPointerLeave={e => { if (e.pointerType === 'mouse') parar() }}
          onFocus={e => { if (e.currentTarget.matches(':focus-visible')) tocar() }}
          onBlur={parar} onClick={() => video.current?.paused ? tocar() : parar()}>
          <video ref={video} src={p.exemplo} poster={p.poster} muted loop playsInline preload="none"
            onPlaying={() => setTocando(true)} onPause={() => setTocando(false)} onError={() => setErro(true)} />
          {poster && <span aria-hidden="true">{tocando ? 'Ⅱ' : '▶'}</span>}
        </button>
      )}
      <b>{p.estilo}</b>
    </div>
  )
}

type Saldo = { saldo?: number | null }

export function CartaoPreset({ p, saldo, custo }: Saldo & { p: PresetInfo; custo?: number }) {
  const insuficiente = saldo != null && custo != null && saldo < custo
  return (
    <article className="modelo" data-preset={p.id}>
      <Previa p={p} />
      <div className="modelo-info">
        <div className="modelo-selos">
          <span className={p.pronto ? 'disponivel' : 'futuro'}>{p.pronto ? 'Disponível' : 'Em breve'}</span>
          {custo != null && <strong>{creditos(custo)}</strong>}
        </div>
        <h2>{p.nome}</h2>
        <p>{p.desc}</p>
        {p.id === 'claude_livre' && <small>✨ O Claude cria a cena do zero.</small>}
        <div className="modelo-tags">{p.tags?.map(tag => <span key={tag}>{tag}</span>)}</div>
        {p.pronto && (insuficiente ? (
          <div className="modelo-acoes">
            <button className="botao" disabled>Créditos insuficientes</button>
            <a href="#/comprar">Ver planos</a>
          </div>
        ) : <a className="botao primario" href={`#/novo?preset=${p.id}`}>Usar em um vídeo</a>)}
      </div>
    </article>
  )
}

export function Presets({ saldo }: Saldo) {
  const [filtro, setFiltro] = useState<Filtro>('Todos')
  const custo = useCustoPresets()
  const rota = { pagina: 'presets' } as const
  return (
    <section className="catalogo">
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Presets de animação</h1>
          <p className="lide">Escolha o ritmo, a câmera e as reações para o seu vídeo.</p>
        </div>
        {saldo != null && <strong>Você tem {creditos(saldo)}</strong>}
      </header>
      <div className="modelo-filtros" role="group" aria-label="Estilo de animação">
        {filtros.map(f => (
          <button className="botao" key={f} aria-pressed={f === filtro}
            onClick={() => f !== filtro && transicionar(rota, rota, () => setFiltro(f))}>{f}</button>
        ))}
      </div>
      <div className="modelos">
        {filtrarPresets(filtro).map(p => <CartaoPreset key={p.id} p={p} saldo={saldo} custo={custo(p.id)} />)}
      </div>
    </section>
  )
}
