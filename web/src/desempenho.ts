import { BRL } from './uso'

export function nomeRelatorio(disposicao: string | null) {
  const nome = disposicao?.match(/(?:^|;)\s*filename\s*=\s*(?:"([^"]*)"|([^;"]*))/i)
  return (nome?.[1] ?? nome?.[2])?.trim() || 'relatorio-arara.pdf'
}

interface Metricas {
  views: number | null
  likes: number | null
  comentarios: number | null
  compartilhamentos: number | null
  engajamento: number | null
}
export interface Rede extends Metricas { rede: string; nome: string; videos: number }
export interface Video extends Metricas {
  publicacaoId: string
  projetoId: string
  titulo: string
  rede: string
  url: string | null
  publicadoEm: string
  retencao?: number | null
  novasViews?: number | null
  coletadoEm: string | null
}
export interface Dia {
  dia: string
  views: number
  likes: number
  comentarios: number
  compartilhamentos: number
}
export interface Desempenho {
  periodo: { inicio: string; fim: string; dias: number }
  totais: Metricas & { videos: number }
  porRede: Rede[]
  porVideo: Video[]
  serie: Dia[]
  vendas: {
    pedidos: number
    valor: number
    comissao: number
    porLoja: { loja: string; pedidos: number; comissao: number }[]
  }
  avisos: string[]
  observacao: string
}

const abreviar = new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 })
const decimal = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })
export const compacto = (n?: number | null) => n == null ? '—' : abreviar.format(n)
export const percentual = (n?: number | null) => n == null ? '—' : decimal.format(n) + '%'
export const reais = (n?: number | null) => n == null ? '—' : BRL(n)

function lider<T extends Pick<Metricas, 'views'>>(itens: T[]) {
  let melhor: T | undefined
  for (const item of itens) {
    if (item.views != null && item.views > (melhor?.views ?? -1)) melhor = item
  }
  return melhor
}

export const melhorVideo = (videos: Video[]) => lider(videos)
export const redeLider = (redes: Rede[]) => lider(redes)
export const semDados = (d: Pick<Desempenho, 'porVideo'>) => !melhorVideo(d.porVideo)

// Compara duas semanas completas. Um dia ausente não equivale a zero visualizações.
export function variacao(serie: Pick<Dia, 'dia' | 'views'>[]) {
  if (serie.length < 14) return null
  const dias = [...serie].sort((a, b) => a.dia.localeCompare(b.dia)).slice(-14)
  const inicio = Date.parse(dias[0].dia)
  if (dias.some((d, i) => Date.parse(d.dia) !== inicio + i * 86400000 || d.views == null)) return null
  const soma = (inicio: number) => dias.slice(inicio, inicio + 7).reduce((s, d) => s + d.views, 0)
  const anterior = soma(0)
  return anterior > 0 ? (soma(7) - anterior) * 100 / anterior : null
}

const tipos = {
  REPETIR_NICHO: 'Repetir',
  REVER_NICHO: 'Rever',
  PRIORIZAR_REDE: 'Priorizar rede',
}

export interface Padrao {
  videos: number
  viewsMedia: number
  engajamentoMedio: number
  vsGeral: number | null
}

export interface Sugestoes {
  versaoAlgoritmo: number
  minimo: number
  medidos: number
  pronto: boolean
  mensagem: string
  padroes: {
    porNicho: (Padrao & { nicho: string })[]
    porRede: (Padrao & { rede: string })[]
    viewsMediaGeral: number
  }
  sugestoes: { tipo: keyof typeof tipos; titulo: string; motivo: string }[]
}

export function progressoSugestoes(medidos: number, minimo: number) {
  return minimo > 0 ? Math.max(0, Math.min(100, medidos * 100 / minimo)) : 0
}

export const rotuloTipo = (tipo: keyof typeof tipos) => tipos[tipo]
export const formatarVsGeral = (n: number | null) => n == null ? '—' : decimal.format(n) + '× a média'

export const widgets = {
  resumo: 'Resumo',
  evolucao: 'Evolução diária',
  redes: 'Por rede',
  melhor: 'Melhor vídeo',
  vendas: 'Vendas e comissão',
  ranking: 'Ranking de vídeos',
  sugestoes: 'Sugestões para o próximo vídeo',
}
export type Widget = keyof typeof widgets
const padrao = Object.keys(widgets) as Widget[]
export function aplicarPreferencia(ordem: string[], ocultos: string[]) {
  const ids = [...new Set([...ordem, ...padrao])].filter((id): id is Widget => Object.hasOwn(widgets, id))
  return { ordem: ids, ocultos: ids.filter(id => ocultos.includes(id)) }
}
