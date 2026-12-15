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
  it('vídeo aprovado completa tudo; rejeição marca a etapa do pedido rejeitado', () => {
    expect(etapas(com({ status: 'VIDEO_APPROVED' })).every((x) => x.estado === 'feito')).toBe(true)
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
