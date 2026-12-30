import { describe, expect, it, vi } from 'vitest'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { podeMarcar, avisarAuditoria, progressoKit, tempoKit, permiteTrocarLink, trocaConfirmada, confirmarAoVivo, destinosConfiguraveis, intervaloPostagem, atalhoDestino, destinosMarcados, podePedirPostagem, rotuloPostagem, arquivoFinal, linkValido, montarLegenda, pendencia } from './postagem'
import CartaoPostagemProjeto from './componentes/PostagemProjeto'
import { CartaoPostagem } from './paginas/Link'
import { frenteDa, lerRota } from './rota'
import { api, type Arquivo, type PostagemProjeto, type ResumoProjeto } from './api'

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

it.each([
  ['WAITING_APPROVAL', 'Aguardando seu APROVAR no WhatsApp'],
  ['APPROVED', 'Aprovada'], ['PUBLISHING', 'Enviando…'], ['PUBLISHED', 'Publicada'],
  ['REHEARSED', 'Ensaio concluído'], ['REJECTED', 'Recusada'],
  ['FAILED', 'Precisa de atenção'], ['UNKNOWN', 'Precisa de atenção'], ['NEEDS_HUMAN', 'Precisa de atenção'],
])('traduz o estado %s', (estado, texto) => {
  expect(rotuloPostagem(estado)).toBe(texto)
})

const postagem: PostagemProjeto = {
  capaEstado: 'preparando', capas: null,
  videoAprovado: true, kitPronto: true, kitDesde: null, kitEstimativaS: 100, videoExportadoId: 'arquivo',
  link: { trocado: false, linkOriginal: 'https://loja.example', url: 'https://loja.example', produtoUrl: null, valido: true, motivo: null },
  destinos: [{ correcaoPendente: false, codigo: 'TIKTOK', nome: 'TikTok', modo: 'LIVE', pronta: true, assistida: false, motivo: null, estado: null, erro: null, publicacaoId: null }],
}

it('exige arquivo, aprovação, kit, link e seleção válida sem outra ação em andamento', () => {
  const redes = ['TIKTOK']
  expect(podePedirPostagem(postagem, redes, false)).toBe(true)
  expect(podePedirPostagem(postagem, redes, true)).toBe(false)
  expect(podePedirPostagem(postagem, [], false)).toBe(false)
  for (const mudanca of [
    { videoAprovado: false }, { kitPronto: false }, { videoExportadoId: null },
    { link: { ...postagem.link, valido: false } },
  ]) expect(podePedirPostagem({ ...postagem, ...mudanca }, redes, false)).toBe(false)
})

it.each(['FAILED', 'REJECTED', 'NEEDS_HUMAN'])('inclui novo pedido para %s só quando a rede está pronta', estado => {
  const rede = { ...postagem.destinos[0], codigo: 'YOUTUBE_SHORTS', estado, publicacaoId: 'anterior' }
  const dados = { ...postagem, destinos: [...postagem.destinos, rede] }
  expect(destinosMarcados(dados, ['TIKTOK', rede.codigo])).toEqual(['TIKTOK', rede.codigo])
  expect(podePedirPostagem(dados, [rede.codigo], false)).toBe(true)
  expect(podeMarcar({ pronta: false, estado })).toBe(false)
})

it.each(['UNKNOWN', 'WAITING_APPROVAL', 'APPROVED', 'PUBLISHING', 'PUBLISHED', 'REHEARSED'])(
  'bloqueia novo pedido em %s', estado => expect(podeMarcar({ pronta: true, estado })).toBe(false),
)

it('avisa sobre auditoria só para Shorts com visibilidade não privada', () => {
  const code = 'YOUTUBE_SHORTS'
  expect(avisarAuditoria({ code, visibility: 'PRIVATE' })).toBe(false)
  expect(avisarAuditoria({ code, visibility: 'UNLISTED' })).toBe(true)
  expect(avisarAuditoria({ code, visibility: 'PUBLIC' })).toBe(true)
  expect(avisarAuditoria({ code: 'TIKTOK', visibility: 'PUBLIC' })).toBe(false)
})

