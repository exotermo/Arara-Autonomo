import type { Estilo } from './roteiroModelo'
import type { Elenco, FichaAtor, Leitura, Pedido } from './elenco'
import { nomeRelatorio, type Desempenho, type Sugestoes } from './desempenho'
import { formatoArquivo } from './acervo'
import type { Catalogo, Gerado, Motor, PresetApi, SchemaPreset, Spec, Validacao } from './presets'
// Cliente da API Arara (via proxy do Vite, que injeta o token).

export type StatusProjeto =
  | 'DRAFT' | 'WAITING_TOPIC_APPROVAL' | 'TOPIC_APPROVED' | 'WAITING_PRODUCT_APPROVAL' | 'PRODUCT_APPROVED'
  | 'WAITING_LINK_APPROVAL' | 'LINK_APPROVED' | 'WAITING_SCRIPT_APPROVAL' | 'SCRIPT_APPROVED'
  | 'WAITING_VIDEO_APPROVAL' | 'VIDEO_APPROVED' | 'VIDEO_REJECTED' | 'REJECTED'

export type TipoAprovacao = 'TOPIC' | 'PRODUCT' | 'LINK' | 'SCRIPT' | 'VIDEO' | 'PUBLICATION'

export interface ResumoProjeto {
  id: string
  topic: string
  status: StatusProjeto
  version: number
  origin: 'AFILIADO' | 'CLIENTE'
  createdAt: string
  updatedAt: string
  packageId: string | null
  packageState: string | null
  sceneStatus: 'READY' | 'NEEDS_SCENE' | null
  sceneAttempts: number | null
  titulo: string | null
  apelido: string | null
  progressStage: string | null
  progressPct: number | null
  progressText: string | null
  progressAt: string | null
  pendingApproval: TipoAprovacao | null
  pendingExpiresAt: string | null
  hasPreview: boolean
}

export interface Aprovacao {
  id: string
  kind: TipoAprovacao
  projectVersion: number
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'EXPIRED'
  createdAt: string
  decidedAt: string | null
  expiresAt: string
  /** Entrega da mensagem de aprovação no WhatsApp (null quando não há mensagem). */
  whatsapp?: 'NA_FILA' | 'TENTANDO' | 'ENVIADO' | 'FALHOU' | null
}

export interface Brief {
  produto: string
  uso: string
  ideia: string
  apelido?: string
  tom: 'caotico' | 'fofo' | 'serio' | 'absurdo'
  formato: '9:16'
  duracao: number
  preset: string
  sobMedida?: boolean
}

export interface DesempenhoPostagem {
  dia: string
  views: number
  likes: number
  comentarios: number
  compartilhamentos: number
}

export interface DestinoPostagem {
  correcaoPendente: boolean
  erro: string | null
  desempenho?: DesempenhoPostagem | null
  codigo: string
  nome: string
  modo: 'DRY_RUN' | 'LIVE'
  pronta: boolean
  motivo: string | null
  assistida: boolean
  titulo?: string | null
  texto?: string | null
  publicacaoId: string | null
  estado: string | null
}
export interface DestinoPublicacao {
  code: string
  enabled: boolean
  mode: 'DRY_RUN' | 'LIVE'
  visibility: 'PRIVATE' | 'UNLISTED' | 'PUBLIC'
}
export type FormatoCapa = 'vertical' | 'horizontal'
export interface PostagemProjeto {
  capaEstado: 'pronta' | 'preparando' | 'aguardando'
  capas: Record<FormatoCapa, boolean> | null
  videoAprovado: boolean
  kitPronto: boolean
  kitDesde: string | null
  kitEstimativaS: number
  videoExportadoId: string | null
  link: {
    url: string | null
    produtoUrl: string | null
    valido: boolean
    motivo: string | null
    trocado: boolean
    linkOriginal: string | null
  }
  destinos: DestinoPostagem[]
}

export interface JobEdicao { id: string; hash: string; state: 'PENDING' | 'RUNNING' | 'DONE' | 'FAILED'; attempts: number; error: string | null; bytes: number | null; temVideo: boolean; arquivoId: string | null; atualizadoEm: string }
export interface Marcador { id: string; tMs: number; texto: string; camada: 1 | 3; estado: 'ABERTO' | 'APLICADO' | 'IGNORADO' | 'ENVIADO'; rodada: number | null }
export interface Midia { legendas: { ini: number; fim: number; texto: string }[]; fala: [number, number][]; picos: { por_s: number; dados: number[] }; atraso: number }
export interface CustoCorrecao { iaMinUsd: number; iaMaxUsd: number; cenaAtualUsd: number; renderMin: number; renderUsd: number; gastoVideoUsd: number; tetoVideoUsd: number; medido: boolean }
export interface Correcao {
  id: string; rodada: number; estado: 'AGUARDANDO_APROVACAO' | 'APROVADA' | 'REJEITADA'; pedidos: { tMs: number; texto: string }[]; custo: CustoCorrecao | null
  criadaEm: string; decididaEm: string | null; venceEm: string | null; novaVersao: number | null; pacoteEstado: string | null; cenaEstado: string | null; videoAprovacao: string | null
}
export interface EdicaoEstado { correcoes?: Correcao[]; midia?: Midia | null; packageId: string; marcadores: Marcador[]; rodadasUsadas: number; rodadasMax: number; duracao: number; temPlaca: boolean; edl: { versao: 1; itens: import('./editor').Item[] }; hash: string | null; jobs: JobEdicao[] }
export interface CatalogoEditor { musicas: { id: string; nome: string; bpm?: number; duracao_s?: number; licenca: string }[]; efeitos: { id: string }[] }

