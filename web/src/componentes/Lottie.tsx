import { useEffect, useEffectEvent, useRef } from 'react'

type Props = {
  src: object
  loop?: boolean
  autoplay?: boolean
  aoTerminar?: () => void
  className?: string
}

export function Lottie({ src, loop = false, autoplay = true, aoTerminar, className = '' }: Props) {
  const alvo = useRef<HTMLSpanElement>(null)
  const terminar = useEffectEvent(() => aoTerminar?.())
  useEffect(() => {
    const container = alvo.current!
    let cancelado = false
    let limpar: (() => void) | undefined
    void import('lottie-web/build/player/lottie_light').then(({ default: lottie }) => {
      if (cancelado) return
      const reduzir = matchMedia('(prefers-reduced-motion: reduce)')
      const player = lottie.loadAnimation({
        container, renderer: 'svg', animationData: structuredClone(src), loop, autoplay: false,
      })
      const ajustar = () => {
        if (reduzir.matches) player.goToAndStop(player.totalFrames - 1, true)
        else if (autoplay) player.goToAndPlay(0, true)
        else player.goToAndStop(0, true)
      }
      player.addEventListener('complete', () => terminar())
      reduzir.addEventListener('change', ajustar)
      ajustar()
      limpar = () => {
        reduzir.removeEventListener('change', ajustar)
        player.destroy()
      }
    }).catch(() => { /* O texto de cada estado continua disponível sem o SVG. */ })
    return () => { cancelado = true; limpar?.() }
  }, [src, loop, autoplay])
  return <span ref={alvo} className={`lottie ${className}`} aria-hidden="true" />
}
