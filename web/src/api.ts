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
}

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

async function pedir<T>(caminho: string, corpo?: unknown): Promise<T> {
  const r = await fetch(caminho, {
    method: corpo === undefined ? 'GET' : 'POST',
    headers: corpo === undefined ? {} : { 'Content-Type': 'application/json' },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  })
  const texto = await r.text()
  const dados = texto ? JSON.parse(texto) : null
  if (!r.ok) {
    const msg = (dados && (dados.message || dados.detail || dados.error)) || `HTTP ${r.status}`
    throw new ErroApi(r.status, r.status === 401 ? 'API recusou o token (confira ARARA_API_TOKEN no servidor do painel)' : msg)
  }
  return dados as T
}

export const api = {
  projetos: (arquivados = false) => pedir<{ items: ResumoProjeto[] }>(`/api/v1/dashboard/projects?limit=200${arquivados ? '&arquivados=true' : ''}`).then((d) => d.items),
  arquivar: (id: string, arquivar = true) => pedir<{ id: string }>(`/api/v1/dashboard/projects/${id}/archive?arquivar=${arquivar}`, {}),
  projeto: (id: string) => pedir<DetalheProjeto>(`/api/v1/dashboard/projects/${id}`),
  criar: (b: Brief) => pedir<{ id: string; topic: string }>('/api/v1/dashboard/projects', b),
  pedirAprovacaoTema: (id: string) => pedir<{ approvalId: string }>(`/api/v1/projects/${id}/topic-approval`, {}),
  renovar: (id: string, aprovacao: string, revisado: boolean) =>
    pedir<{ approvalId: string }>(`/api/v1/projects/${id}/approvals/${aprovacao}/renew`, { reviewConfirmed: revisado }),
  previa: (pacote: string) => `/api/v1/dashboard/packages/${pacote}/preview`,
}
