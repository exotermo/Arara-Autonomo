import { describe, expect, it } from 'vitest'
import type { ResumoProjeto } from './api'
import { etapas, posicao, progressoGeral, proximaAcao } from './etapas'

const base: ResumoProjeto = {
  id: 'p', topic: 't', status: 'DRAFT', version: 1, origin: 'AFILIADO', createdAt: '', updatedAt: '',
  packageId: null, packageState: null, sceneStatus: null, sceneAttempts: null, titulo: null, apelido: null,
  progressStage: null, progressPct: null, progressText: null, progressAt: null, pendingApproval: null,
  pendingExpiresAt: null, hasPreview: false,
}
const com = (x: Partial<ResumoProjeto>) => ({ ...base, ...x })

describe('etapas', () => {
  it('rascunho fica na etapa Pedido esperando ação', () => {
    const e = etapas(base)
    expect(e[0]).toMatchObject({ chave: 'pedido', estado: 'espera' })
    expect(e.slice(1).every((x) => x.estado === 'pendente')).toBe(true)
  })
  it('aprovação pendente espera no WhatsApp na etapa certa', () => {
    expect(posicao(com({ status: 'WAITING_SCRIPT_APPROVAL' }))).toMatchObject({ i: 4, estado: 'espera' })
    const e = etapas(com({ status: 'WAITING_LINK_APPROVAL' }))
    expect(e.filter((x) => x.estado === 'feito').map((x) => x.chave)).toEqual(['pedido', 'tema', 'produto'])
  })
  it('cena: tentativa atual e falha após 2 tentativas', () => {
    const r = com({ status: 'SCRIPT_APPROVED', packageState: 'AVAILABLE', sceneStatus: 'NEEDS_SCENE', sceneAttempts: 1 })
    expect(posicao(r)).toMatchObject({ i: 5, estado: 'atual', detalhe: 'Claude escrevendo a cena (tentativa 2)' })
    expect(posicao({ ...r, sceneAttempts: 2 }).estado).toBe('falhou')
  })
  it('render usa o progresso gravado', () => {
    const r = com({ status: 'SCRIPT_APPROVED', packageState: 'IN_PRODUCTION', sceneStatus: 'READY', progressPct: 66 })
    expect(posicao(r)).toMatchObject({ i: 6, detalhe: 'Produzindo · 66%' })
    expect(progressoGeral(r)).toBe(Math.round((6 + 0.66) / 8 * 100))
  })
  it('vídeo aprovado encerra a produção; rejeição marca a etapa do pedido rejeitado', () => {
    expect(etapas(com({ status: 'VIDEO_APPROVED' })).slice(0, 8).every((x) => x.estado === 'feito')).toBe(true)
    expect(progressoGeral(com({ status: 'VIDEO_APPROVED' }))).toBe(100)
    expect(posicao(com({ status: 'REJECTED' }), 'PRODUCT')).toMatchObject({ i: 2, estado: 'falhou' })
  })
})

import { validar } from './paginas/NovoVideo'
describe('assistente', () => {
  const b = { produto: 'Fita', uso: 'prender cabos da TV', ideia: '', tom: 'caotico' as const, formato: '9:16' as const, duracao: 30, preset: 'padrao' }
  it('cada passo exige só o que já foi pedido', () => {
    expect(validar(b, 0)).toBeNull()
    expect(validar(b, 1)).toMatch(/ideia/)
    expect(validar({ ...b, uso: 'curto' }, 0)).toMatch(/como o produto/)
  })
})

describe('proximaAcao', () => {
  it('só pede algo quando depende de você', () => {
    expect(proximaAcao(base)).toMatch(/tema/)
    expect(proximaAcao(com({ status: 'WAITING_SCRIPT_APPROVAL' }))).toMatch(/WhatsApp/)
    expect(proximaAcao(com({ status: 'SCRIPT_APPROVED', packageState: 'IN_PRODUCTION' }))).toBeNull()
    expect(proximaAcao(com({ status: 'VIDEO_APPROVED' }))).toBeNull()
    expect(proximaAcao(com({ status: 'REJECTED' }))).toBe('Ver o que falhou')
  })
})

