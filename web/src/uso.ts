import type { ResultadoAfiliado, Uso } from './api'

const GB = 1024 ** 3
export const formatarBytes = (n: number) => n >= GB ? `${(n / GB).toFixed(n % GB ? 1 : 0)} GB` : `${Math.round(n / 1024 ** 2)} MB`

export const ROTULO_TIPO: Record<string, string> = { CLAUDE: 'Claude (cenas e roteiros)', GPU: 'Render (GPU)', API_CHAMADA: 'Chamadas de API' }

export const mesAtual = () => new Date().toISOString().slice(0, 7)
export const USD = (n: number) => `US$ ${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: n < 1 ? 4 : 2 })}`
export const BRL = (n: number) => n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

export function centavos(valor: string) {
  const limpo = valor.trim()
  if (!/^\d{1,10}([,.]\d{1,2})?$/.test(limpo)) return null
  return Math.round(Number(limpo.replace(',', '.')) * 100)
}

export function resultado(linhas: ResultadoAfiliado[]) {
  if (!linhas.length) return null
  const comissao = linhas.reduce((t, l) => t + l.comissaoConfirmadaCentavos, 0)
  const custo = linhas.reduce((t, l) => t + l.custoProducaoCentavos, 0)
  return { comissao, custo, lucro: comissao - custo }
}

export function custosDiarios(uso: Pick<Uso, 'mes' | 'porDia' | 'usdBrl'>) {
  const [ano, mes] = uso.mes.split('-').map(Number)
  const dias = new Date(ano, mes, 0).getDate()
  const valores = new Map(uso.porDia.map(d => [d.dia, d.custoUsd * uso.usdBrl]))
  return Array.from({ length: dias }, (_, i) => {
    const dia = `${uso.mes}-${String(i + 1).padStart(2, '0')}`
    return { dia, valor: valores.get(dia) ?? 0 }
  })
}