it('revalida a seleção após a sondagem e exclui redes indisponíveis ou com envio incerto', () => {
  const rede = postagem.destinos[0]
  const dados = { ...postagem, destinos: [
    rede, { ...rede, codigo: 'A', pronta: false }, { ...rede, codigo: 'B', estado: 'UNKNOWN' },
    { ...rede, codigo: 'C', assistida: true },
  ] }
  expect(destinosMarcados(dados, ['A', 'B', 'C', 'D'])).toEqual(['C'])
  expect(podePedirPostagem(dados, ['A', 'B', 'D'], false)).toBe(false)
})

it('direciona problemas de conexão e reserva o atalho de configuração ao admin', () => {
  expect(atalhoDestino('Falta conectar a conta', false)).toBe('#/integracoes')
  expect(atalhoDestino('Desligada pelo administrador', false)).toBeUndefined()
  expect(atalhoDestino('Desligada pelo administrador', true)).toBe('#/configuracoes?aba=publicacao')
})

it('gera o link sem corpo e pede aprovação apenas dos códigos selecionados', async () => {
  const enviar = vi.fn(async (_url: string, _init: RequestInit) => new Response('{}'))
  vi.stubGlobal('fetch', enviar)
  try {
    await api.gerarLinkPostagem(p.id)
    await api.pedirPostagem(p.id, ['TIKTOK'])
    const rota = `/api/v1/dashboard/projects/${p.id}/postagem`
    expect(enviar.mock.calls.map(([url, init]) => [url, init.method, init.credentials, init.body])).toEqual([
      [rota + '/link', 'POST', 'same-origin', undefined],
      [rota, 'POST', 'same-origin', JSON.stringify({ destinos: ['TIKTOK'] })],
    ])
  } finally { vi.unstubAllGlobals() }
})

it('consulta em 10 s durante o preparo e volta a acompanhar as redes em 5 s', () => {
  expect(intervaloPostagem({ capaEstado: 'preparando' })).toBe(10000)
  expect(intervaloPostagem({ capaEstado: 'aguardando' })).toBe(5000)
  expect(intervaloPostagem({ capaEstado: 'pronta' })).toBe(5000)
})

it('mantém Shorts e exclui o YouTube comum das configurações', () => {
  const rede = { code: 'YOUTUBE_SHORTS', enabled: false, mode: 'DRY_RUN', visibility: 'PRIVATE' } as const
  expect(destinosConfiguraveis([{ ...rede, code: 'YOUTUBE' }, rede])).toEqual([rede])
  const live = { ...rede, mode: 'LIVE' } as const
  expect(confirmarAoVivo(rede, live)).toBe(true)
  expect(confirmarAoVivo(live, { ...live, enabled: true })).toBe(true)
  expect(confirmarAoVivo(live, rede)).toBe(false)
  expect(confirmarAoVivo(rede, { ...rede, enabled: true })).toBe(false)
})

it('busca a capa com sessão e salva apenas os campos editáveis do destino', async () => {
  const fetch = vi.fn(async (_url: string, _init: RequestInit) => new Response('imagem'))
  vi.stubGlobal('fetch', fetch)
  try {
    const signal = new AbortController().signal
    const blob = await api.capaPostagem(p.id, 'vertical', signal)
    expect(await blob.text()).toBe('imagem')
    expect(fetch).toHaveBeenCalledWith(`/api/v1/dashboard/projects/${p.id}/postagem/capa/vertical`,
      { headers: { 'X-Arara': '1' }, credentials: 'same-origin', signal })
    const campos = { enabled: false, mode: 'DRY_RUN', visibility: 'UNLISTED' } as const
    await api.salvarDestino({ ...campos, code: 'IG_REELS' })
    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/publicacao/destinos/IG_REELS',
      expect.objectContaining({ method: 'PUT', body: JSON.stringify(campos) }))
  } finally { vi.unstubAllGlobals() }
})