describe('etapas depois da aprovação do vídeo', () => {
  const projeto = com({ id: 'abcd1234-0000', status: 'VIDEO_APPROVED' })
  const exportado = { videoExportadoId: 'arquivo', destinos: [] }
  const metrica = { dia: '2026-12-23', views: 123, likes: 10, comentarios: 3, compartilhamentos: 1 }

  it('ignora a postagem antes de aprovar o vídeo e mantém a ordem das etapas', () => {
    const novas = etapas(com({ status: 'WAITING_VIDEO_APPROVAL' }), undefined, exportado).slice(8)
    expect(novas.map(e => e.chave)).toEqual(['exportar', 'postagem', 'publicado', 'desempenho'])
    expect(novas.every(e => e.estado === 'pendente')).toBe(true)
  })

  it('orienta a montagem e depois a escolha das redes', () => {
    const semArquivo = { ...exportado, videoExportadoId: null }
    expect(etapas(projeto, undefined, semArquivo)[9]).toMatchObject({ rotulo: 'Aprovar postagem', estado: 'pendente' })
    expect(posicao(projeto, undefined, semArquivo)).toEqual({ i: 8, estado: 'atual', detalhe: 'Monte o vídeo no editor' })
    const semPedido = { ...exportado, destinos: [{ nome: 'TikTok', estado: null }] }
    expect(etapas(projeto, undefined, semPedido)[8].estado).toBe('feito')
    expect(posicao(projeto, undefined, semPedido)).toEqual({ i: 9, estado: 'atual', detalhe: 'Escolha as redes e peça a aprovação' })
  })

  it('tudo recusado não conclui a aprovação nem inicia a publicação', () => {
    const dados = { ...exportado, destinos: [
      { nome: 'TikTok', estado: 'REJECTED' }, { nome: 'Kwai', estado: 'REJECTED' }, { nome: 'Reels', estado: null },
    ] }
    const e = etapas(projeto, undefined, dados)
    expect(e[9].estado).toBe('atual')
    expect(posicao(projeto, undefined, dados)).toEqual({
      i: 9, estado: 'atual', detalhe: 'Recusada/evitada em TikTok, Kwai. Peça de novo: PUBLICAR abcd1234 <rede>',
    })
    expect(e[10].estado).toBe('pendente')
    expect(e[10].detalhe).toBeUndefined()
  })

  it('indica o comando da rede recusada e aguarda a correção sem sugerir reenvio', () => {
    const rede = { nome: 'TikTok', codigo: 'TIKTOK', estado: 'REJECTED' }
    const dados = { ...exportado, destinos: [rede] }
    expect(posicao(projeto, undefined, dados).detalhe).toBe('Recusada/evitada em TikTok. Peça de novo: PUBLICAR abcd1234 TIKTOK')
    const corrigindo = { ...exportado, destinos: [{ ...rede, correcaoPendente: true }] }
    expect(posicao(projeto, undefined, corrigindo)).toEqual({ i: 9, estado: 'atual', detalhe: 'Refazendo… TikTok' })
  })

  it.each(['PUBLISHED', 'REHEARSED', 'ASSISTED'])('reconhece %s mesmo com outra rede recusada', estado => {
    const dados = { ...exportado, destinos: [{ nome: 'Kwai', estado }, { nome: 'TikTok', estado: 'REJECTED' }] }
    expect(etapas(projeto, undefined, dados)[9].estado).toBe('feito')
  })

  it.each(['FAILED', 'UNKNOWN', 'NEEDS_HUMAN'])('marca a falha depois da aprovação em %s', estado => {
    const e = etapas(projeto, undefined, { ...exportado, destinos: [{ nome: 'TikTok', estado }] })
    expect(e[9].estado).toBe('feito')
    expect(e[10]).toMatchObject({ estado: 'falhou', detalhe: 'Falha em TikTok' })
  })

  it('lista somente aprovações pendentes e reconhece uma publicação simultânea', () => {
    const dados = { ...exportado, destinos: [
      { nome: 'TikTok', estado: 'WAITING_APPROVAL' }, { nome: 'Kwai', estado: 'WAITING_APPROVAL' },
      { nome: 'Reels', estado: 'PUBLISHED' }, { nome: 'Stories', estado: null },
    ] }
    const e = etapas(projeto, undefined, dados)
    expect(e[9]).toMatchObject({ estado: 'espera', detalhe: 'Aguardando seu APROVAR no WhatsApp: TikTok, Kwai' })
    expect(e[10]).toMatchObject({ estado: 'feito', detalhe: 'Publicado em 1 rede' })
    expect(e[11]).toMatchObject({ estado: 'atual', detalhe: 'Esperando as primeiras métricas (coleta diária, depois das 6h)' })
    expect(posicao(projeto, undefined, dados).i).toBe(9)
  })

  it('não mostra Desempenho em andamento enquanto nada foi publicado', () => {
    const e = etapas(projeto, undefined, { ...exportado, destinos: [{ nome: 'TikTok', estado: null }] })
    expect(e[11]).toMatchObject({ estado: 'pendente' })
  })

  it.each(['APPROVED', 'PUBLISHING'])('acompanha a publicação em %s', estado => {
    const e = etapas(projeto, undefined, { ...exportado, destinos: [{ nome: 'TikTok', estado }] })
    expect(e[9].estado).toBe('feito')
    expect(e[10].estado).toBe('atual')
  })

  it('destaca a falha sem perder a contagem de redes publicadas', () => {
    const dados = { ...exportado, destinos: [{ nome: 'TikTok', estado: 'FAILED' }, { nome: 'Kwai', estado: 'PUBLISHED' }] }
    expect(posicao(projeto, undefined, dados)).toMatchObject({ estado: 'falhou', detalhe: 'Publicado em 1 rede · Falha em TikTok' })
  })

  it('soma métricas disponíveis sem contar redes sem coleta', () => {
    const dados = { ...exportado, destinos: [
      { nome: 'TikTok', estado: 'PUBLISHED', desempenho: metrica },
      { nome: 'Reels', estado: 'PUBLISHED', desempenho: { ...metrica, views: 7 } },
      { nome: 'Kwai', estado: null, desempenho: null },
    ] }
    const e = etapas(projeto, undefined, dados)
    expect(e[10].detalhe).toBe('Publicado em 2 redes')
    expect(e[11]).toMatchObject({ estado: 'feito', detalhe: '130 views · 20 curtidas · 6 comentários' })
    expect(progressoGeral(projeto, dados)).toBe(100)
  })

  it('distingue métricas zeradas de coleta pendente', () => {
    const desempenho = { ...metrica, views: 0, likes: 0, comentarios: 0, compartilhamentos: 0 }
    const dados = { ...exportado, destinos: [{ nome: 'TikTok', estado: 'PUBLISHED', desempenho }] }
    expect(posicao(projeto, undefined, dados)).toMatchObject({ i: 11, estado: 'feito' })
  })
})
