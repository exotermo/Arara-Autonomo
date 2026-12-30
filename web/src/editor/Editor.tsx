import { useEffect, useState } from 'react'
import { api, type DetalheProjeto } from '../api'
import { CATEGORIAS, CATEGORIA_DO, duracaoEditada, passosDaProducao, type Categoria, type Item } from '../editor'
import { CarregandoEditor } from './CarregandoEditor'
import { Lottie } from '../componentes/Lottie'
import check from '../animacoes/check.json'
import { parametros } from '../rota'
import { Exportar } from './Exportar'
import { LinhaDoTempo } from './LinhaDoTempo'
import { Painel } from './Paineis'
import { Palco } from './Palco'
import { Passos } from './Passos'
import { useEditor } from './useEditor'
import { usePreviaAudio } from './audioPreview'
import { usePlayer, type ModoVideo } from './usePlayer'
import './editor.css'

const SALVAMENTO = { salvo: 'Rascunho salvo', pendente: 'Alterações não salvas…', salvando: 'Salvando…', erro: '⚠ Não salvou' }

/** Editor de vídeo do Arara Studio: prévia real, ferramentas por categoria, ajustes com IA e linha do tempo em camadas. */
export function Editor({ projeto, admin }: { admin: boolean; projeto: DetalheProjeto }) {
  const ed = useEditor(projeto.id)
  const [houveEdicao, marcarEdicao] = useState(false)
  useEffect(() => {
    if (ed.salvamento === 'salvando') marcarEdicao(true)
  }, [ed.salvamento])
  const [modo, setModo] = useState<ModoVideo>('original')
  const pl = usePlayer(ed.itens, modo, !!ed.estado?.temPlaca)
  const [somExtra, setSomExtra] = useState(true)
  const audio = usePreviaAudio({ itens: ed.itens, midia: ed.midia, catalogo: ed.catalogo, pl, dur: ed.dur, ativo: modo === 'original' && somExtra })
  const [categoria, setCategoria] = useState<Categoria>('ia')
  const [selMarcador, setSelMarcador] = useState<string | null>(null)
  const [exportar, setExportar] = useState(() => parametros(location.hash).get('exportar') === '1')

  // Vídeo montado pronto: mostra automaticamente.
  useEffect(() => { if (ed.jobAtual?.state === 'DONE' && ed.exportando === null && ed.ultimoPronto && ed.aviso?.startsWith('Vídeo montado')) setModo('montado') }, [ed.jobAtual?.state, ed.exportando, ed.ultimoPronto, ed.aviso])

  const [zoom, setZoom] = useState(100)
  const [ajuda, setAjuda] = useState(false)
  const FPS = 24

  // Atalhos de editor (não valem quando o foco está num campo de texto).
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (exportar) return
      const alvo = e.target as HTMLElement
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(alvo.tagName) || alvo.isContentEditable || alvo.closest('dialog')) return
      const k = e.key.toLowerCase()
      const mod = e.ctrlKey || e.metaKey
      const noClipe = !!alvo.closest('.ed-clip')
      if (mod && k === 'z') { e.preventDefault(); if (e.shiftKey) ed.refazer(); else ed.desfazer() }
      else if (mod && k === 'y') { e.preventDefault(); ed.refazer() }
      else if (mod || e.altKey) return
      else if (k === ' ' && alvo.tagName !== 'BUTTON') { e.preventDefault(); pl.alternar() }
      else if (k === 's') { e.preventDefault(); ed.dividirEm(pl.t) }
      else if ((k === 'delete' || k === 'backspace') && ed.sel && !noClipe) { e.preventDefault(); ed.remover(ed.sel) }
      else if (k === 'k') { e.preventDefault(); pl.ref.current?.pause() }
      else if (k === 'l') { e.preventDefault(); void pl.ref.current?.play() }
      else if (k === 'j') { e.preventDefault(); pl.seek(pl.t - 2) }
      else if (k === 'home') { e.preventDefault(); pl.seek(0) }
      else if (k === 'end') { e.preventDefault(); pl.seek(ed.dur) }
      else if (!noClipe && (k === 'arrowleft' || k === 'arrowright')) { e.preventDefault(); pl.seek(pl.t + (k === 'arrowleft' ? -1 : 1) * (e.shiftKey ? 1 : 1 / FPS)) }
      else if (k === 'm') { e.preventDefault(); setCategoria('ia'); ed.setSel(null); document.getElementById('ed-msg')?.focus() }
      else if (k === '+' || k === '=') { e.preventDefault(); setZoom((z) => Math.min(400, z + 40)) }
      else if (k === '-') { e.preventDefault(); setZoom((z) => Math.max(100, z - 40)) }
      else if (k === '?') { e.preventDefault(); setAjuda((a) => !a) }
    }
    addEventListener('keydown', tecla)
    return () => removeEventListener('keydown', tecla)
  })

  if (ed.carregando && !ed.estado) return <div className="ed ed-pagina ed-central"><a className="ed-voltar" href={`#/projeto/${projeto.id}`}>← Voltar ao projeto</a><CarregandoEditor /></div>
  if (!ed.estado) {
    return (
      <div className="ed ed-pagina ed-central"><a className="ed-voltar" href={`#/projeto/${projeto.id}`}>← Voltar ao projeto</a><div className="ed-bloco">
        <p className="ed-erro" role="alert">{ed.erro ?? 'Não consegui abrir o editor.'}</p>
        <button onClick={() => void ed.recarregar()}>Tentar de novo</button>
      </div></div>
    )
  }
  if (!ed.estado.temPlaca) {
    return (
      <div className="ed ed-pagina ed-central"><a className="ed-voltar" href={`#/projeto/${projeto.id}`}>← Voltar ao projeto</a><div className="ed-bloco">
        <h2>Editor</h2>
        <p>Este vídeo foi produzido antes do editor e não guardou a placa 3D. Para editar, a produção precisa rodar de novo (o render leva cerca de 17 min). Os próximos vídeos já nascem editáveis.</p>
      </div></div>
    )
  }

  const enviados = ed.marcadores.filter((m) => m.estado === 'ENVIADO').length
  const passos = passosDaProducao({
    produto: projeto.product, topico: projeto.topic, versao: projeto.version, statusProjeto: projeto.status, sceneStatus: projeto.sceneStatus,
    packageState: projeto.packageState, rodadasUsadas: ed.rodadas.usadas, marcadoresEnviados: enviados, job: ed.jobAtual,
  })
  const escolher = (i: Item) => { ed.setSel(i.id); setCategoria(CATEGORIA_DO[i.tipo]) }
  const cat = CATEGORIAS.find((c) => c.id === categoria)!
  const montadoUrl = ed.ultimoPronto ? api.videoEditado(projeto.id, ed.ultimoPronto.id) : null
  const duracaoFinal = duracaoEditada(ed.itens, ed.dur)

  return (
    <div className="ed ed-pagina">
      <header className="ed-topbar">
        <a className="ed-voltar" href={`#/projeto/${projeto.id}`}>← Voltar ao projeto</a>
        <div className="ed-titulo">
          <h1>{projeto.titulo || projeto.topic}</h1>
          <p>{ed.dur.toFixed(0)} s · {duracaoFinal.toFixed(1).replace('.', ',')} s após edição</p>
        </div>
        <div className="ed-spacer" />
        <span className={`ed-save ed-save-${ed.salvamento}`} role="status" aria-live="polite">
          {ed.salvamento === 'salvo' && (houveEdicao ? <Lottie src={check} className="ed-check" /> : '✓')}
          {SALVAMENTO[ed.salvamento]}
          {ed.salvamento === 'erro' && <button className="ed-linkbtn" onClick={ed.salvarAgora}>Tentar de novo</button>}
        </span>
        <button onClick={ed.desfazer} disabled={!ed.podeDesfazer} title="Desfazer (Ctrl+Z)" aria-label="Desfazer">↶</button>
        <button onClick={ed.refazer} disabled={!ed.podeRefazer} title="Refazer (Ctrl+Y)" aria-label="Refazer">↷</button>
        <button className="ed-soft" onClick={ed.otimizarRetencao} title="Texto de gancho, impacto e zooms rítmicos, sem IA">✦ Retenção</button>
        <button onClick={() => setAjuda((a) => !a)} aria-expanded={ajuda} title="Atalhos (?)">⌨ Atalhos</button>
        {ed.ultimoPronto?.arquivoId && <a className="ed-baixar" href={`/api/v1/dashboard/files/${ed.ultimoPronto.arquivoId}/download`} download>⇩ Baixar</a>}
        <button className="ed-primary" onClick={() => setExportar(true)}>Exportar</button>
      </header>
      {ajuda && (
        <div className="ed-atalhos" role="dialog" aria-label="Atalhos do teclado">
          <button className="ed-linkbtn ed-fechar" onClick={() => setAjuda(false)}>Fechar</button>
          <dl>
            <dt>S</dt><dd>Dividir o clipe na agulha</dd>
            <dt>Espaço · K · L</dt><dd>Tocar/pausar · pausar · tocar</dd>
            <dt>← →</dt><dd>Um quadro (Shift: 1 s)</dd>
            <dt>J · Home · End</dt><dd>Voltar 2 s · início · fim</dd>
            <dt>Delete</dt><dd>Apagar o clipe selecionado</dd>
            <dt>Ctrl+Z · Ctrl+Y</dt><dd>Desfazer · refazer</dd>
            <dt>M</dt><dd>Nova sugestão de ajuste no ponto atual</dd>
            <dt>+ −</dt><dd>Zoom da linha do tempo</dd>
          </dl>
        </div>
      )}
      {ed.erro && ed.salvamento !== 'erro' && <p className="ed-erro" role="alert">{ed.erro} <button className="ed-linkbtn" onClick={() => ed.setErro(null)}>Fechar</button></p>}
      {ed.aviso && <p className="ed-aviso" role="status">{ed.aviso} <button className="ed-linkbtn" onClick={() => ed.setAviso(null)}>Fechar</button></p>}
      {ed.jobAtual?.state === 'FAILED' && <p className="ed-erro" role="alert">Não deu para montar o vídeo: {ed.jobAtual.error ?? 'erro no servidor'}.</p>}

      <Passos passos={passos} />

      <section className="ed-editor">
        <nav className="ed-tools" aria-label="Ferramentas do editor" role="tablist" aria-orientation="vertical">
          {CATEGORIAS.map((c) => (
            <button key={c.id} role="tab" aria-selected={categoria === c.id} className={`ed-tool ${categoria === c.id ? 'ed-active' : ''}`}
              onClick={() => { setCategoria(c.id); ed.setSel(null) }}>
              <span className="ed-icon" aria-hidden="true">{c.icone}</span>{c.rotulo}
            </button>
          ))}
        </nav>
        <Palco pl={pl} dur={ed.dur} previaUrl={api.previa(ed.estado.packageId)} montadoUrl={montadoUrl} modo={modo} aoMudarModo={setModo} somExtra={somExtra} aoSomExtra={setSomExtra} avisoAudio={audio.erro} />
        <aside className="ed-inspector" aria-label={cat.titulo}>
          <div className="ed-inspector-title">
            <span className="ed-ai-icon" aria-hidden="true">{cat.icone}</span>
            <h2>{cat.titulo}</h2>
          </div>
          <Painel ed={ed} categoria={categoria} t={pl.t} selMarcador={selMarcador} aoSelecionarMarcador={setSelMarcador} aoIr={pl.seek} />
        </aside>
      </section>

      <LinhaDoTempo ed={ed} pl={pl} zoom={zoom} setZoom={setZoom} selMarcador={selMarcador} aoItem={escolher}
        aoLegenda={() => { setCategoria('legenda'); ed.setSel(null) }}
        aoMarcador={(id) => { setSelMarcador(id); setCategoria('ia'); ed.setSel(null) }} />
      <Exportar projetoId={projeto.id} admin={admin} ed={ed} aberto={exportar} aoFechar={() => setExportar(false)} />
    </div>
  )
}
