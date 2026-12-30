import type { Arquivo, DestinoPostagem, DestinoPublicacao, PostagemProjeto, ResumoProjeto } from './api'

export function pendencia(p: Pick<ResumoProjeto, 'origin' | 'status'>) {
  if (p.origin !== 'AFILIADO') return
  switch (p.status) {
    case 'WAITING_PRODUCT_APPROVAL': return 'Aprovar produto no WhatsApp'
    case 'PRODUCT_APPROVED': return 'Aguardando link de afiliado'
    case 'WAITING_LINK_APPROVAL': return 'Aprovar link no WhatsApp'
  }
}

export function arquivoFinal(p: Pick<ResumoProjeto, 'id' | 'packageId' | 'status'>, arquivos: Arquivo[]) {
  if (p.status !== 'VIDEO_APPROVED' || !p.packageId) return
  return arquivos.find(a => a.tipo === 'VIDEO_FINAL' && a.projectId === p.id && a.packageId === p.packageId)
}

export function montarLegenda(texto: string, link: string) {
  const url = link.trim()
  if (!url) return texto.trim()
  return [texto.trim(), `Link de afiliado: ${url}`, 'Posso receber comissão pelas compras feitas por este link.'].filter(Boolean).join('\n\n')
}

export function linkValido(link: string) {
  try {
    const url = new URL(link)
    return url.protocol === 'https:' && !url.username && !url.password && !/\s/.test(link)
  } catch {
    return false
  }
}

export function permiteTrocarLink(destinos: Pick<DestinoPostagem, 'estado' | 'publicacaoId'>[]) {
  return !destinos.some(d => d.estado != null || d.publicacaoId != null)
}

export function trocaConfirmada(url: string, confirmo: boolean) {
  return confirmo && linkValido(url.trim())
}

const rotulos = new Map([
  ['WAITING_APPROVAL', 'Aguardando seu APROVAR no WhatsApp'],
  ['APPROVED', 'Aprovada'],
  ['PUBLISHING', 'Enviando…'],
  ['PUBLISHED', 'Publicada'],
  ['REHEARSED', 'Ensaio concluído'],
  ['REJECTED', 'Recusada'],
])

export function rotuloPostagem(estado: string | null, correcaoPendente = false) {
  if (correcaoPendente) return 'Refazendo…'
  if (!estado) return 'Sem pedido'
  return rotulos.get(estado) ?? 'Precisa de atenção'
}

export function podeMarcar(d: Pick<DestinoPostagem, 'pronta' | 'estado'> & { modo?: string; correcaoPendente?: boolean }) {
  if (d.correcaoPendente) return false
  // Ensaio concluído e a rede agora está Ao vivo: um pedido novo (outra aprovação) posta de verdade.
  return d.pronta && (d.estado == null || d.estado === 'FAILED' || d.estado === 'REJECTED' || d.estado === 'NEEDS_HUMAN' ||
    (d.estado === 'REHEARSED' && d.modo === 'LIVE'))
}

export function destinosMarcados(dados: PostagemProjeto, marcadas: string[]) {
  return dados.destinos.filter(d => podeMarcar(d) && marcadas.includes(d.codigo)).map(d => d.codigo)
}

export function podePedirPostagem(dados: PostagemProjeto, marcadas: string[], ocupado: boolean) {
  return !ocupado && dados.videoAprovado && !!dados.videoExportadoId && dados.kitPronto &&
    dados.link.valido && destinosMarcados(dados, marcadas).length > 0
}

export function atalhoDestino(motivo: string | null, admin: boolean) {
  if (/^Falta conectar/i.test(motivo ?? '')) return '#/integracoes'
  if (admin && /^Desligada pelo administrador/i.test(motivo ?? '')) return '#/configuracoes?aba=publicacao'
}

export const prazoCapa = 10 * 60 * 1000

export function intervaloPostagem(dados: Pick<PostagemProjeto, 'capaEstado'> | null) {
  return dados?.capaEstado === 'preparando' ? 10000 : 5000
}

export const nomesDestinos: Record<string, string> = {
  FACEBOOK_REELS: 'Facebook (Reels da Página)',
  IG_REELS: 'Instagram Reels',
  IG_STORY: 'Instagram Stories',
  KWAI: 'Kwai',
  TIKTOK: 'TikTok',
  YOUTUBE_SHORTS: 'YouTube Shorts',
}

export function destinosConfiguraveis(items: DestinoPublicacao[]) {
  return items.filter(item => item.code !== 'YOUTUBE')
}

export function avisarAuditoria({ code, visibility }: Pick<DestinoPublicacao, 'code' | 'visibility'>) {
  return code === 'YOUTUBE_SHORTS' && visibility !== 'PRIVATE'
}

export function confirmarAoVivo(atual: DestinoPublicacao, novo: DestinoPublicacao) {
  return novo.mode === 'LIVE' && (atual.mode !== 'LIVE' || (!atual.enabled && novo.enabled))
}

export function progressoKit(kitDesde: string | null, kitEstimativaS: number, agoraMs: number) {
  const inicio = kitDesde ? Date.parse(kitDesde) : NaN
  if (!Number.isFinite(inicio)) return null
  const estimativa = Number.isFinite(kitEstimativaS) && kitEstimativaS > 0 ? kitEstimativaS : 100
  const decorrido = Math.max(0, Math.floor((agoraMs - inicio) / 1000))
  const percentual = Math.min(95, Math.floor(decorrido * 100 / estimativa))
  const etapa = percentual < 45 ? 'quadros' : percentual < 70 ? 'textos' : 'capa'
  return { decorrido, percentual, etapa, atrasado: decorrido > estimativa, estimativa }
}

export function tempoKit(segundos: number) {
  return `${Math.floor(segundos / 60)}:${String(Math.floor(segundos % 60)).padStart(2, '0')}`
}
