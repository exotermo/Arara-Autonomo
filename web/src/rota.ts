import { useEffect, useState } from 'react'

// Rotas por hash: #/ (painel), #/novo (assistente), #/projeto/<id>.
export type Rota = { pagina: 'painel' } | { pagina: 'novo' } | { pagina: 'projeto'; id: string }

export function lerRota(hash: string): Rota {
  const m = hash.match(/^#\/projeto\/([0-9a-f-]{36})$/)
  if (m) return { pagina: 'projeto', id: m[1] }
  if (hash === '#/novo') return { pagina: 'novo' }
  return { pagina: 'painel' }
}

export function useRota(): Rota {
  const [rota, setRota] = useState(() => lerRota(location.hash))
  useEffect(() => {
    const f = () => { setRota(lerRota(location.hash)); window.scrollTo(0, 0) }
    addEventListener('hashchange', f)
    return () => removeEventListener('hashchange', f)
  }, [])
  return rota
}

export const ir = (hash: string) => { location.hash = hash }

/** Repete `carregar` a cada `ms` enquanto a aba está visível. */
export function useSondagem<T>(carregar: () => Promise<T>, ms: number, deps: unknown[]) {
  const [dados, setDados] = useState<T | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  useEffect(() => {
    let vivo = true
    const tick = () => {
      if (document.hidden) return
      carregar().then((d) => { if (vivo) { setDados(d); setErro(null) } })
        .catch((e: Error) => { if (vivo) setErro(e.message) })
    }
    tick()
    const t = setInterval(tick, ms)
    return () => { vivo = false; clearInterval(t) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return { dados, erro }
}
