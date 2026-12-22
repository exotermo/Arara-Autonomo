import type { ConfigIdeiasRadar, FiltrosRadar, LojaRadar, ProgressoRadar, RadarAgenda, RadarNicho, RadarProduto } from './api'

export const fontesRadar: Record<string, string> = {
  amazon_br: 'Amazon (mais vendidos, novidades, em alta)',
  shopee_feed: 'Shopee: feed de produtos',
  shopee_api: 'Shopee: API de afiliados (comissão real)',
  mercado_livre_api: 'Mercado Livre: API',
  google_trends: 'Google Trends',
  youtube: 'YouTube',
}

export const dicaAmazon = 'Estimativa pela tabela pública de comissões da Amazon por categoria. A Amazon decide a categoria real do item.'

type Comissao = Pick<RadarProduto, 'marketplace' | 'comissaoValor' | 'comissaoPct' | 'comissaoOrigem'>
export function comissaoRadar(p: Comissao) {
  if (p.comissaoValor == null || !p.comissaoOrigem) {
    return { tipo: 'ausente', texto: p.marketplace === 'SHOPEE'
      ? 'Comissão: aparece quando a API da Shopee for liberada' : 'Comissão desconhecida' }
  }
  const estimada = p.comissaoOrigem === 'TABELA'
  const valor = p.comissaoValor.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  const pct = p.comissaoPct == null ? '' : ` (${p.comissaoPct.toLocaleString('pt-BR')}%)`
  return { tipo: estimada ? 'estimada' : 'real', texto: `💰 ${estimada ? '≈' : 'Você ganha'} R$ ${valor}${pct}` }
}

export function validarHorarios(horarios: string[]) {
  if (!horarios.length || horarios.length > 6) return 'Escolha de 1 a 6 horários.'
  if (horarios.some(h => !/^([01]\d|2[0-3]):[0-5]\d$/.test(h))) return 'Informe um horário válido no formato HH:MM.'
  if (new Set(horarios).size !== horarios.length) return 'Este horário já foi adicionado.'
  return null
}

export const intervaloAgenda = (a: RadarAgenda | null) => a?.rodandoDesde ? 10000 : a?.pedirAgora ? 15000 : 60000

const zona = 'America/Sao_Paulo'
const hora = (data: string) => new Date(data).toLocaleTimeString('pt-BR', { timeZone: zona, hour: '2-digit', minute: '2-digit' })
const dia = (data: string) => new Date(data).toLocaleDateString('pt-BR', { timeZone: zona, day: '2-digit', month: '2-digit' })
const dataHora = (data: string) => dia(data) + ' ' + hora(data)

export function statusAgenda(a: RadarAgenda) {
  if (a.rodandoDesde) return ['Rodando desde ' + hora(a.rodandoDesde)]
  const inicio = a.ultimaInicio
  const fim = a.ultimaFim
  let ultima = inicio ? 'Última: ' + dataHora(inicio) : 'Nenhuma busca concluída'
  if (inicio && fim) ultima += ' a ' + (dia(inicio) === dia(fim) ? hora(fim) : dataHora(fim))
  if (a.ultimaStatus) ultima += ' · ' + a.ultimaStatus
  const proxima = a.ativo && a.proxima ? 'Próxima: ' + dataHora(a.proxima) : 'Sem busca agendada'
  return a.pedirAgora ? ['Busca solicitada', ultima, proxima] : [ultima, proxima]
}

export const lojasRadar: Record<LojaRadar, string> = {
  SHOPEE: 'Shopee', AMAZON: 'Amazon', MERCADO_LIVRE: 'Mercado Livre',
}

export function padraoRadar(lojas: LojaRadar[]): FiltrosRadar {
  return { lojas, nichos: [], precoMin: null, precoMax: null, comissaoMinPct: null, achadosPorDia: 3 }
}

export function alternarLoja(lojas: LojaRadar[], loja: LojaRadar) {
  if (!lojas.includes(loja)) return [...lojas, loja]
  return lojas.length === 1 ? lojas : lojas.filter(l => l !== loja)
}

