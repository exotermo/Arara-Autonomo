import { describe, expect, it } from 'vitest'
import type { ProgressoRadar, RadarAgenda } from './api'
import {
  alternarLoja, comissaoRadar, configIdeias, validarIdeias, intervaloAgenda, padraoRadar, resumoPreferencias, statusAgenda,
  temFiltroAtivo, validarHorarios, validarPreferencias, duracaoEtapa, etapasColeta, tempoDecorrido, textoEtapa, totalAtualizados,
} from './radar'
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
    progresso: null, atualizadosPorLoja: {}, pedirAgora: false, rodandoDesde: null, ultimaInicio: '2026-12-19T07:30:00Z', ultimaFim: '2026-12-19T08:12:00Z',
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
    expect(intervaloAgenda(rodando)).toBe(10000)
    expect(statusAgenda(rodando)).toEqual(['Rodando desde 04:30'])
    expect(statusAgenda({ ...agenda, ativo: false })).toContain('Sem busca agendada')
  })
})

it('omite o custo por vídeo do plano Radar + Afiliado', () => {
  expect(unidadePlano({ precoCentavos: 1990, creditos: 0 })).toBeNull()
  expect(unidadePlano({ precoCentavos: 3990, creditos: 10 })).toContain('10 vídeos')
})

describe('preferências pessoais do Radar', () => {
  const padrao = padraoRadar(['AMAZON', 'SHOPEE', 'MERCADO_LIVRE'])
  it('mantém a última loja selecionada e permite reativar outra', () => {
    expect(alternarLoja(['AMAZON'], 'AMAZON')).toEqual(['AMAZON'])
    expect(alternarLoja(['AMAZON'], 'SHOPEE')).toEqual(['AMAZON', 'SHOPEE'])
    expect(alternarLoja(padrao.lojas, 'SHOPEE')).toEqual(['AMAZON', 'MERCADO_LIVRE'])
    expect(validarPreferencias({ ...padrao, lojas: [] })).toMatch(/loja/)
  })
  it('valida limites de preço, comissão e achados', () => {
    expect(validarPreferencias(padrao)).toBeNull()
    expect(validarPreferencias({ ...padrao, precoMin: 20, precoMax: 20, comissaoMinPct: 100, achadosPorDia: 0 })).toBeNull()
    for (const campos of [{ precoMin: -1 }, { precoMax: 0 }, { precoMin: 51, precoMax: 50 },
      { comissaoMinPct: -1 }, { comissaoMinPct: 101 }, { comissaoMinPct: NaN },
      { achadosPorDia: 11 }, { achadosPorDia: -1 }, { achadosPorDia: 0.5 }]) {
      expect(validarPreferencias({ ...padrao, ...campos })).toBeTruthy()
    }
  })
  it('separa filtros de produtos da quantidade diária de achados', () => {
    expect(temFiltroAtivo(padrao)).toBe(false)
    expect(temFiltroAtivo({ ...padrao, achadosPorDia: 0 })).toBe(false)
    expect(temFiltroAtivo({ ...padrao, lojas: ['SHOPEE'] })).toBe(true)
    expect(temFiltroAtivo({ ...padrao, nichos: ['casa'] })).toBe(true)
    expect(temFiltroAtivo({ ...padrao, precoMin: 0 })).toBe(true)
    expect(temFiltroAtivo({ ...padrao, precoMax: 100 })).toBe(true)
    expect(temFiltroAtivo({ ...padrao, comissaoMinPct: 0 })).toBe(true)
  })
  it('resume as lojas, limites e comissão em português', () => {
    expect(resumoPreferencias({ ...padrao, lojas: ['AMAZON', 'SHOPEE'], precoMax: 100, comissaoMinPct: 8 }))
      .toBe('Amazon, Shopee · até R$ 100 · comissão ≥ 8%')
    expect(resumoPreferencias({ ...padrao, nichos: ['casa', 'esporte', 'livros'], precoMin: 10.5, precoMax: 50 }))
      .toBe('Todas as lojas · 3 nichos · R$ 10,50 a R$ 50')
  })
})

