import { afterEach, expect, it, vi } from 'vitest'
import { guardarMenu, menuRecolhido } from './tema'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetModules()
})

function armazenamento() {
  const dados = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: dados.get.bind(dados), setItem: dados.set.bind(dados) })
  return dados
}

it('abre por padrão e persiste a escolha do menu', () => {
  const dados = armazenamento()
  expect(menuRecolhido()).toBe(false)
  guardarMenu(true)
  expect(dados.get('arara.menu')).toBe('recolhido')
  expect(menuRecolhido()).toBe(true)
  guardarMenu(false)
  expect(menuRecolhido()).toBe(false)
  dados.set('arara.menu', 'inválido')
  expect(menuRecolhido()).toBe(false)
})

it('tolera armazenamento bloqueado', () => {
  const negar = () => { throw Error('bloqueado') }
  vi.stubGlobal('localStorage', { getItem: negar, setItem: negar })
  expect(menuRecolhido()).toBe(false)
  expect(guardarMenu(true)).toBe(false)
})

it('inicializa antes da montagem, segue o sistema e restaura o padrão', async () => {
  const dados = armazenamento()
  dados.set('arara.tema', 'automatico')
  dados.set('arara.destaque', 'inválido')
  const dataset = {}
  const sistema = { matches: true, addEventListener: vi.fn() }
  vi.stubGlobal('document', { documentElement: { dataset } })
  vi.stubGlobal('matchMedia', () => sistema)
  vi.resetModules()
  const { mudarAparencia, padrao } = await import('./tema')
  expect(dataset).toEqual({ tema: 'escuro', destaque: 'roxo' })
  sistema.matches = false
  sistema.addEventListener.mock.calls[0][1]()
  expect(dataset).toEqual(padrao)
  mudarAparencia({ tema: 'escuro', destaque: 'azul' })
  expect(dados.get('arara.destaque')).toBe('azul')
  expect(dados.get('arara.tema')).toBe('escuro')
  mudarAparencia(padrao)
  expect(dataset).toEqual(padrao)
})
