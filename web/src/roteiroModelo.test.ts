import { api } from './api'
import { lerRota } from './rota'
import { codigoCurto, definirEstilo, estiloNoTexto, filtrarEstilos, type Estilo } from './roteiroModelo'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it, vi } from 'vitest'
import type { Leitura } from './elenco'
import { DicaFalas, Resultado } from './paginas/RoteiroModelo'

function resultado(resposta: Leitura) {
  return renderToStaticMarkup(createElement(Resultado, { resposta, abrir: vi.fn(), ocupado: false }))
}

it('explica como separar ações de falas e quando o agente escreve', () => {
  const html = renderToStaticMarkup(createElement(DicaFalas))
  expect(html).toContain('nome do ator, dois-pontos e a fala entre aspas')
  expect(html).toContain('Lia: &quot;Eu resolvo com um organizador de cabos!&quot;')
  expect(html).toContain('O resto da cena descreve o que acontece')
  expect(html).toContain('números por extenso, sem preço e sem link')
  expect(html).toContain('Com duas ou mais falas')
  expect(html).toContain('sem o agente de texto. Sem falas, o agente escreve.')
})

it('exibe o nome do ator e a fala na ordem recebida, inclusive na mesma cena', () => {
  const html = resultado({ pronto: true, bloqueios: [], falas: [
    { cena: 1, ator: 'Obelisco o Atormentador', quem: 'obelisco', texto: 'Que bagunça!' },
    { cena: 1, ator: 'Lia', quem: 'lia', texto: 'Eu resolvo!' },
  ] })
  expect(html).toContain('Falas (2)')
  expect(html).toContain('<li><strong>Obelisco o Atormentador:</strong> &quot;Que bagunça!&quot;</li><li><strong>Lia:</strong> &quot;Eu resolvo!&quot;</li>')
})

it('preserva avisos e bloqueios sem exibir lista vazia', () => {
  const html = resultado({ pronto: true, bloqueios: [], falas: [], avisos: ['O agente vai escrever.'] })
  expect(html).toContain('O agente vai escrever.')
  expect(html).not.toContain('Falas (')
  expect(resultado({ pronto: false, bloqueios: ['Lia não está em Atores.'] })).toContain('Lia não está em Atores.')
})

const texto = 'Organizador\nAtores: Lia\nCenário: sala\nProblema: cabos\n\nCena 1: Lia: "Oi"'

it('insere o estilo junto dos metadados e preserva as cenas', () => {
  const novo = definirEstilo(texto, 'Ator 2.5D')
  expect(novo).toBe(texto.replace('Problema:', 'Estilo: Ator 2.5D\nProblema:'))
  expect(estiloNoTexto(novo)).toBe('Ator 2.5D')
  expect(definirEstilo(novo, '')).toBe(texto)
  expect(definirEstilo('Título\n\nCena 1: Oi', 'padrao')).toBe('Título\nEstilo: padrao\n\nCena 1: Oi')
})

it.each(['Estilo', 'Animação', 'ANIMACAO'])('atualiza %s sem duplicar a linha', campo => {
  const anterior = 'Título\r\n' + campo + ': padrao\r\nCena 1: Lia fala.'
  expect(estiloNoTexto(anterior)).toBe('padrao')
  expect(definirEstilo(anterior, 'ator_25d')).toBe('Título\r\nEstilo: ator_25d\r\nCena 1: Lia fala.')
})

const estilos: Estilo[] = [
  { motor: '25d_camadas', titulo: 'Ator 2.5D', slug: 'ator_25d' },
  { motor: '3d_cartoon', titulo: 'Padrão', slug: 'padrao' },
  { motor: '3d_explicativo', titulo: 'Explicativo', slug: 'explicativo' },
  { motor: 'lowpoly_quiz', titulo: 'Quiz', slug: 'quiz' },
  { motor: '2d_papel', titulo: 'Papel', slug: 'papel' },
]

it('filtra pelos atores reconhecidos e não permite misturar motores', () => {
  const lia = { nome: 'Lia', papel: '', encontrado: true, tipo: '2.5D' } as const
  const protagonista = { nome: 'Protagonista', papel: '', encontrado: true, tipo: '3D' } as const
  expect(filtrarEstilos(estilos, undefined)).toEqual(estilos)
  expect(filtrarEstilos(estilos, [lia, { ...protagonista, encontrado: false }])).toEqual([estilos[0]])
  expect(filtrarEstilos(estilos, [protagonista])).toEqual(estilos.slice(1, 4))
  expect(filtrarEstilos(estilos, [lia, protagonista])).toEqual([])
  expect(resultado({ pronto: true, bloqueios: [], estilo: estilos[0] })).toContain('Estilo: Ator 2.5D')
})

it('usa oito caracteres no WhatsApp e mantém o id completo do link', () => {
  for (const id of ['abcdef01-1234-1234-1234-123456789abc', '1234567890']) {
    expect(codigoCurto(id)).toBe(id.substring(0, 8))
    expect(lerRota('#/projeto/' + id)).toEqual({ pagina: 'projeto', id })
  }
  expect(codigoCurto('42')).toBe('42')
})

it('separa a validação do reenvio ao projeto original', async () => {
  const id = 'abcdef01-1234-1234-1234-123456789abc'
  const caminho = '/api/v1/dashboard/projetos/' + id + '/roteiro'
  const fetch = vi.fn(async (_url: string, _opcoes: RequestInit) => new Response('{}'))
  vi.stubGlobal('fetch', fetch)
  try {
    await api.roteiroProjeto(id)
    await api.lerRoteiro(texto, false)
    await api.reenviarRoteiro(id, texto)
    expect(fetch.mock.calls.map(([url, opcoes]) => [url, opcoes.method, opcoes.body])).toEqual([
      [caminho, 'GET', undefined],
      ['/api/v1/dashboard/roteiro', 'POST', JSON.stringify({ texto, criar: false })],
      [caminho, 'POST', JSON.stringify({ texto })],
    ])
  } finally { vi.unstubAllGlobals() }
})
