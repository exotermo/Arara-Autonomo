import { useEffect, useRef } from 'react'
import { aparar, duracaoEditada, inicioFim, mover, ROTULO, tempo, TEM_INTERVALO, TRILHAS, type Item } from '../editor'
import type { Ed } from './useEditor'
import type { Player } from './usePlayer'

/** Contorno espelhado da narração (0–100) para um <svg> que escala sozinho com o zoom. */
function ondaPath(d: number[]): string {
  if (d.length === 0) return ''
  const cima = d.map((v, i) => `${i} ${50 - v / 2}`)
  const baixo = d.map((_, i) => `${d.length - 1 - i} ${50 + d[d.length - 1 - i] / 2}`)
  return `M${cima.join(' L')} L${baixo.join(' L')} Z`
}

type Arrasto = { id: string; modo: 'mover' | 'esq' | 'dir'; x0: number; item: Item; largura: number }

/** Linha do tempo em camadas, com zoom e rolagem horizontal; o cursor segue o vídeo real. */
export function LinhaDoTempo({ ed, pl, zoom, setZoom, selMarcador, aoMarcador, aoItem, aoLegenda }: {
  ed: Ed; pl: Player; zoom: number; setZoom: (z: number) => void; selMarcador: string | null; aoMarcador: (id: string) => void; aoItem: (i: Item) => void
  aoLegenda: (indice: number) => void
}) {
  const { dur } = ed
  const rascunhoT = useRef<number | null>(null)
  const quadro = useRef(0)
  const varrendo = useRef(false)
  const rolagem = useRef<HTMLDivElement>(null)
  const conteudo = useRef<HTMLDivElement>(null)
  const arrasto = useRef<Arrasto | null>(null)
  const pct = (s: number) => `${(s / dur) * 100}%`

  // Acompanha o cursor quando há zoom e o vídeo está tocando.
  useEffect(() => {
    const r = rolagem.current, c = conteudo.current
    if (!r || !c || zoom <= 100 || !pl.tocando) return
    const x = (pl.t / dur) * c.clientWidth
    if (x < r.scrollLeft + 20 || x > r.scrollLeft + r.clientWidth - 40) r.scrollLeft = Math.max(0, x - r.clientWidth / 3)
  }, [pl.t, pl.tocando, zoom, dur])

  const tempoDoX = (x: number) => {
    const c = conteudo.current
    if (!c) return 0
    const r = c.getBoundingClientRect()
    return Math.max(0, Math.min(dur, ((x - r.left) / r.width) * dur))
  }
  // Agulha: arrastar a régua, uma trilha vazia ou a cabeça move o vídeo continuamente (um seek por quadro de tela).
  const irPara = (x: number) => {
    rascunhoT.current = tempoDoX(x)
    if (quadro.current) return
    quadro.current = requestAnimationFrame(() => { quadro.current = 0; if (rascunhoT.current != null) pl.seek(rascunhoT.current) })
  }
  const comecarVarredura = (e: React.PointerEvent) => {
    if (e.button !== 0) return
    varrendo.current = true
    conteudo.current?.setPointerCapture(e.pointerId)
    pl.seek(tempoDoX(e.clientX))
  }

  const iniciar = (e: React.PointerEvent, i: Item, modo: Arrasto['modo']) => {
    e.stopPropagation()
    aoItem(i)
    arrasto.current = { id: i.id, modo, x0: e.clientX, item: i, largura: conteudo.current?.clientWidth || 1 }
    ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  }
  const mexer = (e: React.PointerEvent) => {
    if (varrendo.current) { irPara(e.clientX); return }
    const a = arrasto.current
    if (!a) return
    const dt = ((e.clientX - a.x0) / a.largura) * dur
    const novo = a.modo === 'mover' ? mover(a.item, dt, dur)
      : aparar(a.item, a.modo, inicioFim(a.item, dur)[a.modo === 'esq' ? 0 : 1] + dt, dur)
    ed.aoVivo(novo)
  }
  const soltar = () => { varrendo.current = false; if (arrasto.current) { arrasto.current = null; ed.confirmarArrasto() } }
  const teclas = (e: React.KeyboardEvent, i: Item) => {
    const passo = e.shiftKey ? 1 : 0.1
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); const n = mover(i, e.key === 'ArrowLeft' ? -passo : passo, dur); ed.atualizar(i.id, n) }
    else if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); ed.remover(i.id) }
  }

  const final = duracaoEditada(ed.itens, dur)
  const selecionado = ed.itens.find((i) => i.id === ed.sel)
  const legendaOff = ed.itens.some((i) => i.tipo === 'legenda_estilo' && i.ligada === false)
  const linhas = [...TRILHAS.slice(0, 3), { id: 'fala', rotulo: 'Fala', icone: '🎙', tipos: [] as Item['tipo'][] }, TRILHAS[3], { id: 'legendas', rotulo: 'Legendas', icone: '▤', tipos: [] as Item['tipo'][] }]
  const midia = ed.midia
  const textoDe = (k: number, original: string) => ed.itens.find((i) => i.tipo === 'legenda_texto' && i.bloco === k)?.texto ?? original
  const passoMarca = zoom > 220 ? 1 : dur > 40 ? 10 : 5
  const marcas = Array.from({ length: Math.floor(dur / passoMarca) + 1 }, (_, k) => k * passoMarca)
  const rotuloClipe = (i: Item) => i.tipo === 'texto' ? (i.texto ?? '') : i.tipo === 'sfx' ? (i.efeito ?? '') : i.tipo === 'musica'
    ? (ed.catalogo?.musicas.find((m) => m.id === i.faixa)?.nome ?? i.faixa ?? 'Música') : ROTULO[i.tipo]

  return (
    <section className="ed-timeline" aria-label="Linha do tempo">
      <div className="ed-tl-top">
        <h2>Linha do tempo</h2>
        <span className="ed-pill ed-purple">{ed.itens.length} {ed.itens.length === 1 ? 'item' : 'itens'}</span>
        <button className="ed-dividir" onClick={() => ed.dividirEm(pl.t)} title="Dividir na agulha (S)" aria-label="Dividir na agulha">✂ Dividir <kbd>S</kbd></button>
        <button onClick={() => ed.sel && ed.remover(ed.sel)} disabled={!ed.sel} title="Apagar clipe selecionado (Delete)" aria-label="Apagar clipe selecionado">🗑</button>
        <span className="ed-agulha-tempo" aria-hidden="true">{tempo(pl.t)}</span>
        <div className="ed-spacer" />
        <span className="ed-muted ed-small ed-zoomlabel">Zoom</span>
        <input type="range" min={100} max={400} step={10} value={zoom} className="ed-zoom" onChange={(e) => setZoom(Number(e.target.value))} aria-label="Zoom da linha do tempo" />
      </div>
      <div className="ed-tl-body">
        <div className="ed-track-labels">
          <div>Tempo</div>
          {linhas.map((r) => <div key={r.id}><span aria-hidden="true">{r.icone}</span> {r.rotulo}</div>)}
          <div><span aria-hidden="true">⚑</span> Ajustes IA</div>
        </div>
        <div className="ed-track-scroll" ref={rolagem}>
          <div className="ed-track-content" ref={conteudo} style={{ width: `${zoom}%` }} onPointerMove={mexer} onPointerUp={soltar} onPointerCancel={soltar}>
            <div className="ed-ruler" onPointerDown={comecarVarredura} role="presentation">
              {marcas.map((s) => <span key={s} className="ed-tick" style={{ left: pct(s) }}>{tempo(s).slice(1, 5)}</span>)}
            </div>
            {linhas.map((r) => (
              <div key={r.id} className={`ed-track ed-track-${r.id}`} onPointerDown={comecarVarredura} role="presentation">
                {r.id === 'cenas' && <div className="ed-base" style={{ left: 0, width: '100%' }} aria-hidden="true">Vídeo 3D</div>}
                {r.id === 'fala' && (midia
                  ? <svg className="ed-onda" viewBox={`0 0 ${Math.max(1, Math.round(dur * midia.picos.por_s))} 100`} preserveAspectRatio="none" aria-label="Forma de onda da narração" role="img">
                      <path d={ondaPath(midia.picos.dados)} />
                    </svg>
                  : <span className="ed-faixa-vazia">Sem dados da narração (vídeo produzido antes do editor)</span>)}
                {r.id === 'legendas' && (midia
                  ? midia.legendas.map((b, k) => (
                      <button key={k} className={`ed-clip ed-leg ${legendaOff ? 'ed-off' : ''} ${pl.t >= b.ini && pl.t < b.fim ? 'ed-ativa' : ''}`}
                        style={{ left: pct(b.ini), width: pct(Math.max(0.05, b.fim - b.ini)) }} title={textoDe(k, b.texto)}
                        aria-label={`Legenda de ${tempo(b.ini)} a ${tempo(b.fim)}: ${textoDe(k, b.texto)}`}
                        onPointerDown={(e) => e.stopPropagation()} onClick={(e) => { e.stopPropagation(); pl.seek(b.ini); aoLegenda(k) }}>
                        <span className="ed-clip-txt">{textoDe(k, b.texto)}</span>
                      </button>))
                  : <span className="ed-faixa-vazia">Sem legendas publicadas para este vídeo</span>)}
                {ed.itens.filter((i) => r.tipos.includes(i.tipo)).map((i) => {
                  const [a, b] = inicioFim(i, dur)
                  const ponto = !TEM_INTERVALO(i.tipo) && i.tipo !== 'musica'
                  const classe = r.id === 'cenas' ? 'edit' : r.id === 'camera' ? 'edit' : r.id === 'audio' ? 'audio' : 'text'
                  return (
                    <div key={i.id} role="button" tabIndex={0} aria-pressed={ed.sel === i.id}
                      aria-label={`${ROTULO[i.tipo]} de ${tempo(a)} a ${tempo(b)}`}
                      className={`ed-clip ed-${classe} ed-t-${i.tipo} ${ed.sel === i.id ? 'ed-selected' : ''} ${i.tipo === 'musica' ? 'ed-wave' : ''}`}
                      style={ponto ? { left: `min(${pct(a)}, calc(100% - 18px))`, width: 18 } : { left: pct(a), width: pct(b - a) }}
                      onClick={(e) => { e.stopPropagation(); aoItem(i) }}
                      onKeyDown={(e) => teclas(e, i)}
                      onPointerDown={(e) => iniciar(e, i, 'mover')}>
                      {!ponto && <i className="ed-pega ed-esq" onPointerDown={(e) => iniciar(e, i, 'esq')} />}
                      <span className="ed-clip-txt">{ponto ? (i.tipo === 'flash' ? '⚡' : '♪') : rotuloClipe(i)}</span>
                      {!ponto && <i className="ed-pega ed-dir" onPointerDown={(e) => iniciar(e, i, 'dir')} />}
                    </div>
                  )
                })}
              </div>
            ))}
            <div className="ed-track ed-track-marcadores" onPointerDown={comecarVarredura} role="presentation">
              {ed.marcadores.map((m) => (
                <button key={m.id} className={`ed-clip ed-marker ${m.camada === 3 ? 'ed-m3' : ''} ${m.estado !== 'ABERTO' ? 'ed-feito' : ''} ${selMarcador === m.id ? 'ed-selected' : ''}`}
                  style={{ left: `min(${pct(m.tMs / 1000)}, calc(100% - 20px))`, width: 20 }} title={m.texto}
                  aria-label={`Sugestão em ${tempo(m.tMs / 1000)}: ${m.texto}`}
                  onPointerDown={(e) => e.stopPropagation()} onClick={(e) => { e.stopPropagation(); pl.seek(m.tMs / 1000); aoMarcador(m.id) }}>⚑</button>
              ))}
            </div>
            <div className="ed-playhead" style={{ left: pct(Math.min(pl.t, dur)) }} aria-hidden="true"><i className="ed-head" onPointerDown={comecarVarredura} /></div>
          </div>
        </div>
      </div>
      <div className="ed-tl-footer">
        <b>{selecionado ? ROTULO[selecionado.tipo] : 'Nenhum clipe selecionado'}</b>
        <span>{selecionado ? (() => { const [a, b] = inicioFim(selecionado, dur); return `${tempo(a)} – ${tempo(b)}` })() : 'Clique em um clipe para ajustar. Setas movem; Delete remove.'}</span>
        <div className="ed-spacer" />
        <span>{dur.toFixed(1).replace('.', ',')} s originais</span><span>·</span><span>{final.toFixed(1).replace('.', ',')} s após edição</span>
      </div>
    </section>
  )
}
