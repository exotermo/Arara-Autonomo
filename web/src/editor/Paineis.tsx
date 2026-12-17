import { useState } from 'react'
import type { Marcador } from '../api'
import { CATEGORIAS, CATEGORIA_DO, ROTULO, estadoCorrecao, tempo, type Categoria, type Item, type TipoItem } from '../editor'
import { Campos } from './Campos'
import type { Ed } from './useEditor'

const ESTADO: Record<Marcador['estado'], string> = { ABERTO: 'Pendente', ENVIADO: 'Enviado', APLICADO: 'Aplicado', IGNORADO: 'Ignorado' }
const COR: Record<Marcador['estado'], string> = { ABERTO: 'ed-amber', ENVIADO: 'ed-purple', APLICADO: 'ed-success', IGNORADO: 'ed-muted-pill' }
const TOM = { espera: 'ed-amber', andamento: 'ed-purple', feito: 'ed-success', falhou: 'ed-danger', neutro: 'ed-muted-pill' } as const

/** Conteúdo do painel lateral conforme a ferramenta escolhida. */
export function Painel({ ed, categoria, t, selMarcador, aoSelecionarMarcador, aoIr }: {
  ed: Ed; categoria: Categoria; t: number; selMarcador: string | null; aoSelecionarMarcador: (id: string | null) => void; aoIr: (s: number) => void
}) {
  if (categoria === 'ia') return <PainelIA ed={ed} t={t} sel={selMarcador} aoSel={aoSelecionarMarcador} aoIr={aoIr} />
  if (categoria === 'legenda') return <PainelLegenda ed={ed} t={t} aoIr={aoIr} />
  if (categoria === 'audio') return <PainelAudio ed={ed} />
  return <PainelItens ed={ed} categoria={categoria} t={t} />
}

function PainelItens({ ed, categoria, t }: { ed: Ed; categoria: Categoria; t: number }) {
  const cat = CATEGORIAS.find((c) => c.id === categoria)!
  const selecionado = ed.itens.find((i) => i.id === ed.sel && CATEGORIA_DO[i.tipo] === categoria)
  const [tipo, setTipo] = useState<TipoItem>(cat.tipos[0])
  const [rascunho, setRascunho] = useState<Partial<Item>>({})
  const descricao: Record<string, string> = {
    video: 'Dê ritmo ao vídeo: aproxime a câmera, corte pausas ou acelere trechos.',
    texto: 'Adicione uma chamada na tela para prender a atenção.',
    efeitos: 'Efeitos de câmera e som no ponto atual do vídeo.',
  }
  return (
    <div>
      <p>{selecionado ? 'Ajuste o clipe selecionado. As mudanças valem na hora.' : descricao[categoria]}</p>
      {selecionado ? (
        <>
          <div className="ed-round"><b>{ROTULO[selecionado.tipo]}</b><span className="ed-pill ed-purple">selecionado</span></div>
          <Campos item={selecionado} tipo={selecionado.tipo} dur={ed.dur} catalogo={ed.catalogo} aoMudar={(m) => ed.atualizar(selecionado.id, m)} />
          <button className="ed-full" onClick={() => ed.remover(selecionado.id)}>Remover clipe</button>
          <button className="ed-full ed-ghost" onClick={() => ed.setSel(null)}>Concluir</button>
        </>
      ) : (
        <>
          <label htmlFor="ed-tipo">Tipo</label>
          <select id="ed-tipo" value={tipo} onChange={(e) => { setTipo(e.target.value as TipoItem); setRascunho({}) }}>
            {cat.tipos.map((x) => <option key={x} value={x}>{ROTULO[x]}</option>)}
          </select>
          <Campos item={rascunho} tipo={tipo} dur={ed.dur} catalogo={ed.catalogo} semTempo aoMudar={(m) => setRascunho((r) => ({ ...r, ...m }))} />
          <button className="ed-primary ed-full" onClick={() => { ed.adicionar(tipo, t, rascunho); setRascunho({}) }}>＋ Adicionar em {tempo(t)}</button>
          <div className="ed-tip">O clipe nasce no ponto atual. Depois você ajusta início e fim na linha do tempo.</div>
        </>
      )}
    </div>
  )
}