export interface DetalheProjeto extends ResumoProjeto {
  brief: Brief | null
  scriptBriefing: string | null
  approvals: Aprovacao[]
  events: { type: string; createdAt: string }[]
  scriptTasks: { id: string; projectVersion: number; status: string; attempts: number; lastErrorCode: string | null; updatedAt: string }[]
  product: string | null
}

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) { super(mensagem) }
}

/** Avisa o App que a sessão acabou (401 fora das rotas de login). */
export const EVENTO_SEM_SESSAO = 'arara:sem-sessao'

async function pedir<T>(caminho: string, corpo?: unknown, metodo?: 'POST' | 'DELETE' | 'PUT' | 'PATCH'): Promise<T> {
  const r = await fetch(caminho, {
    method: metodo ?? (corpo === undefined ? 'GET' : 'POST'),
    // X-Arara: a API só aceita pedidos que mudam estado vindos desta página (defesa contra CSRF).
    headers: { 'X-Arara': '1', ...(corpo === undefined ? {} : { 'Content-Type': 'application/json' }) },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
    credentials: 'same-origin',
  })
  const texto = await r.text()
  let dados: any = null
  try { dados = texto ? JSON.parse(texto) : null } catch { dados = null }
  if (!r.ok) {
    if (r.status === 401 && !caminho.startsWith('/api/v1/auth/') && caminho !== '/api/v1/me') dispatchEvent(new Event(EVENTO_SEM_SESSAO))
    const erros = Array.isArray(dados?.erros) ? dados.erros.join(' · ') : undefined
    const msg = erros || (dados && (dados.message || dados.detail || dados.error)) || `HTTP ${r.status}`
    throw new ErroApi(r.status, msg)
  }
  return dados as T
}

export interface Usuario { id: string; email: string; nome: string; role: 'ADMIN' | 'USER'; quotaBytes: number; recuperacaoRestantes: number; criadoEm?: string; frentes: Frente[]; creditosVideo?: number | null }
export type Frente = 'VIDEO3D' | 'LINK' | 'RADAR'
export const NOME_FRENTE: Record<Frente, string> = { VIDEO3D: 'Roteiro → Vídeo 3D', LINK: 'Vídeo + link + postagem', RADAR: 'Radar de produtos' }
export interface ContaAdmin { id: string; email: string; nome: string; role: 'ADMIN' | 'USER'; criadoEm: string; desativadoEm: string | null; frentes: Frente[] }
export interface SessaoInfo { id: string; criadaEm: string; ultimoUso: string; ip: string | null; agent: string | null; atual: boolean }

export interface UsoTipo { kind: 'CLAUDE' | 'GPU' | 'API_CHAMADA'; eventos: number; quantidade: number; unidade: string; custoUsd: number }
// Extensão opcional de /me/uso. Quando presente, traz o fechamento completo do mês
// por projeto de afiliado, incluindo os que tiveram custo sem conversões.
export interface ResultadoAfiliado {
  projectId: string
  comissaoConfirmadaCentavos: number
  custoProducaoCentavos: number
}
export interface Uso {
  afiliados?: ResultadoAfiliado[]
  mes: string; totalUsd: number; usdBrl: number; totalBrl: number; porTipo: UsoTipo[]; nota: string
  porVideo: { projectId: string; topic: string; custoUsd: number; chamadasClaude: number; segundosGpu: number }[]
  porDia: { dia: string; custoUsd: number }[]
  armazenamento: { usadosBytes: number; arquivos: number; cotaBytes: number }
}
export interface Arquivo { id: string; tipo: string; bytes: number; sha256: string; criadoEm: string; projectId: string; packageId: string; topic: string; titulo: string | null; emPublicacao: boolean }
export type EstadoEnvio = 'ENVIANDO' | 'PROCESSANDO' | 'NA_CAIXA' | 'PUBLICADO' | 'FALHOU'
export interface EnvioTikTok {
  id: string; fileId: string; estado: EstadoEnvio; erro: string | null; criadoEm: string; projeto: string
}
export type PainelTikTok = { envios: EnvioTikTok[] } & ({ conectado: true; conta: string } | { conectado: false })
export interface VideoTikTok {
  id: string; titulo: string; duracao: number; capa: string | null; url: string | null; publicadoEm: string
  views: number; curtidas: number; comentarios: number; compartilhamentos: number
}

export interface Arquivos { items: Arquivo[]; usadosBytes: number; cotaBytes: number | null }