describe('progresso da coleta', () => {
  const progresso: ProgressoRadar = {
    etapa: 'amazon_br', indice: 2, total: 4, lumi: true, passos: { semear: { status: 'OK', s: 12 } },
  }
  it('respeita a ordem das fontes ligadas entre a preparação e a seleção', () => {
    const etapas = etapasColeta(['amazon_br', 'youtube'], progresso)
    expect(etapas.map(p => [p.id, p.status])).toEqual([
      ['semear', 'OK'], ['amazon_br', 'ATUAL'], ['youtube', 'PENDENTE'], ['sugerir', 'PENDENTE'],
    ])
    expect(etapas[0].segundos).toBe(12)
    expect(duracaoEtapa(12)).toBe('12 s')
    expect(duracaoEtapa(123.1)).toBe('2 min 3 s')
  })
  it('mantém as etapas puladas, erros e tempos esgotados', () => {
    const etapas = etapasColeta(['youtube', 'amazon_br', 'shopee_api', 'google_trends'], {
      ...progresso, etapa: 'sugerir', indice: 6, total: 6, passos: {
        ...progresso.passos, youtube: { status: 'ERRO' }, amazon_br: { status: 'TEMPO' },
        shopee_api: { status: 'PULADA' }, google_trends: { status: 'SEM_TEMPO' },
      },
    })
    expect(etapas.map(p => p.status)).toEqual(['OK', 'ERRO', 'TEMPO', 'PULADA', 'SEM_TEMPO', 'ATUAL'])
  })
  it('usa os nomes amigáveis e reconhece a finalização', () => {
    expect(textoEtapa(progresso)).toBe('Etapa 2 de 4: Amazon (mais vendidos, novidades, em alta)')
    expect(textoEtapa({ ...progresso, etapa: 'semear' })).toContain('Preparando nichos')
    expect(textoEtapa({ ...progresso, etapa: 'sugerir' })).toContain('Escolhendo os melhores')
    expect(textoEtapa({ ...progresso, etapa: null })).toBe('Finalizando')
  })
  it('soma os produtos das lojas e aceita contadores parciais ou vazios', () => {
    expect(totalAtualizados({ AMAZON: 132, SHOPEE: 250, MERCADO_LIVRE: 30 })).toBe(412)
    expect(totalAtualizados({ AMAZON: 132 })).toBe(132)
    expect(totalAtualizados({})).toBe(0)
  })
  it('coleta antiga exibe o tempo sem inventar etapas', () => {
    expect(etapasColeta(['amazon_br'], null)).toEqual([])
    expect(tempoDecorrido('2026-12-19T04:00:00Z', Date.parse('2026-12-19T04:12:11Z'))).toBe('há 12 min')
  })
})

describe('ideias de vídeo do Radar', () => {
  const config = { ativo: false, maxPorRodada: 1, modelo: 'sonnet', tom: 'Leve', orientacoes: '' } as const
  it('envia apenas configurações editáveis', () => {
    const resposta = { ...config, comIdeia: 10, semIdeia: 5, atualizadoEm: null, modelosDisponiveis: ['sonnet'] }
    expect(configIdeias(resposta)).toEqual(config)
  })
  it.each([0, -1, 1.5, 31, NaN])('recusa quantidade inválida %s', maxPorRodada => {
    expect(validarIdeias({ ...config, maxPorRodada })).toMatch(/1 a 30/)
  })
  it('aceita os limites inclusive e recusa textos maiores', () => {
    expect(validarIdeias(config)).toBeUndefined()
    const maximo = { ...config, maxPorRodada: 30, tom: 'a'.repeat(200), orientacoes: 'b'.repeat(1000) }
    expect(validarIdeias(maximo)).toBeUndefined()
    expect(validarIdeias({ ...maximo, tom: maximo.tom + '!' })).toMatch(/200/)
    expect(validarIdeias({ ...maximo, orientacoes: maximo.orientacoes + '!' })).toMatch(/1000/)
  })
})
