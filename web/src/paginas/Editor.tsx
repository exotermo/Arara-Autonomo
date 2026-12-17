import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, type CatalogoEditor, type EdicaoEstado, type Marcador } from '../api'
import {
  aparar, duracaoEditada, EFEITOS, estadoNoTempo, FAIXA, fmt, Historico, inicioFim, mover, novoItem, pacoteRetencao,
  ROTULO, TEM_INTERVALO, type Item, type TipoItem,
} from '../editor'
import { useSondagem } from '../rota'

const FAIXAS: { id: 'camera' | 'ritmo' | 'audio' | 'texto'; nome: string }[] = [
  { id: 'camera', nome: 'Câmera' }, { id: 'ritmo', nome: 'Ritmo' }, { id: 'audio', nome: 'Áudio' }, { id: 'texto', nome: 'Texto' },
]
const BOTOES: TipoItem[] = ['zoom', 'tremida', 'flash', 'corte', 'velocidade', 'sfx', 'musica', 'texto']
const PX_POR_S = 46

type Arrasto = { id: string; modo: 'mover' | 'esq' | 'dir'; x0: number; item: Item }

/** Timeline do vídeo: o usuário monta cortes, zooms, efeitos, música e texto sobre a placa 3D; exportar é só ffmpeg (segundos). */
export function Editor({ projetoId, previaUrl }: { projetoId: string; previaUrl: string }) {
  const [estado, setEstado] = useState<EdicaoEstado | null>(null)
  const [catalogo, setCatalogo] = useState<CatalogoEditor | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [itens, setItens] = useState<Item[]>([])
  const hist = useRef(new Historico([]))
  const [sel, setSel] = useState<string | null>(null)
  const [t, setT] = useState(0)
  const [salvo, setSalvo] = useState(true)
  const [marcadores, setMarcadores] = useState<Marcador[]>([])
  const [rodadas, setRodadas] = useState({ usadas: 0, max: 2 })
  const [nota, setNota] = useState('')
  const [camada, setCamada] = useState<1 | 3>(1)
  const [exportando, setExportando] = useState<string | null>(null)
  const video = useRef<HTMLVideoElement>(null)
  const arrasto = useRef<Arrasto | null>(null)

  useEffect(() => {
    Promise.all([api.edicao(projetoId), api.musicas().catch(() => ({ musicas: [], efeitos: [] }) as CatalogoEditor)])
      .then(([e, c]) => { setEstado(e); setCatalogo(c); hist.current = new Historico(e.edl.itens); setItens(e.edl.itens); setMarcadores(e.marcadores); setRodadas({ usadas: e.rodadasUsadas, max: e.rodadasMax }) })
      .catch((e: Error) => setErro(e.message))
  }, [projetoId])

  const dur = estado?.duracao || 0
  const aplicar = useCallback((novo: Item[]) => { hist.current.aplicar(novo); setItens(novo); setSalvo(false) }, [])
  const desfazer = () => { if (hist.current.desfazer()) { setItens(hist.current.atual); setSalvo(false) } }
  const refazer = () => { if (hist.current.refazer()) { setItens(hist.current.atual); setSalvo(false) } }

  // Rascunho automático (1,2 s depois da última mudança): não custa nada ao servidor além de gravar 64 KB.
  useEffect(() => {
    if (salvo || !estado) return
    const h = setTimeout(() => {
      api.salvarEdicao(projetoId, { versao: 1, itens }).then(() => { setSalvo(true); setErro(null) }).catch((e: Error) => setErro(e.message))
    }, 1200)
    return () => clearTimeout(h)
  }, [itens, salvo, estado, projetoId])

  // Prévia no navegador: o vídeo de 360p com os efeitos visuais por cima (zoom, tremida, flash, texto, corte, velocidade).
  const vis = useMemo(() => estadoNoTempo(itens, t), [itens, t])
  useEffect(() => {
    const v = video.current
    if (!v) return
    let quadro = 0
    const laco = () => {
      setT(v.currentTime)
      const e = estadoNoTempo(itens, v.currentTime)
      if (e.corteAte != null && !v.paused) v.currentTime = Math.min(e.corteAte, v.duration || e.corteAte)
      if (v.playbackRate !== e.velocidade) v.playbackRate = e.velocidade
      quadro = requestAnimationFrame(laco)
    }
    quadro = requestAnimationFrame(laco)
    return () => cancelAnimationFrame(quadro)
  }, [itens])

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement
      if (alvo.tagName === 'INPUT' || alvo.tagName === 'SELECT' || alvo.tagName === 'TEXTAREA') return
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); e.shiftKey ? refazer() : desfazer() }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { e.preventDefault(); refazer() }
      else if ((e.key === 'Delete' || e.key === 'Backspace') && sel) { e.preventDefault(); aplicar(itens.filter((i) => i.id !== sel)); setSel(null) }
      else if (e.key === ' ') { e.preventDefault(); const v = video.current; if (v) void (v.paused ? v.play() : v.pause()) }
    }
    addEventListener('keydown', tecla)
    return () => removeEventListener('keydown', tecla)
  })

  // Estado do job de exportação.
  const { dados: ao } = useSondagem(() => (exportando ? api.edicao(projetoId) : Promise.resolve(null)), 1500, [exportando, projetoId])
  const job = exportando ? ao?.jobs.find((j) => j.id === exportando) : undefined
  useEffect(() => { if (job && (job.state === 'DONE' || job.state === 'FAILED')) setExportando(null) }, [job])
  const ultimoPronto = (ao ?? estado)?.jobs.find((j) => j.state === 'DONE' && j.temVideo)

  const adicionar = (tipo: TipoItem) => {
    const faixa = catalogo?.musicas[0]?.id
    if (tipo === 'musica') {
      if (!faixa) { setMsg('Nenhuma música no acervo ainda: coloque faixas licenciadas em producao-audiovisual/acervo/musica e registre no catalogo.json.'); return }
      if (itens.some((i) => i.tipo === 'musica')) { setMsg('Só uma música por vídeo.'); return }
    }
    setMsg(null)
    const novo = novoItem(tipo, t, dur, itens, faixa)
    aplicar([...itens, novo]); setSel(novo.id)
  }
  const atualizar = (id: string, mudanca: Partial<Item>) => aplicar(itens.map((i) => (i.id === id ? { ...i, ...mudanca } : i)))

  const recarregarMarcadores = () => api.edicao(projetoId).then((e) => { setMarcadores(e.marcadores); setRodadas({ usadas: e.rodadasUsadas, max: e.rodadasMax }) }).catch((e: Error) => setErro(e.message))
  const marcar = async () => {
    if (!nota.trim()) return
    try { await api.marcar(projetoId, Math.round(t * 1000), nota.trim(), camada); setNota(''); await recarregarMarcadores() } catch (e) { setErro((e as Error).message) }
  }
  const abertos3 = marcadores.filter((m) => m.camada === 3 && m.estado === 'ABERTO').length
  const pedir3d = async () => {
    if (!confirm(`Enviar ${abertos3} pedido(s) de correção do 3D? Corrigir a cena usa IA (cerca de US$ 3–4) e um novo render de ~20 min, e vale como a rodada ${rodadas.usadas + 1} de ${rodadas.max}. Nada roda sozinho: o operador recebe o pedido no WhatsApp.`)) return
    try { const r = await api.pedirCorrecoes(projetoId); setMsg(`Rodada ${r.rodada} enviada (${r.pedidos} pedido(s)). Restam ${r.restantes}.`); await recarregarMarcadores() } catch (e) { setErro((e as Error).message) }
  }
  const irPara = (ms: number) => { if (video.current) video.current.currentTime = ms / 1000; setT(ms / 1000) }

  const exportar = async () => {
    setErro(null); setMsg(null)
    try {
      await api.salvarEdicao(projetoId, { versao: 1, itens }); setSalvo(true)
      const r = await api.exportarEdicao(projetoId)
      setExportando(r.jobId)
      setMsg(r.reaproveitado ? 'Essa edição já foi montada: mostrando o resultado.' : 'Montando o vídeo no servidor (alguns segundos)…')
    } catch (e) { setErro((e as Error).message) }
  }

  const aoMoverPonteiro = (e: React.PointerEvent) => {
    const a = arrasto.current
    if (!a) return
    const dt = (e.clientX - a.x0) / PX_POR_S
    const novo = a.modo === 'mover' ? mover(a.item, dt, dur)
      : aparar(a.item, a.modo, inicioFim(a.item, dur)[a.modo === 'esq' ? 0 : 1] + dt, dur)
    setItens((atual) => atual.map((i) => (i.id === a.id ? novo : i)))
  }
  const soltar = () => {
    const a = arrasto.current
    arrasto.current = null
    if (!a) return
    const final = itens.find((i) => i.id === a.id)
    // Durante o arrasto só a tela muda; ao soltar vira um passo do histórico (desfazer volta para antes do arrasto).
    if (final && JSON.stringify(final) !== JSON.stringify(a.item)) { hist.current.aplicar(itens); setSalvo(false) }
  }
  const procurar = (e: React.MouseEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect()
    const x = e.clientX - r.left + e.currentTarget.scrollLeft
    const alvo = Math.max(0, Math.min(dur, x / PX_POR_S))
    if (video.current) video.current.currentTime = alvo
    setT(alvo)
  }

  if (erro && !estado) return <p className="erro">{erro}</p>
  if (!estado) return <p className="vazio">Carregando editor…</p>
  if (!estado.temPlaca) {
    return <div className="bloco"><h2>Editor</h2><p className="nota">Este vídeo foi produzido antes do editor e não guardou a placa 3D. Para editar, a produção precisa rodar de novo (o render leva cerca de 17 min); os próximos vídeos já nascem editáveis.</p></div>
  }
  const selecionado = itens.find((i) => i.id === sel)
  const larg = Math.max(600, dur * PX_POR_S)
  const nova = duracaoEditada(itens, dur)

  return (
    <div className="bloco editor" onPointerMove={aoMoverPonteiro} onPointerUp={soltar}>
      <div className="editor-topo">
        <h2>Editor</h2>
        <span className="nota">{fmt(dur)} → {fmt(nova)} · {itens.length} itens · {salvo ? 'rascunho salvo' : 'salvando…'}</span>
        <div className="editor-acoes">
          <button className="botao" onClick={desfazer} disabled={!hist.current.podeDesfazer}>Desfazer</button>
          <button className="botao" onClick={refazer} disabled={!hist.current.podeRefazer}>Refazer</button>
          <button className="botao" onClick={() => { aplicar(pacoteRetencao(dur, catalogo?.musicas[0]?.id)); setSel(null) }}>Pacote retenção</button>
          <button className="botao primario" onClick={exportar} disabled={!!exportando}>{exportando ? (job?.state === 'RUNNING' ? 'Montando…' : 'Na fila…') : 'Exportar'}</button>
        </div>
      </div>
      {msg && <p className="nota">{msg}</p>}
      {erro && <p className="erro">{erro}</p>}
      {job?.state === 'FAILED' && <p className="erro">Não deu para montar: {job.error ?? 'erro no servidor'}</p>}

      <div className="editor-corpo">
        <div className="editor-video">
          <div className="palco">
            <video ref={video} className="previa" src={previaUrl} controls playsInline preload="metadata"
              style={{ transform: `translate(${vis.tremX * 100}%, ${vis.tremY * 100}%) scale(${vis.zoom})` }} />
            {vis.flash > 0 && <div className="flash" style={{ opacity: vis.flash }} />}
            {vis.textos.map((x, k) => (
              <div key={k} className={`texto-editor ${x.pos}`} style={{ fontSize: `${x.tamanho / 3.2}px` }}>{x.texto}</div>
            ))}
          </div>
          <p className="nota">A prévia acima mostra a câmera, o texto, os cortes e a velocidade. Música e efeitos você ouve no vídeo exportado.</p>
          {ultimoPronto && (
            <div>
              <h3>Último vídeo montado</h3>
              <video className="previa" src={api.videoEditado(projetoId, ultimoPronto.id)} controls playsInline preload="metadata" />
            </div>
          )}
        </div>

        <div className="editor-lado">
          <div className="editor-botoes">
            {BOTOES.map((b) => <button key={b} className="botao" onClick={() => adicionar(b)}>+ {ROTULO[b]}</button>)}
            <button className="botao" onClick={() => {
              const l = itens.find((i) => i.tipo === 'legenda_estilo')
              if (l) aplicar(itens.filter((i) => i.id !== l.id)); else aplicar([...itens, novoItem('legenda_estilo', 0, dur, itens)])
            }}>{itens.some((i) => i.tipo === 'legenda_estilo') ? 'Legenda: desligada' : 'Legenda: ligada'}</button>
          </div>
          <div className="editor-linha" onClick={procurar} role="presentation">
            <div className="regua" style={{ width: larg }}>
              {Array.from({ length: Math.floor(dur) + 1 }, (_, s) => <span key={s} className="marca" style={{ left: s * PX_POR_S }}>{s % 5 === 0 ? s : ''}</span>)}
              {marcadores.map((m) => <span key={m.id} className={`bandeira c${m.camada} ${m.estado.toLowerCase()}`} title={m.texto} style={{ left: (m.tMs / 1000) * PX_POR_S }}
                onClick={(e) => { e.stopPropagation(); irPara(m.tMs) }}>⚑</span>)}
              <div className="cabeca" style={{ left: t * PX_POR_S }} />
            </div>
            {FAIXAS.map((f) => (
              <div key={f.id} className="faixa" style={{ width: larg }}>
                <span className="faixa-nome">{f.nome}</span>
                {itens.filter((i) => FAIXA[i.tipo] === f.id && i.tipo !== 'legenda_estilo').map((i) => {
                  const [a, b] = inicioFim(i, dur)
                  const ponto = !TEM_INTERVALO(i.tipo) && i.tipo !== 'musica'
                  return (
                    <div key={i.id} className={`clipe ${i.tipo} ${sel === i.id ? 'sel' : ''}`} style={{ left: a * PX_POR_S, width: Math.max(ponto ? 18 : 10, (b - a) * PX_POR_S) }}
                      onClick={(e) => { e.stopPropagation(); setSel(i.id) }}
                      onPointerDown={(e) => { e.stopPropagation(); setSel(i.id); arrasto.current = { id: i.id, modo: 'mover', x0: e.clientX, item: i }; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId) }}>
                      {!ponto && <i className="pega esq" onPointerDown={(e) => { e.stopPropagation(); arrasto.current = { id: i.id, modo: 'esq', x0: e.clientX, item: i }; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId) }} />}
                      <span>{i.tipo === 'texto' ? i.texto : i.tipo === 'sfx' ? i.efeito : i.tipo === 'musica' ? (catalogo?.musicas.find((m) => m.id === i.faixa)?.nome ?? i.faixa) : ROTULO[i.tipo]}</span>
                      {!ponto && <i className="pega dir" onPointerDown={(e) => { e.stopPropagation(); arrasto.current = { id: i.id, modo: 'dir', x0: e.clientX, item: i }; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId) }} />}
                    </div>
                  )
                })}
              </div>
            ))}
          </div>

          <div className="marcadores">
            <h3>Marcadores</h3>
            <div className="marcar-linha">
              <select value={camada} onChange={(e) => setCamada(Number(e.target.value) as 1 | 3)}>
                <option value={1}>Ajuste de edição (grátis)</option><option value={3}>Correção no 3D (usa IA)</option>
              </select>
              <input type="text" maxLength={300} placeholder={`O que mudar em ${fmt(t)}?`} value={nota} onChange={(e) => setNota(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void marcar() }} />
              <button className="botao" onClick={marcar} disabled={!nota.trim()}>Marcar aqui</button>
            </div>
            <ul className="lista-marcadores">
              {marcadores.length === 0 && <li className="nota">Nenhum marcador. Pause no ponto e escreva o que quer mudar.</li>}
              {marcadores.map((m) => (
                <li key={m.id} className={`${m.estado.toLowerCase()}`}>
                  <button className="link" onClick={() => irPara(m.tMs)}>{fmt(m.tMs / 1000)}</button>
                  <span className="rotulo-camada">{m.camada === 1 ? 'edição' : '3D'}</span>
                  <span className="txt">{m.texto}</span>
                  <span className="estado">{m.estado === 'ENVIADO' ? `enviado (rodada ${m.rodada})` : m.estado.toLowerCase()}</span>
                  {m.estado !== 'ENVIADO' && (<>
                    {m.camada === 1 && m.estado === 'ABERTO' && <button className="link" onClick={() => api.estadoMarcador(projetoId, m.id, 'APLICADO').then(recarregarMarcadores)}>feito</button>}
                    <button className="link" onClick={() => api.apagarMarcador(projetoId, m.id).then(recarregarMarcadores)}>apagar</button>
                  </>)}
                </li>
              ))}
            </ul>
            {abertos3 > 0 && <button className="botao" onClick={pedir3d} disabled={rodadas.usadas >= rodadas.max}>
              {rodadas.usadas >= rodadas.max ? 'Rodadas de correção esgotadas' : `Pedir correção no 3D (${abertos3}) · rodada ${rodadas.usadas + 1}/${rodadas.max}`}</button>}
          </div>

          {selecionado ? <Inspetor item={selecionado} dur={dur} catalogo={catalogo} aoMudar={(m) => atualizar(selecionado.id, m)}
            aoApagar={() => { aplicar(itens.filter((i) => i.id !== selecionado.id)); setSel(null) }} /> : <p className="nota">Clique num clipe para ajustar. Delete apaga; Ctrl+Z desfaz; espaço toca e pausa.</p>}
        </div>
      </div>
    </div>
  )
}

