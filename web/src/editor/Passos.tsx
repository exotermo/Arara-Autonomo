import type { Passo } from '../editor'

/** Acompanhamento da produção: cinco etapas com o estado real do projeto. */
export function Passos({ passos }: { passos: Passo[] }) {
  return (
    <ol className="ed-workflow" aria-label="Etapas da produção">
      {passos.map((p, i) => (
        <li key={p.chave} className={`ed-step ed-${p.estado}`} aria-current={p.estado === 'atual' ? 'step' : undefined}>
          <div className="ed-stepicon" aria-hidden="true">{p.estado === 'processando' ? <span className="ed-spin" /> : p.estado === 'falhou' ? '!' : p.icone}</div>
          <div>
            <strong>{p.rotulo}</strong>
            <small>{p.detalhe}</small>
          </div>
          {i < passos.length - 1 && <span className="ed-connector" aria-hidden="true" />}
        </li>
      ))}
    </ol>
  )
}
