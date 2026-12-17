import { useCallback, useEffect, useRef, useState } from 'react'
import { estadoNoTempo, type EstadoVisual, type Item } from '../editor'

const NEUTRO: EstadoVisual = { corteAte: null, velocidade: 1, zoom: 1, tremX: 0, tremY: 0, flash: 0, textos: [], legenda: true }
export type ModoVideo = 'original' | 'montado'

/** Controle do vídeo: o cursor da timeline segue o vídeo real; cortes e velocidade são aplicados enquanto toca. */
export function usePlayer(itens: Item[], modo: ModoVideo, pronto = true) {
  const ref = useRef<HTMLVideoElement>(null)
  const palco = useRef<HTMLDivElement>(null)
  const itensRef = useRef(itens); itensRef.current = itens
  const [tv, setTv] = useState(0)          // tempo do arquivo que está tocando
  const [t, setT] = useState(0)            // tempo na linha do tempo original (só no modo original)
  const [tocando, setTocando] = useState(false)
  const [duracaoVideo, setDuracaoVideo] = useState(0)
  const [cheia, setCheia] = useState(false)

  const sync = useCallback(() => {
    const v = ref.current
    if (!v) return
    setTv((p) => (Math.abs(p - v.currentTime) > 0.02 ? v.currentTime : p))
    if (modo === 'original') setT((p) => (Math.abs(p - v.currentTime) > 0.02 ? v.currentTime : p))
  }, [modo])

  useEffect(() => {
    const v = ref.current
    if (!v) return
    const meta = () => { setDuracaoVideo(v.duration || 0); sync() }
    const play = () => setTocando(true), pause = () => setTocando(false)
    for (const e of ['seeked', 'timeupdate', 'loadedmetadata']) v.addEventListener(e, e === 'loadedmetadata' ? meta : sync)
    v.addEventListener('play', play); v.addEventListener('pause', pause); v.addEventListener('ended', pause)
    return () => {
      for (const e of ['seeked', 'timeupdate', 'loadedmetadata']) v.removeEventListener(e, e === 'loadedmetadata' ? meta : sync)
      v.removeEventListener('play', play); v.removeEventListener('pause', pause); v.removeEventListener('ended', pause)
    }
  }, [sync, pronto])   // `pronto`: o <video> só existe depois que o editor carrega; religa os eventos quando ele aparece

  // Só gasta quadro de animação enquanto toca (parado, os eventos do vídeo bastam).
  useEffect(() => {
    if (!tocando) return
    let q = 0
    const laco = () => {
      const v = ref.current
      if (v) {
        if (modo === 'original') {
          const e = estadoNoTempo(itensRef.current, v.currentTime)
          if (e.corteAte != null) v.currentTime = Math.min(e.corteAte, v.duration || e.corteAte)
          if (v.playbackRate !== e.velocidade) v.playbackRate = e.velocidade
        } else if (v.playbackRate !== 1) v.playbackRate = 1
        sync()
      }
      q = requestAnimationFrame(laco)
    }
    q = requestAnimationFrame(laco)
    return () => cancelAnimationFrame(q)
  }, [tocando, modo, sync])

  useEffect(() => { const v = ref.current; if (v && modo === 'montado') v.playbackRate = 1 }, [modo])
  useEffect(() => {
    const f = () => setCheia(document.fullscreenElement === palco.current)
    document.addEventListener('fullscreenchange', f)
    return () => document.removeEventListener('fullscreenchange', f)
  }, [])

  const seek = (s: number) => {
    const v = ref.current
    const alvo = Math.max(0, Math.min(s, (v?.duration || Infinity)))
    if (v) v.currentTime = alvo
    setTv(alvo); if (modo === 'original') setT(alvo)
  }
  const alternar = () => { const v = ref.current; if (v) void (v.paused ? v.play() : v.pause()) }
  const telaCheia = () => { const p = palco.current; if (!p) return; if (document.fullscreenElement) void document.exitFullscreen(); else void p.requestFullscreen?.() }
  const vis = modo === 'original' ? estadoNoTempo(itens, t) : NEUTRO
  return { ref, palco, t, tv, tocando, duracaoVideo, cheia, seek, alternar, telaCheia, vis }
}
export type Player = ReturnType<typeof usePlayer>
