import type { ConfigPiloto, Frente } from './api'

export function podeUsarPiloto(frentes: Frente[]) {
  return frentes.includes('RADAR') && frentes.includes('VIDEO3D')
}

export function dataPreparo(dia?: string | null) {
  // O dia da busca é uma data de calendário, sem conversão de fuso.
  const data = dia?.match(/^\d{4}-(\d{2})-(\d{2})(?:T|$)/)
  return data ? `${data[2]}/${data[1]}` : null
}

export function alterarPiloto(atual: ConfigPiloto, mudanca: Partial<ConfigPiloto>): ConfigPiloto {
  return {
    ativo: mudanca.ativo ?? atual.ativo,
    videosPorDia: mudanca.videosPorDia ?? atual.videosPorDia,
  }
}
