import { flushSync } from 'react-dom'
import { useEffect, useState } from 'react'

// Rotas por hash. As três frentes do produto têm página própria:
//   #/            Início
//   #/projeto/<id>/editor  editor de vídeo em tela cheia
//   #/estudio     frente 1: roteiro → vídeo 3D (lista de projetos)   · #/novo (assistente) · #/projeto/<id>
//   #/link        frente 2: vídeo + link de venda + postagem
//   #/radar       frente 3: produtos em alta
//   #/presets     biblioteca de presets · #/integracoes redes sociais · #/conta perfil e segurança
//   #/entrar      login com 2FA · #/convite/<código> primeiro acesso · #/comprar compra de plano (pública)
export type Pagina = 'acervo' | 'preset' | 'recibo' | 'inicio' | 'estudio' | 'novo' | 'projeto' | 'link' | 'radar' | 'presets' | 'integracoes' | 'arquivos' | 'tiktok' | 'configuracoes' | 'conta' | 'entrar' | 'convite' | 'comprar' | 'termos' | 'demo' | 'previa' | 'editor'
export type Rota = { pagina: 'preset'; id: string } | { pagina: 'recibo'; codigo: string } | { pagina: Exclude<Pagina, 'preset' | 'projeto' | 'convite' | 'previa' | 'editor' | 'recibo'> } | { pagina: 'projeto'; id: string } | { pagina: 'editor'; id: string } | { pagina: 'convite'; codigo: string } | { pagina: 'previa'; token?: string }
export type Frente = 'roteiro' | 'link' | 'radar' | 'neutra'

const SIMPLES: Record<string, Exclude<Pagina, 'preset' | 'projeto' | 'convite' | 'previa' | 'editor' | 'recibo'>> = {
  '#/arquivos/tiktok': 'tiktok',
  '#/configuracoes': 'configuracoes',
  '#/estudio': 'estudio', '#/novo': 'novo', '#/link': 'link', '#/radar': 'radar', '#/presets': 'presets', '#/integracoes': 'integracoes', '#/arquivos': 'arquivos', '#/conta': 'conta', '#/entrar': 'entrar', '#/comprar': 'comprar', '#/termos': 'termos', '#/demo': 'demo',
}

export function lerRota(completo: string): Rota {
  const hash = completo.split('?')[0]   // #/novo?produto=… leva parâmetros
  if (hash === '#/presets/acervo') return { pagina: 'acervo' }
  const preset = hash.match(/^#\/presets\/([a-zA-Z0-9_-]+)$/)
  if (preset) return { pagina: 'preset', id: preset[1] }
  const m = hash.match(/^#\/projeto\/([0-9a-f-]{36}|\d+)$/i)
  if (m) return { pagina: 'projeto', id: m[1] }
  const ed = hash.match(/^#\/projeto\/([0-9a-f-]{36})\/editor$/)
  if (ed) return { pagina: 'editor', id: ed[1] }
  const c = hash.match(/^#\/convite\/([A-Za-z0-9_-]{20,100})$/)
  if (c) return { pagina: 'convite', codigo: c[1] }
  const rc = hash.match(/^#\/recibo\/(ARA-[0-9A-Z]{4}-[0-9A-Z]{4})$/i)
  if (rc) return { pagina: 'recibo', codigo: rc[1].toUpperCase() }
  const pv = hash.match(/^#\/previa(?:\/([A-Za-z0-9_-]{20,100}))?$/)
  if (pv) return { pagina: 'previa', token: pv[1] }
  return { pagina: SIMPLES[hash] ?? 'inicio' }
}

/** Parâmetros depois do `?` no hash. */
export function parametros(hash: string): URLSearchParams {
  return new URLSearchParams(hash.includes('?') ? hash.slice(hash.indexOf('?') + 1) : '')
}

/** Cor da página: cada frente tem a sua; o resto fica neutro. */
export function frenteDa(r: Rota): Frente {
  switch (r.pagina) {
    case 'estudio': case 'novo': case 'projeto': case 'editor': return 'roteiro'
    case 'link': return 'link'
    case 'radar': return 'radar'
    default: return 'neutra'
  }
}

let ativa: ViewTransition | undefined

export function transicionar(origem: Rota, destino: Rota, atualizar: () => void) {
  const html = document.documentElement
  ativa?.skipTransition()
  ativa = undefined
  delete html.dataset.nav
  if (!document.startViewTransition || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    atualizar()
    return
  }

  const abrir = origem.pagina === 'projeto' && destino.pagina === 'editor' && origem.id === destino.id
  const voltar = origem.pagina === 'editor' && destino.pagina === 'projeto' && origem.id === destino.id
  html.dataset.nav = voltar ? 'voltar' : abrir ? 'abrir' : 'pagina'
  const transicao = document.startViewTransition(() => flushSync(atualizar))
  ativa = transicao
  // Uma navegação subsequente pode interromper a captura.
  void transicao.ready.catch(() => {})
  void transicao.finished.finally(() => {
    if (ativa === transicao) {
      ativa = undefined
      delete html.dataset.nav
    }
  })
}

export function useRota(): Rota {
  const [rota, setRota] = useState(() => lerRota(location.hash))
  useEffect(() => {
    const f = () => {
      const destino = lerRota(location.hash)
      document.documentElement.classList.toggle('sem-transicao', typeof document.startViewTransition !== 'function')
      transicionar(rota, destino, () => {
        setRota(destino)
        window.scrollTo(0, 0)
      })
    }
    addEventListener('hashchange', f)
    return () => removeEventListener('hashchange', f)
  }, [rota])
  return rota
}

export const ir = (hash: string) => { location.hash = hash }

/** Repete `carregar` a cada `ms` enquanto a aba está visível. */
export function useSondagem<T>(carregar: () => Promise<T>, ms: number | ((dados: T | null) => number), deps: unknown[]) {
  const [dados, setDados] = useState<T | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  useEffect(() => {
    let vivo = true
    let intervalo = typeof ms === 'number' ? ms : ms(null)
    let pendente = false
    const tick = async () => {
      if (document.hidden || pendente) return
      pendente = true
      try {
        const resultado = await carregar()
        if (!vivo) return
        setDados(resultado)
        setErro(null)
        if (typeof ms === 'function') {
          const novo = ms(resultado)
          if (novo !== intervalo) {
            intervalo = novo
            clearInterval(t)
            t = setInterval(tick, intervalo)
          }
        }
      } catch (e) {
        if (vivo) setErro((e as Error).message)
      } finally {
        pendente = false
      }
    }
    let t = setInterval(tick, intervalo)
    tick()
    return () => { vivo = false; clearInterval(t) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return { dados, erro }
}
