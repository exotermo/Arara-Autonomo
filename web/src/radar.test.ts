import { describe, expect, it } from 'vitest'
import type { RadarAgenda } from './api'
import { comissaoRadar, intervaloAgenda, statusAgenda, validarHorarios } from './radar'
import { unidadePlano } from './paginas/Comprar'

describe('comissão do Radar', () => {
  const produto = { marketplace: 'AMAZON', comissaoPct: 8, comissaoValor: 3.44 }
  it.each(['API', 'CENTRAL'] as const)('mostra o valor informado por %s', comissaoOrigem => {
    expect(comissaoRadar({ ...produto, comissaoOrigem })).toEqual({ tipo: 'real', texto: '💰 Você ganha R$ 3,44 (8%)' })
  })
  it('identifica a estimativa e mantém duas casas decimais', () => {
    expect(comissaoRadar({ ...produto, comissaoOrigem: 'TABELA', comissaoValor: 4 }))
      .toEqual({ tipo: 'estimada', texto: '💰 ≈ R$ 4,00 (8%)' })
  })
  it('diferencia comissão desconhecida, Shopee pendente e valor zero', () => {
    const vazio = { ...produto, comissaoValor: null, comissaoOrigem: null }
    expect(comissaoRadar(vazio).texto).toBe('Comissão desconhecida')
    expect(comissaoRadar({ ...vazio, marketplace: 'SHOPEE' }).texto).toContain('API da Shopee')
    expect(comissaoRadar({ ...produto, comissaoValor: 0, comissaoOrigem: 'API' }).texto).toContain('R$ 0,00')
  })
})

describe('agenda da busca', () => {
  const agenda: RadarAgenda = {
    ativo: true, horarios: ['04:30'], fontes: ['amazon_br'], fontesDisponiveis: ['amazon_br'], lumi: true,
    pedirAgora: false, rodandoDesde: null, ultimaInicio: '2026-12-19T07:30:00Z', ultimaFim: '2026-12-19T08:12:00Z',
    ultimaStatus: 'OK', ultimaResumo: null, proxima: '2026-12-20T07:30:00Z',
  }
  it('aceita de um a seis horários distintos no formato HH:MM', () => {
    const seis = ['00:00', '04:30', '09:00', '10:00', '15:30', '23:59']
    expect(validarHorarios(seis)).toBeNull()
    expect(validarHorarios([])).toBeTruthy()
    expect(validarHorarios([...seis, '16:00'])).toBeTruthy()
    expect(validarHorarios(['04:30', '04:30'])).toMatch(/já/)
    for (const h of ['1:00', '24:00', '12:60', '', '10:00:00']) expect(validarHorarios([h])).toBeTruthy()
  })
  it('mostra horário de Brasília e acelera a sondagem durante pedido e execução', () => {
    expect(statusAgenda(agenda)).toEqual(['Última: 19/12 04:30 a 05:12 · OK', 'Próxima: 20/12 04:30'])
    expect(intervaloAgenda(agenda)).toBe(60000)
    expect(intervaloAgenda({ ...agenda, pedirAgora: true })).toBe(15000)
    const rodando = { ...agenda, rodandoDesde: agenda.ultimaInicio }
    expect(intervaloAgenda(rodando)).toBe(15000)
    expect(statusAgenda(rodando)).toEqual(['Rodando desde 04:30'])
    expect(statusAgenda({ ...agenda, ativo: false })).toContain('Sem busca agendada')
  })
})

it('omite o custo por vídeo do plano Radar + Afiliado', () => {
  expect(unidadePlano({ precoCentavos: 1990, creditos: 0 })).toBeNull()
  expect(unidadePlano({ precoCentavos: 3990, creditos: 10 })).toContain('10 vídeos')
})
