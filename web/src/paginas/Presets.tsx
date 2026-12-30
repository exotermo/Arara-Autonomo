import { ResumoElenco } from './Elenco'
import { useEffect, useRef, useState } from 'react'
import { AbasPresets } from './Acervo'
import { DetalhesPreset } from './DetalhesPreset'
import { api } from '../api'
import { motores, previas, type Motor, type PresetApi } from '../presets'
import { ir, parametros, transicionar, useSondagem } from '../rota'
import { creditos, emoji, estilos, localizar, referencia } from '../editorPreset'
import './presets.css'

function Previa({ preset }: { preset: PresetApi }) {
  const p = preset.sistema && preset.slug !== 'claude_livre' ? previas[preset.slug] : undefined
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
      <span aria-hidden="true">{emoji(preset)}</span>
      {visivel && !erro && p?.exemplo && p.poster && (
        <img src={p.poster} alt="" hidden={!poster} onLoad={() => setPoster(true)} onError={() => setPoster(false)} />
      )}
      {ativo && (
        <button type="button" aria-label={`Ver detalhes de ${preset.titulo}`} data-tocando={tocando}
          onPointerEnter={e => { if (e.pointerType === 'mouse') tocar() }}
          onPointerLeave={e => { if (e.pointerType === 'mouse') parar() }}
          onFocus={e => { if (e.currentTarget.matches(':focus-visible')) tocar() }}
          onBlur={parar} onClick={parar}>
          <video ref={video} src={p?.exemplo} poster={p.poster} muted loop playsInline preload="none"
            onPlaying={() => setTocando(true)} onPause={() => setTocando(false)} onError={() => setErro(true)} />
          {poster && <span aria-hidden="true">{tocando ? 'Ⅱ' : '▶'}</span>}
        </button>
      )}
      <b>{motores[preset.motor]}</b>
    </div>
  )
}

type Acao = 'duplicar' | 'apagar' | 'copiarEditar'
type Props = {
  p: PresetApi; saldo: number; ocupado: boolean; agir: (p: PresetApi, acao: Acao) => void
}

function Acoes({ p, saldo, ocupado, agir, detalhes }: Props & { detalhes?: boolean }) {
  const insuficiente = saldo >= 0 && saldo < p.custo
  return (
    <div className="modelo-acoes">
      {insuficiente ? <>
        <button className="botao" disabled>Créditos insuficientes</button>
        <a href="#/comprar">Ver planos</a>
      </> : <a className="botao primario" href={`#/novo?preset=${referencia(p)}`}>Usar em um vídeo</a>}
      <div>
        {!p.sistema && <a href={`#/presets/${p.id}`}>Editar</a>}
        <button disabled={ocupado} onClick={() => agir(p, detalhes ? 'copiarEditar' : 'duplicar')}>{detalhes ? 'Duplicar e editar' : 'Duplicar'}</button>
        {!p.sistema && <button disabled={ocupado} onClick={() => agir(p, 'apagar')}>Apagar</button>}
      </div>
    </div>
  )
}

export function CartaoPreset(props: Props & { abrir?: () => void }) {
  const { p, abrir } = props
  return (
    <article className="modelo" data-preset={p.slug} onClick={e => {
      if (!(e.target as Element).closest('.modelo-acoes a, .modelo-acoes button')) abrir?.()
    }}>
      <Previa preset={p} />
      <div className="modelo-info">
        <div className="modelo-selos">
          <strong>{creditos(p.custo)}</strong>
          {!p.sistema && <small>Versão {p.versao}</small>}
        </div>
        <h3><button aria-haspopup="dialog">{p.titulo}</button></h3>
        <p>{p.descricao}</p>
        {p.motor !== '25d_camadas' && p.spec.claude === 'sempre' && <small>✨ O Claude cria a cena do zero.</small>}
        <Acoes {...props} />
      </div>
    </article>
  )
}

export function Presets() {
  return <><AbasPresets atual="presets" /><CatalogoPresets /></>
}

function CatalogoPresets() {
  const [filtro, setFiltro] = useState<Motor | ''>('')
  const [ver, setVer] = useState(() => parametros(location.hash).get('ver'))
  const { dados: schema, erro: erroSchema } = useSondagem(api.presetSchema, 300000, [])
  useEffect(() => {
    const ler = () => setVer(parametros(location.hash).get('ver'))
    addEventListener('hashchange', ler)
    return () => removeEventListener('hashchange', ler)
  }, [])
  function mostrar(ref: string | null) {
    history.replaceState(history.state, '', ref ? `#/presets?ver=${encodeURIComponent(ref)}` : '#/presets')
    setVer(ref)
    setFalha('')
  }
  const [rodada, atualizar] = useState(0)
  const { dados, erro } = useSondagem(api.presets, 60000, [rodada])
  const [ocupado, ocupar] = useState(false)
  const [falha, setFalha] = useState('')
  const [aviso, setAviso] = useState('')
  const mensagem = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!ver && (aviso || falha)) mensagem.current?.scrollIntoView({ block: 'nearest' })
  }, [aviso, falha, ver])
  const rota = { pagina: 'presets' } as const

  async function agir(p: PresetApi, acao: Acao) {
    if (acao === 'apagar' && !confirm(`Apagar “${p.titulo}” dos seus presets?`)) return
    ocupar(true)
    setFalha('')
    setAviso('')
    try {
      if (acao === 'apagar') {
        await api.apagarPreset(p.id)
        mostrar(null)
        setAviso('Preset apagado.')
      } else {
        const copia = await api.duplicarPreset(p.id)
        if (acao === 'copiarEditar') return ir(`#/presets/${copia.id}`)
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
  const disponiveis = schema ? (schema.properties.motor.enum as Motor[]).filter(m => schema['x-motores'][m].pronto) : []
  const filtros: (Motor | '')[] = ['', ...disponiveis]
  const selecionado = localizar(dados.items, ver)
  const props = { saldo: dados.creditos, ocupado, agir }
  return (
    <section className="catalogo">
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Presets de animação</h1>
          <p className="lide">Escolha um estilo ou duplique um preset para personalizar.</p>
        </div>
        <div className="criar-presets">
          <a className="botao" href="#/presets/novo?gerar=1">✨ Gerar preset</a>
          <a className="botao primario" href="#/presets/novo">Criar preset</a>
        </div>
      </header>
      <ResumoElenco />
      <div className="modelo-filtros" role="group" aria-label="Motor">
        {filtros.map(f => (
          <button className="botao" key={f} aria-pressed={f === filtro}
            onClick={() => f !== filtro && transicionar(rota, rota, () => setFiltro(f))}>{f ? estilos[f] : 'Todos'}</button>
        ))}
        {dados.creditos >= 0 && <strong>Você tem {creditos(dados.creditos)}</strong>}
      </div>
      {erroSchema && <p className="erro">Não foi possível carregar os estilos. {erroSchema}</p>}
      {selecionado && <DetalhesPreset key={selecionado.id} p={selecionado} fechar={() => mostrar(null)}>
        {falha && <p className="erro" role="alert">{falha}</p>}
        <Acoes p={selecionado} {...props} detalhes />
      </DetalhesPreset>}
      {ver && !selecionado && <p role="status">Preset indisponível.</p>}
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
            {items.map(p => <CartaoPreset key={p.id} p={p} {...props} abrir={() => mostrar(referencia(p))} />)}
          </div>
        </section>
      })}
    </section>
  )
}
