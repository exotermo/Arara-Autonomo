import { useState } from 'react'
import { api, type RadarColeta, type RadarProduto, type Usuario } from '../api'
import { quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'

const BRL = (n: number | null) => n == null ? '—' : n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const MARKET: Record<string, string> = { AMAZON: 'Amazon', SHOPEE: 'Shopee', MERCADO_LIVRE: 'Mercado Livre', OUTRO: 'Outro' }
const FONTE: Record<string, string> = { amazon_br: 'Amazon · Mais vendidos', google_trends: 'Google Trends', youtube: 'YouTube', shopee_br: 'Shopee', mercado_livre_br: 'Mercado Livre' }
const PARTES: [string, string, number][] = [['demanda', 'Demanda', 30], ['prova_social', 'Prova social', 25], ['preco', 'Preço', 15], ['comissao', 'Comissão', 10], ['video', 'Cabe em vídeo 3D', 20]]

export function Radar({ usuario }: { usuario: Usuario }) {
  const [nicho, setNicho] = useState<string | null>(null)
  const [ver, setVer] = useState<'NOVO' | 'APROVADO' | 'DESCARTADO'>('NOVO')
  const [rodada, setRodada] = useState(0)
  const [erro, setErro] = useState<string | null>(null)
  const { dados: nichos } = useSondagem(api.radarNichos, 60000, [rodada])
  const { dados: sugestoes } = useSondagem(api.radarSugestoes, 60000, [rodada])
  const { dados: coletas } = useSondagem(api.radarColetas, 30000, [rodada])
  const { dados: produtos } = useSondagem(() => api.radarProdutos(nicho, ver === 'NOVO' ? undefined : ver), 30000, [nicho, ver, rodada])
  const admin = usuario.role === 'ADMIN'
  const lista = (produtos ?? []).filter((p) => ver !== 'NOVO' || p.status === 'NOVO' || p.status === 'APROVADO')

  const decidir = (p: RadarProduto, status: RadarProduto['status']) =>
    api.radarDecidir(p.id, status).then(() => { setErro(null); setRodada((r) => r + 1) }).catch((e: Error) => setErro(e.message))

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

      <div className="chips" role="group" aria-label="Nicho">
        <button className={`chip ${nicho === null ? 'ativo' : ''}`} onClick={() => setNicho(null)}>Todos</button>
        {(nichos ?? []).filter((n) => n.ativo).map((n) => (
          <button key={n.id} className={`chip ${nicho === n.slug ? 'ativo' : ''}`} onClick={() => setNicho(n.slug)}>
            {n.nome}{n.produtos ? <em>{n.produtos}</em> : null}
          </button>
        ))}
      </div>

      <div className="chips" role="group" aria-label="Situação">
        {(['NOVO', 'APROVADO', 'DESCARTADO'] as const).map((s) => (
          <button key={s} className={`chip ${ver === s ? 'ativo' : ''}`} onClick={() => setVer(s)}>{{ NOVO: 'Para avaliar', APROVADO: 'Aprovados', DESCARTADO: 'Descartados' }[s]}</button>
        ))}
      </div>
      {erro && <p className="erro" role="alert">{erro}</p>}

      <div className="radar-grade">
        {lista.map((p) => <Cartao key={p.id} p={p} admin={admin} aoDecidir={decidir} />)}
      </div>
      {produtos && lista.length === 0 && <p className="nota">Nada aqui ainda. Rode uma coleta ou troque o filtro.</p>}

      {(sugestoes?.length ?? 0) > 0 && (
        <div className="bloco">
          <h2>Nichos sugeridos</h2>
          <ul className="sugestoes">
            {sugestoes!.map((n) => (
              <li key={n.id}>
                <div><strong>{n.nome}</strong>{n.score != null && <span className="score-mini">{n.score}</span>}<p className="nota">{(n.motivos ?? []).join(' · ')}</p></div>
                {admin && <button className="botao pequeno" onClick={() => api.radarNichoAtivo(n.id, true).then(() => setRodada((r) => r + 1))}>Acompanhar</button>}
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

function Cartao({ p, admin, aoDecidir }: { p: RadarProduto; admin: boolean; aoDecidir: (p: RadarProduto, s: RadarProduto['status']) => void }) {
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
          <p className="nota">Avaliações são proxy de popularidade, não vendas. Comissão ainda desconhecida.</p>
        </details>
        <div className="produto-acoes">
          {p.status === 'VIROU_VIDEO' && p.projetoId ? <a className="botao pequeno" href={`#/projeto/${p.projetoId}`}>Ver projeto</a>
            : <a className="botao primario pequeno" href={href}>Criar vídeo</a>}
          <a className="botao pequeno" href={p.url} target="_blank" rel="noopener noreferrer">Abrir página</a>
          {admin && p.status !== 'DESCARTADO' && p.status !== 'VIROU_VIDEO' && <button className="botao pequeno" onClick={() => aoDecidir(p, 'DESCARTADO')}>Descartar</button>}
          {admin && p.status === 'DESCARTADO' && <button className="botao pequeno" onClick={() => aoDecidir(p, 'NOVO')}>Reavaliar</button>}
        </div>
      </div>
    </article>
  )
}
