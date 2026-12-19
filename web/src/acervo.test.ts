import { describe, expect, it } from 'vitest'
import type { Modelo } from './api'
import { filtrarObjetos, formatoArquivo, intervaloAcervo, medidas, validarEnvio } from './acervo'

const base: Modelo = {
  id: '1', nome: 'Cafeteira elétrica', slug: 'cafeteira', tipo: '3d', origem: 'sistema',
  categoria: 'cozinha', descricao: 'Faz café', motores: ['3d_cartoon'], thumb: null,
}
const limites = { usados: 1, maxModelos: 10, maxBytes2d: 100, maxBytes3d: 200 }

describe('acervo', () => {
  it('combina motor, categoria e busca pelo nome ou descrição, sem acento ou caixa', () => {
    const modelos: Modelo[] = [base, { ...base, categoria: 'loja' }, { ...base, motores: ['lowpoly_quiz'] },
      { ...base, origem: 'meu' }, { ...base, tipo: '2d' }, { ...base, nome: 'Pia', descricao: '' }]
    for (const busca of [' ELETRICA ', 'FAZ CAFE', 'caféTEIRA']) {
      expect(filtrarObjetos(modelos, '3d_cartoon', 'cozinha', busca)).toEqual([base])
    }
    expect(filtrarObjetos(modelos, '', '', '')).toHaveLength(4)
  })

  it('mostra dimensões em metros com uma casa decimal', () => {
    expect(medidas([0.9, 0.9, 2.1])).toBe('0,9 × 0,9 × 2,1 m')
    expect(medidas(undefined)).toBe('')
  })

  it('valida extensão, limite por tipo, nome e direitos', () => {
    const validar = (name: string, size = 100, nome = 'Mesa', direitos = true) =>
      validarEnvio({ name, size }, nome, direitos, limites)
    expect(validar('mesa.glb.zip')).toMatch(/glb/)
    expect(validar('mesa.glb', 201)).toMatch(/limite/)
    expect(validar('mesa.png', 101)).toMatch(/limite/)
    expect(validar('mesa.svg', 100, ' M ')).toMatch(/nome/)
    expect(validar('mesa.svg', 100, 'a'.repeat(61))).toMatch(/nome/)
    expect(validar('mesa.svg', 100, 'Mesa', false)).toMatch(/direitos/)
    expect(validar('mesa.GLB', 200)).toBeNull()
    expect(formatoArquivo('mesa.GLB')?.mime).toBe('model/gltf-binary')
    expect(formatoArquivo('mesa.svg')?.mime).toBe('image/svg+xml')
    expect(formatoArquivo('mesa.png')?.mime).toBe('image/png')
  })

  it('sonda a cada 5 s enquanto houver análise e volta a 60 s ao terminar', () => {
    const modelo: Modelo = { ...base, origem: 'meu', status: 'ANALISANDO' }
    expect(intervaloAcervo(null)).toBe(60000)
    expect(intervaloAcervo({ modelos: [base, modelo] })).toBe(5000)
    modelo.status = 'PRONTO'
    expect(intervaloAcervo({ modelos: [base, modelo] })).toBe(60000)
  })
})
