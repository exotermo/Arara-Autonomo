import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { motores, previas, type Motor, type PresetApi } from '../presets'
import { transicionar, useSondagem } from '../rota'
import { creditos, referencia } from '../editorPreset'
import './presets.css'

function Previa({ preset }: { preset: PresetApi }) {
  const p = preset.sistema ? previas[preset.slug] : undefined
  const area = useRef<HTMLDivElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const [visivel, setVisivel] = useState(false)
  const [reduzir, setReduzir] = useState(false)
  const [erro, setErro] = useState(false)
  const [poster, setPoster] = useState(false)
  const [tocando, setTocando] = useState(false)

  useEffect(() => {
    if (!p?.exemplo) return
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
  }, [p?.exemplo])

  const ativo = visivel && !reduzir && !erro && !!p?.exemplo
  useEffect(() => {
    if (!ativo) setTocando(false)
  }, [ativo])

  function tocar() {
    void video.current?.play().catch(() => setTocando(false))
  }
  const parar = () => video.current?.pause()

  return (
    <div className="amostra" ref={area}>
      <span aria-hidden="true">{p?.emoji ?? (preset.motor === '2d_papel' ? '✂️' : '🎬')}</span>
      {visivel && !erro && p?.exemplo && p.poster && (
        <img src={p.poster} alt="" hidden={!poster} onLoad={() => setPoster(true)} onError={() => setPoster(false)} />
      )}
      {ativo && (
        <button type="button" aria-label={`Prévia de ${preset.titulo}`} aria-pressed={tocando}
          onPointerEnter={e => { if (e.pointerType === 'mouse') tocar() }}
          onPointerLeave={e => { if (e.pointerType === 'mouse') parar() }}
          onFocus={e => { if (e.currentTarget.matches(':focus-visible')) tocar() }}
          onBlur={parar} onClick={() => video.current?.paused ? tocar() : parar()}>
          <video ref={video} src={p?.exemplo} poster={p.poster} muted loop playsInline preload="none"
            onPlaying={() => setTocando(true)} onPause={() => setTocando(false)} onError={() => setErro(true)} />
          {poster && <span aria-hidden="true">{tocando ? 'Ⅱ' : '▶'}</span>}
        </button>
      )}
      <b>{motores[preset.motor]}</b>
    </div>
  )
}

type Acao = 'duplicar' | 'apagar'

export function CartaoPreset({ p, saldo, ocupado, agir }: {
  p: PresetApi; saldo: number; ocupado: boolean; agir: (p: PresetApi, acao: Acao) => void
}) {
  const insuficiente = saldo >= 0 && saldo < p.custo
  return (
    <article className="modelo" data-preset={p.slug}>
      <Previa preset={p} />
      <div className="modelo-info">
        <div className="modelo-selos">
          <strong>{creditos(p.custo)}</strong>
          {!p.sistema && <small>Versão {p.versao}</small>}
        </div>
        <h3>{p.titulo}</h3>
        <p>{p.descricao}</p>
        {p.spec.claude === 'sempre' && <small>✨ O Claude cria a cena do zero.</small>}
        <div className="modelo-acoes">
          {insuficiente ? <>
            <button className="botao" disabled>Créditos insuficientes</button>
            <a href="#/comprar">Ver planos</a>
          </> : <a className="botao primario" href={`#/novo?preset=${referencia(p)}`}>Usar</a>}
          <div>
            {!p.sistema && <a href={`#/presets/${p.id}`}>Editar</a>}
            <button disabled={ocupado} onClick={() => agir(p, 'duplicar')}>Duplicar</button>
            {!p.sistema && <button disabled={ocupado} onClick={() => agir(p, 'apagar')}>Apagar</button>}
          </div>
        </div>
      </div>
    </article>
  )
}

export function Presets() {
  const [filtro, setFiltro] = useState<Motor | ''>('')
  const [rodada, atualizar] = useState(0)
  const { dados, erro } = useSondagem(api.presets, 60000, [rodada])
  const [ocupado, ocupar] = useState(false)
  const [falha, setFalha] = useState('')
  const [aviso, setAviso] = useState('')
  const mensagem = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (aviso || falha) mensagem.current?.scrollIntoView({ block: 'nearest' })
  }, [aviso, falha])
  const rota = { pagina: 'presets' } as const

  async function agir(p: PresetApi, acao: Acao) {
    if (acao === 'apagar' && !confirm(`Apagar “${p.titulo}” dos seus presets?`)) return
    ocupar(true)
    setFalha('')
    setAviso('')
    try {
      if (acao === 'apagar') {
        await api.apagarPreset(p.id)
        setAviso('Preset apagado.')
      } else {
        const copia = await api.duplicarPreset(p.id)
        setAviso(`“${copia.titulo}” foi adicionado a Meus presets.`)
      }
      atualizar(n => n + 1)
    } catch (e) {
      setFalha((e as Error).message)
    } finally {
      ocupar(false)
    }
  }

  if (!dados) return erro ? <p role="alert" className="erro">{erro}</p> : <p>Carregando presets…</p>
  const meus = dados.items.filter(p => !p.sistema).length
  const filtros = Array.from(new Set<Motor | ''>(['', ...dados.items.map(p => p.motor)]))
  return (
    <section className="catalogo">
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Presets de animação</h1>
          <p className="lide">Escolha um estilo ou duplique um preset para personalizar.</p>
        </div>
        <a className="botao primario" href="#/presets/novo">Criar preset</a>
      </header>
      <div className="modelo-filtros" role="group" aria-label="Motor">
        {filtros.map(f => (
          <button className="botao" key={f} aria-pressed={f === filtro}
            onClick={() => f !== filtro && transicionar(rota, rota, () => setFiltro(f))}>{f ? motores[f] : 'Todos'}</button>
        ))}
        {dados.creditos >= 0 && <strong>Você tem {creditos(dados.creditos)}</strong>}
      </div>
      <div ref={mensagem}>
        {(falha || erro) && <p className="erro" role="alert">{falha || erro}</p>}
        {aviso && <p role="status" className="aviso-ok">{aviso}</p>}
      </div>
      {[true, false].map(sistema => {
        const items = dados.items.filter(p => p.sistema === sistema && (!filtro || p.motor === filtro))
        return <section key={String(sistema)}>
          <h2>{sistema ? 'Do Arara' : `Meus presets (${meus}/${dados.limite})`}</h2>
          {!items.length && <p className="nota">{!sistema && !meus ? 'Crie ou duplique um preset para começar.' : 'Nenhum preset com este motor.'}</p>}
          <div className="modelos">
            {items.map(p => <CartaoPreset key={p.id} p={p} saldo={dados.creditos} ocupado={ocupado} agir={agir} />)}
          </div>
        </section>
      })}
    </section>
  )
}
