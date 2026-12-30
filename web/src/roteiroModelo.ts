import type { Leitura } from './elenco'
import type { PresetApi } from './presets'

export type Estilo = Pick<PresetApi, 'slug' | 'titulo' | 'motor' | 'ativo'>

export const codigoCurto = (id: string) => id.slice(0, 8)

const linhaEstilo = /^[ \t]*(?:estilo|animação|animacao)[ \t]*:[ \t]*(.*)$/i

export function estiloNoTexto(texto: string) {
  for (const linha of texto.split(/\r?\n/)) {
    const resultado = linhaEstilo.exec(linha)
    if (resultado) return resultado[1].trim()
  }
  return ''
}

export function definirEstilo(texto: string, estilo: string) {
  const quebra = texto.includes('\r\n') ? '\r\n' : '\n'
  const linhas = texto.split(quebra)
  let indice = linhas.findIndex(l => linhaEstilo.test(l))
  const restantes = linhas.filter(l => !linhaEstilo.test(l))
  if (estilo) {
    if (indice < 0) {
      indice = restantes.findIndex(l => /^\s*(problema|produto|cena\s+\d+)\s*:/i.test(l))
      if (indice < 0) indice = restantes.length
      while (indice > 0 && !restantes[indice - 1].trim()) indice--
    }
    restantes.splice(indice, 0, 'Estilo: ' + estilo)
  }
  return restantes.join(quebra)
}

export function filtrarEstilos(estilos: Estilo[], atores: Leitura['atores']) {
  const tipos = new Set(atores?.filter(a => a.encontrado && a.tipo).map(a => a.tipo))
  return estilos.filter(e => {
    if (e.ativo === false || tipos.size > 1) return false
    if (tipos.has('2.5D')) return e.motor === '25d_camadas'
    if (tipos.has('3D')) return ['3d_cartoon', '3d_explicativo', 'lowpoly_quiz'].includes(e.motor)
    return true
  })
}
