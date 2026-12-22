import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { api, ErroApi, type PreferenciasRadar, type Usuario, type RadarColeta, type RadarProduto } from '../api'
import { comissaoRadar, dicaAmazon, fontesRadar, lojasRadar, resumoPreferencias, temFiltroAtivo } from '../radar'
import { PilotoRadar } from '../componentes/PilotoRadar'
import { quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'
import './radar.css'

const PainelPreferencias = lazy(() => import('./PreferenciasRadar'))
const IdeiasRadar = lazy(() => import('./IdeiasRadar'))
const AgendaRadar = lazy(() => import('./AgendaRadar'))
const BRL = (n: number | null) => n == null ? '—' : n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const MARKET: Record<string, string> = { ...lojasRadar, OUTRO: 'Outro' }
const FONTE: Record<string, string> = { ...fontesRadar, amazon_br: 'Amazon · listas públicas', shopee_br: 'Shopee', mercado_livre_br: 'Mercado Livre' }
const PARTES: [string, string, number][] = [['demanda', 'Demanda', 30], ['prova_social', 'Prova social', 25], ['preco', 'Preço', 15], ['comissao', 'Comissão', 10], ['video', 'Cabe em vídeo 3D', 20]]

export default function Radar({ usuario }: { usuario: Usuario }) {
  if (!usuario.frentes.includes('RADAR')) return <section><h1>Radar de produtos</h1><PilotoRadar frentes={usuario.frentes} /></section>
  return <RadarContratado usuario={usuario} />
}

function RadarContratado({ usuario }: { usuario: Usuario }) {
  const [preferencias, setPreferencias] = useState<PreferenciasRadar | null>(null)
  const [aberto, abrir] = useState(false)
  const [todas, setTodas] = useState(false)
  const [erroPrefs, setErroPrefs] = useState('')
  const [tentativa, tentar] = useState(0)
  const botaoPrefs = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    let ativo = true
    setErroPrefs('')
    api.preferenciasRadar().then(p => { if (ativo) setPreferencias(p) })
      .catch((e: Error) => { if (ativo) setErroPrefs(e.message) })
    return () => { ativo = false }
  }, [tentativa])

  function fecharPreferencias() {
    abrir(false)
    botaoPrefs.current?.focus()
  }

  function preferenciasSalvas(p: PreferenciasRadar) {
    setPreferencias(p)
    setTodas(false)
    setRodada(r => r + 1)
    setAviso('Preferências salvas.')
    fecharPreferencias()
  }

  const [ordenar, setOrdenar] = useState(false)
  const [links, setLinks] = useState<Record<string, string>>({})
  const [nicho, setNicho] = useState<string | null>(null)
  const [ver, setVer] = useState<'NOVO' | 'APROVADO' | 'DESCARTADO'>('NOVO')
  const [rodada, setRodada] = useState(0)
  const [erro, setErro] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const { dados: nichos, erro: erroNichos } = useSondagem(api.radarNichos, 60000, [rodada])
  const { dados: sugestoes } = useSondagem(api.radarSugestoes, 60000, [rodada])
  const { dados: coletas } = useSondagem(api.radarColetas, 30000, [rodada])
  const [listaFiltro, setListaFiltro] = useState('')
  const [busca, setBusca] = useState('')
  const [buscaAplicada, setBuscaAplicada] = useState('')
  const [extra, setExtra] = useState<RadarProduto[]>([])
  const [carregando, setCarregando] = useState(false)
  useEffect(() => { const t = setTimeout(() => setBuscaAplicada(busca), 350); return () => clearTimeout(t) }, [busca])
  const escolhido = (nichos ?? []).find((n) => n.slug === nicho)
  const sub = escolhido?.origem === 'SUGERIDO'
  const filtro = { todas, nicho: sub ? null : nicho, subnicho: sub ? nicho : null, status: ver === 'NOVO' ? 'NOVO' : ver === 'APROVADO' ? 'ATIVOS' : 'DESCARTADO', lista: listaFiltro || undefined, q: buscaAplicada }
  const consulta = JSON.stringify([filtro, rodada])
  const { dados: resultado, erro: erroLista } = useSondagem(async () => ({
    consulta, pagina: await api.radarProdutos(filtro),
  }), 60000, [consulta])
  const pagina = resultado?.consulta === consulta ? resultado.pagina : null
  const versao = useRef(0)
  useEffect(() => {
    versao.current++
    setExtra([])
    setCarregando(false)
  }, [consulta])
  const produtos = pagina ? [...pagina.items, ...extra] : null
  // O offset segue a página bruta mesmo se a API devolver comissão nula com mínimo ativo.
  const exigirComissao = pagina?.preferencias && preferencias?.comissaoMinPct != null
  const lista = exigirComissao ? (produtos ?? []).filter(p => p.comissaoPct != null) : produtos ?? []
  const total = pagina?.total ?? 0
  if (ordenar) lista.sort((a, b) => (b.comissaoValor ?? -1) - (a.comissaoValor ?? -1))
  const maisProdutos = async () => {
    const atual = versao.current
    setCarregando(true)
    try {
      const r = await api.radarProdutos({ ...filtro, offset: produtos?.length ?? 0 })
      if (atual === versao.current) setExtra(e => [...e, ...r.items])
    } catch (e) { if (atual === versao.current) setErro((e as Error).message) }
    finally { if (atual === versao.current) setCarregando(false) }
  }
  const ativos = (nichos ?? []).filter((n) => n.ativo)
  const totalProdutos = ativos.reduce((a, n) => a + (n.produtos ?? 0), 0)

  const decidir = (p: RadarProduto, status: RadarProduto['status']) =>
    api.radarDecidir(p.id, status).then(() => {
      setLinks(anteriores => {
        const copia = { ...anteriores }
        delete copia[p.id]
        return copia
      })
      setErro(null); setRodada((r) => r + 1)
      if (status === 'APROVADO') setAviso(`“${p.nome.slice(0, 50)}” aprovado. Ele está em Aprovados.`)
    }).catch((e: Error) => setErro(e.message))
  const acompanhar = (id: string, nome: string) =>
    api.radarSeguir(id, true).then((r) => {
      setErro(null); setRodada((n) => n + 1)
      setAviso(r.produtos > 0 ? `Acompanhando “${nome}”: ${r.produtos} produtos. Ele já aparece no filtro Nicho.` : `Acompanhando “${nome}”, mas ainda sem produtos ligados. Rode a sugestão de novo (radar sugerir) para ligar os produtos.`)
    }).catch((e: Error) => setErro(e.message))

  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Frente 3</p>
          <h1>Radar de produtos</h1>
          <p className="lide">Compare preços, comissões e demanda por nicho. A pontuação indica potencial e não garante vendas.</p>
        </div>
        <button ref={botaoPrefs} className="botao" aria-expanded={aberto} aria-controls="radar-preferencias"
          onClick={() => abrir(!aberto)}>Minhas preferências</button>
      </header>
      <div id="radar-preferencias" hidden={!aberto}>
        {aberto && (preferencias ?
          <Suspense fallback={<p role="status">Carregando…</p>}>
            <PainelPreferencias salvo={preferencias} opcoes={nichos} erroNichos={erroNichos}
              aoSalvar={preferenciasSalvas} fechar={fecharPreferencias} />
          </Suspense>
          : erroPrefs ? <div className="erro" role="alert">{erroPrefs} <button className="botao" onClick={() => tentar(n => n + 1)}>Tentar de novo</button></div>
            : <p role="status">Carregando preferências…</p>)}
      </div>

      <PilotoRadar frentes={usuario.frentes} />
      <div className="radar-coletas" aria-label="Última coleta por fonte">
        {(coletas ?? []).map((c) => <Coleta key={c.fonte} c={c} />)}
        {coletas && coletas.length === 0 && <p className="nota">Nenhuma busca concluída ainda.</p>}
      </div>

      {usuario.role === 'ADMIN' && <Suspense fallback={<p className="nota">Carregando configurações do Radar…</p>}>
        <AgendaRadar aoTerminar={() => setRodada(r => r + 1)} />
        <IdeiasRadar rodada={rodada} />
      </Suspense>}

      {preferencias && temFiltroAtivo(preferencias) && <div className="prefs-faixa">
        <div>
          <strong>{todas ? 'Mostrando sem os filtros das suas preferências' : 'Mostrando conforme as suas preferências'}</strong>
          <p className="nota">{resumoPreferencias(preferencias, nichos ?? [])}</p>
        </div>
        <button className="botao" onClick={() => setTodas(!todas)}>{todas ? 'Aplicar preferências' : 'Ver todos'}</button>
      </div>}
      <p className="radar-resumo"><b>{totalProdutos.toLocaleString('pt-BR')}</b> produtos em <b>{ativos.length}</b> nichos acompanhados{(sugestoes?.length ?? 0) > 0 && <> · {sugestoes!.length} nichos sugeridos abaixo</>}</p>
      <div className="radar-filtros">
        <label>Nicho
          <select value={nicho ?? ''} onChange={(e) => setNicho(e.target.value || null)}>
            <option value="">Todos os nichos ({totalProdutos.toLocaleString('pt-BR')})</option>
            {ativos.filter((n) => (n.produtos ?? 0) > 0).sort((a, b) => (b.produtos ?? 0) - (a.produtos ?? 0)).map((n) => <option key={n.id} value={n.slug}>{n.nome} ({n.produtos})</option>)}
          </select>
        </label>
        <label>Lista
          <select value={listaFiltro} onChange={(e) => setListaFiltro(e.target.value)}>
            <option value="">Todas</option><option value="amazon_bestsellers">Mais vendidos</option>
            <option value="amazon_new_releases">Novidades</option><option value="amazon_movers_and_shakers">Em alta (subindo)</option>
          </select>
        </label>
        <label>Ordenar nesta página
          <select value={ordenar ? 'comissao' : 'padrao'} onChange={e => setOrdenar(e.target.value === 'comissao')}>
            <option value="padrao">Ordem padrão</option>
            <option value="comissao">Maior comissão</option>
          </select>
        </label>
        <label className="busca">Buscar<input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="nome do produto" maxLength={60} /></label>
      </div>

      <div className="chips" role="group" aria-label="Situação">
        {(['NOVO', 'APROVADO', 'DESCARTADO'] as const).map((s) => (
          <button key={s} className={`chip ${ver === s ? 'ativo' : ''}`} onClick={() => setVer(s)}>{{ NOVO: 'Para avaliar', APROVADO: 'Aprovados', DESCARTADO: 'Descartados' }[s]}</button>
        ))}
      </div>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {aviso && <p className="aviso-ok" role="status">{aviso} <button className="botao pequeno" onClick={() => setAviso(null)}>Fechar</button></p>}

      {erroLista && <p className="erro" role="alert">{erroLista}</p>}
      <div className="radar-grade" aria-busy={!pagina && !erroLista}>
        {lista.map((p) => <Cartao key={p.id} produto={p} aoDecidir={decidir} usuario={usuario}
          link={links[p.id]} aoGerar={url => setLinks(l => ({ ...l, [p.id]: url }))} />)}
      </div>
      {produtos && lista.length === 0 && produtos.length >= total && <p className="nota">Nada aqui ainda. Rode uma coleta ou troque o filtro.</p>}
      {produtos && <p className="nota radar-contagem">Mostrando {lista.length.toLocaleString('pt-BR')} {produtos.length === lista.length && <>de {total.toLocaleString('pt-BR')}</>}</p>}
      {produtos && produtos.length < total && <button className="botao" disabled={carregando} onClick={maisProdutos}>{carregando ? 'Carregando…' : 'Carregar mais'}</button>}

      {(sugestoes?.length ?? 0) > 0 && (
        <div className="bloco">
          <h2>Nichos sugeridos</h2>
          <ul className="sugestoes">
            {sugestoes!.map((n) => (
              <li key={n.id}>
                <div><strong>{n.nome}</strong>{n.produtos != null && <span className="score-mini">{n.produtos} produtos</span>}{n.score != null && <span className="score-mini">{n.score}</span>}<p className="nota">{(n.motivos ?? []).join(' · ')}</p></div>
                <button className="botao pequeno" onClick={() => acompanhar(n.id, n.nome)}>Acompanhar</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

function Coleta({ c }: { c: RadarColeta }) {
  const rot = { OK: 'ok', BLOQUEADO: 'alerta', ERRO: 'alerta', PARCIAL: 'alerta', RODANDO: 'neutro' }[c.status]
  return (
    <div className={`coleta ${rot}`} title={c.erro ?? undefined}>
      <strong>{FONTE[c.fonte] ?? c.fonte}</strong>
      <span>{{ OK: `${c.itens} itens`, BLOQUEADO: 'Bloqueada pelo site', ERRO: 'Falhou', PARCIAL: 'Parcial', RODANDO: 'Rodando…' }[c.status]} · {quando(c.terminouEm ?? c.iniciadoEm)}</span>
    </div>
  )
}

function ResultadoLink({ url }: { url: string }) {
  const [aviso, setAviso] = useState('')
  async function copiar() {
    try {
      await navigator.clipboard.writeText(url)
      setAviso('Copiado!')
    } catch { setAviso('Selecione o link e copie manualmente.') }
  }
  return <div className="radar-link">
    <input aria-label="Meu link de afiliado" readOnly value={url} onFocus={e => e.target.select()} />
    <button className="botao pequeno" onClick={copiar}>Copiar</button>
    <a href={url} target="_blank" rel="noopener noreferrer">Abrir</a>
    <span role="status">{aviso}</span>
  </div>
}

interface PropsCartao {
  produto: RadarProduto
  usuario: Usuario
  link?: string
  aoGerar: (url: string) => void
  aoDecidir: (p: RadarProduto, s: RadarProduto['status']) => void
}

function Cartao({ produto, usuario, link, aoGerar, aoDecidir }: PropsCartao) {
  const [gerando, setGerando] = useState(false)
  const [falha, setFalha] = useState<{ texto: string; destino?: string; acao?: string }>()
  const podeGerar = usuario.frentes.includes('LINK')
  const p: RadarProduto = link && produto.status !== 'VIROU_VIDEO' ? { ...produto, status: 'APROVADO' } : produto
  const comissao = comissaoRadar(p)

  async function gerar() {
    setGerando(true)
    setFalha(undefined)
    try { aoGerar((await api.linkRadar(p.id)).url) }
    catch (e) {
      if (e instanceof ErroApi && e.status === 403) {
        setFalha({ texto: 'O seu plano não inclui link de afiliado', destino: '#/comprar', acao: 'Ver planos' })
      } else if (e instanceof ErroApi && e.status === 409 && e.message.startsWith('SEM_CREDENCIAL:')) {
        setFalha({ texto: e.message.slice('SEM_CREDENCIAL:'.length).trim(), destino: '#/integracoes', acao: 'Cadastrar em Integrações' })
      } else {
        setFalha({ texto: e instanceof ErroApi && e.status === 409 ? e.message : 'Não foi possível gerar o link agora. Tente de novo.' })
      }
    } finally { setGerando(false) }
  }

  const d = p.scoreDetalhe as Record<string, number | string | null>
  const href = `#/novo?produto=${encodeURIComponent(p.nome.slice(0, 120))}&radar=${p.id}`
  return (
    <article className="produto" data-status={p.status}>
      <div className="produto-img">{p.imagemUrl ? <img src={p.imagemUrl} alt="" loading="lazy" referrerPolicy="no-referrer" /> : <span aria-hidden="true">📦</span>}
        <span className="score" aria-label={`Pontuação ${p.score} de 100`}>{Math.round(p.score)}</span></div>
      <div className="produto-corpo">
        <p className="cartao-topo"><span>{MARKET[p.marketplace] ?? p.marketplace}</span>{p.nichoNome && <span>· {p.nichoNome}</span>}</p>
        <h3 title={p.nome}>{p.nome}</h3>
        <p className="produto-nums"><b>{BRL(p.preco)}</b>{p.avaliacao != null && <span>★ {p.avaliacao.toLocaleString('pt-BR')}</span>}
          {typeof d.avaliacoes_qtd === 'number' && <span>{d.avaliacoes_qtd.toLocaleString('pt-BR')} avaliações</span>}</p>
        <p className={comissao.tipo === 'ausente' ? 'nota' : 'radar-comissao'}
          title={comissao.tipo === 'estimada' ? dicaAmazon : undefined}>
          {comissao.texto}{comissao.tipo === 'estimada' && <span>estimada</span>}
        </p>
        <details className="porque"><summary>Por que essa nota?</summary>
          <ul>{PARTES.map(([k, nome, max]) => <li key={k}><span>{nome}</span><i><b style={{ width: `${Math.min(100, ((Number(d[k]) || 0) / max) * 100)}%` }} /></i><em>{Number(d[k]) || 0}/{max}</em></li>)}</ul>
          {typeof d.produto_generico === 'string' && <p className="nota">Lumi leu o título como: {d.produto_generico}</p>}
          {comissao.tipo === 'estimada' && <p className="nota">{dicaAmazon}</p>}
          <p className="nota">{p.vendas == null ? 'Avaliações indicam popularidade, não vendas.' : p.vendas.toLocaleString('pt-BR') + ' vendas'}</p>
        </details>
        {podeGerar && link && <>
          <strong role="status">{p.status === 'APROVADO' ? 'Produto aprovado' : 'Link gerado'}</strong>
          <ResultadoLink url={link} />
        </>}
        {falha && <div className="erro" role="alert">{falha.texto}
          {falha.destino && <a className="botao pequeno" href={falha.destino}>{falha.acao}</a>}
        </div>}
        <div className="produto-acoes">
          {podeGerar && !link && <button className="botao pequeno primario" disabled={gerando} onClick={gerar}>
            {gerando ? 'Gerando…' : 'Gerar meu link'}</button>}
          {usuario.frentes.includes('VIDEO3D') && (p.status === 'VIROU_VIDEO' && p.projetoId ? <a className="botao pequeno" href={`#/projeto/${p.projetoId}`}>Ver projeto</a>
            : <a className={`botao pequeno ${p.status === 'APROVADO' ? 'primario' : ''}`} href={href}>Criar vídeo</a>)}
          <a className="botao pequeno" href={p.url} target="_blank" rel="noopener noreferrer">Abrir página</a>
          {p.status === 'NOVO' && <button className="botao primario pequeno" disabled={gerando} onClick={() => aoDecidir(p, 'APROVADO')}>Aprovar</button>}
          {p.status === 'APROVADO' && <button className="botao pequeno" disabled={gerando} onClick={() => aoDecidir(p, 'NOVO')}>Tirar dos aprovados</button>}
          {p.status !== 'DESCARTADO' && p.status !== 'VIROU_VIDEO' && <button className="botao pequeno" disabled={gerando} onClick={() => aoDecidir(p, 'DESCARTADO')}>Descartar</button>}
          {p.status === 'DESCARTADO' && <button className="botao pequeno" disabled={gerando} onClick={() => aoDecidir(p, 'NOVO')}>Reavaliar</button>}
        </div>
      </div>
    </article>
  )
}