function Num({ rotulo, valor, passo = 0.1, min, max, aoMudar }: { rotulo: string; valor: number | null | undefined; passo?: number; min: number; max: number; aoMudar: (v: number) => void }) {
  return (
    <label>{rotulo}
      <input type="number" step={passo} min={min} max={max} value={valor ?? ''} onChange={(e) => { const v = parseFloat(e.target.value); if (!Number.isNaN(v)) aoMudar(Math.min(max, Math.max(min, v))) }} />
    </label>
  )
}

function Inspetor({ item: i, dur, catalogo, aoMudar, aoApagar }: { item: Item; dur: number; catalogo: CatalogoEditor | null; aoMudar: (m: Partial<Item>) => void; aoApagar: () => void }) {
  return (
    <div className="inspetor">
      <h3>{ROTULO[i.tipo]}</h3>
      {TEM_INTERVALO(i.tipo) && (<><Num rotulo="De (s)" valor={i.de} min={0} max={dur} aoMudar={(v) => aoMudar({ de: Math.min(v, (i.ate ?? dur) - 0.3) })} />
        <Num rotulo="Até (s)" valor={i.ate} min={0} max={dur} aoMudar={(v) => aoMudar({ ate: Math.max(v, (i.de ?? 0) + 0.3) })} /></>)}
      {(i.tipo === 'flash' || i.tipo === 'sfx') && <Num rotulo="Em (s)" valor={i.em} min={0} max={dur} aoMudar={(v) => aoMudar({ em: v })} />}
      {i.tipo === 'velocidade' && <Num rotulo="Fator (0,5–2)" valor={i.fator} min={0.5} max={2} passo={0.1} aoMudar={(v) => aoMudar({ fator: v })} />}
      {i.tipo === 'zoom' && <Num rotulo="Intensidade (1,05–1,8)" valor={i.intensidade} min={1.05} max={1.8} passo={0.05} aoMudar={(v) => aoMudar({ intensidade: v })} />}
      {i.tipo === 'tremida' && <Num rotulo="Força (1–10)" valor={i.forca} min={1} max={10} passo={1} aoMudar={(v) => aoMudar({ forca: v })} />}
      {i.tipo === 'sfx' && (<>
        <label>Efeito<select value={i.efeito} onChange={(e) => aoMudar({ efeito: e.target.value })}>{EFEITOS.map((x) => <option key={x}>{x}</option>)}</select></label>
        <Num rotulo="Volume (dB)" valor={i.ganho_db} min={-30} max={6} passo={1} aoMudar={(v) => aoMudar({ ganho_db: v })} /></>)}
      {i.tipo === 'texto' && (<>
        <label>Texto<input type="text" maxLength={60} value={i.texto} onChange={(e) => aoMudar({ texto: e.target.value.replace(/[\r\n]/g, ' ') })} /></label>
        <label>Posição<select value={i.pos} onChange={(e) => aoMudar({ pos: e.target.value as Item['pos'] })}><option value="topo">topo</option><option value="centro">centro</option><option value="base">base</option></select></label>
        <Num rotulo="Tamanho" valor={i.tamanho} min={30} max={140} passo={5} aoMudar={(v) => aoMudar({ tamanho: v })} /></>)}
      {i.tipo === 'musica' && (<>
        <label>Faixa<select value={i.faixa} onChange={(e) => aoMudar({ faixa: e.target.value })}>
          {(catalogo?.musicas ?? []).map((m) => <option key={m.id} value={m.id}>{m.nome}{m.bpm ? ` · ${m.bpm} bpm` : ''}</option>)}</select></label>
        <Num rotulo="Volume (dB)" valor={i.ganho_db} min={-40} max={0} passo={1} aoMudar={(v) => aoMudar({ ganho_db: v })} />
        <label className="marcar"><input type="checkbox" checked={i.ducking !== false} onChange={(e) => aoMudar({ ducking: e.target.checked })} /> Abaixar quando houver fala</label></>)}
      <button className="botao" onClick={aoApagar}>Apagar</button>
    </div>
  )
}
