import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from './api'
import { ajustarMotor, alterar, amostras, aparencia, estilos, creditos, errosPorCampo, pedido, presetInicial } from './editorPreset'
import { CartaoPreset } from './paginas/Presets'
import { CamposPreset } from './paginas/CamposPreset'
import { DetalhesPreset } from './paginas/DetalhesPreset'
import { motores, type CampoSchema, type PresetApi, type SchemaPreset } from './presets'
import { lerRota } from './rota'

const sistema: PresetApi = {
  id: 'a1', slug: 'padrao', titulo: 'Padrão', descricao: '', motor: '3d_cartoon',
  sistema: true, versao: 1, custo: 1, atualizadoEm: '', spec: {},
}
const meu: PresetApi = { ...sistema, id: 'b2', slug: 'meu', sistema: false, custo: 3 }

afterEach(() => vi.unstubAllGlobals())

it('abre as duas rotas do editor', () => {
  for (const id of ['novo', meu.id]) expect(lerRota(`#/presets/${id}`)).toEqual({ pagina: 'preset', id })
})

it('aceita slug ou id e envia o id dos presets do cliente', () => {
  const lista = [meu, sistema]
  for (const ref of [meu.id, meu.slug]) expect(presetInicial(lista, ref)).toBe(meu.id)
  for (const ref of [sistema.id, 'inexistente', null]) expect(presetInicial(lista, ref)).toBe('padrao')
})

it('mantém somente os campos alterados, inclusive zero, false e null', () => {
  let s = alterar({}, 'titulo', 'Teste')
  s = alterar(s, 'camera.zoom_lento', 0)
  s = alterar(s, 'graficos.quiz.ativo', false)
  s = alterar(s, 'cenario', null)
  expect(s).toStrictEqual({ titulo: 'Teste', camera: { zoom_lento: 0 }, graficos: { quiz: { ativo: false } }, cenario: null })
  expect(alterar(s, 'graficos.quiz.ativo', undefined)).not.toHaveProperty('graficos')
})

it('preserva campos da cópia ao editar e não altera o original', () => {
  const original = { titulo: 'Meu', camera: { corte_s: 1.2, zoom_lento: 0.02 } }
  expect(alterar(original, 'camera.corte_s', 2)).toEqual({ titulo: 'Meu', camera: { corte_s: 2, zoom_lento: 0.02 } })
  expect(original.camera.corte_s).toBe(1.2)
})

it('associa a lista de erros e a mensagem do 400 aos controles', () => {
  expect(errosPorCampo(['camera.corte_s: fora da faixa; titulo: obrigatório', 'motor: indisponível; escolha outro'])).toEqual({
    'camera.corte_s': 'fora da faixa', titulo: 'obrigatório', motor: 'indisponível; escolha outro',
  })
})

it('valida o spec sem salvar e exibe o custo devolvido pela API', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true, erros: [], custo: 5 })))
  vi.stubGlobal('fetch', fetch)
  const spec = { titulo: 'Meu 2D rápido', motor: '2d_papel', camera: { corte_s: 1.2 } } as const
  const v = await api.validarPreset(spec)
  expect(fetch).toHaveBeenCalledWith('/api/v1/presets/validar', expect.objectContaining({
    method: 'POST', body: JSON.stringify(spec), headers: expect.objectContaining({ 'X-Arara': '1' }),
  }))
  expect(creditos(v.custo)).toBe('5 créditos')
})

it('respeita saldo, isenção e propriedade nos cartões', () => {
  const cartao = (p: PresetApi, saldo: number) => renderToStaticMarkup(createElement(CartaoPreset, { p, saldo, ocupado: false, agir: vi.fn() }))
  expect(cartao(meu, 2)).toMatch(/<button[^>]*disabled[^>]*>Créditos insuficientes/)
  expect(cartao(meu, 3)).toContain('#/novo?preset=b2')
  expect(cartao(meu, -1)).toContain('#/presets/b2')
  expect(cartao(sistema, -1)).not.toMatch(/Editar|Apagar/)
  expect(cartao(sistema, 1)).toContain('Duplicar')
})