function PainelAudio({ ed }: { ed: Ed }) {
  const atual = ed.itens.find((i) => i.tipo === 'musica')
  const musicas = ed.catalogo?.musicas ?? []
  const [faixa, setFaixa] = useState(atual?.faixa ?? musicas[0]?.id ?? '')
  const [db, setDb] = useState(atual?.ganho_db ?? -18)
  const [duck, setDuck] = useState(atual?.ducking !== false)
  if (musicas.length === 0) {
    return (
      <div>
        <p>Ainda não há músicas no acervo. Coloque faixas licenciadas em <code>producao-audiovisual/acervo/musica</code> e registre cada uma no <code>catalogo.json</code> (com a licença).</p>
        <div className="ed-tip">Importar um arquivo próprio pelo painel ainda não existe: toda música precisa de licença registrada.</div>
        {atual && <button className="ed-full" onClick={() => ed.remover(atual.id)}>Remover a música do vídeo</button>}
      </div>
    )
  }
  return (
    <div>
      <p>Escolha a música de fundo. Ela abaixa sozinha quando alguém fala.</p>
      <label htmlFor="ed-musica">Música</label>
      <select id="ed-musica" value={faixa} onChange={(e) => setFaixa(e.target.value)}>
        {musicas.map((m) => <option key={m.id} value={m.id}>{m.nome}{m.bpm ? ` · ${m.bpm} bpm` : ''}</option>)}
      </select>
      {musicas.find((m) => m.id === faixa)?.licenca.startsWith('AVISO') && <p className="ed-aviso" role="alert">⚠ Esta faixa tem direitos autorais de terceiros. Se o vídeo for publicado, a plataforma pode bloquear, remover ou tirar a monetização. O risco é seu.</p>}
      <label>Volume da música</label>
      <div className="ed-sliderrow"><input type="range" min={-40} max={0} step={1} value={db} aria-label="Volume da música" onChange={(e) => setDb(Number(e.target.value))} /><b>{db} dB</b></div>
      <label className="ed-checkrow"><input type="checkbox" checked={duck} onChange={(e) => setDuck(e.target.checked)} /> Abaixar quando houver fala</label>
      <button className="ed-primary ed-full" onClick={() => {
        if (atual) ed.atualizar(atual.id, { faixa, ganho_db: db, ducking: duck })
        else ed.adicionar('musica', 0, { faixa, ganho_db: db, ducking: duck })
      }}>{atual ? 'Atualizar música' : 'Aplicar música'}</button>
      {atual && <button className="ed-full" onClick={() => ed.remover(atual.id)}>Sem música</button>}
      <div className="ed-tip">A música toca na prévia junto com o vídeo (aproximação). O volume final e o abaixar na fala são calculados de verdade ao exportar.</div>
    </div>
  )
}

function PainelLegenda({ ed, t, aoIr }: { ed: Ed; t: number; aoIr: (s: number) => void }) {
  const estilo = ed.itens.find((i) => i.tipo === 'legenda_estilo')
  const ligada = estilo?.ligada !== false
  const alternar = (liga: boolean) => {
    if (liga) { if (estilo) ed.remover(estilo.id) } else if (estilo) ed.atualizar(estilo.id, { ligada: false }); else ed.adicionar('legenda_estilo', 0, { ligada: false })
  }
  const blocos = ed.midia?.legendas ?? []
  return (
    <div>
      <p>As legendas ajudam quem assiste sem som. Elas já nascem sincronizadas com a fala.</p>
      <label className="ed-checkrow"><input type="checkbox" checked={ligada} onChange={(e) => alternar(e.target.checked)} /> Exibir legendas no vídeo final</label>
      <div className="ed-req-head"><b>Texto das legendas</b><span>{blocos.length} blocos</span></div>
      {blocos.length === 0 ? <p className="ed-vazio">Os blocos de legenda deste vídeo ainda não foram publicados pelo servidor de vídeo. Tente de novo em instantes.</p> : (
        <ul className="ed-blocos">
          {blocos.map((b, k) => {
            const troca = ed.itens.find((i) => i.tipo === 'legenda_texto' && i.bloco === k)
            const ativo = t >= b.ini && t < b.fim
            return (
              <li key={k} className={`ed-bloco-leg ${ativo ? 'ed-ativa' : ''}`}>
                <button className="ed-linkbtn" onClick={() => aoIr(b.ini)} aria-label={`Ir para ${tempo(b.ini)}`}>{tempo(b.ini)}</button>
                {troca && <span className="ed-pill ed-amber">editada</span>}
                <input value={troca?.texto ?? b.texto} maxLength={120} aria-label={`Texto da legenda em ${tempo(b.ini)}`}
                  onChange={(e) => ed.textoLegenda(k, e.target.value, b.texto)} />
              </li>
            )
          })}
        </ul>
      )}
      <div className="ed-tip">O texto editado vale no vídeo montado; na prévia de 360p a legenda original continua gravada. Um bloco editado perde o destaque palavra a palavra. O estilo é fixo.</div>
    </div>
  )
}