export interface ConfigPiloto { ativo: boolean; videosPorDia: 1 | 2 | 3 }
export interface Piloto extends ConfigPiloto { ultimoDia?: string | null; disponivel: boolean }
export interface RadarNicho { id: string; slug: string; nome: string; origem: 'SEED' | 'MANUAL' | 'SUGERIDO'; ativo: boolean; score: number | null; motivos: string[]; produtos?: number; seguindo?: boolean }
export interface RadarProduto {
  id: string; nome: string; marketplace: string; url: string; preco: number | null; avaliacao: number | null; vendas: number | null
  comissaoPct: number | null; comissaoValor: number | null; comissaoOrigem: 'API' | 'CENTRAL' | 'TABELA' | null
  imagemUrl: string | null; status: 'NOVO' | 'APROVADO' | 'DESCARTADO' | 'VIROU_VIDEO'; projetoId: string | null
  score: number; scoreDetalhe: Record<string, unknown>; ultimoVisto: string; nicho: string | null; nichoNome: string | null; subnicho?: string | null; subnichoNome?: string | null
}
export type LojaRadar = 'SHOPEE' | 'AMAZON' | 'MERCADO_LIVRE'
export interface FiltrosRadar {
  lojas: LojaRadar[]
  nichos: string[]
  precoMin: number | null
  precoMax: number | null
  comissaoMinPct: number | null
  achadosPorDia: number
}
export interface PreferenciasRadar extends FiltrosRadar {
  atualizadoEm: string | null
  lojasDisponiveis: LojaRadar[]
}
export type ModeloIdeias = 'haiku' | 'sonnet' | 'opus'
export interface ConfigIdeiasRadar {
  ativo: boolean
  maxPorRodada: number
  modelo: ModeloIdeias
  tom: string
  orientacoes: string
}
export interface IdeiasRadar extends ConfigIdeiasRadar {
  modelosDisponiveis: ModeloIdeias[]
  comIdeia: number
  semIdeia: number
  atualizadoEm: string | null
}

export interface ConfigAgendaRadar {
  ativo: boolean
  horarios: string[]
  fontes: string[]
  lumi: boolean
}
export interface ProgressoRadar {
  etapa: string | null
  indice: number
  total: number
  lumi: boolean
  passos: Record<string, { status: 'OK' | 'ERRO' | 'PULADA' | 'TEMPO' | 'SEM_TEMPO'; s?: number; motivo?: string }>
}
export interface RadarAgenda extends ConfigAgendaRadar {
  progresso: ProgressoRadar | null
  atualizadosPorLoja: Partial<Record<LojaRadar, number>>
  fontesDisponiveis: string[]
  pedirAgora: boolean
  rodandoDesde: string | null
  ultimaInicio: string | null
  ultimaFim: string | null
  ultimaStatus: 'OK' | 'PARCIAL' | 'FALHOU' | 'INTERROMPIDA' | null
  ultimaResumo: Record<string, { status: string; s?: number; motivo?: string }> | null
  proxima: string | null
}
export interface RadarColeta { fonte: string; status: 'RODANDO' | 'OK' | 'PARCIAL' | 'BLOQUEADO' | 'ERRO'; itens: number; erro: string | null; iniciadoEm: string; terminouEm: string | null; nicho: string | null }

export interface ExtraPublico { code: string; nome: string; descricao: string; precoCentavos: number }
export interface PlanoPublico {
  code: string; nome: string; descricao: string; precoCentavos: number; unidade: 'VIDEO' | 'MES'; frentes: string
  creditos?: number; validadeDias?: number; destaque?: boolean; inclui?: string[]
}
/** Quem vende e como falar com alguém: aparece no checkout e no recibo. */
export interface Confianca { vendedor: string | null; suporteEmail: string | null; suporteWhatsapp: string | null; processador: string; emailAtivo?: boolean; whatsappAtivo?: boolean }
export interface PedidoPublico extends Partial<Confianca> {
  status: 'PENDENTE' | 'PAGO' | 'CANCELADO' | 'REEMBOLSADO' | 'ESGOTADO'; plano: string; descricao?: string; valorCentavos: number; expiraEm: string | null
  criadoEm?: string; codigo?: string | null; emailMascarado?: string | null; telefoneMascarado?: string | null; comprovanteWhatsapp?: boolean
  copiaECola?: string; qrCodeBase64?: string | null; token?: string
  operacaoMercadoPago?: string; pagoEm?: string; verificacao?: string | null
}
export interface ReciboPublico extends Confianca {
  codigo: string; status: 'PAGO' | 'REEMBOLSADO'; plano: string; valorCentavos: number; pagoEm: string; reembolsadoEm: string | null
  operacaoFinal: string | null; verificacaoConfere?: boolean
}

export interface DemoVideo { arquivo: string; titulo: string }
export interface DemoNicho { slug: string; nome: string }
export interface DemoProduto { nome: string; marketplace: string; preco: number | null; avaliacao: number | null; imagemUrl: string | null; score: number; partes: { demanda: number; provaSocial: number; preco: number; video: number } }
export interface ChaveApi { id: string; nome: string; prefixo: string; escopos: string; criadaEm: string; ultimoUsoEm: string | null; expiraEm: string | null }
export interface WebhookCfg { id: string; url: string; eventos: string; ativo: boolean; falhasSeguidas: number; desativadoMotivo: string | null; criadoEm: string; pendentes: number; ultimaEntrega: string | null }
export interface EntregaWebhook { id: number; tipo: string; status: 'PENDENTE' | 'ENVIADO' | 'FALHOU'; tentativas: number; httpStatus: number | null; erro: string | null; criadoEm: string; enviadoEm: string | null; proximoEnvio: string }
export interface ItemBase {
  provider: string
  slug: string
  nome: string
  tipo: 'oauth' | 'credencial' | 'assistido'
  configurado: boolean
  conectado: boolean
  limite?: string
  conta?: string
  desde?: string
  status?: 'ATIVA' | 'REVOGADA'
}
export interface ItemOAuth extends ItemBase {
  tipo: 'oauth'
  faltando?: string[]
  paginas?: { id: string; nome: string; instagram?: string; escolhida: boolean }[]
}
export interface ItemCredencial extends ItemBase {
  tipo: 'credencial'
  descricao: string
  geraLink: boolean
  leVendas: boolean
  erro?: string
  campos: { nome: string; rotulo: string; segredo: boolean; dica?: string }[]
}
export type ItemIntegracao = ItemOAuth | ItemCredencial | (ItemBase & { tipo: 'assistido' })
export interface Avisos { alertaRadar: boolean; resumoWhatsapp: boolean; resumoEmail: boolean; hora: number; driveEntrega: boolean }
export interface IntegracoesConta { items: ItemIntegracao[]; avisos: Avisos }
export interface LinkAfiliado { loja: string; convertido: boolean; url: string }

