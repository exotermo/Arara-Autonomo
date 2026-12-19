import type { RadarAgenda, RadarProduto } from './api'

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

export const intervaloAgenda = (a: RadarAgenda | null) => a?.rodandoDesde || a?.pedirAgora ? 15000 : 60000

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
