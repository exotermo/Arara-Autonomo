import type { Etapa } from '../etapas'

const ICONE = { feito: '✓', atual: '●', espera: '⏳', falhou: '!', pendente: '' }

export function LinhaEtapas({ etapas, compacta = false }: { etapas: Etapa[]; compacta?: boolean }) {
  return (
    <ol className={`etapas ${compacta ? 'compacta' : ''}`}>
      {etapas.map((e) => (
        <li key={e.chave} className={`etapa ${e.estado}`} title={e.detalhe ?? e.rotulo}>
          <span className="bolinha">{ICONE[e.estado]}</span>
          {!compacta && <span className="rotulo">{e.rotulo}</span>}
          {!compacta && e.detalhe && <span className="detalhe">{e.detalhe}</span>}
        </li>
      ))}
    </ol>
  )
}

export function Barra({ pct, animada = false }: { pct: number; animada?: boolean }) {
  return (
    <div className={`barra ${animada ? 'animada' : ''}`} role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
      <div style={{ width: `${Math.max(2, Math.min(100, pct))}%` }} />
    </div>
  )
}

export function quando(iso: string | null): string {
  if (!iso) return '—'
  const s = (Date.now() - new Date(iso).getTime()) / 1000
  if (s < 60) return 'agora'
  if (s < 3600) return `há ${Math.floor(s / 60)} min`
  if (s < 86400) return `há ${Math.floor(s / 3600)} h`
  return new Date(iso).toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' })
}
