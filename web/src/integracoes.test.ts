import { afterEach, expect, it, vi } from 'vitest'
import { api, type ItemOAuth } from './api'
import { estadoIntegracao, permiteDrive, retornoOAuth } from './integracoes'

const google: ItemOAuth = {
  slug: 'google', nome: 'Google', provider: 'GOOGLE', tipo: 'oauth', configurado: true, conectado: true,
}
const meta: ItemOAuth = { ...google, slug: 'meta', nome: 'Instagram e Facebook', provider: 'META' }

afterEach(() => vi.unstubAllGlobals())

it('distingue os estados de conexão e o fluxo assistido', () => {
  expect(estadoIntegracao(google)).toBe('Conectado')
  expect(estadoIntegracao({ ...google, conectado: false })).toBe('Não conectado')
  expect(estadoIntegracao({ ...google, conectado: false, status: 'REVOGADA' })).toBe('Acesso revogado')
  expect(estadoIntegracao({ ...google, configurado: false })).toBe('Aguardando configuração')
  expect(estadoIntegracao({ ...google, faltando: ['ler o desempenho'] })).toBe('Falta permissão')
  expect(estadoIntegracao({ ...google, tipo: 'assistido', conectado: false })).toBe('Assistido')
})

it('habilita o Drive independentemente da ordem e da permissão do Analytics', () => {
  expect(permiteDrive([meta])).toBe(false)
  expect(permiteDrive([meta, { ...google, faltando: ['ler o desempenho (YouTube Analytics)'] }])).toBe(true)
  expect(permiteDrive([{ ...google, faltando: ['entregar no Drive'] }])).toBe(false)
  expect(permiteDrive([{ ...google, conectado: false }])).toBe(false)
})

it('resolve o nome do provedor no retorno e não indica sucesso sem conexão', () => {
  const retorno = (query: string) => retornoOAuth(new URLSearchParams(query), [google, meta])
  expect(retorno('conectado=meta')?.texto).toContain(meta.nome)
  expect(retorno('erro=negado&provedor=google')).toMatchObject({ erro: true, texto: expect.stringContaining('Google') })
  expect(retorno('conectado=desconhecido')).toBeUndefined()
  expect(retornoOAuth(new URLSearchParams('conectado=google'), [{ ...google, conectado: false }])).toBeUndefined()
})

it('usa a sessão e envia apenas os campos solicitados em cada operação', async () => {
  const fetch = vi.fn(async (_url: string, _init: RequestInit) => new Response('{}'))
  vi.stubGlobal('fetch', fetch)
  await api.integracoes()
  await api.integracaoIniciar('tiktok')
  await api.integracaoDesconectar('meta')
  await api.integracaoCredenciais('amazon', { tag: 'teste-20' })
  await api.integracaoPaginaMeta('pg2')
  await api.afiliadoConverter('https://example.org')
  await api.salvarAvisos({ hora: 23 })
  await api.salvarAvisos({ alertaRadar: false })
  const base = '/api/v1/me/integracoes'
  expect(fetch.mock.calls.map(([url, init]) => {
    expect(init.credentials).toBe('same-origin')
    expect(init.headers).toMatchObject({ 'X-Arara': '1' })
    expect(url.startsWith(base)).toBe(true)
    return [url.slice(base.length), init.method, init.body && JSON.parse(String(init.body))]
  })).toEqual([
    ['', 'GET', undefined],
    ['/tiktok/iniciar', 'POST', {}],
    ['/meta', 'DELETE', undefined],
    ['/amazon/credenciais', 'PUT', { campos: { tag: 'teste-20' } }],
    ['/meta/pagina', 'PUT', { paginaId: 'pg2' }],
    ['/afiliados/converter', 'POST', { url: 'https://example.org' }],
    ['/avisos', 'PUT', { hora: 23 }],
    ['/avisos', 'PUT', { alertaRadar: false }],
  ])
})
