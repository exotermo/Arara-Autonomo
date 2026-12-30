import { previas, type Motor, type PresetApi, type Spec } from './presets'

export function creditos(n: number) {
  return `${n} ${n === 1 ? 'crédito' : 'créditos'}`
}

export function referencia(p: PresetApi) {
  return p.sistema ? p.slug : p.id
}

export function localizar(items: PresetApi[], ref: string | null) {
  return items.find(p => p.id === ref) ?? items.find(p => p.slug === ref)
}

export function presetInicial(items: PresetApi[], ref: string | null) {
  const p = localizar(items, ref)
    ?? items.find(p => p.sistema && p.slug === 'padrao') ?? items[0]
  return p ? referencia(p) : ''
}

// Apenas caminhos definidos pelos controles. O PUT conserva o restante do spec original.
export function alterar(spec: Spec, caminho: string, valor: unknown): Spec {
  function atualizar(obj: unknown, [campo, ...resto]: string[]): Record<string, unknown> {
    const copia: Record<string, unknown> = obj && typeof obj === 'object' ? { ...obj } : {}
    const novo = resto.length ? atualizar(copia[campo], resto) : valor
    if (novo === undefined || (resto.length && !Object.keys(novo as object).length)) delete copia[campo]
    else copia[campo] = novo
    return copia
  }
  return atualizar(spec, caminho.split('.'))
}

export function errosPorCampo(mensagens: string[]) {
  const erros: Record<string, string> = Object.create(null)
  for (const texto of mensagens.flatMap(m => m.split(/;\s*(?=[\w.\[\]/-]+:)/))) {
    const partes = texto.match(/^([^:]+):\s*(.+)$/)
    const campo = (partes?.[1] ?? 'preset').replace(/^\$[./]?|^\//, '').replaceAll('/', '.').replace(/\[\d+\]$/, '')
    erros[campo] = [erros[campo], partes?.[2] ?? texto].filter(Boolean).join(' ')
  }
  return erros
}

export const estilos: Record<Motor, string> = {
  '3d_cartoon': '3D', '2d_papel': '2D papel', '25d_camadas': '2.5D', '3d_explicativo': 'Explicativo', lowpoly_quiz: 'Quiz',
}
export const amostras: Record<Motor, string> = {
  '3d_cartoon': 'padrao', '2d_papel': 'papel_2d', '25d_camadas': 'ator_25d', '3d_explicativo': 'explicativo_natal', lowpoly_quiz: 'quiz_lowpoly',
}
export const descricao25d = 'Usa os atores 2.5D do Elenco, de pé num cenário 3D. As falas vêm do roteiro em modelo.'

export function semFigurinoETremor(motor: Motor) {
  return ['2d_papel', '25d_camadas'].includes(motor)
}

export function ajustarMotor(spec: Spec): Spec {
  if (!spec.motor) return spec
  let novo = spec
  if (semFigurinoETremor(spec.motor)) {
    novo = alterar(novo, 'figurino', undefined)
    novo = alterar(novo, 'gags.tremor', undefined)
  }
  if (spec.motor !== '2d_papel') novo = alterar(novo, 'personagem', undefined)
  if (spec.motor === '25d_camadas') {
    novo = alterar(novo, 'instrucoes_claude', undefined)
    novo.claude = 'nunca'
  }
  return novo
}

export function emoji(p: PresetApi) {
  return (p.sistema && previas[p.slug]?.emoji) || previas[amostras[p.motor]]?.emoji || '🎬'
}

export function pedido(p: PresetApi, opcao: boolean, adicional: number) {
  const proibido = p.motor === '25d_camadas' || p.spec.claude === 'nunca'
  const incluido = !proibido && p.spec.claude === 'sempre'
  const extra = opcao && !incluido && !proibido
  return { incluido, proibido, extra, total: p.custo + (extra ? adicional : 0) }
}

// Espelha PADRAO e PADRAO_MOTOR só para exibição. O spec enviado continua esparso.
export function aparencia(motor: Motor, s: Spec) {
  const papel = motor === '2d_papel'
  const explica = motor === '3d_explicativo'
  const quiz = motor === 'lowpoly_quiz'
  return {
    cenario: s.cenario ?? null,
    figurino: s.figurino ?? null,
    abertura: { plano: 'geral', ...s.abertura },
    gags: {
      plano: 'personagem', reacoes: ['susto', 'sei_la', 'facepalm', 'comemorar'], ...s.gags,
      tremor: { ativo: true, intensidade: 0.012, velocidade: 3, ...s.gags?.tremor },
    },
    produto: { baixa_apos_s: 2, ocupacao_close: 0.42, ...s.produto },
    final: s.final ?? 'olhar_camera',
    camera: {
      corte_s: papel ? 1.3 : explica ? 1 : quiz ? 2 : 2.5,
      zoom_lento: papel ? 0.05 : explica ? 0.03 : 0, ...s.camera,
    },
    visual: {
      contorno_px: papel ? 2.5 : 2, fundo: explica ? 'liso' : 'cenario', ...s.visual,
      paleta: {
        fundo: explica ? '#fbe7d3' : '#e9e0cc', primaria: explica ? '#f26b1d' : '#4f7fbf',
        destaque: explica ? '#ffffff' : '#ffd21f', contorno: '#2b2622', ...s.visual?.paleta,
      },
    },
    personagem: { pele: '#e0a77a', cabelo: '#3b2a20', roupa: '#4f7fbf', calca: '#34405a', ...s.personagem },
    graficos: {
      lupa: papel, icones_certo_errado: papel || explica, passos_numerados: explica, etiqueta_tema: explica,
      rastro_queda: papel, ...s.graficos, quiz: { ativo: quiz, contagem_s: 5, ...s.graficos?.quiz },
    },
    legendas: {
      posicao: papel ? 'topo' : 'baixo', palavras_por_bloco: explica ? 1 : quiz ? 4 : 3,
      cor_destaque: quiz ? '#f28c28' : '#ffd21f', caixa_palavra_chave: papel, maiusculas: true, ...s.legendas,
    },
    narracao: { voz: 'pm_santa', velocidade: 1, ...s.narracao },
  }
}
