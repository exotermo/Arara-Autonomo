import { describe, expect, it } from 'vitest'
import { frenteDa, lerRota } from './rota'

describe('rotas', () => {
  it('lê as páginas simples e cai no início', () => {
    expect(lerRota('#/radar')).toEqual({ pagina: 'radar' })
    expect(lerRota('#/estudio')).toEqual({ pagina: 'estudio' })
    expect(lerRota('')).toEqual({ pagina: 'inicio' })
    expect(lerRota('#/qualquer')).toEqual({ pagina: 'inicio' })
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
