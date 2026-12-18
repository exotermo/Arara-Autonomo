import type { Arquivo, ResumoProjeto } from './api'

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
