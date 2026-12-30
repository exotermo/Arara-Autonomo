import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { duracaoEditada } from '../editor'
import type { Ed } from './useEditor'

const Postagem = lazy(() => import('./Postagem'))

/** Exportação com as opções que o renderizador realmente tem hoje (um único formato). */
export function Exportar({ ed, aberto, aoFechar, projetoId, admin }: { projetoId: string; admin: boolean; ed: Ed; aberto: boolean; aoFechar: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (aberto && !d.open) d.showModal()
    if (!aberto && d.open) d.close()
  }, [aberto])
  const musica = ed.itens.find((i) => i.tipo === 'musica')
  const legenda = !ed.itens.some((i) => i.tipo === 'legenda_estilo' && i.ligada === false)
  const [iniciando, iniciar] = useState(false)
  const ocupado = iniciando || !!ed.exportando
  const pronto = !ocupado && ed.jobAtual?.state === 'DONE' && ed.jobAtual.temVideo ? ed.jobAtual : null
  // Uma edição salva depois da montagem pode ter cortes diferentes.
  const mesmoRascunho = ed.estado?.hash === pronto?.hash
  const duracao = ed.montagem?.duracao ?? (mesmoRascunho ? duracaoEditada(ed.estado?.edl.itens ?? [], ed.dur) : null)
  async function montar() {
    iniciar(true)
    try { await ed.exportar() } finally { iniciar(false) }
  }
  return (
    <dialog className="ed-exportar" ref={ref} onClose={aoFechar} aria-labelledby="ed-exp-titulo">
      <header>
        <h2 id="ed-exp-titulo">Exportar vídeo</h2>
        <button onClick={aoFechar}>Fechar</button>
      </header>
      <div className="ed-video-dados">
        <dl className="ed-spec">
          <dt>Formato</dt><dd>MP4 · 9:16 vertical · 720×1280 · 24 quadros</dd>
          <dt>Duração</dt><dd>{duracaoEditada(ed.itens, ed.dur).toFixed(1).replace('.', ',')} s</dd>
          <dt>Edições</dt><dd>{ed.itens.length} {ed.itens.length === 1 ? 'item' : 'itens'}{musica ? ' · com música' : ''}</dd>
          <dt>Legendas</dt><dd>{legenda ? 'Ligadas' : 'Desligadas'}</dd>
          <dt>Áudio</dt><dd>Volume equilibrado automaticamente (−16 LUFS)</dd>
        </dl>
        <p className="ed-muted ed-small">A montagem substitui a anterior em Arquivos e não gasta IA.</p>
        {ed.erro && <p className="ed-erro" role="alert">{ed.erro}</p>}
        <div className="ed-actions">
          <button className="ed-primary" disabled={ocupado || ed.salvamento === 'salvando'} onClick={montar}>
            {ocupado ? 'Montando…' : 'Montar o vídeo'}
          </button>
        </div>
        {ocupado && <p role="status" className="ed-tip">Montando o vídeo. A postagem ficará disponível aqui.</p>}
        {!ocupado && ed.jobAtual?.state === 'FAILED' && <p className="ed-erro" role="alert">
          Não deu para montar o vídeo. {ed.jobAtual.error}
        </p>}
      </div>
      {!pronto && <div className="ed-sem-redes">
        <h3>Enviar para aprovação e postar</h3>
        <p>Quando o vídeo estiver montado, escolha as redes e confira os textos antes de pedir aprovação.</p>
      </div>}
      {aberto && pronto && <Suspense fallback={<p role="status">Carregando postagem…</p>}>
        <Postagem key={pronto.id} projetoId={projetoId} admin={admin} job={pronto} duracao={duracao} />
      </Suspense>}
    </dialog>
  )
}