it('exige consentimento e endereço HTTPS preenchido para trocar o link', () => {
  const url = 'https://loja.example/oferta?tag=minha-20'
  expect(trocaConfirmada(url, false)).toBe(false)
  expect(trocaConfirmada('  ', true)).toBe(false)
  expect(trocaConfirmada('http://loja.example', true)).toBe(false)
  expect(trocaConfirmada('  ' + url + '  ', true)).toBe(true)
})

it('bloqueia a troca se qualquer rede já tem pedido, inclusive se falhou', () => {
  const livre = { estado: null, erro: null, publicacaoId: null }
  expect(permiteTrocarLink([livre])).toBe(true)
  expect(permiteTrocarLink([livre, { ...livre, publicacaoId: 'pedido' }])).toBe(false)
  expect(permiteTrocarLink([{ ...livre, estado: 'FAILED' }, livre])).toBe(false)
})

it('aceita link manual válido depois de refazer o kit, sem depender da credencial', () => {
  const link = { ...postagem.link, trocado: true, url: 'https://loja.example/novo', motivo: 'Cadastre o seu ID' }
  const dados = { ...postagem, link }
  expect(podePedirPostagem({ ...dados, kitPronto: false }, ['TIKTOK'], false)).toBe(false)
  expect(podePedirPostagem(dados, ['TIKTOK'], false)).toBe(true)
})

it('envia consentimento explícito no PUT e restaura o link por DELETE sem corpo', async () => {
  const url = 'https://loja.example/oferta?tag=minha-20'
  const link = { ...postagem.link, url, trocado: true }
  const enviar = vi.fn(async (_url: string, _init: RequestInit) => new Response(JSON.stringify(link)))
  vi.stubGlobal('fetch', enviar)
  try {
    expect(await api.trocarLinkPostagem(p.id, url, true)).toEqual(link)
    await api.restaurarLinkPostagem(p.id)
    const rota = `/api/v1/dashboard/projects/${p.id}/postagem/link`
    expect(enviar.mock.calls.map(([caminho, init]) => [caminho, init.method, init.credentials, init.body])).toEqual([
      [rota, 'PUT', 'same-origin', JSON.stringify({ url, confirmo: true })],
      [rota, 'DELETE', 'same-origin', undefined],
    ])
  } finally { vi.unstubAllGlobals() }
})

describe('estimativa do kit de postagem', () => {
  const desde = '2026-12-23T10:00:00-03:00'
  const inicio = Date.parse('2026-12-23T13:00:00Z')
  const progresso = (segundos: number, estimativa = 100) => progressoKit(desde, estimativa, inicio + segundos * 1000)

  it('calcula segundos inteiros a partir do início informado e respeita o fuso', () => {
    expect(progresso(42.9)).toEqual({ decorrido: 42, percentual: 42, etapa: 'quadros', estimativa: 100, atrasado: false })
    expect(tempoKit(42)).toBe('0:42')
    expect(tempoKit(100)).toBe('1:40')
    expect(tempoKit(125)).toBe('2:05')
  })

  it.each([
    [89, 44, 'quadros'], [90, 45, 'textos'], [139, 69, 'textos'], [140, 70, 'capa'],
  ] as const)('usa os limites proporcionais aos %i segundos', (segundos, percentual, etapa) => {
    expect(progresso(segundos, 200)).toMatchObject({ percentual, etapa })
  })

  it('limita a barra a 95% e continua contando sem antecipar atraso', () => {
    expect(progresso(94)).toMatchObject({ percentual: 94, atrasado: false })
    expect(progresso(100)).toMatchObject({ percentual: 95, atrasado: false })
    expect(progresso(101)).toMatchObject({ percentual: 95, atrasado: true })
    expect(progresso(600)).toMatchObject({ percentual: 95, decorrido: 600, etapa: 'capa', atrasado: true })
  })

  it('não inventa início e evita valores negativos se o relógio estiver atrasado', () => {
    expect(progressoKit(null, 100, inicio)).toBeNull()
    expect(progressoKit('inválido', 100, inicio)).toBeNull()
    expect(progresso(-10)).toMatchObject({ decorrido: 0, percentual: 0 })
    expect(progresso(42, 0)).toMatchObject({ estimativa: 100, percentual: 42 })
  })
})