export interface PreviaVisao { status: 'AGUARDANDO_EMAIL' | 'NA_FILA' | 'ESGOTADO' | 'PRONTO'; produto: string; videoDisponivel: boolean; vagasRestantes: number; vagasDia: number; expiraEm?: string; progressoPct?: number; progressoTexto?: string }
export interface PreviaAdmin { id: string; email: string; produto: string; status: string; projetoId: string | null; confirmadoEm: string | null; criadoEm: string }
export interface PedidoAdmin { id: string; email: string; plano: string; status: PedidoPublico['status']; valorCentavos: number; criadoEm: string; pagoEm: string | null; convitePendente: string | null }
interface ItemAcervo {
  slug: string
  nome: string
  descricao: string
  tipo: '3d' | '2d'
  motores: Motor[]
  thumb: string | null
}
export interface Boneco extends ItemAcervo {
  variacoes: { slug: string; nome: string; descricao: string; thumb: string | null }[]
  cores?: { pele: string; cabelo: string; roupa: string; calca: string }
}
export interface Cenario extends ItemAcervo { planos?: string[] }
export interface Modelo extends ItemAcervo {
  id: string
  categoria: string
  origem: 'sistema' | 'meu'
  dims?: [number, number, number]
  status?: 'ANALISANDO' | 'PRONTO' | 'RECUSADO'
  erro?: string
  criadoEm?: string
}
export interface Acervo {
  bonecos: Boneco[]
  cenarios: Cenario[]
  modelos: Modelo[]
  categorias: { slug: string; nome: string }[]
  limites: { maxModelos: number; usados: number; maxBytes3d: number; maxBytes2d: number }
}

type CamposModelo = Pick<Modelo, 'nome' | 'categoria'>
const rotaAcervo = '/api/v1/dashboard/acervo'

