import { useEffect, useState } from 'react'
import { api, type DetalheProjeto } from '../api'
import { CATEGORIAS, CATEGORIA_DO, duracaoEditada, passosDaProducao, type Categoria, type Item } from '../editor'
import { Exportar } from './Exportar'
import { LinhaDoTempo } from './LinhaDoTempo'
import { Painel } from './Paineis'
import { Palco } from './Palco'
import { Passos } from './Passos'
import { useEditor } from './useEditor'
import { usePlayer, type ModoVideo } from './usePlayer'
import './editor.css'

const SALVAMENTO = { salvo: '✓ Rascunho salvo', pendente: 'Alterações não salvas…', salvando: 'Salvando…', erro: '⚠ Não salvou' }

/** Editor de vídeo do Arara Studio: prévia real, ferramentas por categoria, ajustes com IA e linha do tempo em camadas. */
export function Editor({ projeto }: { projeto: DetalheProjeto }) {
  const ed = useEditor(projeto.id)
  const [modo, setModo] = useState<ModoVideo>('original')
  const pl = usePlayer(ed.itens, modo)
  const [categoria, setCategoria] = useState<Categoria>('ia')
  const [selMarcador, setSelMarcador] = useState<string | null>(null)
  const [exportar, setExportar] = useState(false)

  // Vídeo montado pronto: mostra automaticamente.
  useEffect(() => { if (ed.jobAtual?.state === 'DONE' && ed.exportando === null && ed.ultimoPronto && ed.aviso?.startsWith('Vídeo montado')) setModo('montado') }, [ed.jobAtual?.state, ed.exportando, ed.ultimoPronto, ed.aviso])

  // Atalhos (não atrapalham quando o foco está num campo).
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(alvo.tagName) || alvo.isContentEditable) return
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); if (e.shiftKey) ed.refazer(); else ed.desfazer() }
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { e.preventDefault(); ed.refazer() }
      else if (e.key === ' ' && alvo.tagName !== 'BUTTON') { e.preventDefault(); pl.alternar() }
    }
    addEventListener('keydown', tecla)
    return () => removeEventListener('keydown', tecla)
  })

  if (ed.carregando && !ed.estado) return <div className="ed"><p className="ed-vazio" role="status">Carregando o editor…</p></div>
  if (!ed.estado) {
    return (
      <div className="ed"><div className="ed-bloco">
        <p className="ed-erro" role="alert">{ed.erro ?? 'Não consegui abrir o editor.'}</p>
        <button onClick={() => void ed.recarregar()}>Tentar de novo</button>
      </div></div>
    )
  }
  if (!ed.estado.temPlaca) {
    return (
      <div className="ed"><div className="ed-bloco">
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
    <div className="ed">
      <div className="ed-titlebar">
        <div>
          <h2>{projeto.titulo || projeto.topic}</h2>
          <p>{projeto.origin === 'CLIENTE' ? 'Projeto de cliente' : 'Projeto de afiliado'} · {ed.dur.toFixed(0)} segundos · {duracaoFinal.toFixed(1).replace('.', ',')} s após edição</p>
        </div>
        <div className="ed-title-actions">
          <span className={`ed-save ed-save-${ed.salvamento}`} role="status" aria-live="polite">
            {SALVAMENTO[ed.salvamento]}
            {ed.salvamento === 'erro' && <button className="ed-linkbtn" onClick={ed.salvarAgora}>Tentar de novo</button>}
          </span>
          <button onClick={ed.desfazer} disabled={!ed.podeDesfazer} title="Desfazer (Ctrl+Z)" aria-label="Desfazer">↶ <span>Desfazer</span></button>
          <button onClick={ed.refazer} disabled={!ed.podeRefazer} title="Refazer (Ctrl+Y)" aria-label="Refazer">↷</button>
          <button className="ed-soft" onClick={ed.otimizarRetencao} title="Texto de gancho, impacto e zooms rítmicos, sem IA">✦ Otimizar retenção</button>
          <button className="ed-primary" onClick={() => setExportar(true)}>⇩ Exportar vídeo</button>
          {ed.ultimoPronto?.arquivoId && <a className="ed-baixar" href={`/api/v1/dashboard/files/${ed.ultimoPronto.arquivoId}/download`} download>Baixar vídeo montado</a>}
        </div>
      </div>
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
        <Palco pl={pl} dur={ed.dur} previaUrl={api.previa(ed.estado.packageId)} montadoUrl={montadoUrl} modo={modo} aoMudarModo={setModo} />
        <aside className="ed-inspector" aria-label={cat.titulo}>
          <div className="ed-inspector-title">
            <span className="ed-ai-icon" aria-hidden="true">{cat.icone}</span>
            <h2>{cat.titulo}</h2>
            <span className="ed-spacer" />
            <span className="ed-pill ed-purple">Revisão</span>
          </div>
          <Painel ed={ed} categoria={categoria} t={pl.t} selMarcador={selMarcador} aoSelecionarMarcador={setSelMarcador} aoIr={pl.seek} />
        </aside>
      </section>

      <LinhaDoTempo ed={ed} pl={pl} selMarcador={selMarcador} aoItem={escolher}
        aoMarcador={(id) => { setSelMarcador(id); setCategoria('ia'); ed.setSel(null) }} />
      <Exportar ed={ed} aberto={exportar} aoFechar={() => setExportar(false)} />
    </div>
  )
}
