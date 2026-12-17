import { api } from '../api'
import { useSondagem } from '../rota'
import { Editor } from './Editor'

/** Página do editor em tela cheia (#/projeto/<id>/editor): sem menu lateral, só o editor. */
export function EditorPagina({ id }: { id: string }) {
  const { dados: p, erro } = useSondagem(() => api.projeto(id), 5000, [id])
  const voltar = <a className="ed-voltar" href={`#/projeto/${id}`}>← Voltar ao projeto</a>
  if (!p) {
    return (
      <div className="ed ed-pagina ed-central">
        {voltar}
        {erro ? <p className="ed-erro" role="alert">{erro}</p> : <p className="ed-vazio" role="status">Abrindo o editor…</p>}
      </div>
    )
  }
  if (!p.hasPreview || !p.packageId) {
    return (
      <div className="ed ed-pagina ed-central">
        {voltar}
        <div className="ed-bloco"><h2>Editor indisponível</h2><p>Este projeto ainda não tem vídeo para editar. Quando a prévia estiver pronta, o editor abre aqui.</p></div>
      </div>
    )
  }
  return <Editor projeto={p} />
}