it('aplica padrões do motor sem perder valores explícitos nem alterar o spec', () => {
  const spec = { camera: { zoom_lento: 0 }, graficos: { lupa: false } }
  const papel = aparencia('2d_papel', spec)
  expect(papel.camera).toEqual({ corte_s: 1.3, zoom_lento: 0 })
  expect(papel.graficos.lupa).toBe(false)
  expect(papel.legendas.posicao).toBe('topo')
  expect(aparencia('3d_explicativo', {}).graficos.passos_numerados).toBe(true)
  expect(aparencia('lowpoly_quiz', {}).graficos.quiz.ativo).toBe(true)
  expect(spec.camera).not.toHaveProperty('corte_s')
})

it('cobra o adicional da API somente quando a opção é permitida e ainda não está incluída', () => {
  expect(pedido(sistema, false, 3).total).toBe(1)
  expect(pedido(sistema, true, 3)).toMatchObject({ total: 4, extra: true })
  const sempre = { ...sistema, custo: 2, spec: { claude: 'sempre' } } as const
  expect(pedido(sempre, true, 3)).toMatchObject({ incluido: true, extra: false, total: 2 })
  expect(pedido({ ...sistema, spec: { claude: 'nunca' } }, true, 3)).toMatchObject({ proibido: true, extra: false, total: 1 })
})

it('gera sem salvar e omite o estilo quando não foi sugerido', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ spec: {}, notas: [], custo: 1 })))
  vi.stubGlobal('fetch', fetch)
  await api.gerarPreset('Papel recortado')
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(fetch).toHaveBeenCalledWith('/api/v1/presets/gerar', expect.objectContaining({
    method: 'POST', body: JSON.stringify({ descricao: 'Papel recortado' }),
  }))
})

const camadas: PresetApi = {
  ...sistema, motor: '25d_camadas', slug: 'ator_25d',
  spec: { motor: '25d_camadas', claude: 'sempre', figurino: 'avental', personagem: { roupa: '#ff0000' },
    instrucoes_claude: 'Teste', gags: { tremor: { ativo: true }, plano: 'geral' }, cenario: 'cozinha' },
}

it('identifica o motor e a amostra 2.5D mesmo sem mídia de prévia', () => {
  expect(motores[camadas.motor]).toBe('Ator 2.5D')
  expect(estilos[camadas.motor]).toBe('2.5D')
  expect(amostras[camadas.motor]).toBe('ator_25d')
  expect(pedido(camadas, true, 3)).toEqual({ incluido: false, proibido: true, extra: false, total: 1 })
  const html = renderToStaticMarkup(createElement(DetalhesPreset, { p: camadas, fechar: vi.fn(), children: null }))
  expect(html).toContain('Usa os atores 2.5D do Elenco, de pé num cenário 3D. As falas vêm do roteiro em modelo.')
  expect(html).not.toMatch(/tremida|Claude/)
})

it('remove campos incompatíveis sem perder cenário e plano das reações', () => {
  expect(ajustarMotor(camadas.spec)).toEqual({
    motor: '25d_camadas', claude: 'nunca', cenario: 'cozinha', gags: { plano: 'geral' },
  })
  expect(camadas.spec.claude).toBe('sempre')
  expect(ajustarMotor({ ...camadas.spec, motor: '2d_papel' }).personagem).toEqual(camadas.spec.personagem)
})

it('esconde os controles incompatíveis no 2.5D e oferece os cenários do schema', () => {
  function campos(obj: object): Record<string, CampoSchema> {
    return Object.fromEntries(Object.entries(obj).map(([k, v]) => [k,
      v && typeof v === 'object' && !Array.isArray(v) ? { properties: campos(v) } : {},
    ]))
  }
  const cenarios = ['banheiro', 'cozinha', 'escritorio', 'garagem', 'parque', 'quarto', 'sala']
  const schema: SchemaPreset = {
    properties: {
      ...campos(aparencia(camadas.motor, {})), titulo: {}, descricao: {}, motor: { enum: Object.keys(motores) },
      claude: {}, instrucoes_claude: {},
    },
    'x-motores': Object.fromEntries(Object.keys(motores).map(m => [m, {
      pronto: true, cenarios: m === '25d_camadas' ? cenarios : ['outro'],
    }])) as SchemaPreset['x-motores'],
  }
  const html = renderToStaticMarkup(createElement(CamposPreset, { spec: camadas.spec, schema, erros: {}, mudar: vi.fn() }))
  expect(html).toContain('As falas vêm do roteiro em modelo.')
  expect(html).not.toMatch(/personagem\.|figurino|tremor|claude|value="outro"/i)
  for (const cenario of cenarios) expect(html).toContain('value="' + cenario + '"')
})
