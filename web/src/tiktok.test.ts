import type { EnvioTikTok } from './api'
import { expect, it } from 'vitest'
import { rotuloEnvio, ultimosEnvios } from './tiktok'
import { lerRota } from './rota'

it('abre a lista de vídeos pela biblioteca', () => {
  expect(lerRota('#/arquivos/tiktok')).toEqual({ pagina: 'tiktok' })
})

it('descreve todos os estados de envio', () => {
  expect(rotuloEnvio).toEqual({
    ENVIANDO: 'Enviando', PROCESSANDO: 'Processando', NA_CAIXA: 'Na caixa do TikTok',
    PUBLICADO: 'Publicado', FALHOU: 'Falhou',
  })
})

it('seleciona o envio mais recente de cada arquivo independentemente da ordem e do fuso', () => {
  const antigo = { id: '1', fileId: 'a', estado: 'PUBLICADO' as const, erro: null, criadoEm: '2026-05-01T12:00:00Z', projeto: 'Teste' }
  const recente = { ...antigo, id: '2', estado: 'FALHOU' as const, criadoEm: '2026-05-01T10:00:00-03:00' }
  const outro = { ...antigo, id: '3', fileId: 'b' }
  for (const lista of [[antigo, outro, recente], [recente, outro, antigo]]) {
    expect(ultimosEnvios(lista)).toEqual(new Map<string, EnvioTikTok>([['a', recente], ['b', outro]]))
  }
  expect(ultimosEnvios([]).size).toBe(0)
})
