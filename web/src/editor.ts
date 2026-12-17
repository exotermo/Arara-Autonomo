// Lógica pura do editor de vídeo (marco 094): itens da EDL, mapa de tempo, estado visual no instante t, histórico.
// O servidor (EdlValidador/edl.py) é quem manda; aqui só evitamos montar coisa que ele vai recusar.

export type TipoItem = 'corte' | 'velocidade' | 'zoom' | 'tremida' | 'flash' | 'musica' | 'sfx' | 'texto' | 'legenda_estilo'
export interface Item {
  id: string
  tipo: TipoItem
  de?: number; ate?: number; em?: number; dur?: number
  fator?: number; intensidade?: number; forca?: number
  efeito?: string; ganho_db?: number
  faixa?: string; inicio?: number; fim?: number | null; ducking?: boolean
  texto?: string; pos?: 'topo' | 'centro' | 'base'; tamanho?: number
  ligada?: boolean
}
export interface Edl { versao: 1; itens: Item[] }

export const EFEITOS = ['impacto', 'ploc', 'bonk', 'boing', 'whoosh'] as const
export const ROTULO: Record<TipoItem, string> = {
  corte: 'Corte', velocidade: 'Velocidade', zoom: 'Zoom', tremida: 'Tremida', flash: 'Flash',
  musica: 'Música', sfx: 'Efeito', texto: 'Texto', legenda_estilo: 'Legenda',
}
/** Faixa (linha) de cada tipo na timeline. */
export const FAIXA: Record<TipoItem, 'camera' | 'ritmo' | 'audio' | 'texto'> = {
  zoom: 'camera', tremida: 'camera', flash: 'camera', corte: 'ritmo', velocidade: 'ritmo', musica: 'audio', sfx: 'audio', texto: 'texto', legenda_estilo: 'texto',
}
export const TEM_INTERVALO = (t: TipoItem) => ['corte', 'velocidade', 'zoom', 'tremida', 'texto'].includes(t)

const arred = (x: number) => Math.round(x * 100) / 100
export const limitar = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x))

export function novoId(itens: Item[]): string {
  let n = itens.length + 1
  while (itens.some((i) => i.id === `i${n}`)) n++
  return `i${n}`
}

/** Item novo no instante `t`, já dentro dos limites que a API aceita. */
export function novoItem(tipo: TipoItem, t: number, dur: number, itens: Item[], faixa?: string): Item {
  const id = novoId(itens)
  const ini = limitar(arred(t), 0, Math.max(0, dur - 0.5))
  const fim = (d: number) => arred(Math.min(dur, ini + d))
  switch (tipo) {
    case 'corte': return { id, tipo, de: ini, ate: fim(1) }
    case 'velocidade': return { id, tipo, de: ini, ate: fim(2), fator: 1.5 }
    case 'zoom': return { id, tipo, de: ini, ate: fim(1.5), intensidade: 1.25 }
    case 'tremida': return { id, tipo, de: ini, ate: fim(0.6), forca: 5 }
    case 'flash': return { id, tipo, em: ini, dur: 0.12 }
    case 'sfx': return { id, tipo, efeito: 'impacto', em: ini, ganho_db: -6 }
    case 'texto': return { id, tipo, texto: 'TEXTO', de: ini, ate: fim(2.5), pos: 'topo', tamanho: 80 }
    case 'musica': return { id, tipo, faixa: faixa ?? '', inicio: 0, fim: null, ganho_db: -18, ducking: true }
    case 'legenda_estilo': return { id, tipo, ligada: false }
  }
}

export function inicioFim(i: Item, dur: number): [number, number] {
  if (i.tipo === 'flash') return [i.em ?? 0, Math.min(dur, (i.em ?? 0) + Math.max(0.3, i.dur ?? 0.12))]
  if (i.tipo === 'sfx') return [i.em ?? 0, Math.min(dur, (i.em ?? 0) + 0.6)]
  if (i.tipo === 'musica') return [i.inicio ?? 0, i.fim ?? dur]
  if (i.tipo === 'legenda_estilo') return [0, dur]
  return [i.de ?? 0, i.ate ?? 0]
}

/** Move o item inteiro por `dt` segundos, sem sair de [0, dur]. */
export function mover(i: Item, dt: number, dur: number): Item {
  const [a, b] = inicioFim(i, dur)
  const largura = b - a
  const novo = limitar(a + dt, 0, Math.max(0, dur - (TEM_INTERVALO(i.tipo) ? largura : 0)))
  switch (i.tipo) {
    case 'flash': case 'sfx': return { ...i, em: arred(limitar(novo, 0, dur)) }
    case 'musica': return { ...i, inicio: arred(novo), fim: i.fim == null ? null : arred(novo + largura) }
    case 'legenda_estilo': return i
    default: return { ...i, de: arred(novo), ate: arred(novo + largura) }
  }
}

/** Puxa a borda esquerda ou direita de um item com intervalo. */
export function aparar(i: Item, borda: 'esq' | 'dir', t: number, dur: number, minimo = 0.3): Item {
  if (i.tipo === 'musica') {
    return borda === 'esq' ? { ...i, inicio: arred(limitar(t, 0, (i.fim ?? dur) - 1)) } : { ...i, fim: arred(limitar(t, (i.inicio ?? 0) + 1, dur)) }
  }
  if (!TEM_INTERVALO(i.tipo)) return i
  const de = i.de ?? 0, ate = i.ate ?? 0
  return borda === 'esq' ? { ...i, de: arred(limitar(t, 0, ate - minimo)) } : { ...i, ate: arred(limitar(t, de + minimo, dur)) }
}