function PainelIA({ ed, t, sel, aoSel, aoIr }: { ed: Ed; t: number; sel: string | null; aoSel: (id: string | null) => void; aoIr: (s: number) => void }) {
  const [camada, setCamada] = useState<1 | 3>(3)
  const [texto, setTexto] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const abertos3 = ed.marcadores.filter((m) => m.camada === 3 && m.estado === 'ABERTO').length
  const esgotado = ed.rodadas.usadas >= ed.rodadas.max
  const aguardando = ed.correcoes.some((c) => c.estado === 'AGUARDANDO_APROVACAO')
  const adicionar = async () => {
    if (!texto.trim()) { ed.setErro('Escreva a sugestão antes de adicionar.'); return }
    setOcupado(true)
    if (await ed.marcar(Math.round(t * 1000), texto.trim(), camada)) setTexto('')
    setOcupado(false)
  }
  const enviar = async () => {
    if (!confirm(`Enviar ${abertos3} pedido(s) de correção do 3D?\n\nVocê recebe no WhatsApp um pedido de aprovação com o custo estimado (IA para reescrever a cena e o tempo de render). Nada é gasto até você responder APROVAR; se rejeitar, a rodada ${ed.rodadas.usadas + 1} de ${ed.rodadas.max} volta para você.`)) return
    setOcupado(true); await ed.pedirCorrecoes(); setOcupado(false)
  }
  return (
    <div>
      <p>Diga o que quer mudar no momento escolhido. O pedido é guardado junto com o tempo do vídeo.</p>
      <div className="ed-round"><b>Momento selecionado</b><span className="ed-pill ed-purple">{tempo(t)}</span></div>
      <label htmlFor="ed-kind">Tipo de ajuste</label>
      <select id="ed-kind" value={camada} onChange={(e) => setCamada(Number(e.target.value) as 1 | 3)}>
        <option value={3}>Corrigir cena 3D (usa IA)</option>
        <option value={1}>Ajuste de edição (grátis)</option>
      </select>
      <label htmlFor="ed-msg">O que você quer mudar?</label>
      <textarea id="ed-msg" maxLength={300} value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Ex.: faça o personagem demonstrar mais surpresa." />
      <button className="ed-soft ed-full" onClick={adicionar} disabled={ocupado}>＋ Adicionar sugestão</button>
      <div className="ed-req-head">Sugestões <span className="ed-muted">{abertos3 > 0 ? `${abertos3} para o 3D pendente(s)` : `${ed.marcadores.length} no total`}</span></div>
      <ul className="ed-notes" aria-live="polite">
        {ed.marcadores.length === 0 && <li className="ed-vazio">Nenhuma sugestão ainda. Pause no ponto do vídeo e descreva a mudança.</li>}
        {ed.marcadores.map((m) => (
          <li key={m.id} className={`ed-note ${sel === m.id ? 'ed-sel' : ''}`}>
            <div className="ed-note-top">
              <button className="ed-linkbtn" onClick={() => { aoSel(m.id); aoIr(m.tMs / 1000) }} aria-label={`Ir para ${tempo(m.tMs / 1000)}`}>{tempo(m.tMs / 1000)}</button>
              <span className="ed-pill ed-purple">{m.camada === 3 ? '3D' : 'Edição'}</span>
              <span className={`ed-pill ${COR[m.estado]}`}>{m.estado === 'ENVIADO' ? `Enviado · rodada ${m.rodada}` : ESTADO[m.estado]}</span>
              {m.estado !== 'ENVIADO' && <button className="ed-delete ed-linkbtn" onClick={() => ed.apagarMarcador(m.id)} aria-label="Apagar sugestão">Apagar</button>}
            </div>
            <p>{m.texto}</p>
            {m.camada === 1 && m.estado === 'ABERTO' && <button className="ed-linkbtn" onClick={() => ed.estadoMarcador(m.id, 'APLICADO')}>Marcar como feito</button>}
          </li>
        ))}
      </ul>
      <div className="ed-round" style={{ marginTop: 12 }}><span>Rodada {Math.min(ed.rodadas.usadas + 1, ed.rodadas.max)} de {ed.rodadas.max}</span><span>Correções em 3D</span></div>
      {ed.correcoes.length > 0 && (
        <ul className="ed-notes" aria-label="Rodadas de correção">
          {ed.correcoes.map((c) => {
            const e = estadoCorrecao(c)
            return (
              <li key={c.id} className="ed-note">
                <div className="ed-note-top"><b>Rodada {c.rodada}</b><span className={`ed-pill ${TOM[e.tom]}`}>{e.texto}</span></div>
                {c.custo && <p className="ed-muted">Estimativa: IA US$ {c.custo.iaMinUsd.toFixed(2)} a {c.custo.iaMaxUsd.toFixed(2)} · render ~{c.custo.renderMin} min</p>}
              </li>
            )
          })}
        </ul>
      )}
      <button className="ed-primary ed-full" onClick={enviar} disabled={abertos3 === 0 || esgotado || aguardando || ocupado}>
        {esgotado ? 'Rodadas de correção esgotadas' : aguardando ? 'Aguardando sua aprovação no WhatsApp' : `Pedir aprovação da correção 3D${abertos3 ? ` (${abertos3})` : ''}`}
      </button>
      <div className="ed-tip">O pedido de aprovação chega no seu WhatsApp com o instante de cada sugestão e o custo estimado. Aprovado, a cena é refeita e a prévia nova chega para você aprovar.</div>
    </div>
  )
}
