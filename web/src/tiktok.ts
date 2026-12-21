import type { EnvioTikTok, EstadoEnvio } from './api'

export const rotuloEnvio: Record<EstadoEnvio, string> = {
  ENVIANDO: 'Enviando',
  PROCESSANDO: 'Processando',
  NA_CAIXA: 'Na caixa do TikTok',
  PUBLICADO: 'Publicado',
  FALHOU: 'Falhou',
}

export function ultimosEnvios(envios: EnvioTikTok[]) {
  const porArquivo = new Map<string, EnvioTikTok>()
  for (const envio of envios) {
    const anterior = porArquivo.get(envio.fileId)
    if (!anterior || Date.parse(envio.criadoEm) > Date.parse(anterior.criadoEm)) {
      porArquivo.set(envio.fileId, envio)
    }
  }
  return porArquivo
}
