// Converte o estado do projeto na linha de etapas do painel (função pura, testada em etapas.test.ts).
import type { DestinoPostagem, PostagemProjeto, ResumoProjeto, TipoAprovacao } from './api'
import { codigoCurto } from './roteiroModelo'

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
  { chave: 'exportar', rotulo: 'Exportar' },
  { chave: 'postagem', rotulo: 'Aprovar postagem' },
  { chave: 'publicado', rotulo: 'Publicado' },
  { chave: 'desempenho', rotulo: 'Desempenho' },
] as const

const DO_TIPO: Record<TipoAprovacao, number> = { TOPIC: 1, PRODUCT: 2, LINK: 3, SCRIPT: 4, VIDEO: 7, PUBLICATION: 7 }

type Pos = { i: number; estado: EstadoEtapa; detalhe: string }

const FIM_VIDEO = ETAPAS.findIndex(e => e.chave === 'exportar')
type Postagem = Pick<PostagemProjeto, 'videoExportadoId'> & {
  destinos: (Pick<DestinoPostagem, 'nome' | 'estado' | 'desempenho'> & Partial<Pick<DestinoPostagem, 'codigo' | 'correcaoPendente'>>)[]
}

export function resumoMetricas({ views, likes, comentarios }: { views: number; likes: number; comentarios: number }) {
  return `${views.toLocaleString('pt-BR')} views · ${likes.toLocaleString('pt-BR')} curtidas · ${comentarios.toLocaleString('pt-BR')} comentários`
}

// Cada rede avança separadamente. Pode haver métricas enquanto outra rede aguarda aprovação.
function etapasPostagem({ videoExportadoId, destinos }: Postagem, projetoId: string): Etapa[] {
  const pedidos = destinos.filter(d => d.estado != null)
  const aguardando = pedidos.filter(d => d.estado === 'WAITING_APPROVAL')
  const publicadas = pedidos.filter(d => d.estado === 'PUBLISHED').length
  const soRecusados = pedidos.length > 0 && pedidos.every(d => d.estado === 'REJECTED')
  const falhas = pedidos.filter(d => d.estado === 'FAILED' || d.estado === 'UNKNOWN' || d.estado === 'NEEDS_HUMAN')
  const metricas = destinos.flatMap(d => d.desempenho ? [d.desempenho] : [])
  const nomes = (redes: Postagem['destinos']) => redes.map(d => d.nome).join(', ')
  const fases: Etapa[] = ETAPAS.slice(FIM_VIDEO).map(e => ({ ...e, estado: 'pendente' }))
  const [exportar, aprovacao, publicado, desempenho] = fases
  if (videoExportadoId) exportar.estado = 'feito'
  else {
    exportar.estado = 'atual'
    exportar.detalhe = 'Monte o vídeo no editor'
  }

  if (aguardando.length) {
    aprovacao.estado = 'espera'
    aprovacao.detalhe = 'Aguardando seu APROVAR no WhatsApp: ' + nomes(aguardando)
  } else if (soRecusados) {
    aprovacao.estado = 'atual'
    const recusadas = pedidos.filter(d => !d.correcaoPendente)
    const refazendo = pedidos.filter(d => d.correcaoPendente)
    const rede = recusadas.length === 1 ? recusadas[0].codigo ?? recusadas[0].nome : '<rede>'
    aprovacao.detalhe = [
      recusadas.length ? `Recusada/evitada em ${nomes(recusadas)}. Peça de novo: PUBLICAR ${codigoCurto(projetoId)} ${rede}` : null,
      refazendo.length ? `Refazendo… ${nomes(refazendo)}` : null,
    ].filter(Boolean).join(' · ')
  } else if (pedidos.length) aprovacao.estado = 'feito'
  else if (videoExportadoId) {
    aprovacao.estado = 'atual'
    aprovacao.detalhe = 'Escolha as redes e peça a aprovação'
  }

  if (publicadas) {
    publicado.estado = 'feito'
    publicado.detalhe = publicadas === 1 ? 'Publicado em 1 rede' : `Publicado em ${publicadas} redes`
  } else if (pedidos.some(d => d.estado === 'APPROVED' || d.estado === 'PUBLISHING')) {
    publicado.estado = 'atual'
    publicado.detalhe = 'Publicação em andamento'
  } else if (aprovacao.estado === 'feito') {
    publicado.detalhe = 'Confira os pedidos por rede'
  }
  if (falhas.length) {
    publicado.estado = 'falhou'
    publicado.detalhe = [publicadas ? publicado.detalhe : null, 'Falha em ' + nomes(falhas)].filter(Boolean).join(' · ')
  }

  if (metricas.length) {
    const total = metricas.reduce((s, m) => ({
      views: s.views + m.views, likes: s.likes + m.likes, comentarios: s.comentarios + m.comentarios,
    }), { views: 0, likes: 0, comentarios: 0 })
    desempenho.estado = 'feito'
    desempenho.detalhe = resumoMetricas(total)
  } else if (publicadas) {   // sem publicação não há o que medir: a etapa fica pendente
    desempenho.estado = 'atual'
    desempenho.detalhe = 'Esperando as primeiras métricas (coleta diária, depois das 6h)'
  }
  return fases
}