export function validarPreferencias(p: FiltrosRadar) {
  if (!p.lojas.length) return 'Escolha pelo menos uma loja.'
  if (p.nichos.length > 30) return 'Selecione no máximo 30 nichos.'
  if (p.precoMin != null && !(p.precoMin >= 0)) return 'Informe um preço mínimo válido, a partir de R$ 0.'
  if (p.precoMax != null && !(p.precoMax > 0)) return 'Informe um preço máximo maior que R$ 0.'
  if (p.precoMin != null && p.precoMax != null && p.precoMin > p.precoMax) return 'O preço mínimo não pode passar do máximo.'
  if (p.comissaoMinPct != null && !(p.comissaoMinPct >= 0 && p.comissaoMinPct <= 100)) return 'Informe uma comissão de 0 a 100%.'
  if (!Number.isInteger(p.achadosPorDia) || p.achadosPorDia < 0 || p.achadosPorDia > 10) return 'Escolha de 0 a 10 achados por dia.'
  return null
}

export function temFiltroAtivo(p: FiltrosRadar) {
  return p.lojas.length < Object.keys(lojasRadar).length || p.nichos.length > 0 ||
    p.precoMin != null || p.precoMax != null || p.comissaoMinPct != null
}

const reais = (n: number) => 'R$ ' + n.toLocaleString('pt-BR', { minimumFractionDigits: Number.isInteger(n) ? 0 : 2, maximumFractionDigits: 2 })

export function resumoPreferencias(p: FiltrosRadar, nichos: RadarNicho[] = []) {
  const partes = [p.lojas.length === Object.keys(lojasRadar).length ? 'Todas as lojas' : p.lojas.map(l => lojasRadar[l]).join(', ')]
  if (p.nichos.length > 2) partes.push(p.nichos.length + ' nichos')
  else if (p.nichos.length) partes.push(p.nichos.map(slug => nichos.find(n => n.slug === slug)?.nome ?? slug).join(', '))
  if (p.precoMin != null && p.precoMax != null) partes.push(reais(p.precoMin) + ' a ' + reais(p.precoMax))
  else if (p.precoMin != null) partes.push('a partir de ' + reais(p.precoMin))
  else if (p.precoMax != null) partes.push('até ' + reais(p.precoMax))
  if (p.comissaoMinPct != null) partes.push('comissão ≥ ' + p.comissaoMinPct.toLocaleString('pt-BR') + '%')
  return partes.join(' · ')
}

const nomesEtapas: Record<string, string> = {
  ...fontesRadar, semear: 'Preparando nichos', sugerir: 'Escolhendo os melhores',
}

export function textoEtapa(p: ProgressoRadar) {
  return p.etapa == null ? 'Finalizando' : `Etapa ${p.indice} de ${p.total}: ${nomesEtapas[p.etapa] ?? p.etapa}`
}

export function etapasColeta(fontes: string[], progresso: ProgressoRadar | null) {
  if (!progresso) return []
  return ['semear', ...fontes, 'sugerir'].map(id => {
    const passo = progresso.passos[id]
    return {
      id, nome: nomesEtapas[id] ?? id,
      status: id === progresso.etapa ? 'ATUAL' as const : passo?.status ?? 'PENDENTE' as const,
      segundos: passo?.s, motivo: passo?.motivo,
    }
  })
}

export function totalAtualizados(contadores: RadarAgenda['atualizadosPorLoja']) {
  return (contadores.AMAZON ?? 0) + (contadores.SHOPEE ?? 0) + (contadores.MERCADO_LIVRE ?? 0)
}

export function duracaoEtapa(segundos: number) {
  const s = Math.round(segundos)
  return s < 60 ? s + ' s' : Math.floor(s / 60) + ' min' + (s % 60 ? ' ' + (s % 60) + ' s' : '')
}

export function tempoDecorrido(inicio: string, agora = Date.now()) {
  const minutos = Math.floor((agora - Date.parse(inicio)) / 60000)
  return minutos > 0 ? 'há ' + minutos + ' min' : 'há menos de 1 min'
}

export const limitesIdeias = { produtos: 30, tom: 200, orientacoes: 1000 }

export function configIdeias({ ativo, maxPorRodada, modelo, tom, orientacoes }: ConfigIdeiasRadar) {
  return { ativo, maxPorRodada, modelo, tom, orientacoes }
}

export function validarIdeias({ maxPorRodada, tom, orientacoes }: ConfigIdeiasRadar) {
  if (!Number.isInteger(maxPorRodada) || maxPorRodada < 1 || maxPorRodada > limitesIdeias.produtos) {
    return 'Informe um número inteiro de 1 a 30 produtos por busca.'
  }
  if (tom.length > limitesIdeias.tom) return 'O tom do vídeo deve ter até 200 caracteres.'
  if (orientacoes.length > limitesIdeias.orientacoes) return 'As orientações devem ter até 1000 caracteres.'
}
