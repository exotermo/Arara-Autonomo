import { expect, it } from 'vitest'
import { alterarPiloto, dataPreparo, podeUsarPiloto } from './piloto'

it('exige Radar e vídeo, mesmo para quem tem Links', () => {
  expect(podeUsarPiloto([])).toBe(false)
  expect(podeUsarPiloto(['RADAR', 'LINK'])).toBe(false)
  expect(podeUsarPiloto(['VIDEO3D'])).toBe(false)
  expect(podeUsarPiloto(['VIDEO3D', 'RADAR'])).toBe(true)
})

it('mostra dia e mês sem deslocar a data da busca pelo fuso', () => {
  expect(dataPreparo('2026-01-03')).toBe('03/01')
  expect(dataPreparo('2026-12-31T00:00:00Z')).toBe('31/12')
  expect(dataPreparo()).toBeNull()
  expect(dataPreparo(null)).toBeNull()
  expect(dataPreparo('')).toBeNull()
})

it('permite ligar antes da liberação e envia apenas os campos editáveis', () => {
  const atual = { ativo: false, videosPorDia: 2, disponivel: false, ultimoDia: null } as const
  expect(alterarPiloto(atual, { ativo: true })).toEqual({ ativo: true, videosPorDia: 2 })
  expect(atual.ativo).toBe(false)
})

it('preserva a quantidade ao desligar e não liga ao mudar o limite', () => {
  const desligado = alterarPiloto({ ativo: true, videosPorDia: 3 }, { ativo: false })
  expect(desligado).toEqual({ ativo: false, videosPorDia: 3 })
  expect(alterarPiloto(desligado, { videosPorDia: 1 })).toEqual({ ativo: false, videosPorDia: 1 })
})
