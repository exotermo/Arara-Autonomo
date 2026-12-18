import { useEffect, useState } from 'react'
import { api } from './api'

type Tabela = Pick<Awaited<ReturnType<typeof api.planosPublicos>>, 'custoPresets' | 'custoPresetPadrao'>

export function custoPreset(tabela: Tabela, id: string) {
  return tabela.custoPresets?.[id] ?? tabela.custoPresetPadrao ?? 1
}

export function creditos(n: number) {
  return `${n} ${n === 1 ? 'crédito' : 'créditos'}`
}

export function useCustoPresets() {
  const [tabela, setTabela] = useState<Tabela>()
  useEffect(() => {
    api.planosPublicos().then(setTabela).catch(() => undefined)
  }, [])
  return (id: string) => tabela && custoPreset(tabela, id)
}
