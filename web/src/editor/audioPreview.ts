import { useEffect, useRef, useState } from 'react'
import { api, type CatalogoEditor, type Midia } from '../api'
import { segmentos, type Item } from '../editor'
import type { Player } from './usePlayer'

export const dbParaLinear = (db: number) => Math.pow(10, db / 20)
export const emFala = (fala: [number, number][], t: number) => fala.some(([a, b]) => t >= a && t < b)

/** Tempo na linha do tempo editada (depois dos cortes e das velocidades) que corresponde ao instante `t` do vídeo original. */
export function tempoEditado(itens: Item[], dur: number, t: number): number {
  let s = 0
  for (const [a, b, f] of segmentos(itens, dur)) {
    if (t <= a) break
    s += (Math.min(b, t) - a) / f
  }
  return s
}

/** Volume da música na prévia: ganho do item, abaixado enquanto há fala se o ducking estiver ligado (aproximação do servidor). */
export const volumeMusica = (ganhoDb: number, ducking: boolean, falando: boolean) =>
  Math.min(1, dbParaLinear(ganhoDb) * (ducking && falando ? 0.3 : 1))

/**
 * Prévia de áudio da música e dos efeitos, sincronizada com o <video> (o vídeo de 360p já traz a narração).
 * É uma aproximação: o servidor aplica o ducking de verdade e equilibra o volume final (−16 LUFS) ao montar.
 */
export function usePreviaAudio(opts: { itens: Item[]; midia: Midia | null; catalogo: CatalogoEditor | null; pl: Player; dur: number; ativo: boolean }) {
  const { itens, midia, catalogo, pl, dur, ativo } = opts
  const ref = useRef({ itens, midia, dur }); ref.current = { itens, midia, dur }
  const musica = itens.find((i) => i.tipo === 'musica')
  const faixa = musica?.faixa && catalogo?.musicas.some((m) => m.id === musica.faixa) ? musica.faixa : null
  const el = useRef<HTMLAudioElement | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    if (!faixa) { el.current = null; return }
    const a = new Audio(api.amostraMusica(faixa))
    a.loop = true; a.preload = 'auto'; a.volume = 0
    a.addEventListener('error', () => setErro('Não consegui carregar a amostra desta música. Ela ainda pode não ter sido preparada pelo servidor.'))
    a.addEventListener('canplay', () => setErro(null))
    el.current = a
    return () => { a.pause(); el.current = null }
  }, [faixa])

  useEffect(() => {
    if (!ativo || !pl.tocando) { el.current?.pause(); return }
    let q = 0
    let ultimo = pl.ref.current?.currentTime ?? 0
    let vol = 0
    const laco = () => {
      const v = pl.ref.current
      if (v) {
        const { itens: its, midia: md, dur: d } = ref.current
        const t = v.currentTime
        const m = its.find((i) => i.tipo === 'musica')
        const a = el.current
        if (m && a) {
          const ini = m.inicio ?? 0, fim = m.fim ?? d
          if (t >= ini && t < fim) {
            const pos = Math.max(0, tempoEditado(its, d, t) - tempoEditado(its, d, ini))
            const alvo = Number.isFinite(a.duration) && a.duration > 0 ? pos % a.duration : pos
            if (a.paused) { a.currentTime = alvo; void a.play().catch(() => undefined) }
            else if (Math.abs(a.currentTime - alvo) > 0.35) a.currentTime = alvo
            vol += (volumeMusica(m.ganho_db ?? -18, m.ducking !== false, emFala(md?.fala ?? [], t)) - vol) * 0.2
            a.volume = Math.max(0, Math.min(1, vol))
          } else if (!a.paused) a.pause()
        }
        for (const s of its) {   // efeitos: toca quando a agulha passa pelo instante (não em saltos)
          if (s.tipo === 'sfx' && s.efeito && s.em != null && ultimo < s.em && s.em <= t && t - ultimo < 0.5) {
            const x = new Audio(api.amostraEfeito(s.efeito))
            x.volume = Math.min(1, dbParaLinear(s.ganho_db ?? -6))
            void x.play().catch(() => undefined)
          }
        }
        ultimo = t
      }
      q = requestAnimationFrame(laco)
    }
    q = requestAnimationFrame(laco)
    return () => { cancelAnimationFrame(q); el.current?.pause() }
  }, [ativo, pl.tocando, pl.ref])

  return { erro, temMusica: !!faixa }
}
