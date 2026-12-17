/**
 * Contrato visual do painel. <html data-tema="claro|escuro" data-destaque="…">
 * expõe o tema efetivo, inclusive no automático. Tokens estáveis para integração:
 * --fundo, --cartao, --tinta, --suave, --linha, --linha-forte, --marca (com branco),
 * --destaque (texto e foco), --destaque-suave (superfície). O editor é independente.
 */
export const temas = { claro: 'Claro', escuro: 'Escuro', automatico: 'Automático' }
export const destaques = { roxo: 'Roxo', azul: 'Azul', verde: 'Verde', rosa: 'Rosa', cobre: 'Cobre' }
export type Aparencia = { tema: keyof typeof temas; destaque: keyof typeof destaques }
export const padrao: Aparencia = { tema: 'claro', destaque: 'roxo' }

function ler(chave: string) {
  try { return localStorage.getItem('arara.' + chave) } catch { return null }
}

function gravar(chave: string, valor: string) {
  try {
    localStorage.setItem('arara.' + chave, valor)
    return true
  } catch { return false }
}

export const menuRecolhido = () => ler('menu') === 'recolhido'
export const guardarMenu = (recolhido: boolean) => gravar('menu', recolhido ? 'recolhido' : 'expandido')

function preferencia<T extends string>(chave: string, opcoes: Record<T, string>, fallback: T): T {
  const valor = ler(chave)
  return valor && Object.hasOwn(opcoes, valor) ? valor as T : fallback
}

let atual: Aparencia = {
  tema: preferencia('tema', temas, padrao.tema),
  destaque: preferencia('destaque', destaques, padrao.destaque),
}
export const aparenciaAtual = () => atual
const sistema = globalThis.matchMedia?.('(prefers-color-scheme: dark)')

function aplicar() {
  if (typeof document === 'undefined') return
  const html = document.documentElement
  html.dataset.tema = atual.tema === 'automatico' ? (sistema?.matches ? 'escuro' : 'claro') : atual.tema
  html.dataset.destaque = atual.destaque
}

// O módulo é importado antes de createRoot em main.tsx.
aplicar()
sistema?.addEventListener('change', aplicar)
if (import.meta.hot) import.meta.hot.dispose(() => sistema?.removeEventListener('change', aplicar))

export function mudarAparencia(valor: Aparencia) {
  atual = valor
  aplicar()
  const temaSalvo = gravar('tema', valor.tema)
  return gravar('destaque', valor.destaque) && temaSalvo
}