/** Onde o projeto está: índice da etapa atual, estado dela e o que está acontecendo. */
export function posicao(p: ResumoProjeto, rejeitadoEm?: TipoAprovacao, postagem?: Postagem | null): Pos {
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
    case 'VIDEO_APPROVED': {
      if (!postagem) return { i: 7, estado: 'feito', detalhe: 'Vídeo aprovado' }
      const fases = etapasPostagem(postagem, p.id)
      const aberta = fases.findIndex(e => e.estado !== 'feito')
      const indice = aberta < 0 ? fases.length - 1 : aberta
      const { estado, detalhe } = fases[indice]
      return { i: FIM_VIDEO + indice, estado, detalhe: detalhe ?? 'Vídeo aprovado' }
    }
    case 'VIDEO_REJECTED': return { i: 7, estado: 'falhou', detalhe: 'Vídeo rejeitado: peça um roteiro novo' }
    case 'REJECTED': {
      const i = rejeitadoEm ? DO_TIPO[rejeitadoEm] : (p.pendingApproval ? DO_TIPO[p.pendingApproval] : 1)
      return { i, estado: 'falhou', detalhe: 'Rejeitado no WhatsApp' }
    }
  }
}

export function etapas(p: ResumoProjeto, rejeitadoEm?: TipoAprovacao, postagem?: Postagem | null): Etapa[] {
  if (p.status === 'VIDEO_APPROVED' && postagem) {
    return [...ETAPAS.slice(0, FIM_VIDEO).map(e => ({ ...e, estado: 'feito' as const })), ...etapasPostagem(postagem, p.id)]
  }
  const pos = posicao(p, rejeitadoEm)
  return ETAPAS.map((e, i) => ({
    ...e,
    estado: i < pos.i ? 'feito' : i === pos.i ? pos.estado : 'pendente',
    ...(i === pos.i ? { detalhe: pos.detalhe } : {}),
  }))
}

/** Progresso total (0–100) para a barra do cartão: etapas concluídas + progresso da produção. */
export function progressoGeral(p: ResumoProjeto, postagem?: Postagem | null): number {
  // Os cartões sem consulta de postagem continuam mostrando o progresso da produção.
  if (p.status === 'VIDEO_APPROVED') {
    if (!postagem) return 100
    const feitas = etapasPostagem(postagem, p.id).filter(e => e.estado === 'feito').length
    return Math.round((FIM_VIDEO + feitas) / ETAPAS.length * 100)
  }
  const pos = posicao(p)
  const base = (pos.i / FIM_VIDEO) * 100
  const dentro = pos.i === 6 && p.progressPct != null ? p.progressPct / 100 : pos.i === 5 && p.progressPct != null ? p.progressPct / 100 : 0
  return Math.round(base + dentro * (100 / FIM_VIDEO))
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
