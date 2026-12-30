import type { Motor } from './presets'

export const tiposAtor = ['3D', '2.5D', '2D', 'IA'] as const
export type TipoAtor = typeof tiposAtor[number]
type Status = 'PRONTO' | 'EM_CRIACAO'
interface Item {
  id: string
  nome: string
  descricao?: string | null
  sistema: boolean
  status: Status
}
export interface Etapa { codigo: string; rotulo: string; quem: 'Você' | 'Arara' }
export interface VisualAtor {
  estado: 'AGUARDANDO' | 'PRODUZINDO' | 'REVISAO' | 'APROVADO' | 'FALHOU'
  versao: number
  tentativas: number
  maximoTentativas: number
  erro: string | null
  nota: string | null
  arquivos: string[]
}
export interface Ator extends Item {
  visual?: VisualAtor | null
  tipo: TipoAtor
  aparencia?: string | null
  personalidade?: string | null
  voz?: string | null
  origem: 'SISTEMA' | 'WHATSAPP' | 'PAINEL'
  etapaAtual?: string | null
  etapas: (Etapa & { feita: boolean })[]
}
export interface Dublador extends Item { slug: string; motor: 'kokoro' | 'clone' }
export interface Elenco {
  atores: Ator[]
  dubladores: Dublador[]
  cenarios: (Item & { slug: string })[]
  tipos: { codigo: TipoAtor; rotulo: string; etapas: Etapa[] }[]
}
export interface Pedido { nome: string; descricao?: string }
export interface FichaAtor extends Pedido {
  aparencia?: string
  personalidade?: string
  voz?: string
  tipo: TipoAtor
}

interface Papel { nome: string; papel: string }
export interface Leitura {
  pronto: boolean
  bloqueios: string[]
  avisos?: string[]
  roteiroId?: string
  reenviado?: boolean
  estilo?: { slug: string; titulo: string; motor: Motor }
  falas?: { cena: number; ator: string; quem: string; texto: string }[]
  modelo?: {
    titulo: string
    atores: Papel[]
    vozes: Record<string, string>
    cenario: string
    problema: string
    produto: string
    cenas: { numero: number; texto: string }[]
  }
  atores?: (Papel & { encontrado: boolean; id?: string; tipo?: TipoAtor; status?: Status; voz?: string | null })[]
  cenario?: { texto: string; tipo: 'CATALOGO' | 'SUGERIDO' | 'SOB_MEDIDA' | 'NAO_INFORMADO'; slug?: string; nome?: string }
  projetoId?: string
}

export function rotuloTipo(tipo: TipoAtor) {
  return { '3D': '3D (boneco no Blender)', '2.5D': '2.5D', '2D': '2D', IA: 'IA (inteligência artificial)' }[tipo]
}

export function etapaAtual(ator: Pick<Ator, 'etapas' | 'etapaAtual'>) {
  const abertas = ator.etapas.filter(e => !e.feita)
  return abertas.find(e => e.codigo === ator.etapaAtual) ?? abertas[0]
}

export function progressoEtapas(ator: Pick<Ator, 'etapas'>) {
  return { feitas: ator.etapas.filter(e => e.feita).length, total: ator.etapas.length }
}

export function nomeDaVoz(voz: string | null | undefined, dubladores: Dublador[]) {
  if (!voz) return 'A decidir'
  return dubladores.find(d => d.slug === voz || d.nome === voz)?.nome ?? 'Voz não encontrada'
}

export function resumoValidacao(r: Leitura) {
  const atores = r.atores ?? []
  return {
    atores: atores.length, encontrados: atores.filter(a => a.encontrado).length,
    cenas: r.modelo?.cenas.length ?? 0, avisos: r.avisos?.length ?? 0,
    bloqueios: r.bloqueios ?? [], podeCriar: r.pronto && !r.bloqueios?.length,
  }
}

export function rotuloVisual({ estado, tentativas, maximoTentativas }: Pick<VisualAtor, 'estado' | 'tentativas' | 'maximoTentativas'>) {
  const numero = `${tentativas} de ${maximoTentativas}`
  switch (estado) {
    case 'AGUARDANDO': return 'Na fila para o Arara desenhar' + (tentativas > 0 ? ' · Tentativa ' + numero : '')
    case 'PRODUZINDO': return `O Arara está desenhando (tentativa ${numero}). Leva uns minutos.`
    case 'REVISAO': return 'Pronto para você ver'
    case 'APROVADO': return 'Visual aprovado'
    case 'FALHOU': return `Não consegui criar depois de ${tentativas} ${tentativas === 1 ? 'tentativa' : 'tentativas'}`
  }
}

export function nomeCamada(arquivo: string) {
  return /^camada-([^/]+)\.png$/.exec(arquivo)?.[1]
}

export function emProducao(estado: VisualAtor['estado']) {
  return estado === 'AGUARDANDO' || estado === 'PRODUZINDO'
}

export function intervaloElenco(dados: Elenco | null) {
  return dados?.atores.some(a => a.tipo === '2.5D' && a.visual && emProducao(a.visual.estado)) ? 20000 : 60000
}
