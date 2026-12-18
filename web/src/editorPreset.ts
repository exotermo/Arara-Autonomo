import type { PresetApi, Spec } from './presets'

export function creditos(n: number) {
  return `${n} ${n === 1 ? 'crédito' : 'créditos'}`
}

export function referencia(p: PresetApi) {
  return p.sistema ? p.slug : p.id
}

export function presetInicial(items: PresetApi[], ref: string | null) {
  const p = items.find(p => p.id === ref) ?? items.find(p => p.slug === ref)
    ?? items.find(p => p.sistema && p.slug === 'padrao') ?? items[0]
  return p ? referencia(p) : ''
}

// Apenas caminhos definidos pelos controles. O PUT conserva o restante do spec original.
export function alterar(spec: Spec, caminho: string, valor: unknown): Spec {
  function atualizar(obj: unknown, [campo, ...resto]: string[]): Record<string, unknown> {
    const copia: Record<string, unknown> = obj && typeof obj === 'object' ? { ...obj } : {}
    const novo = resto.length ? atualizar(copia[campo], resto) : valor
    if (novo === undefined || (resto.length && !Object.keys(novo as object).length)) delete copia[campo]
    else copia[campo] = novo
    return copia
  }
  return atualizar(spec, caminho.split('.'))
}

export function errosPorCampo(mensagens: string[]) {
  const erros: Record<string, string> = Object.create(null)
  for (const texto of mensagens.flatMap(m => m.split(/;\s*(?=[\w.\[\]/-]+:)/))) {
    const partes = texto.match(/^([^:]+):\s*(.+)$/)
    const campo = (partes?.[1] ?? 'preset').replace(/^\$[./]?|^\//, '').replaceAll('/', '.').replace(/\[\d+\]$/, '')
    erros[campo] = [erros[campo], partes?.[2] ?? texto].filter(Boolean).join(' ')
  }
  return erros
}
