import { expect, it } from 'vitest'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { arquivoFinal, linkValido, montarLegenda, pendencia } from './postagem'
import { CartaoPostagem } from './paginas/Link'
import { frenteDa, lerRota } from './rota'
import type { Arquivo, ResumoProjeto } from './api'

const p = { id: '00000000-0000-0000-0000-000000000001', status: 'VIDEO_APPROVED', origin: 'AFILIADO', packageId: 'v2', topic: 'Mesa' } as ResumoProjeto

it('mantém o vídeo na área de postagem e não abre o estúdio', () => {
  const html = renderToStaticMarkup(createElement(CartaoPostagem, { p }))
  const url = `#/link?video=${p.id}`
  expect(html).toContain(url)
  expect(html).toContain('Preparar postagem')
  expect(html).not.toContain('#/projeto')
  expect(frenteDa(lerRota(url))).toBe('link')
})

it('separa aprovações de produto e link dos vídeos aprovados', () => {
  expect(pendencia(p)).toBeUndefined()
  expect(pendencia({ origin: 'CLIENTE', status: 'PRODUCT_APPROVED' })).toBeUndefined()
  expect(pendencia({ origin: 'AFILIADO', status: 'WAITING_LINK_APPROVAL' })).toContain('WhatsApp')
})

it('oferece somente o arquivo final da versão aprovada do projeto', () => {
  const final = { projectId: p.id, packageId: p.packageId, tipo: 'VIDEO_FINAL' } as Arquivo
  const outros = [{ ...final, packageId: 'v1' }, { ...final, tipo: 'VIDEO_EDITADO' }, { ...final, projectId: 'outro' }]
  expect(arquivoFinal(p, outros)).toBeUndefined()
  expect(arquivoFinal(p, [...outros, final])).toBe(final)
  expect(arquivoFinal({ ...p, status: 'VIDEO_REJECTED' }, [final])).toBeUndefined()
})

it('preserva parâmetros do link e inclui divulgação apenas para afiliados', () => {
  const url = 'https://loja.example/produto?ref=ela&campanha=abc'
  expect(linkValido(url)).toBe(true)
  expect(linkValido('https://loja.example/\nabc')).toBe(false)
  expect(linkValido('javascript:alert(1)')).toBe(false)
  expect(montarLegenda('Mesa', url)).toContain(url)
  expect(montarLegenda('Mesa', url)).toContain('comissão')
  expect(montarLegenda('Mesa', '')).toBe('Mesa')
})