function enviarModelo(arquivo: File, campos: CamposModelo, onProgresso: (pct: number) => void) {
  return new Promise<{ modelo: Modelo }>((resolve, reject) => {
    const formato = formatoArquivo(arquivo.name)
    if (!formato) return reject(new Error('Formato de arquivo inválido.'))
    const query = new URLSearchParams({ ...campos, direitos: 'true' })
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${rotaAcervo}/modelos?${query}`)
    xhr.setRequestHeader('X-Arara', '1')
    xhr.setRequestHeader('Content-Type', formato.mime)
    xhr.responseType = 'json'
    xhr.upload.onprogress = e => {
      if (e.lengthComputable && e.total) onProgresso(Math.round(e.loaded * 100 / e.total))
    }
    xhr.onerror = () => reject(new Error('Falha de rede durante o envio. Tente de novo.'))
    xhr.onabort = () => reject(new Error('Envio cancelado.'))
    xhr.onload = () => {
      if (xhr.status === 201 && xhr.response?.modelo) return resolve(xhr.response)
      if (xhr.status === 401) dispatchEvent(new Event(EVENTO_SEM_SESSAO))
      const motivo = xhr.status === 413 ? 'Arquivo grande demais para o envio.' : 'Não foi possível enviar o modelo.'
      reject(new ErroApi(xhr.status, xhr.response?.message || motivo))
    }
    xhr.send(arquivo)
  })
}

const rotaElenco = '/api/v1/dashboard/elenco'
const rotaVisual = (id: string) => `${rotaElenco}/atores/${encodeURIComponent(id)}/visual`
const rotaRoteiro = '/api/v1/dashboard/roteiro'
const roteiroDoProjeto = (id: string) => `/api/v1/dashboard/projetos/${encodeURIComponent(id)}/roteiro`

export const api = {
  elenco: () => pedir<Elenco>(rotaElenco),
  arquivoVisual: (id: string, nome: string, versao: number) =>
    `${rotaVisual(id)}/${encodeURIComponent(nome)}?v=${versao}`,
  aprovarVisual: (id: string) => pedir<{ message: string }>(rotaVisual(id) + '/aprovar', undefined, 'POST'),
  refazerVisual: (id: string, nota?: string) => pedir<{ message: string }>(rotaVisual(id) + '/refazer', { nota }),
  criarAtor: (ficha: FichaAtor) => pedir<{ id: string }>(rotaElenco + '/atores', ficha),
  excluirAtor: (id: string) => pedir<void>(`${rotaElenco}/atores/${encodeURIComponent(id)}`, undefined, 'DELETE'),
  concluirEtapa: (id: string, codigo: string) =>
    pedir<void>(`${rotaElenco}/atores/${encodeURIComponent(id)}/etapas/${encodeURIComponent(codigo)}`, undefined, 'PUT'),
  pedirVoz: (dados: Pedido) => pedir<unknown>(rotaElenco + '/dubladores', dados),
  pedirCenario: (dados: Pedido) => pedir<unknown>(rotaElenco + '/cenarios', dados),
  roteiroProjeto: (id: string) => pedir<{ roteiroId: string; texto: string }>(roteiroDoProjeto(id)),
  reenviarRoteiro: (id: string, texto: string) => pedir<Leitura>(roteiroDoProjeto(id), { texto }),
  estilosRoteiro: async () => {
    const lista = await pedir<Estilo[] | { items: Estilo[] }>('/api/v1/dashboard/presets')
    return Array.isArray(lista) ? lista : lista.items
  },
  modeloRoteiro: () => pedir<{ modelo: string; maximo: number }>(rotaRoteiro + '/modelo'),
  lerRoteiro: (texto: string, criar: boolean) => pedir<Leitura>(rotaRoteiro, { texto, criar }),
  acervo: () => pedir<Acervo>(rotaAcervo),
  enviarModelo,
  editarModelo: (id: string, campos: CamposModelo) =>
    pedir<{ modelo: Modelo }>(`${rotaAcervo}/modelos/${encodeURIComponent(id)}`, campos, 'PUT'),
  apagarModelo: (id: string) => pedir<void>(`${rotaAcervo}/modelos/${encodeURIComponent(id)}`, undefined, 'DELETE'),
  presets: () => pedir<Catalogo>('/api/v1/presets'),
  preset: (id: string) => pedir<PresetApi>(`/api/v1/presets/${id}`),
  criarPreset: (spec: Spec) => pedir<PresetApi>('/api/v1/presets', spec),
  editarPreset: (id: string, spec: Spec) => pedir<PresetApi>(`/api/v1/presets/${id}`, spec, 'PUT'),
  apagarPreset: (id: string) => pedir<void>(`/api/v1/presets/${id}`, undefined, 'DELETE'),
  duplicarPreset: (id: string) => pedir<PresetApi>(`/api/v1/presets/${id}/duplicar`, {}),
  gerarPreset: (descricao: string, motor?: Motor) => pedir<Gerado>('/api/v1/presets/gerar', { descricao, motor }),
  validarPreset: (spec: Spec) => pedir<Validacao>('/api/v1/presets/validar', spec),
  presetSchema: () => pedir<SchemaPreset>('/api/v1/public/preset-schema.json'),
  chavesApi: () => pedir<{ escopos: string[]; items: ChaveApi[] }>('/api/v1/me/api-keys'),
  criarChaveApi: (d: { nome: string; escopos: string[]; expiraDias?: number }) => pedir<{ id: string; chave: string; prefixo: string }>('/api/v1/me/api-keys', d),
  revogarChaveApi: (id: string) => pedir<{ id: string }>(`/api/v1/me/api-keys/${id}`, undefined, 'DELETE'),
  webhooks: () => pedir<{ eventosDisponiveis: string[]; items: WebhookCfg[] }>('/api/v1/me/webhooks'),
  criarWebhook: (d: { url: string; eventos: string[] }) => pedir<{ id: string; segredo: string }>('/api/v1/me/webhooks', d),
  mudarWebhook: (id: string, d: { ativo?: boolean; eventos?: string[] }) => pedir<{ id: string; ativo: boolean }>(`/api/v1/me/webhooks/${id}`, d, 'PATCH'),
  removerWebhook: (id: string) => pedir<{ id: string }>(`/api/v1/me/webhooks/${id}`, undefined, 'DELETE'),
  testarWebhook: (id: string) => pedir<{ enviado: boolean }>(`/api/v1/me/webhooks/${id}/teste`, {}),
  entregasWebhook: (id: string) => pedir<{ items: EntregaWebhook[] }>(`/api/v1/me/webhooks/${id}/entregas`),
  integracoes: () => pedir<IntegracoesConta>('/api/v1/me/integracoes'),
  integracaoIniciar: (slug: string) => pedir<{ url: string }>(`/api/v1/me/integracoes/${slug}/iniciar`, {}),
  integracaoDesconectar: (slug: string) =>
    pedir<{ desconectado: boolean; revogadoNoProvedor?: boolean }>(`/api/v1/me/integracoes/${slug}`, undefined, 'DELETE'),
  integracaoCredenciais: (slug: string, campos: Record<string, string>) =>
    pedir<{ conectado: boolean; conta: string }>(`/api/v1/me/integracoes/${slug}/credenciais`, { campos }, 'PUT'),
  integracaoPaginaMeta: (paginaId: string) =>
    pedir<{ paginaId: string; conta: string; instagram: boolean }>('/api/v1/me/integracoes/meta/pagina', { paginaId }, 'PUT'),
  afiliadoConverter: (url: string) => pedir<LinkAfiliado>('/api/v1/me/integracoes/afiliados/converter', { url }),
  salvarAvisos: (parcial: Partial<Avisos>) => pedir<Avisos>('/api/v1/me/integracoes/avisos', parcial, 'PUT'),
  previaEstado: () => pedir<{ disponivel: boolean; vagasRestantes: number; vagasDia: number }>('/api/v1/public/previas/estado'),
  previaPedir: (d: { email: string; produto: string; uso: string; aceiteTermos: boolean }) => pedir<{ ok: boolean }>('/api/v1/public/previas', d),
  previaVer: (t: string) => pedir<PreviaVisao>(`/api/v1/public/previas/${t}`),
  previaIniciar: (t: string) => pedir<PreviaVisao>(`/api/v1/public/previas/${t}/iniciar`, {}),
  demoVideos: () => pedir<{ items: DemoVideo[] }>('/api/v1/public/demo/videos').then((d) => d.items),
  demoNichos: () => pedir<{ items: DemoNicho[] }>('/api/v1/public/demo/nichos').then((d) => d.items),
  demoRadar: (nicho: string) => pedir<{ items: DemoProduto[]; total: number }>(`/api/v1/public/demo/radar?nicho=${encodeURIComponent(nicho)}`),
  pedidosAdmin: () => pedir<{ vagasDia: number; vagasOcupadas: number; emailAtivo: boolean; items: PedidoAdmin[]; previas: PreviaAdmin[] }>('/api/v1/dashboard/admin/orders'),
  reembolsar: (id: string) => pedir<{ id: string; status: string }>(`/api/v1/dashboard/admin/orders/${id}/refund`, {}),
  novoConvitePedido: (id: string) => pedir<{ contaExistente: boolean; link?: string }>(`/api/v1/dashboard/admin/orders/${id}/invite`, {}),
  planosPublicos: () => pedir<{ pagamentoDisponivel: boolean; vagasRestantes: number; vagasDia: number; items: PlanoPublico[]; extras: ExtraPublico[]; custoPresets?: Record<string, number>; custoPresetPadrao?: number } & Confianca>('/api/v1/public/planos'),
  criarPedido: (email: string, plano: string, aceiteTermos: boolean, telefone: string, aceiteWhatsapp: boolean, extras?: string[]) =>
    pedir<PedidoPublico>('/api/v1/public/pedidos', { email, plano, aceiteTermos, telefone, aceiteWhatsapp, extras: extras?.length ? extras : undefined }),
  reciboPublico: (codigo: string, verificacao?: string) =>
    pedir<ReciboPublico>(`/api/v1/public/recibos/${encodeURIComponent(codigo)}${verificacao ? `?v=${encodeURIComponent(verificacao)}` : ''}`),
  statusPedido: (token: string) => pedir<PedidoPublico>(`/api/v1/public/pedidos/${encodeURIComponent(token)}`),
  desempenho: (dias = 30) => pedir<Desempenho>(`/api/v1/dashboard/desempenho?dias=${dias}`),
  sugestoes: () => pedir<Sugestoes>('/api/v1/dashboard/desempenho/sugestoes'),
  baixarRelatorio: async (dias: number) => {
    const r = await fetch('/api/v1/dashboard/desempenho/relatorio.pdf?dias=' + dias, {
      headers: { 'X-Arara': '1' }, credentials: 'same-origin',
    })
    if (r.status === 401) dispatchEvent(new Event(EVENTO_SEM_SESSAO))
    if (!r.ok) throw new ErroApi(r.status, 'Não foi possível gerar o relatório.')
    const pdf = await r.blob()
    if (!pdf.size || !pdf.type.startsWith('application/pdf')) throw new Error('Relatório inválido.')
    const link = document.createElement('a')
    link.download = nomeRelatorio(r.headers.get('Content-Disposition'))
    const url = URL.createObjectURL(pdf)
    try {
      link.href = url
      document.body.append(link)
      link.click()
    } finally {
      link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    }
  },
  uso: (mes?: string) => pedir<Uso>(`/api/v1/me/uso${mes ? `?mes=${mes}` : ''}`),
  tiktok: () => pedir<PainelTikTok>('/api/v1/dashboard/tiktok'),
  enviarTikTok: (fileId: string) => pedir<{ id: string; estado: EstadoEnvio; mensagem: string }>('/api/v1/dashboard/tiktok/enviar', { fileId }),
  videosTikTok: () => pedir<{ items: VideoTikTok[] }>('/api/v1/dashboard/tiktok/videos'),
  arquivos: () => pedir<Arquivos>('/api/v1/dashboard/files'),
  excluirArquivo: (id: string) => pedir<{ id: string; bytesLiberados: number }>(`/api/v1/dashboard/files/${id}?confirmar=true`, undefined, 'DELETE'),
  linkRadar: (id: string) => pedir<{ url: string; conversor: string; original: string }>(
    `/api/v1/dashboard/radar/products/${encodeURIComponent(id)}/link`, {}),
  piloto: () => pedir<Piloto | null>('/api/v1/dashboard/piloto'),
  salvarPiloto: (config: ConfigPiloto) => pedir<void>('/api/v1/dashboard/piloto', config, 'PUT'),
  ideiasRadar: () => pedir<IdeiasRadar>('/api/v1/dashboard/admin/radar/ideias'),
  salvarIdeiasRadar: (config: ConfigIdeiasRadar) => pedir<void>('/api/v1/dashboard/admin/radar/ideias', config, 'PUT'),
  refazerIdeiasSemana: () => pedir<IdeiasRadar & { apagadas: number }>('/api/v1/dashboard/admin/radar/ideias/refazer', { todos: false }),
  agendaRadar: () => pedir<RadarAgenda>('/api/v1/dashboard/admin/radar/agenda'),
  salvarAgendaRadar: (config: ConfigAgendaRadar) => pedir<RadarAgenda>('/api/v1/dashboard/admin/radar/agenda', config, 'PUT'),
  rodarRadarAgora: () => pedir<RadarAgenda>('/api/v1/dashboard/admin/radar/rodar-agora', {}),
  preferenciasRadar: () => pedir<PreferenciasRadar>('/api/v1/dashboard/radar/preferencias'),
  salvarPreferenciasRadar: (filtros: FiltrosRadar) => pedir<PreferenciasRadar>('/api/v1/dashboard/radar/preferencias', filtros, 'PUT'),
  radarNichos: () => pedir<{ items: RadarNicho[] }>('/api/v1/dashboard/radar/niches').then((d) => d.items),
  radarSugestoes: () => pedir<{ items: RadarNicho[] }>('/api/v1/dashboard/radar/suggestions').then((d) => d.items),
  radarColetas: () => pedir<{ items: RadarColeta[] }>('/api/v1/dashboard/radar/runs').then((d) => d.items),
  radarProdutos: (f: { todas?: boolean; nicho?: string | null; subnicho?: string | null; status?: string; lista?: string; q?: string; offset?: number }) => {
    const p = new URLSearchParams({ limit: '60', offset: String(f.offset ?? 0) })
    if (f.todas) p.set('todas', 'true')
    if (f.nicho) p.set('nicho', f.nicho); if (f.subnicho) p.set('subnicho', f.subnicho); if (f.status) p.set('status', f.status); if (f.lista) p.set('lista', f.lista); if (f.q && f.q.trim().length >= 2) p.set('q', f.q.trim())
    return pedir<{ items: RadarProduto[]; total: number; preferencias: boolean }>(`/api/v1/dashboard/radar/products?${p}`)
  },
  radarDecidir: (id: string, status: RadarProduto['status'], projetoId?: string) => pedir<{ id: string }>(`/api/v1/dashboard/radar/products/${id}/decisao`, { status, projetoId }),
  radarSeguir: (id: string, seguir: boolean) => pedir<{ id: string; seguindo: boolean; produtos: number; slug: string }>(`/api/v1/dashboard/radar/niches/${id}/seguir`, { seguir }),
  radarNichoAtivo: (id: string, ativo: boolean) => pedir<{ id: string }>(`/api/v1/dashboard/radar/niches/${id}/ativo`, { ativo }),
  projetos: (arquivados = false) => pedir<{ items: ResumoProjeto[] }>(`/api/v1/dashboard/projects?limit=200${arquivados ? '&arquivados=true' : ''}`).then((d) => d.items),
  arquivar: (id: string, arquivar = true) => pedir<{ id: string }>(`/api/v1/dashboard/projects/${id}/archive?arquivar=${arquivar}`, {}),
  projeto: (id: string) => pedir<DetalheProjeto>(`/api/v1/dashboard/projects/${id}`),
  criar: (b: Brief) => pedir<{ id: string; topic: string }>('/api/v1/dashboard/projects', b),
  pedirAprovacaoTema: (id: string) => pedir<{ approvalId: string }>(`/api/v1/projects/${id}/topic-approval`, {}),
  reenviarAprovacao: (id: string, aprovacao: string) =>
    pedir<{ reenviado: boolean }>(`/api/v1/dashboard/projects/${id}/approvals/${aprovacao}/reenviar`, {}),
  renovar: (id: string, aprovacao: string, revisado: boolean) =>
    pedir<{ approvalId: string }>(`/api/v1/projects/${id}/approvals/${aprovacao}/renew`, { reviewConfirmed: revisado }),
  destinosPublicacao: () => pedir<{ items: DestinoPublicacao[] }>('/api/v1/dashboard/publicacao/destinos'),
  salvarDestino: ({ code, enabled, mode, visibility }: DestinoPublicacao) =>
    pedir<void>(`/api/v1/dashboard/publicacao/destinos/${encodeURIComponent(code)}`, { enabled, mode, visibility }, 'PUT'),
  capaPostagem: async (id: string, formato: FormatoCapa, signal: AbortSignal) => {
    const r = await fetch(`/api/v1/dashboard/projects/${id}/postagem/capa/${formato}`, {
      headers: { 'X-Arara': '1' }, credentials: 'same-origin', signal,
    })
    if (r.status === 401) dispatchEvent(new Event(EVENTO_SEM_SESSAO))
    if (!r.ok) throw new ErroApi(r.status, 'Não foi possível carregar a capa.')
    return r.blob()
  },
  postagem: (id: string) => pedir<PostagemProjeto>(`/api/v1/dashboard/projects/${id}/postagem`),
  gerarLinkPostagem: (id: string) =>
    pedir<{ url: string; conversor: string }>(`/api/v1/dashboard/projects/${id}/postagem/link`, undefined, 'POST'),
  trocarLinkPostagem: (id: string, url: string, confirmo: true) =>
    pedir<PostagemProjeto['link']>(`/api/v1/dashboard/projects/${id}/postagem/link`, { url, confirmo }, 'PUT'),
  restaurarLinkPostagem: (id: string) =>
    pedir<void>(`/api/v1/dashboard/projects/${id}/postagem/link`, undefined, 'DELETE'),
  evitarPostagem: (id: string, destino: string) =>
    pedir<{ mensagem: string }>(`/api/v1/dashboard/projects/${id}/postagem/evitar`, { destino }),
  corrigirPostagem: (id: string, destino: string, tipo: 'THUMB' | 'DESCRICAO', pedido: string) =>
    pedir<{ mensagem: string }>(`/api/v1/dashboard/projects/${id}/postagem/corrigir`, { destino, tipo, pedido }),
  pedirPostagem: (id: string, destinos: string[]) =>
    pedir<{ criados: unknown[] }>(`/api/v1/dashboard/projects/${id}/postagem`, { destinos }),
  edicao: (id: string) => pedir<EdicaoEstado>(`/api/v1/dashboard/projects/${id}/edicao`),
  salvarEdicao: (id: string, edl: unknown) => pedir<{ hash: string }>(`/api/v1/dashboard/projects/${id}/edicao`, edl, 'PUT'),
  exportarEdicao: (id: string) => pedir<{ jobId: string; state: string; reaproveitado: boolean }>(`/api/v1/dashboard/projects/${id}/edicao/exportar`, {}),
  marcar: (id: string, tMs: number, texto: string, camada: 1 | 3) => pedir<{ id: string }>(`/api/v1/dashboard/projects/${id}/edicao/marcadores`, { tMs, texto, camada }),
  estadoMarcador: (id: string, m: string, estado: 'ABERTO' | 'APLICADO' | 'IGNORADO') => pedir<{ id: string }>(`/api/v1/dashboard/projects/${id}/edicao/marcadores/${m}`, { estado }, 'PUT'),
  apagarMarcador: (id: string, m: string) => pedir<{ id: string }>(`/api/v1/dashboard/projects/${id}/edicao/marcadores/${m}`, undefined, 'DELETE'),
  pedirCorrecoes: (id: string) => pedir<{ rodada: number; pedidos: number; restantes: number; approvalId: string; custo: CustoCorrecao; estado: string }>(`/api/v1/dashboard/projects/${id}/edicao/correcoes`, {}),
  videoEditado: (id: string, job: string) => `/api/v1/dashboard/projects/${id}/edicao/video?job=${job}`,
  musicas: () => pedir<{ catalogo: CatalogoEditor }>('/api/v1/dashboard/musicas').then((d) => d.catalogo),
  amostraMusica: (id: string) => `/api/v1/dashboard/musicas/${encodeURIComponent(id)}/amostra`,
  amostraEfeito: (id: string) => `/api/v1/dashboard/efeitos/${encodeURIComponent(id)}/amostra`,
  previa: (pacote: string) => `/api/v1/dashboard/packages/${pacote}/preview`,

  // ---- conta e login ----
  contas: () => pedir<{ items: ContaAdmin[] }>('/api/v1/dashboard/admin/users').then((d) => d.items),
  definirFrentes: (id: string, frentes: Frente[]) => pedir<{ id: string; frentes: Frente[] }>(`/api/v1/dashboard/admin/users/${id}/frentes`, { frentes }, 'PUT'),
  convidar: (email: string, frentes: Frente[]) => pedir<{ caminho: string; email: string; frentes: Frente[] }>('/api/v1/dashboard/admin/invites', { email, role: 'USER', frentes }),
  eu: () => pedir<Usuario>('/api/v1/me'),
  login: (email: string, senha: string) => pedir<{ etapa: 'totp'; mfaToken: string }>('/api/v1/auth/login', { email, senha }),
  totp: (mfaToken: string, codigo: string) => pedir<{ nome: string; email: string; role: string; recuperacaoRestantes: number }>('/api/v1/auth/totp', { mfaToken, codigo }),
  sair: () => pedir<{ ok: boolean }>('/api/v1/auth/logout', {}),
  convite: (codigo: string) => pedir<{ email: string; role: string }>(`/api/v1/auth/convite/${encodeURIComponent(codigo)}`),
  conviteSenha: (codigo: string, nome: string, senha: string) =>
    pedir<{ segredo: string; uri: string }>(`/api/v1/auth/convite/${encodeURIComponent(codigo)}/senha`, { nome, senha }),
  conviteAtivar: (codigo: string, totp: string) =>
    pedir<{ codigosDeRecuperacao: string[]; projetosHerdados: number }>(`/api/v1/auth/convite/${encodeURIComponent(codigo)}/ativar`, { codigo: totp }),
  trocarSenha: (atual: string, nova: string, codigo: string) => pedir<{ ok: boolean }>('/api/v1/me/senha', { atual, nova, codigo }),
  novosCodigos: (senha: string, codigo: string) => pedir<{ codigosDeRecuperacao: string[] }>('/api/v1/me/recuperacao', { senha, codigo }),
  sessoes: () => pedir<{ items: SessaoInfo[] }>('/api/v1/me/sessoes').then((d) => d.items),
  encerrarSessao: (id: string) => pedir<{ ok: boolean }>(`/api/v1/me/sessoes/${id}`, undefined, 'DELETE'),
}
