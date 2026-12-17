import { describe, expect, it } from 'vitest'
import { passosDaProducao, tempo, aparar, duracaoEditada, estadoNoTempo, Historico, mover, novoItem, pacoteRetencao, segmentos, type Item } from './editor'

const DUR = 28

describe('editor', () => {
  it('cria itens dentro dos limites e com ids únicos', () => {
    const itens: Item[] = []
    for (const t of ['zoom', 'flash', 'sfx', 'texto', 'corte'] as const) itens.push(novoItem(t, 27.9, DUR, itens))
    expect(new Set(itens.map((i) => i.id)).size).toBe(5)
    for (const i of itens) for (const v of [i.de, i.ate, i.em]) if (v != null) expect(v).toBeLessThanOrEqual(DUR)
  })

  it('mapa de tempo: corte e velocidade mudam a duração como no servidor', () => {
    const itens: Item[] = [
      { id: 'c', tipo: 'corte', de: 2, ate: 3 },
      { id: 'v', tipo: 'velocidade', de: 4, ate: 6, fator: 2 },
    ]
    expect(duracaoEditada(itens, 8)).toBeCloseTo(6)
    expect(segmentos(itens, 8)).toEqual([[0, 2, 1], [3, 4, 1], [4, 6, 2], [6, 8, 1]])
  })

  it('mover e aparar respeitam o vídeo', () => {
    const z = novoItem('zoom', 26, DUR, [])
    const m = mover(z, 10, DUR)
    expect(m.ate).toBeLessThanOrEqual(DUR)
    expect((m.ate ?? 0) - (m.de ?? 0)).toBeCloseTo((z.ate ?? 0) - (z.de ?? 0))
    expect(aparar(z, 'dir', 1000, DUR).ate).toBe(DUR)
    expect((aparar(z, 'esq', 1000, DUR).ate ?? 0) - (aparar(z, 'esq', 1000, DUR).de ?? 0)).toBeGreaterThanOrEqual(0.3)
  })

  it('estado visual: zoom sobe e desce, flash e texto aparecem só no seu intervalo', () => {
    const itens: Item[] = [
      { id: 'z', tipo: 'zoom', de: 2, ate: 4, intensidade: 1.4 },
      { id: 'f', tipo: 'flash', em: 5, dur: 0.12 },
      { id: 't', tipo: 'texto', texto: 'OI', de: 0, ate: 1, pos: 'base', tamanho: 60 },
      { id: 'c', tipo: 'corte', de: 6, ate: 7 },
    ]
    expect(estadoNoTempo(itens, 2.0).zoom).toBeCloseTo(1)
    expect(estadoNoTempo(itens, 3.0).zoom).toBeCloseTo(1.4)
    expect(estadoNoTempo(itens, 4.5).zoom).toBe(1)
    expect(estadoNoTempo(itens, 5.05).flash).toBeGreaterThan(0)
    expect(estadoNoTempo(itens, 5.5).flash).toBe(0)
    expect(estadoNoTempo(itens, 0.5).textos).toHaveLength(1)
    expect(estadoNoTempo(itens, 1.5).textos).toHaveLength(0)
    expect(estadoNoTempo(itens, 6.5).corteAte).toBe(7)
  })

  it('pacote retenção gera itens válidos para o servidor (até 200, sem sobrepor cortes)', () => {
    const itens = pacoteRetencao(DUR, 'lofi-01')
    expect(itens.length).toBeGreaterThan(4)
    expect(itens.length).toBeLessThanOrEqual(60)
    expect(itens.filter((i) => i.tipo === 'musica')).toHaveLength(1)
    expect(new Set(itens.map((i) => i.id)).size).toBe(itens.length)
    expect(itens.filter((i) => i.tipo === 'sfx').length).toBeLessThanOrEqual(60)
    expect(pacoteRetencao(DUR).some((i) => i.tipo === 'musica')).toBe(false)
  })

  it('histórico desfaz e refaz', () => {
    const h = new Historico([])
    h.aplicar([novoItem('flash', 1, DUR, [])])
    h.aplicar([])
    expect(h.desfazer()).toBe(true)
    expect(h.atual).toHaveLength(1)
    expect(h.refazer()).toBe(true)
    expect(h.atual).toHaveLength(0)
    expect(h.refazer()).toBe(false)
  })

  it('formata o tempo como o protótipo', () => { expect(tempo(5.43)).toBe('00:05.4'); expect(tempo(65)).toBe('01:05.0') })

  it('etapas refletem o estado real: revisão, exportação em andamento e falha', () => {
    const base = { produto: 'Mini liquidificador', topico: 't', versao: 1, statusProjeto: 'WAITING_VIDEO_APPROVAL', sceneStatus: 'READY', packageState: 'PRODUCED', rodadasUsadas: 0, marcadoresEnviados: 0 }
    const e = (o = {}) => Object.fromEntries(passosDaProducao({ ...base, ...o }).map((p) => [p.chave, p.estado]))
    expect(e()).toEqual({ produto: 'feito', roteiro: 'feito', cenas: 'feito', revisao: 'atual', exportar: 'pendente' })
    expect(e({ job: { state: 'RUNNING' } }).exportar).toBe('processando')
    expect(e({ job: { state: 'DONE' } }).exportar).toBe('feito')
    expect(e({ job: { state: 'FAILED' } }).exportar).toBe('falhou')
    expect(e({ statusProjeto: 'VIDEO_APPROVED' }).revisao).toBe('feito')
    expect(e({ statusProjeto: 'VIDEO_REJECTED' }).revisao).toBe('falhou')
    expect(e({ packageState: 'PRODUCTION_FAILED' }).cenas).toBe('falhou')
    expect(passosDaProducao({ ...base, rodadasUsadas: 1, marcadoresEnviados: 2 })[2].detalhe).toContain('rodada 1')
  })
})
