export const motores = {
  '3d_cartoon': '3D cartoon', '2d_papel': '2D papel', '25d_camadas': 'Ator 2.5D',
  '3d_explicativo': '3D explicativo', lowpoly_quiz: 'Quiz low-poly',
}
export type Motor = keyof typeof motores
export interface Spec {
  titulo?: string
  descricao?: string
  nome?: string
  versao?: number
  motor?: Motor
  claude?: 'so_se_falhar' | 'sempre' | 'nunca'
  cenario?: string | null
  figurino?: string | null
  abertura?: { plano?: string }
  gags?: { plano?: string; reacoes?: string[]; tremor?: { ativo?: boolean; intensidade?: number; velocidade?: number } }
  produto?: { baixa_apos_s?: number; ocupacao_close?: number }
  final?: string
  visual?: { paleta?: Partial<Record<'fundo' | 'primaria' | 'destaque' | 'contorno', string>>; contorno_px?: number; fundo?: string }
  personagem?: Partial<Record<'pele' | 'cabelo' | 'roupa' | 'calca', string>>
  camera?: { corte_s?: number; zoom_lento?: number }
  graficos?: {
    etiqueta_tema?: boolean; icones_certo_errado?: boolean; lupa?: boolean
    passos_numerados?: boolean; rastro_queda?: boolean; quiz?: { ativo?: boolean; contagem_s?: number }
  }
  legendas?: { posicao?: string; palavras_por_bloco?: number; cor_destaque?: string; caixa_palavra_chave?: boolean; maiusculas?: boolean }
  narracao?: { voz?: 'pm_santa' | 'pm_alex' | 'pf_dora'; velocidade?: number }
  instrucoes_claude?: string
}

export interface PresetApi {
  id: string; slug: string; titulo: string; descricao: string; motor: Motor
  ativo?: boolean; sistema: boolean; versao: number; custo: number; atualizadoEm: string; spec: Spec
}
export interface Catalogo { items: PresetApi[]; limite: number; creditos: number; custoSobMedida: number }
export interface Gerado { spec: Spec; notas: string[]; custo: number }
export interface Validacao { ok: boolean; erros: string[]; custo: number }
export interface CampoSchema {
  properties?: Record<string, CampoSchema>
  enum?: (string | null)[]
  items?: CampoSchema
  minimum?: number
  maximum?: number
  maxLength?: number
  maxItems?: number
}
export interface SchemaPreset {
  properties: Record<string, CampoSchema>
  'x-motores': Record<Motor, { pronto: boolean; cenarios: string[] }>
}

export const previas: Record<string, { emoji: string; exemplo: string; poster: string }> = Object.fromEntries(
  Object.entries({ padrao: '🎬', caos_total: '🌀', demonstracao_calma: '🎯', claude_livre: '✨', papel_2d: '✂️', explicativo_natal: '🧸', quiz_lowpoly: '🧊' })
    .map(([slug, emoji]) => [slug, { emoji, exemplo: `/presets/${slug}.mp4`, poster: `/presets/${slug}.jpg` }]),
)

export const rotulos: Record<string, string> = {
  so_se_falhar: 'Automático (Claude só se precisar)', sempre: 'Cena sob medida (2 créditos)', nunca: 'Sem Claude',
  pm_santa: 'Santa', pm_alex: 'Alex', pf_dora: 'Dora', sei_la: 'Sei lá', facepalm: 'Mão na testa',
  olhar_camera: 'Olhar para a câmera', escritorio: 'Escritório', cenario: 'Cenário', degrade: 'Degradê',
  camiseta_bermuda: 'Camiseta e bermuda', medio: 'Médio',
}