/** Segmentos que sobram do vídeo depois dos cortes e das velocidades (espelho de edl.segmentos). */
export function segmentos(itens: Item[], dur: number): [number, number, number][] {
  const cortes = itens.filter((i) => i.tipo === 'corte').map((i) => [i.de ?? 0, i.ate ?? 0] as const)
  const vels = itens.filter((i) => i.tipo === 'velocidade').map((i) => [i.de ?? 0, i.ate ?? 0, i.fator ?? 1] as const)
  const pontos = new Set<number>([0, dur])
  for (const [a, b] of cortes) { pontos.add(a); pontos.add(b) }
  for (const [a, b] of vels) { pontos.add(a); pontos.add(b) }
  const ord = [...pontos].filter((p) => p >= 0 && p <= dur).sort((x, y) => x - y)
  const seg: [number, number, number][] = []
  for (let k = 0; k + 1 < ord.length; k++) {
    const a = ord[k], b = ord[k + 1]
    if (b - a < 1e-6) continue
    const meio = (a + b) / 2
    if (cortes.some(([c0, c1]) => c0 <= meio && meio < c1)) continue
    seg.push([a, b, vels.find(([v0, v1]) => v0 <= meio && meio < v1)?.[2] ?? 1])
  }
  return seg
}

export const duracaoEditada = (itens: Item[], dur: number) => segmentos(itens, dur).reduce((s, [a, b, f]) => s + (b - a) / f, 0)

export interface EstadoVisual {
  corteAte: number | null
  velocidade: number
  zoom: number
  tremX: number
  tremY: number
  flash: number
  textos: { texto: string; pos: 'topo' | 'centro' | 'base'; tamanho: number }[]
  legenda: boolean
}

const rampa = (t: number, a: number, b: number, d = 0.25) => {
  const dd = Math.min(d, (b - a) / 2)
  return dd <= 0 ? 1 : limitar(Math.min((t - a) / dd, (b - t) / dd), 0, 1)
}

/** O que a prévia do navegador mostra no instante `t` (tempo original do vídeo). */
export function estadoNoTempo(itens: Item[], t: number): EstadoVisual {
  const e: EstadoVisual = { corteAte: null, velocidade: 1, zoom: 1, tremX: 0, tremY: 0, flash: 0, textos: [], legenda: true }
  for (const i of itens) {
    const dentro = i.de != null && i.ate != null && t >= i.de && t < i.ate
    if (i.tipo === 'corte' && dentro) e.corteAte = i.ate ?? null
    else if (i.tipo === 'velocidade' && dentro) e.velocidade = i.fator ?? 1
    else if (i.tipo === 'zoom' && dentro) e.zoom += ((i.intensidade ?? 1) - 1) * rampa(t, i.de!, i.ate!)
    else if (i.tipo === 'tremida' && dentro) {
      const f = i.forca ?? 5
      e.zoom += 0.012 * f + 0.02
      const amp = (3 + f * 2.2) / 720            // fração da largura, como no ffmpeg
      e.tremX += amp * Math.sin(t * 61); e.tremY += amp * Math.cos(t * 47)
    } else if (i.tipo === 'flash' && i.em != null && t >= i.em && t < i.em + (i.dur ?? 0.12)) e.flash = 0.85
    else if (i.tipo === 'texto' && dentro) e.textos.push({ texto: i.texto ?? '', pos: i.pos ?? 'topo', tamanho: i.tamanho ?? 80 })
    else if (i.tipo === 'legenda_estilo' && i.ligada === false) e.legenda = false
  }
  return e
}

/** Pacote retenção: gancho de texto, abertura com impacto, pulsos de zoom a cada ~6 s e música (se houver catálogo). Grátis, sem IA. */
export function pacoteRetencao(dur: number, faixa?: string): Item[] {
  const itens: Item[] = []
  const add = (tipo: TipoItem, t: number, fn?: (i: Item) => Item) => {
    const base = novoItem(tipo, t, dur, itens, faixa)
    itens.push(fn ? fn(base) : base)
  }
  add('texto', 0, (i) => ({ ...i, texto: 'ESPERA ATÉ O FINAL', de: 0, ate: Math.min(2.5, dur), tamanho: 76 }))
  add('flash', 0.05)
  add('sfx', 0.05, (i) => ({ ...i, efeito: 'impacto' }))
  for (let t = 5; t < dur - 3; t += 6) {
    add('zoom', t, (i) => ({ ...i, de: arred(t), ate: arred(Math.min(dur, t + 1.2)), intensidade: 1.22 }))
    add('sfx', t, (i) => ({ ...i, efeito: 'whoosh', ganho_db: -10 }))
  }
  if (faixa) add('musica', 0)
  return itens.slice(0, 60)
}

/** Histórico de desfazer/refazer sobre a lista de itens. */
export class Historico {
  private passado: Item[][] = []
  private futuro: Item[][] = []
  constructor(public atual: Item[]) {}
  aplicar(novo: Item[]) { this.passado.push(this.atual); if (this.passado.length > 100) this.passado.shift(); this.atual = novo; this.futuro = [] }
  desfazer(): boolean { const p = this.passado.pop(); if (!p) return false; this.futuro.push(this.atual); this.atual = p; return true }
  refazer(): boolean { const f = this.futuro.pop(); if (!f) return false; this.passado.push(this.atual); this.atual = f; return true }
  get podeDesfazer() { return this.passado.length > 0 }
  get podeRefazer() { return this.futuro.length > 0 }
}

export const fmt = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`
