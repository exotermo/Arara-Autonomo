import { afterEach, describe, expect, it, vi } from 'vitest'
import { frenteDa, lerRota, parametros, transicionar } from './rota'

describe('rotas', () => {
  it('lê as páginas simples e cai no início', () => {
    expect(lerRota('#/configuracoes')).toEqual({ pagina: 'configuracoes' })
    expect(frenteDa(lerRota('#/configuracoes'))).toBe('neutra')
    expect(lerRota('#/radar')).toEqual({ pagina: 'radar' })
    expect(lerRota('#/estudio')).toEqual({ pagina: 'estudio' })
    expect(lerRota('')).toEqual({ pagina: 'inicio' })
    expect(lerRota('#/previa')).toEqual({ pagina: 'previa', token: undefined })
    expect(lerRota('#/previa/' + 'a'.repeat(43))).toEqual({ pagina: 'previa', token: 'a'.repeat(43) })
    expect(lerRota('#/previa/curto')).toEqual({ pagina: 'inicio' })
    expect(lerRota('#/qualquer')).toEqual({ pagina: 'inicio' })
  })
  it('reserva acervo antes da rota de edição de presets', () => {
    const id = '6f0826e7-3f13-4887-8a95-36c6f187b3f1'
    expect(lerRota('#/presets/acervo')).toEqual({ pagina: 'acervo' })
    expect(lerRota(`#/presets/${id}`)).toEqual({ pagina: 'preset', id })
    expect(lerRota('#/presets/novo')).toEqual({ pagina: 'preset', id: 'novo' })
  })

  it('lê o projeto só com UUID', () => {
    const id = '6f0826e7-3f13-4887-8a95-36c6f187b3f1'
    expect(lerRota(`#/projeto/${id}`)).toEqual({ pagina: 'projeto', id })
    expect(lerRota('#/projeto/abc')).toEqual({ pagina: 'inicio' })
  })
  it('cada frente tem sua cor', () => {
    expect(frenteDa(lerRota('#/novo'))).toBe('roteiro')
    expect(frenteDa(lerRota('#/link'))).toBe('link')
    expect(frenteDa(lerRota('#/radar'))).toBe('radar')
    expect(frenteDa(lerRota('#/'))).toBe('neutra')
  })
})

describe('login e convite', () => {
  it('lê o convite só com código no formato esperado', () => {
    const c = 'AbCdEfGhIjKlMnOpQrStUvWx-_0123456789abc'
    expect(lerRota(`#/convite/${c}`)).toEqual({ pagina: 'convite', codigo: c })
    expect(lerRota('#/comprar')).toEqual({ pagina: 'comprar' })
    expect(lerRota('#/demo')).toEqual({ pagina: 'demo' })
    expect(lerRota('#/convite/curto')).toEqual({ pagina: 'inicio' })
    expect(lerRota('#/entrar')).toEqual({ pagina: 'entrar' })
    expect(lerRota('#/conta')).toEqual({ pagina: 'conta' })
  })
})

describe('parâmetros no hash', () => {
  it('ignora a query ao achar a página e a expõe à parte', () => {
    expect(lerRota('#/novo?produto=Pote&radar=abc')).toEqual({ pagina: 'novo' })
    expect(parametros('#/novo?produto=Pote%20X&radar=abc').get('produto')).toBe('Pote X')
    expect(parametros('#/novo').get('produto')).toBeNull()
  })
})

describe('transições de rota', () => {
  afterEach(() => vi.unstubAllGlobals())

  it.each([
    { suporte: true, reduzir: false, animar: true },
    { suporte: false, reduzir: false, animar: false },
    { suporte: true, reduzir: true, animar: false },
  ])('suporte=$suporte, movimento reduzido=$reduzir', async ({ suporte, reduzir, animar }) => {
    const dataset: DOMStringMap = {}
    const atualizar = vi.fn()
    const start = vi.fn((trocar: () => void) => {
      expect(dataset.nav).toBe('voltar')
      expect(atualizar).not.toHaveBeenCalled()
      trocar()
      return { ready: Promise.resolve(), finished: Promise.resolve() }
    })
    vi.stubGlobal('document', { documentElement: { dataset }, startViewTransition: suporte ? start : undefined })
    vi.stubGlobal('window', { matchMedia: () => ({ matches: reduzir }) })
    transicionar({ pagina: 'editor', id: 'a' }, { pagina: 'projeto', id: 'a' }, atualizar)
    expect(start).toHaveBeenCalledTimes(animar ? 1 : 0)
    expect(atualizar).toHaveBeenCalledOnce()
    await Promise.resolve()
    expect(dataset.nav).toBeUndefined()
  })
})
