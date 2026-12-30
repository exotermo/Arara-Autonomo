import { expect, it } from 'vitest'
import {
  aplicarPreferencia, compacto, melhorVideo, nomeRelatorio, percentual, reais, redeLider, semDados, variacao, widgets,
  formatarVsGeral, progressoSugestoes, rotuloTipo, type Rede, type Video,
} from './desempenho'

it.each([
  ['attachment; filename="relatorio-arara-2026-12-24.pdf"', 'relatorio-arara-2026-12-24.pdf'],
  ['attachment; filename=dezembro.pdf; size=123', 'dezembro.pdf'],
  ['attachment; filename=""', 'relatorio-arara.pdf'],
  ['attachment', 'relatorio-arara.pdf'],
  [null, 'relatorio-arara.pdf'],
])('define o nome do relatório para Content-Disposition %s', (cabecalho, esperado) => {
  expect(nomeRelatorio(cabecalho)).toBe(esperado)
})

it('formata em português e distingue ausência de zero', () => {
  expect(compacto(1234).replace(/\s/g, ' ')).toBe('1,2 mil')
  expect(percentual(4.5)).toBe('4,5%')
  expect(reais(1234.5).replace(/\s/g, ' ')).toBe('R$ 1.234,50')
  for (const formatar of [compacto, percentual, reais]) {
    expect(formatar(null)).toBe('—')
    expect(formatar(undefined)).toBe('—')
    expect(formatar(0)).not.toBe('—')
  }
})

const metricas = { views: null, likes: null, comentarios: null, compartilhamentos: null, engajamento: null }
const video: Video = {
  ...metricas, titulo: 'Mesa', projetoId: '1', publicacaoId: '2', rede: 'TIKTOK',
  url: null, publicadoEm: '2026-12-01', coletadoEm: null,
}
const rede: Rede = { ...metricas, rede: 'TIKTOK', nome: 'TikTok', videos: 1 }

it('só considera vazio quando nenhum vídeo tem coleta', () => {
  expect(semDados({ porVideo: [] })).toBe(true)
  expect(semDados({ porVideo: [video] })).toBe(true)
  expect(semDados({ porVideo: [video, { ...video, views: 0 }] })).toBe(false)
})

it('escolhe os líderes por visualizações acumuladas e ignora quem aguarda coleta', () => {
  expect(melhorVideo([video])).toBeUndefined()
  expect(redeLider([])).toBeUndefined()
  const melhor = { ...video, views: 21, novasViews: 1 }
  expect(melhorVideo([video, { ...video, views: 20, novasViews: 15 }, melhor])).toBe(melhor)
  expect(redeLider([rede, { ...rede, views: 0 }])?.views).toBe(0)
  expect(redeLider([{ ...rede, views: 15 }, rede, { ...rede, views: 5 }])?.views).toBe(15)
})

const serie = Array.from({ length: 15 }, (_, i) => ({
  dia: '2026-12-' + String(i + 1).padStart(2, '0'), views: i === 0 ? 999 : i < 8 ? 10 : 15,
}))

it('compara as duas semanas mais recentes mesmo fora de ordem', () => {
  expect(variacao([...serie].reverse())).toBe(50)
  expect(variacao(serie.map((d, i) => i < 8 ? d : { ...d, views: 0 }))).toBe(-100)
})

it('omite variação com lacunas, histórico insuficiente ou base zero', () => {
  expect(variacao(serie.slice(2))).toBeNull()
  expect(variacao(serie.filter((_, i) => i !== 10))).toBeNull()
  expect(variacao(serie.map((d, i) => i < 8 ? { ...d, views: 0 } : d))).toBeNull()
})

it('preserva a ordem, descarta ids desconhecidos e repetidos e inclui novos cartões no fim', () => {
  expect(aplicarPreferencia([], []).ordem).toEqual(Object.keys(widgets))
  expect(aplicarPreferencia(['vendas', 'antigo', 'resumo', 'vendas'], ['antigo', 'resumo'])).toEqual({
    ordem: ['vendas', 'resumo', 'evolucao', 'redes', 'melhor', 'ranking', 'sugestoes'], ocultos: ['resumo'],
  })
})

it.each([
  [-1, 10, 0], [0, 10, 0], [1, 10, 10], [5, 8, 62.5], [10, 10, 100], [11, 10, 100], [0, 0, 0],
])('limita o progresso de %i vídeos com mínimo de %i', (medidos, minimo, esperado) => {
  expect(progressoSugestoes(medidos, minimo)).toBe(esperado)
})

it('traduz os três tipos de sugestão', () => {
  expect(rotuloTipo('REPETIR_NICHO')).toBe('Repetir')
  expect(rotuloTipo('REVER_NICHO')).toBe('Rever')
  expect(rotuloTipo('PRIORIZAR_REDE')).toBe('Priorizar rede')
})

it('mostra a razão em relação à média geral sem converter para porcentagem', () => {
  expect(formatarVsGeral(1.8)).toBe('1,8× a média')
  expect(formatarVsGeral(0)).toBe('0× a média')
  expect(formatarVsGeral(null)).toBe('—')
})
