import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, type CatalogoEditor, type Correcao, type EdicaoEstado, type JobEdicao, type Marcador } from '../api'
import { duracaoEditada, dividir, Historico, novoId, novoItem, pacoteRetencao, type Item, type TipoItem } from '../editor'

export type Salvamento = 'salvo' | 'pendente' | 'salvando' | 'erro'

/** Estado do editor ligado à API real: rascunho (autosave), histórico, marcadores, rodadas de correção e exportação. */
export function useEditor(projetoId: string) {
  const [estado, setEstado] = useState<EdicaoEstado | null>(null)
  const [catalogo, setCatalogo] = useState<CatalogoEditor | null>(null)
  const [carregando, setCarregando] = useState(true)
  const [erro, setErro] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [itens, setItens] = useState<Item[]>([])
  const itensRef = useRef<Item[]>([])
  const hist = useRef(new Historico([]))
  const versao = useRef(0)
  const ultimaEdicao = useRef<{ id: string; em: number } | null>(null)
  const [salvamento, setSalvamento] = useState<Salvamento>('salvo')
  const [sel, setSel] = useState<string | null>(null)
  const [marcadores, setMarcadores] = useState<Marcador[]>([])
  const [rodadas, setRodadas] = useState({ usadas: 0, max: 2 })
  const [correcoes, setCorrecoes] = useState<Correcao[]>([])
  const [jobs, setJobs] = useState<JobEdicao[]>([])
  const [montagem, setMontagem] = useState<{ id: string; duracao: number } | null>(null)
  const [exportando, setExportando] = useState<string | null>(null)

  const carregar = useCallback(() => {
    setCarregando(true)
    return Promise.all([api.edicao(projetoId), api.musicas().catch(() => ({ musicas: [], efeitos: [] }) as CatalogoEditor)])
      .then(([e, c]) => {
        setEstado(e); setCatalogo(c); setMarcadores(e.marcadores); setJobs(e.jobs)
        setRodadas({ usadas: e.rodadasUsadas, max: e.rodadasMax }); setCorrecoes(e.correcoes ?? [])
        hist.current = new Historico(e.edl.itens); itensRef.current = e.edl.itens; setItens(e.edl.itens)
        setErro(null)
      })
      .catch((e: Error) => setErro(e.message))
      .finally(() => setCarregando(false))
  }, [projetoId])
  useEffect(() => { void carregar() }, [carregar])

  const dur = estado?.duracao || 0
  const pendente = () => { versao.current++; setSalvamento('pendente') }

  const aplicar = useCallback((novo: Item[]) => {
    hist.current.aplicar(novo); itensRef.current = novo; setItens(novo); ultimaEdicao.current = null; pendente()
  }, [])
  const desfazer = () => { if (hist.current.desfazer()) { itensRef.current = hist.current.atual; setItens(hist.current.atual); pendente() } }
  const refazer = () => { if (hist.current.refazer()) { itensRef.current = hist.current.atual; setItens(hist.current.atual); pendente() } }

  /** Edita um item. Ajustes seguidos no mesmo item (slider, número) viram um passo só no histórico. */
  const atualizar = (id: string, mudanca: Partial<Item>) => {
    const novo = itensRef.current.map((i) => (i.id === id ? { ...i, ...mudanca } : i))
    const agora = Date.now()
    if (ultimaEdicao.current?.id === id && agora - ultimaEdicao.current.em < 1200) {
      hist.current.substituir(novo); itensRef.current = novo; setItens(novo); pendente()
      ultimaEdicao.current = { id, em: agora }
    } else { aplicar(novo); ultimaEdicao.current = { id, em: agora } }
  }
  const remover = (id: string) => { aplicar(itensRef.current.filter((i) => i.id !== id)); setSel((s) => (s === id ? null : s)) }
  const adicionar = (tipo: TipoItem, t: number, extra: Partial<Item> = {}) => {
    const base = novoItem(tipo, t, dur, itensRef.current, catalogo?.musicas[0]?.id)
    const novo = { ...base, ...extra, id: base.id } as Item
    aplicar([...itensRef.current, novo]); setSel(novo.id)
    return novo
  }
  /** Tecla S / botão Dividir: divide o clipe sob a agulha (ou cria um corte ali). */
  const dividirEm = (t: number) => {
    const r = dividir(itensRef.current, t, dur, sel)
    if (r.itens !== itensRef.current) { aplicar(r.itens); setSel(r.sel) }
    setAviso(r.nota)
  }
  /** Troca o texto de um bloco de legenda; voltar ao texto original remove a troca. */
  const textoLegenda = (bloco: number, texto: string, original: string) => {
    const atual = itensRef.current.find((i) => i.tipo === 'legenda_texto' && i.bloco === bloco)
    const limpo = texto.replace(/[{}\\]/g, '').slice(0, 120)
    if (limpo.trim() === '' || limpo.trim() === original) { if (atual) remover(atual.id); return }
    if (atual) atualizar(atual.id, { texto: limpo })
    else aplicar([...itensRef.current, { id: novoId(itensRef.current), tipo: 'legenda_texto', bloco, texto: limpo }])
  }
  const otimizarRetencao = () => { aplicar(pacoteRetencao(dur, catalogo?.musicas[0]?.id)); setSel(null) }

  // Arrasto: durante o gesto só a tela muda; ao soltar vira um passo do histórico.
  const aoVivo = (item: Item) => { const novo = itensRef.current.map((i) => (i.id === item.id ? item : i)); itensRef.current = novo; setItens(novo) }
  const confirmarArrasto = () => {
    if (JSON.stringify(itensRef.current) !== JSON.stringify(hist.current.atual)) { hist.current.aplicar(itensRef.current); ultimaEdicao.current = null; pendente() }
  }

  // Rascunho automático: 1,2 s depois da última mudança. Se mudar durante o envio, envia de novo.
  useEffect(() => {
    if (salvamento !== 'pendente') return
    const h = setTimeout(() => {
      const v = versao.current
      setSalvamento('salvando')
      api.salvarEdicao(projetoId, { versao: 1, itens: itensRef.current })
        .then(() => { if (v === versao.current) { setSalvamento('salvo'); setErro(null) } else setSalvamento('pendente') })
        .catch((e: Error) => { setSalvamento('erro'); setErro(`Não consegui salvar o rascunho: ${e.message}`) })
    }, 1200)
    return () => clearTimeout(h)
  }, [salvamento, projetoId])
  const salvarAgora = () => { setSalvamento('pendente') }

  // Marcadores e correções
  const recarregarMarcadores = () => api.edicao(projetoId)
    .then((e) => { setMarcadores(e.marcadores); setRodadas({ usadas: e.rodadasUsadas, max: e.rodadasMax }); setCorrecoes(e.correcoes ?? []) })
    .catch((e: Error) => setErro(e.message))
  const marcar = async (tMs: number, texto: string, camada: 1 | 3) => {
    try { await api.marcar(projetoId, tMs, texto, camada); await recarregarMarcadores(); return true } catch (e) { setErro((e as Error).message); return false }
  }
  const estadoMarcador = (id: string, e: 'ABERTO' | 'APLICADO' | 'IGNORADO') => api.estadoMarcador(projetoId, id, e).then(recarregarMarcadores).catch((x: Error) => setErro(x.message))
  const apagarMarcador = (id: string) => api.apagarMarcador(projetoId, id).then(recarregarMarcadores).catch((x: Error) => setErro(x.message))
  const pedirCorrecoes = async () => {
    try {
      const r = await api.pedirCorrecoes(projetoId)
      setAviso(`Rodada ${r.rodada} com ${r.pedidos} pedido(s) enviada ao seu WhatsApp com o custo estimado (IA US$ ${r.custo.iaMinUsd.toFixed(2)} a ${r.custo.iaMaxUsd.toFixed(2)}, render de ~${r.custo.renderMin} min). Nada é gasto até você responder APROVAR.`)
      await recarregarMarcadores()
    } catch (e) { setErro((e as Error).message) }
  }

  // Exportação: salva, pede a montagem (idempotente) e acompanha o job até acabar.
  const exportar = async () => {
    setErro(null); setAviso(null)
    try {
      const itens = itensRef.current
      await api.salvarEdicao(projetoId, { versao: 1, itens }); setSalvamento('salvo')
      const r = await api.exportarEdicao(projetoId)
      setAviso(r.reaproveitado ? 'Essa edição já tinha sido montada.' : 'Montando o vídeo no servidor (costuma levar alguns segundos).')
      setMontagem({ id: r.jobId, duracao: duracaoEditada(itens, dur) })
      setExportando(r.jobId)
    } catch (e) { setErro((e as Error).message) }
  }
  useEffect(() => {
    if (!exportando) return
    let vivo = true
    const h = setInterval(() => {
      api.edicao(projetoId).then((e) => {
        if (!vivo) return
        setJobs(e.jobs)
        const j = e.jobs.find((x) => x.id === exportando)
        if (j && (j.state === 'DONE' || j.state === 'FAILED')) { setExportando(null); if (j.state === 'DONE') setAviso('Vídeo montado. Veja em "Montado".') }
      }).catch(() => undefined)
    }, 1500)
    return () => { vivo = false; clearInterval(h) }
  }, [exportando, projetoId])

  const jobAtual = useMemo(() => jobs.find((j) => j.id === montagem?.id) ?? jobs[0] ?? null, [jobs, montagem])
  const ultimoPronto = useMemo(() => jobs.find((j) => j.state === 'DONE' && j.temVideo) ?? null, [jobs])

  return {
    estado, midia: estado?.midia ?? null, catalogo, carregando, erro, setErro, aviso, setAviso, recarregar: carregar, dur,
    itens, sel, setSel, aplicar, atualizar, remover, adicionar, dividirEm, textoLegenda, otimizarRetencao, desfazer, refazer,
    podeDesfazer: hist.current.podeDesfazer, podeRefazer: hist.current.podeRefazer, aoVivo, confirmarArrasto,
    salvamento, salvarAgora,
    marcadores, rodadas, correcoes, marcar, estadoMarcador, apagarMarcador, pedirCorrecoes,
    exportar, exportando, montagem, jobAtual, ultimoPronto,
  }
}
export type Ed = ReturnType<typeof useEditor>
