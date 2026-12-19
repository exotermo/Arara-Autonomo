import type { Acervo, Modelo } from './api'
import type { Motor } from './presets'

export function porMotor<T extends { motores: Motor[] }>(itens: T[], motor: Motor | '') {
  return motor ? itens.filter(i => i.motores.includes(motor)) : itens
}

const normalizar = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim()

export function porCategoria(modelos: Modelo[], categoria: string) {
  return categoria ? modelos.filter(m => m.categoria === categoria) : modelos
}

export function filtrarObjetos(modelos: Modelo[], motor: Motor | '', categoria: string, busca: string) {
  const termo = normalizar(busca)
  return porCategoria(porMotor(modelos, motor), categoria).filter(m => m.origem === 'sistema' && m.tipo === '3d'
    && (!termo || normalizar(m.nome).includes(termo) || normalizar(m.descricao).includes(termo)))
}

export function medidas(dims: Modelo['dims']) {
  if (!dims) return ''
  return dims.map(v => v.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })).join(' × ') + ' m'
}

export function intervaloAcervo(dados: Pick<Acervo, 'modelos'> | null) {
  return dados?.modelos.some(m => m.status === 'ANALISANDO') ? 5000 : 60000
}

export function formatoArquivo(nome: string) {
  switch (nome.toLowerCase().match(/\.[^.]+$/)?.[0]) {
    case '.glb': return { tipo: '3D', mime: 'model/gltf-binary' }
    case '.png': return { tipo: '2D', mime: 'image/png' }
    case '.svg': return { tipo: '2D', mime: 'image/svg+xml' }
  }
}

const mb = (bytes: number) => (bytes / 1024 ** 2).toLocaleString('pt-BR', { maximumFractionDigits: 2 })

export function textoLimites(l: Acervo['limites']) {
  return `3D: .glb com texturas embutidas, em metros, até ${mb(l.maxBytes3d)} MB. 2D: .png com fundo transparente ou .svg, até ${mb(l.maxBytes2d)} MB. O arquivo passa por uma checagem automática e ganha uma miniatura.`
}

export function validarNome(nome: string) {
  const n = nome.trim().length
  return n < 2 || n > 60 ? 'O nome deve ter de 2 a 60 caracteres.' : null
}

export function validarEnvio(arquivo: Pick<File, 'name' | 'size'> | null, nome: string, direitos: boolean, l: Acervo['limites']) {
  if (l.usados >= l.maxModelos) return 'Você atingiu o limite de modelos. Apague um modelo antes de enviar outro.'
  if (!arquivo) return 'Escolha um arquivo.'
  const formato = formatoArquivo(arquivo.name)
  if (!formato) return 'Escolha um arquivo .glb, .png ou .svg.'
  const max = formato.tipo === '3D' ? l.maxBytes3d : l.maxBytes2d
  if (!arquivo.size) return 'O arquivo está vazio.'
  if (arquivo.size > max) return `O arquivo ultrapassa o limite de ${mb(max)} MB para ${formato.tipo}.`
  return validarNome(nome) ?? (direitos ? null : 'Confirme que tem os direitos de uso deste arquivo.')
}
