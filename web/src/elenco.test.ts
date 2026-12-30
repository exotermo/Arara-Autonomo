import { expect, it, vi } from 'vitest'
import { api } from './api'
import {
  emProducao, intervaloElenco, nomeCamada, rotuloVisual, etapaAtual, nomeDaVoz, progressoEtapas, resumoValidacao, rotuloTipo, tiposAtor,
  type Ator, type Dublador, type Leitura, type VisualAtor,
} from './elenco'

const etapas: Ator['etapas'] = [
  { codigo: 'FICHA', rotulo: 'Ficha', quem: 'Você', feita: true },
  { codigo: 'MODELO', rotulo: 'Modelo', quem: 'Arara', feita: false },
  { codigo: 'VOZ', rotulo: 'Voz', quem: 'Você', feita: false },
]

it('identifica os quatro tipos de ator', () => {
  expect(tiposAtor.map(rotuloTipo)).toEqual(['3D (boneco no Blender)', '2.5D', '2D', 'IA (inteligência artificial)'])
})

it('prioriza a etapa informada e conta apenas as concluídas', () => {
  expect(etapaAtual({ etapas, etapaAtual: 'VOZ' })).toBe(etapas[2])
  expect(etapaAtual({ etapas, etapaAtual: 'FICHA' })).toBe(etapas[1])
  expect(etapaAtual({ etapas })).toBe(etapas[1])
  expect(progressoEtapas({ etapas })).toEqual({ feitas: 1, total: 3 })
})

it('não inventa etapa para ator pronto ou sem etapas', () => {
  expect(etapaAtual({ etapas: etapas.slice(0, 1) })).toBeUndefined()
  expect(etapaAtual({ etapas: [] })).toBeUndefined()
  expect(progressoEtapas({ etapas: [] })).toEqual({ feitas: 0, total: 0 })
})

it('resolve a voz pelo slug ou nome sem exibir códigos desconhecidos', () => {
  const vozes: Dublador[] = [{ id: '1', nome: 'Santa', motor: 'kokoro', status: 'PRONTO', sistema: true, slug: 'pm_santa' }]
  expect(nomeDaVoz('pm_santa', vozes)).toBe('Santa')
  expect(nomeDaVoz('Santa', vozes)).toBe('Santa')
  expect(nomeDaVoz('pm_teste', vozes)).toBe('Voz não encontrada')
  expect(nomeDaVoz(null, vozes)).toBe('A decidir')
})

it('aceita a resposta incompleta de um roteiro inválido', () => {
  expect(resumoValidacao({ pronto: false, bloqueios: ['Texto inválido'] })).toEqual({
    atores: 0, encontrados: 0, cenas: 0, avisos: 0, bloqueios: ['Texto inválido'], podeCriar: false,
  })
})

it('distingue avisos de bloqueios e respeita pronto', () => {
  const r: Leitura = {
    pronto: true, bloqueios: [], avisos: ['Em criação'],
    atores: [{ nome: 'Zé', papel: 'Cliente', encontrado: true, status: 'EM_CRIACAO' }],
    modelo: { titulo: 'Mesa', atores: [], vozes: {}, cenario: '', problema: '', produto: '', cenas: [{ numero: 1, texto: 'Oi' }] },
  }
  expect(resumoValidacao(r)).toEqual({ atores: 1, encontrados: 1, cenas: 1, avisos: 1, bloqueios: [], podeCriar: true })
  expect(resumoValidacao({ ...r, pronto: false }).podeCriar).toBe(false)
  expect(resumoValidacao({ ...r, bloqueios: ['Falta um ator'] }).podeCriar).toBe(false)
})

