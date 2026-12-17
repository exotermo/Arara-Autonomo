import { useEffect, useRef } from 'react'
import { duracaoEditada } from '../editor'
import type { Ed } from './useEditor'

/** Exportação com as opções que o renderizador realmente tem hoje (um único formato). */
export function Exportar({ ed, aberto, aoFechar }: { ed: Ed; aberto: boolean; aoFechar: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (aberto && !d.open) d.showModal()
    if (!aberto && d.open) d.close()
  }, [aberto])
  const musica = ed.itens.find((i) => i.tipo === 'musica')
  const legenda = !ed.itens.some((i) => i.tipo === 'legenda_estilo' && i.ligada === false)
  const ocupado = !!ed.exportando
  return (
    <dialog ref={ref} onClose={aoFechar} aria-labelledby="ed-exp-titulo">
      <h2 id="ed-exp-titulo">Exportar vídeo</h2>
      <p>O servidor monta o vídeo com as suas edições. Costuma levar alguns segundos e não gasta IA. O arquivo em qualidade total fica em Arquivos (e substitui a montagem anterior deste vídeo).</p>
      <dl className="ed-spec">
        <dt>Formato</dt><dd>MP4 · 9:16 vertical · 720×1280 · 24 quadros</dd>
        <dt>Duração</dt><dd>{duracaoEditada(ed.itens, ed.dur).toFixed(1).replace('.', ',')} s</dd>
        <dt>Edições</dt><dd>{ed.itens.length} {ed.itens.length === 1 ? 'item' : 'itens'}{musica ? ' · com música' : ''}</dd>
        <dt>Legendas</dt><dd>{legenda ? 'Ligadas' : 'Desligadas'}</dd>
        <dt>Áudio</dt><dd>Volume equilibrado automaticamente (−16 LUFS)</dd>
      </dl>
      <div className="ed-tip">Destino (TikTok Shop, Shopee…), proporções 1:1 e 16:9 e outras qualidades ainda não existem no renderizador. A publicação nas redes segue pelo fluxo de aprovação do WhatsApp.</div>
      {ed.erro && <p className="ed-erro" role="alert">{ed.erro}</p>}
      <div className="ed-actions">
        <button onClick={aoFechar}>Fechar</button>
        <button className="ed-primary" disabled={ocupado || ed.salvamento === 'salvando'} onClick={() => { void ed.exportar().then(aoFechar) }}>
          {ocupado ? 'Montando…' : 'Montar o vídeo'}
        </button>
      </div>
    </dialog>
  )
}
