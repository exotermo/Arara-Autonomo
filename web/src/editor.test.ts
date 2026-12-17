import { describe, expect, it } from 'vitest'
import { dividir, estadoCorrecao, passosDaProducao, tempo, aparar, duracaoEditada, estadoNoTempo, Historico, mover, novoItem, pacoteRetencao, segmentos, type Item } from './editor'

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

  it('rodada de correção 3D: estado em palavras, do pedido de aprovação à prévia nova', () => {
    const b = { estado: 'APROVADA', venceEm: null, novaVersao: 3, pacoteEstado: 'AVAILABLE', cenaEstado: 'NEEDS_SCENE', videoAprovacao: null }
    expect(estadoCorrecao({ ...b, estado: 'AGUARDANDO_APROVACAO', venceEm: '2026-12-18T15:30:00Z' }).texto).toMatch(/^Aguardando sua aprovação no WhatsApp até 18\/12 \d\d:30$/)
    expect(estadoCorrecao({ ...b, estado: 'REJEITADA' }).texto).toContain('voltou para você')
    expect(estadoCorrecao(b).texto).toBe('Aprovada · refazendo a cena da versão 3')
    expect(estadoCorrecao({ ...b, cenaEstado: 'READY' }).texto).toContain('na fila do render')
    expect(estadoCorrecao({ ...b, cenaEstado: 'READY', pacoteEstado: 'IN_PRODUCTION' }).texto).toContain('renderizando')
    expect(estadoCorrecao({ ...b, cenaEstado: 'READY', pacoteEstado: 'PRODUCED', videoAprovacao: 'PENDING' }).tom).toBe('espera')
    expect(estadoCorrecao({ ...b, cenaEstado: 'READY', pacoteEstado: 'PRODUCED', videoAprovacao: 'APPROVED' }).texto).toBe('Versão 3 aprovada')
    expect(estadoCorrecao({ ...b, pacoteEstado: 'PRODUCTION_FAILED' }).tom).toBe('falhou')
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

describe('dividir (tecla S)', () => {
  const base: Item[] = [{ id: 'i1', tipo: 'zoom', de: 2, ate: 6, intensidade: 1.3 }]
  it('divide o clipe sob a agulha em dois, com o mesmo estilo', () => {
    const r = dividir(base, 4, 28)
    expect(r.itens.map((i) => [i.de, i.ate])).toEqual([[2, 4], [4, 6]])
    expect(r.itens.every((i) => i.intensidade === 1.3)).toBe(true)
    expect(new Set(r.itens.map((i) => i.id)).size).toBe(2)
    expect(r.sel).toBe(r.itens[1].id)
  })
  it('não divide perto demais da borda (cria corte)', () => {
    const r = dividir(base, 2.1, 28)
    expect(r.itens.length).toBe(2); expect(r.itens[1].tipo).toBe('corte')
  })
  it('sem clipe sob a agulha cria um corte de 1 s e o seleciona', () => {
    const r = dividir([], 10, 28)
    expect(r.itens).toEqual([{ id: 'i1', tipo: 'corte', de: 10, ate: 11 }]); expect(r.sel).toBe('i1')
  })
  it('na música apara o fim em vez de duplicar', () => {
    const m: Item[] = [{ id: 'i1', tipo: 'musica', faixa: 'a', inicio: 0, fim: null, ganho_db: -18, ducking: true }]
    expect(dividir(m, 12, 28).itens[1].tipo).toBe('corte')   // sem seleção, a música não é alvo
    const r = dividir(m, 12, 28, 'i1')
    expect(r.itens).toHaveLength(1); expect(r.itens[0].fim).toBe(12)
  })
  it('respeita o clipe selecionado', () => {
    const dois: Item[] = [...base, { id: 'i2', tipo: 'texto', texto: 'A', de: 3, ate: 8, pos: 'topo', tamanho: 80 }]
    expect(dividir(dois, 5, 28, 'i1').itens.filter((i) => i.tipo === 'zoom')).toHaveLength(2)
    expect(dividir(dois, 5, 28).itens.filter((i) => i.tipo === 'texto')).toHaveLength(2)   // sem seleção: texto tem prioridade
  })
})

describe('prévia de áudio', () => {
  it('tempoEditado desconta cortes e respeita a velocidade', async () => {
    const { tempoEditado, volumeMusica } = await import('./editor/audioPreview')
    const itens: Item[] = [{ id: 'c', tipo: 'corte', de: 2, ate: 4 }, { id: 'v', tipo: 'velocidade', de: 6, ate: 8, fator: 2 }]
    expect(tempoEditado(itens, 28, 1)).toBeCloseTo(1)
    expect(tempoEditado(itens, 28, 5)).toBeCloseTo(3)        // 2 s antes do corte + 1 s depois
    expect(tempoEditado(itens, 28, 8)).toBeCloseTo(2 + 2 + 1) // trecho 6–8 acelerado dura 1 s
    expect(tempoEditado([], 28, 10)).toBeCloseTo(10)
    expect(volumeMusica(-18, true, false)).toBeCloseTo(0.126, 2)
    expect(volumeMusica(-18, true, true)).toBeCloseTo(0.126 * 0.3, 2)
    expect(volumeMusica(-18, false, true)).toBeCloseTo(0.126, 2)
    expect(volumeMusica(6, false, false)).toBe(1)
  })
})