it('envia a ficha, as mudanças de etapa e o roteiro pelas rotas do painel com sessão', async () => {
  const fetchSimulado = vi.fn(async (_url: string, _opcoes: RequestInit) => new Response('{}'))
  vi.stubGlobal('fetch', fetchSimulado)
  try {
    const ficha = { nome: 'Zé', tipo: '2.5D' as const, voz: 'pm_santa' }
    await api.elenco()
    await api.criarAtor(ficha)
    await api.concluirEtapa('id', 'MODELO')
    await api.excluirAtor('id')
    await api.pedirCenario({ nome: 'Sala' })
    await api.pedirVoz({ nome: 'Ana' })
    await api.modeloRoteiro()
    await api.lerRoteiro('Texto', false)
    await api.lerRoteiro('Texto', true)
    expect(fetchSimulado.mock.calls.map(([url, opcoes]) => {
      expect(opcoes.credentials).toBe('same-origin')
      expect(opcoes.headers).toMatchObject({ 'X-Arara': '1' })
      expect(url).toMatch(/^\/api\/v1\/dashboard\//)
      return [opcoes.method, url.slice('/api/v1/dashboard/'.length), opcoes.body && JSON.parse(String(opcoes.body))]
    })).toEqual([
      ['GET', 'elenco', undefined], ['POST', 'elenco/atores', ficha],
      ['PUT', 'elenco/atores/id/etapas/MODELO', undefined], ['DELETE', 'elenco/atores/id', undefined],
      ['POST', 'elenco/cenarios', { nome: 'Sala' }], ['POST', 'elenco/dubladores', { nome: 'Ana' }],
      ['GET', 'roteiro/modelo', undefined], ['POST', 'roteiro', { texto: 'Texto', criar: false }],
      ['POST', 'roteiro', { texto: 'Texto', criar: true }],
    ])
  } finally { vi.unstubAllGlobals() }
})

const visual: VisualAtor = {
  estado: 'AGUARDANDO', tentativas: 0, maximoTentativas: 3, versao: 2,
  nota: null, erro: null, arquivos: [],
}

it('mostra a tentativa só quando a produção começou e usa o limite da API', () => {
  expect(rotuloVisual(visual)).toBe('Na fila para o Arara desenhar')
  expect(rotuloVisual({ ...visual, tentativas: 1 })).toBe('Na fila para o Arara desenhar · Tentativa 1 de 3')
  expect(rotuloVisual({ estado: 'PRODUZINDO', tentativas: 2, maximoTentativas: 4 }))
    .toBe('O Arara está desenhando (tentativa 2 de 4). Leva uns minutos.')
  expect(rotuloVisual({ ...visual, estado: 'REVISAO' })).toBe('Pronto para você ver')
  expect(rotuloVisual({ ...visual, estado: 'APROVADO' })).toBe('Visual aprovado')
  expect(rotuloVisual({ ...visual, estado: 'FALHOU', tentativas: 3 })).toBe('Não consegui criar depois de 3 tentativas')
})

it('extrai o papel só dos arquivos de camada', () => {
  expect(nomeCamada('camada-corpo.png')).toBe('corpo')
  expect(nomeCamada('camada-olho-esquerdo.png')).toBe('olho-esquerdo')
  for (const nome of ['contato.png', 'ator25d.json', 'previa.mp4', 'camada-.png', 'camada-olho.png.bak']) {
    expect(nomeCamada(nome)).toBeUndefined()
  }
})

it('acelera a consulta apenas com algum ator 2.5D na fila ou em produção', () => {
  const ator: Ator = { id: '1', nome: 'Zé', tipo: '2.5D', sistema: false, status: 'EM_CRIACAO', origem: 'PAINEL', etapas }
  const dados = { atores: [ator], dubladores: [], cenarios: [], tipos: [] }
  expect(intervaloElenco(null)).toBe(60000)
  expect(intervaloElenco(dados)).toBe(60000)
  expect(intervaloElenco({ ...dados, atores: [{ ...ator, tipo: '3D', visual }] })).toBe(60000)
  for (const estado of ['AGUARDANDO', 'PRODUZINDO', 'REVISAO', 'APROVADO', 'FALHOU'] as const) {
    const ativo = estado === 'AGUARDANDO' || estado === 'PRODUZINDO'
    expect(emProducao(estado)).toBe(ativo)
    expect(intervaloElenco({ ...dados, atores: [ator, { ...ator, visual: { ...visual, estado } }] }))
      .toBe(ativo ? 20000 : 60000)
  }
})

it('usa URLs da sessão, a versão do arquivo e a nota opcional no ajuste', async () => {
  const enviar = vi.fn(async (_url: string, _opcoes: RequestInit) => new Response('{"message":"OK"}'))
  vi.stubGlobal('fetch', enviar)
  try {
    const base = '/api/v1/dashboard/elenco/atores/1/visual/'
    expect(api.arquivoVisual('1', 'contato.png', 2)).toBe(base + 'contato.png?v=2')
    expect(await api.aprovarVisual('1')).toEqual({ message: 'OK' })
    await api.refazerVisual('1', 'chapéu maior')
    await api.refazerVisual('1')
    expect(enviar.mock.calls.map(([url, opcoes]) => {
      expect(opcoes).toMatchObject({ credentials: 'same-origin', method: 'POST', headers: { 'X-Arara': '1' } })
      return [url, opcoes.body]
    })).toEqual([[base + 'aprovar', undefined], [base + 'refazer', '{"nota":"chapéu maior"}'], [base + 'refazer', '{}']])
  } finally { vi.unstubAllGlobals() }
})
