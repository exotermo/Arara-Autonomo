import type { ItemIntegracao } from './api'

const ERROS: Record<string, string> = {
  negado: 'Você cancelou a autorização. Nada foi conectado.',
  permissao: 'Faltou autorizar a postagem de vídeos. Conecte novamente e marque essa permissão.',
  expirado: 'A tentativa expirou. Tente conectar novamente.',
  invalido: 'Não foi possível concluir a conexão. Tente de novo.',
  falha: 'O provedor não respondeu como esperado. Tente de novo em instantes.',
}

export function retornoOAuth(params: URLSearchParams, itens: ItemIntegracao[]) {
  const erro = params.get('erro')
  const slug = erro ? params.get('provedor') : params.get('conectado')
  const item = itens.find(i => i.tipo === 'oauth' && i.slug === slug)
  if (!item && !erro) return
  const nome = item?.nome ?? 'Integração'
  if (erro) return { erro: true, texto: `${nome} — ${Object.hasOwn(ERROS, erro) ? ERROS[erro] : ERROS.invalido}` }
  if (item?.conectado) return { erro: false, texto: `Conexão com ${nome} concluída.` }
}

export function estadoIntegracao(i: ItemIntegracao) {
  if (i.tipo === 'assistido') return 'Assistido'
  if (!i.configurado) return 'Aguardando configuração'
  if (i.status === 'REVOGADA') return 'Acesso revogado'
  if (!i.conectado) return 'Não conectado'
  if (i.tipo === 'oauth' && i.faltando?.length) return 'Falta permissão'
  return 'Conectado'
}

export function permiteDrive(itens: ItemIntegracao[]) {
  return itens.some(i => i.tipo === 'oauth' && i.provider === 'GOOGLE' && i.conectado
    && i.status !== 'REVOGADA' && !i.faltando?.includes('entregar no Drive'))
}
