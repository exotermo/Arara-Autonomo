import { useEffect } from 'react'
import { CarregandoEditor } from './CarregandoEditor'
import { api, type DetalheProjeto } from '../api'
import { useSondagem } from '../rota'
import { Editor } from './Editor'

/** Página do editor em tela cheia (#/projeto/<id>/editor): sem menu lateral, só o editor. */
export function EditorPagina({ id, admin, lembrar }: { admin: boolean; id: string; lembrar: (p: DetalheProjeto) => void }) {
  const { dados: p, erro } = useSondagem(() => api.projeto(id), 5000, [id])
  useEffect(() => { if (p) lembrar(p) }, [p, lembrar])
  const voltar = <a className="ed-voltar" href={`#/projeto/${id}`}>← Voltar ao projeto</a>
  if (!p) {
    return (
      <div className="ed ed-pagina ed-central">
        {voltar}
        {erro ? <p className="ed-erro" role="alert">{erro}</p> : <CarregandoEditor />}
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
  return <Editor projeto={p} admin={admin} />
}
