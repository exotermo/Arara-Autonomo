import { useEffect, useState } from 'react'
import { api, type RadarColeta, type RadarProduto } from '../api'
import { quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'

const BRL = (n: number | null) => n == null ? '—' : n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const MARKET: Record<string, string> = { AMAZON: 'Amazon', SHOPEE: 'Shopee', MERCADO_LIVRE: 'Mercado Livre', OUTRO: 'Outro' }
const FONTE: Record<string, string> = { amazon_br: 'Amazon · listas públicas', google_trends: 'Google Trends', youtube: 'YouTube', shopee_br: 'Shopee', mercado_livre_br: 'Mercado Livre' }
const PARTES: [string, string, number][] = [['demanda', 'Demanda', 30], ['prova_social', 'Prova social', 25], ['preco', 'Preço', 15], ['comissao', 'Comissão', 10], ['video', 'Cabe em vídeo 3D', 20]]

export function Radar() {
  const [nicho, setNicho] = useState<string | null>(null)
  const [ver, setVer] = useState<'NOVO' | 'APROVADO' | 'DESCARTADO'>('NOVO')
  const [rodada, setRodada] = useState(0)
  const [erro, setErro] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const { dados: nichos } = useSondagem(api.radarNichos, 60000, [rodada])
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
  const filtro = { nicho: sub ? null : nicho, subnicho: sub ? nicho : null, status: ver === 'NOVO' ? 'NOVO' : ver === 'APROVADO' ? 'ATIVOS' : 'DESCARTADO', lista: listaFiltro || undefined, q: buscaAplicada }
  const { dados: pagina } = useSondagem(() => api.radarProdutos(filtro), 60000, [nicho, ver, rodada, listaFiltro, buscaAplicada])
  useEffect(() => { setExtra([]) }, [nicho, ver, rodada, listaFiltro, buscaAplicada])
  const produtos = pagina ? [...pagina.items, ...extra] : null
  const total = pagina?.total ?? 0
  const lista = produtos ?? []
  const maisProdutos = () => {
    setCarregando(true)
    api.radarProdutos({ ...filtro, offset: (produtos ?? []).length }).then((r) => setExtra((e) => [...e, ...r.items])).catch((e: Error) => setErro(e.message)).finally(() => setCarregando(false))
  }
  const ativos = (nichos ?? []).filter((n) => n.ativo)
  const totalProdutos = ativos.reduce((a, n) => a + (n.produtos ?? 0), 0)

  const decidir = (p: RadarProduto, status: RadarProduto['status']) =>
    api.radarDecidir(p.id, status).then(() => {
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
          <p className="lide">Candidatos por nicho, com a pontuação explicada. A nota é uma hipótese de potencial, não promessa de venda: você escolhe, o Arara cria o vídeo.</p>
        </div>
      </header>

      <div className="radar-coletas" aria-label="Última coleta por fonte">
        {(coletas ?? []).map((c) => <Coleta key={c.fonte} c={c} />)}
        {coletas && coletas.length === 0 && <p className="nota">Nenhuma coleta ainda. Rode <code>python -m arara_pesquisa.radar rodar --fonte amazon_br</code>.</p>}
      </div>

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
        <label className="busca">Buscar<input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="nome do produto" maxLength={60} /></label>
      </div>

      <div className="chips" role="group" aria-label="Situação">
        {(['NOVO', 'APROVADO', 'DESCARTADO'] as const).map((s) => (
          <button key={s} className={`chip ${ver === s ? 'ativo' : ''}`} onClick={() => setVer(s)}>{{ NOVO: 'Para avaliar', APROVADO: 'Aprovados', DESCARTADO: 'Descartados' }[s]}</button>
        ))}
      </div>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {aviso && <p className="aviso-ok" role="status">{aviso} <button className="botao pequeno" onClick={() => setAviso(null)}>Fechar</button></p>}

      <div className="radar-grade">
        {lista.map((p) => <Cartao key={p.id} p={p} aoDecidir={decidir} />)}
      </div>
      {produtos && lista.length === 0 && <p className="nota">Nada aqui ainda. Rode uma coleta ou troque o filtro.</p>}
      {produtos && <p className="nota radar-contagem">Mostrando {lista.length.toLocaleString('pt-BR')} de {total.toLocaleString('pt-BR')}</p>}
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

function Cartao({ p, aoDecidir }: { p: RadarProduto; aoDecidir: (p: RadarProduto, s: RadarProduto['status']) => void }) {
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
        <details className="porque"><summary>Por que essa nota?</summary>
          <ul>{PARTES.map(([k, nome, max]) => <li key={k}><span>{nome}</span><i><b style={{ width: `${Math.min(100, ((Number(d[k]) || 0) / max) * 100)}%` }} /></i><em>{Number(d[k]) || 0}/{max}</em></li>)}</ul>
          {typeof d.produto_generico === 'string' && <p className="nota">Lumi leu o título como: {d.produto_generico}</p>}
          <p className="nota">{p.comissaoPct != null ? `Comissão ${p.comissaoPct.toLocaleString('pt-BR')}% e ${(p.vendas ?? 0).toLocaleString('pt-BR')} vendas, da API oficial de afiliados.` : 'Avaliações são proxy de popularidade, não vendas. Comissão ainda desconhecida.'}</p>
        </details>
        <div className="produto-acoes">
          {p.status === 'VIROU_VIDEO' && p.projetoId ? <a className="botao pequeno" href={`#/projeto/${p.projetoId}`}>Ver projeto</a>
            : <a className={`botao pequeno ${p.status === 'APROVADO' ? 'primario' : ''}`} href={href}>Criar vídeo</a>}
          <a className="botao pequeno" href={p.url} target="_blank" rel="noopener noreferrer">Abrir página</a>
          {p.status === 'NOVO' && <button className="botao primario pequeno" onClick={() => aoDecidir(p, 'APROVADO')}>Aprovar</button>}
          {p.status === 'APROVADO' && <button className="botao pequeno" onClick={() => aoDecidir(p, 'NOVO')}>Tirar dos aprovados</button>}
          {p.status !== 'DESCARTADO' && p.status !== 'VIROU_VIDEO' && <button className="botao pequeno" onClick={() => aoDecidir(p, 'DESCARTADO')}>Descartar</button>}
          {p.status === 'DESCARTADO' && <button className="botao pequeno" onClick={() => aoDecidir(p, 'NOVO')}>Reavaliar</button>}
        </div>
      </div>
    </article>
  )
}
