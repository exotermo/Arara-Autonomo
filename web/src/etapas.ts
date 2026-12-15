// Converte o estado do projeto na linha de etapas do painel (função pura, testada em etapas.test.ts).
import type { ResumoProjeto, TipoAprovacao } from './api'

export type EstadoEtapa = 'feito' | 'atual' | 'espera' | 'falhou' | 'pendente'

export interface Etapa {
  chave: string
  rotulo: string
  estado: EstadoEtapa
  detalhe?: string
}

export const ETAPAS = [
  { chave: 'pedido', rotulo: 'Pedido' },
  { chave: 'tema', rotulo: 'Tema' },
  { chave: 'produto', rotulo: 'Produto' },
  { chave: 'link', rotulo: 'Link' },
  { chave: 'roteiro', rotulo: 'Roteiro' },
  { chave: 'cena', rotulo: 'Cena 3D' },
  { chave: 'render', rotulo: 'Render' },
  { chave: 'video', rotulo: 'Vídeo' },
] as const

const DO_TIPO: Record<TipoAprovacao, number> = { TOPIC: 1, PRODUCT: 2, LINK: 3, SCRIPT: 4, VIDEO: 7, PUBLICATION: 7 }

type Pos = { i: number; estado: EstadoEtapa; detalhe: string }

/** Onde o projeto está: índice da etapa atual, estado dela e o que está acontecendo. */
export function posicao(p: ResumoProjeto, rejeitadoEm?: TipoAprovacao): Pos {
  const zap = 'Aguardando aprovação no WhatsApp'
  switch (p.status) {
    case 'DRAFT': return { i: 0, estado: 'espera', detalhe: 'Rascunho: peça a aprovação do tema' }
    case 'WAITING_TOPIC_APPROVAL': return { i: 1, estado: 'espera', detalhe: zap }
    case 'TOPIC_APPROVED': return { i: 2, estado: 'atual', detalhe: 'Pesquisando o produto' }
    case 'WAITING_PRODUCT_APPROVAL': return { i: 2, estado: 'espera', detalhe: zap }
    case 'PRODUCT_APPROVED': return { i: 3, estado: 'atual', detalhe: 'Gerando o link de afiliado' }
    case 'WAITING_LINK_APPROVAL': return { i: 3, estado: 'espera', detalhe: zap }
    case 'LINK_APPROVED': return { i: 4, estado: 'atual', detalhe: 'Escrevendo o roteiro' }
    case 'WAITING_SCRIPT_APPROVAL': return { i: 4, estado: 'espera', detalhe: zap }
    case 'SCRIPT_APPROVED': {
      if (p.packageState === 'PRODUCTION_FAILED') return { i: 6, estado: 'falhou', detalhe: 'Produção falhou' }
      if (p.sceneStatus === 'NEEDS_SCENE') {
        const t = p.sceneAttempts ?? 0
        return t >= 2
          ? { i: 5, estado: 'falhou', detalhe: 'Cena falhou 2 vezes: precisa de reabertura' }
          : { i: 5, estado: 'atual', detalhe: `Claude escrevendo a cena (tentativa ${t + 1})` }
      }
      const pct = p.progressPct
      return { i: 6, estado: 'atual', detalhe: p.packageState === 'IN_PRODUCTION'
        ? (pct != null ? `Produzindo · ${pct}%` : 'Produzindo') : 'Na fila de produção' }
    }
    case 'WAITING_VIDEO_APPROVAL': return { i: 7, estado: 'espera', detalhe: zap }
    case 'VIDEO_APPROVED': return { i: 8, estado: 'feito', detalhe: 'Vídeo aprovado' }
    case 'VIDEO_REJECTED': return { i: 7, estado: 'falhou', detalhe: 'Vídeo rejeitado: peça um roteiro novo' }
    case 'REJECTED': {
      const i = rejeitadoEm ? DO_TIPO[rejeitadoEm] : (p.pendingApproval ? DO_TIPO[p.pendingApproval] : 1)
      return { i, estado: 'falhou', detalhe: 'Rejeitado no WhatsApp' }
    }
  }
}

export function etapas(p: ResumoProjeto, rejeitadoEm?: TipoAprovacao): Etapa[] {
  const pos = posicao(p, rejeitadoEm)
  return ETAPAS.map((e, i) => ({
    ...e,
    estado: i < pos.i ? 'feito' : i === pos.i ? pos.estado : 'pendente',
    ...(i === pos.i ? { detalhe: pos.detalhe } : {}),
  }))
}

/** Progresso total (0–100) para a barra do cartão: etapas concluídas + progresso da produção. */
export function progressoGeral(p: ResumoProjeto): number {
  const pos = posicao(p)
  if (pos.i >= ETAPAS.length) return 100
  const base = (pos.i / ETAPAS.length) * 100
  const dentro = pos.i === 6 && p.progressPct != null ? p.progressPct / 100 : pos.i === 5 && p.progressPct != null ? p.progressPct / 100 : 0
  return Math.round(base + dentro * (100 / ETAPAS.length))
}

export function precisaAcao(p: ResumoProjeto): boolean {
  const e = posicao(p).estado
  return e === 'falhou' || p.status === 'DRAFT'
}

/** O que VOCÊ precisa fazer agora neste projeto (null = nada, o robô está trabalhando). */
export function proximaAcao(p: ResumoProjeto): string | null {
  const pos = posicao(p)
  if (p.status === 'DRAFT') return 'Enviar o tema para aprovação'
  if (p.status === 'VIDEO_APPROVED') return null
  if (pos.estado === 'espera') return 'Responder no WhatsApp'
  if (pos.estado === 'falhou') return p.status === 'VIDEO_REJECTED' ? 'Pedir roteiro novo' : 'Ver o que falhou'
  return null
}
