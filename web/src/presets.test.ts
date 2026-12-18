import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { CartaoPreset, filtrarPresets } from './paginas/Presets'
import { presetInicial } from './paginas/NovoVideo'
import { PRESETS } from './presets'
import { parametros } from './rota'
import { custoPreset } from './useCustoPresets'

it('prioriza a tabela, depois o padrão da API e por fim um crédito', () => {
  const tabela = { custoPresets: { claude_livre: 4 }, custoPresetPadrao: 3 }
  expect(custoPreset(tabela, 'claude_livre')).toBe(4)
  expect(custoPreset(tabela, 'padrao')).toBe(3)
  expect(custoPreset({}, 'padrao')).toBe(1)
})

it('pré-seleciona apenas presets prontos pelo hash', () => {
  const inicial = (id: string) => presetInicial(parametros(`#/novo?produto=Fita&preset=${id}`))
  expect(inicial('caos_total')).toBe('caos_total')
  expect(inicial('inexistente')).toBe('padrao')
  for (const p of PRESETS.filter(p => !p.pronto)) expect(inicial(p.id)).toBe('padrao')
})

it('mostra apenas os modelos 2D no filtro 2D', () => {
  const modelos = filtrarPresets('2D')
  expect(modelos.map(p => p.id)).toContain('recorte_2d')
  expect(modelos.every(p => p.estilo === '2D')).toBe(true)
})

it('bloqueia o uso apenas quando o saldo é insuficiente', () => {
  const p = PRESETS.find(p => p.id === 'claude_livre')!
  const cartao = (saldo: number | null, custo?: number) =>
    renderToStaticMarkup(createElement(CartaoPreset, { p, saldo, custo }))
  const bloqueado = cartao(1, 2)
  expect(bloqueado).toMatch(/<button[^>]*disabled[^>]*>Créditos insuficientes/)
  expect(bloqueado).toContain('#/comprar')
  expect(bloqueado).not.toContain('#/novo')
  for (const html of [cartao(2, 2), cartao(null, 2), cartao(0)]) {
    expect(html).toContain('#/novo?preset=claude_livre')
  }
})
