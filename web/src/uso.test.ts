import { expect, it } from 'vitest'
import { centavos, custosDiarios, resultado } from './uso'

it('converte valores brasileiros sem admitir frações de centavo ou comissão vazia', () => {
  expect(centavos('0')).toBe(0)
  expect(centavos('12,50')).toBe(1250)
  expect(centavos('0.29')).toBe(29)
  for (const invalido of ['', '1.234', '-2', '1e3']) expect(centavos(invalido)).toBeNull()
})

it('diferencia ausência de dados, resultado zero e prejuízo', () => {
  const a = { projectId: 'a', comissaoConfirmadaCentavos: 1250, custoProducaoCentavos: 1250 }
  const b = { projectId: 'b', comissaoConfirmadaCentavos: 0, custoProducaoCentavos: 230 }
  expect(resultado([])).toBeNull()
  expect(resultado([a])?.lucro).toBe(0)
  expect(resultado([a, b])).toEqual({ comissao: 1250, custo: 1480, lucro: -230 })
})

it('mantém as datas sem uso no gráfico e aplica o câmbio do relatório', () => {
  const dias = custosDiarios({ mes: '2024-02', usdBrl: 5.5, porDia: [{ dia: '2024-02-29', custoUsd: 2 }] })
  expect(dias).toHaveLength(29)
  expect(dias[0]).toEqual({ dia: '2024-02-01', valor: 0 })
  expect(dias[28]).toEqual({ dia: '2024-02-29', valor: 11 })
})
