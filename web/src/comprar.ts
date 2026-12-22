import type { ExtraPublico } from './api'

export const limiteExtras = 8

export function extrasDoPlano(plano: string, extras: ExtraPublico[]) {
  return plano && plano !== 'teste-1' ? extras : []
}

export function totalPedido(precoPlano: number, selecionados: Pick<ExtraPublico, 'precoCentavos'>[]) {
  return selecionados.reduce((total, extra) => total + extra.precoCentavos, precoPlano)
}