describe('pedir de novo depois do ensaio', () => {
  it('libera a rede com ensaio concluído só quando ela agora está Ao vivo', () => {
    expect(podeMarcar({ pronta: true, estado: 'REHEARSED', modo: 'LIVE' })).toBe(true)
    expect(podeMarcar({ pronta: true, estado: 'REHEARSED', modo: 'DRY_RUN' })).toBe(false)
    expect(podeMarcar({ pronta: false, estado: 'REHEARSED', modo: 'LIVE' })).toBe(false)
  })
})

it.each([
  ['WAITING_APPROVAL', true, true],
  ['REJECTED', false, true],
  ['APPROVED', false, false],
  [null, false, false],
] as const)('oferece as ações por rede para %s', (estado, evitar, corrigir) => {
  const dados = { ...postagem, destinos: [{ ...postagem.destinos[0], estado }] }
  const html = renderToStaticMarkup(createElement(CartaoPostagemProjeto, {
    id: p.id, dados, erro: null, detalhes: [], repetir: vi.fn(),
  }))
  expect(html.includes('Evitar')).toBe(evitar)
  expect(html.includes('Corrigir thumb')).toBe(corrigir)
  expect(html.includes('Corrigir descrição')).toBe(corrigir)
})

it('mostra a correção em andamento sem oferecer um novo pedido', () => {
  const destino = { ...postagem.destinos[0], estado: 'REJECTED', correcaoPendente: true }
  const dados = { ...postagem, destinos: [destino] }
  const html = renderToStaticMarkup(createElement(CartaoPostagemProjeto, {
    id: p.id, dados, erro: null, detalhes: [], repetir: vi.fn(),
  }))
  expect(html).toContain('Refazendo…')
  expect(html).not.toContain('Recusada')
  expect(html).not.toContain('Corrigir')
  expect(destinosMarcados(dados, ['TIKTOK'])).toEqual([])
})

it('envia as ações apenas à rede escolhida e preserva as mensagens da API', async () => {
  const enviar = vi.fn(async (_url: string, _init: RequestInit) => Response.json({ mensagem: 'Recebido' }))
  vi.stubGlobal('fetch', enviar)
  try {
    expect(await api.evitarPostagem(p.id, 'TIKTOK')).toEqual({ mensagem: 'Recebido' })
    await api.corrigirPostagem(p.id, 'TIKTOK', 'THUMB', 'Mudar a cor')
    enviar.mockResolvedValueOnce(Response.json({ message: 'Já estou refazendo…' }, { status: 409 }))
    await expect(api.corrigirPostagem(p.id, 'TIKTOK', 'DESCRICAO', 'Rever o título'))
      .rejects.toMatchObject({ message: 'Já estou refazendo…', status: 409 })
    const rota = `/api/v1/dashboard/projects/${p.id}/postagem`
    expect(enviar.mock.calls.map(([url, init]) => [url, init.method, JSON.parse(String(init.body))])).toEqual([
      [rota + '/evitar', 'POST', { destino: 'TIKTOK' }],
      [rota + '/corrigir', 'POST', { destino: 'TIKTOK', tipo: 'THUMB', pedido: 'Mudar a cor' }],
      [rota + '/corrigir', 'POST', { destino: 'TIKTOK', tipo: 'DESCRICAO', pedido: 'Rever o título' }],
    ])
  } finally { vi.unstubAllGlobals() }
})
