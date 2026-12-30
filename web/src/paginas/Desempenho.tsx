import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { Esqueleto } from '../componentes/Basicos'
import { Icone } from '../componentes/Icones'
import { MarcaIntegracao } from '../componentes/MarcaIntegracao'
import {
  aplicarPreferencia, compacto, melhorVideo, percentual, reais, redeLider, semDados, variacao, widgets,
  formatarVsGeral, progressoSugestoes, rotuloTipo, type Desempenho, type Dia, type Padrao, type Rede, type Widget,
} from '../desempenho'
import './desempenho.css'

const chave = 'arara.widgets.desempenho'
type Preferencia = ReturnType<typeof aplicarPreferencia>

function preferencias() {
  try {
    const dados = JSON.parse(localStorage.getItem(chave) ?? '{}')
    if (dados && typeof dados === 'object' && !Array.isArray(dados)) return dados
  } catch { /* O navegador pode bloquear o armazenamento. */ }
  return {}
}

function ler(usuario: string) {
  const p = preferencias()[usuario]
  return aplicarPreferencia(Array.isArray(p?.ordem) ? p.ordem : [], Array.isArray(p?.ocultos) ? p.ocultos : [])
}

export function PainelDesempenho({ usuario }: { usuario: string }) {
  const [dias, periodo] = useState(30)
  const [aberto, abrir] = useState(false)
  const [pref, definir] = useState(() => ler(usuario))
  const [falha, avisar] = useState(false)

  function salvar(nova: Preferencia) {
    definir(nova)
    try {
      localStorage.setItem(chave, JSON.stringify({ ...preferencias(), [usuario]: nova }))
      avisar(false)
    } catch { avisar(true) }
  }

  return <section className="desempenho" aria-labelledby="titulo-desempenho">
    <header className="titulo-central">
      <h2 id="titulo-desempenho">Desempenho</h2>
      <div className="acoes-central">
        <select aria-label="Período do desempenho" value={dias} onChange={e => periodo(Number(e.target.value))}>
          {[7, 30, 90].map(n => <option key={n} value={n}>Últimos {n} dias</option>)}
        </select>
        <button className="botao" aria-expanded={aberto} onClick={() => abrir(!aberto)}>
          <Icone nome="engrenagem" tamanho={17} /> Personalizar
        </button>
        <Relatorio dias={dias} />
      </div>
    </header>
    {aberto && <Personalizar pref={pref} salvar={salvar} />}
    {falha && <p role="status">Não foi possível salvar a personalização neste navegador.</p>}
    <Resultados dias={dias} visiveis={pref.ordem.filter(id => !pref.ocultos.includes(id))} />
  </section>
}

function Relatorio({ dias }: { dias: number }) {
  const [estado, definir] = useState<'pronto' | 'gerando' | 'erro'>('pronto')

  async function baixar() {
    definir('gerando')
    try {
      await api.baixarRelatorio(dias)
      definir('pronto')
    } catch { definir('erro') }
  }

  return <div className="dp-relatorio">
    <button className="botao" disabled={estado === 'gerando'} onClick={baixar}>
      {estado === 'gerando' ? 'Gerando…' : 'Baixar relatório (PDF)'}
    </button>
    {estado === 'erro' && <p className="erro" role="alert">Não consegui gerar o relatório. Tente de novo.</p>}
  </div>
}

function Personalizar({ pref: { ordem, ocultos }, salvar }: { pref: Preferencia; salvar: (p: Preferencia) => void }) {
  function mover(i: number, passo: number) {
    const nova = [...ordem]
    const [id] = nova.splice(i, 1)
    nova.splice(i + passo, 0, id)
    salvar({ ordem: nova, ocultos })
  }
  return <ol className="indicador dp-opcoes" aria-label="Ordem e visibilidade dos cartões">
    {ordem.map((id, i) => <li key={id}>
      <label><input type="checkbox" role="switch" checked={!ocultos.includes(id)}
        onChange={e => salvar({ ordem, ocultos: e.target.checked ? ocultos.filter(x => x !== id) : [...ocultos, id] })} />
        {widgets[id]}</label>
      <button className="botao" aria-label={'Subir ' + widgets[id]} disabled={!i} onClick={() => mover(i, -1)}>↑</button>
      <button className="botao" aria-label={'Descer ' + widgets[id]} disabled={i === ordem.length - 1} onClick={() => mover(i, 1)}>↓</button>
    </li>)}
  </ol>
}

function useConsulta<T>(carregar: () => Promise<T>) {
  const [resposta, definir] = useState<{ origem: typeof carregar; dados?: T; erro?: string }>()
  const [tentativa, tentar] = useState(0)
  useEffect(() => {
    let ativo = true
    carregar().then(dados => { if (ativo) definir({ origem: carregar, dados }) })
      .catch(e => { if (ativo) definir({ origem: carregar, erro: e.message }) })
    return () => { ativo = false }
  }, [carregar, tentativa])

  const atual = resposta?.origem === carregar ? resposta : undefined
  const repetir = () => { definir(undefined); tentar(n => n + 1) }
  return { dados: atual?.dados, erro: atual?.erro, repetir }
}

function cartoesPeriodo(dados: Desempenho) {
  const vazio = semDados(dados)
  const nomeRede = (codigo: string) => dados.porRede.find(r => r.rede === codigo)?.nome ?? codigo
  const melhor = melhorVideo(dados.porVideo)
  return {
    resumo: !vazio && <Resumo dados={dados} />,
    evolucao: !vazio && <Evolucao serie={dados.serie} />,
    redes: !vazio && <Redes redes={dados.porRede} />,
    melhor: melhor && <>
      <Selo rede={melhor.rede} nome={nomeRede(melhor.rede)} />
      <strong className="dp-titulo">{melhor.titulo}</strong>
      <p>{compacto(melhor.views)} visualizações · {percentual(melhor.engajamento)} de engajamento</p>
      <div className="acoes-central">
        {melhor.url && /^https?:\/\//i.test(melhor.url) &&
          <a className="atalho" href={melhor.url} target="_blank" rel="noopener noreferrer">Abrir publicação ↗</a>}
        <a className="atalho" href={'#/projeto/' + melhor.projetoId}>Abrir projeto →</a>
      </div>
    </>,
    vendas: <Vendas vendas={dados.vendas} />,
    ranking: dados.porVideo.length > 0 && <Ranking videos={dados.porVideo} nomeRede={nomeRede} />,
  }
}

function Resultados({ dias, visiveis }: { dias: number; visiveis: Widget[] }) {
  const carregar = useCallback(() => api.desempenho(dias), [dias])
  const { dados, erro, repetir } = useConsulta(carregar)
  const cartoes = { ...(dados && cartoesPeriodo(dados)), sugestoes: <SugestoesVideo /> }

  return <>
    {erro ? <div className="indicador"><p role="alert" className="erro">{erro}</p>
      <button className="botao" onClick={repetir}>Tentar de novo</button></div>
      : !dados && <Esqueleto n={2} />}
    {dados && dados.avisos.length > 0 && <aside className="dp-avisos" aria-label="Avisos de coleta">
      {dados.avisos.map((texto, i) => <p key={i}>{texto}</p>)}
      {dados.avisos.some(t => /reconecte/i.test(t)) && <a className="atalho" href="#/integracoes">Abrir integrações →</a>}
    </aside>}
    {dados && semDados(dados) && <div className="indicador dp-vazio">
      <Icone nome="relogio" tamanho={30} />
      <h3>{dados.porVideo.length ? 'Aguardando a primeira coleta' : 'Ainda não há vídeos publicados neste período'}</h3>
      <p>O Arara consulta as redes uma vez por dia, depois das 6h. As métricas aparecem aqui após a coleta.</p>
    </div>}
    {!visiveis.length && <p className="nota">Todos os cartões estão ocultos. Use Personalizar para escolher o que ver.</p>}
    <div className="dp-grade">
      {visiveis.map(id => cartoes[id] && <article key={id} className={'indicador dp-' + id}>
        <h3>{widgets[id]}</h3>{cartoes[id]}
      </article>)}
    </div>
    {dados?.observacao && <p className="nota">{dados.observacao}</p>}
  </>
}

function Resumo({ dados }: { dados: Desempenho }) {
  const { views, likes, comentarios, engajamento } = dados.totais
  const mudanca = variacao(dados.serie)
  return <>
    <dl className="dp-valores">
      <div><dt>Visualizações</dt><dd>{compacto(views)}</dd></div>
      <div><dt>Curtidas</dt><dd>{compacto(likes)}</dd></div>
      <div><dt>Comentários</dt><dd>{compacto(comentarios)}</dd></div>
      <div><dt>Engajamento</dt><dd>{percentual(engajamento)}</dd></div>
    </dl>
    <p className="nota">Totais acumulados até a última coleta.</p>
    {mudanca != null && <p><b>{mudanca > 0 ? '+' : ''}{percentual(mudanca)}</b> em novas visualizações nos últimos 7 dias em relação aos 7 anteriores.</p>}
  </>
}

const data = (dia: string) => dia.slice(5).split('-').reverse().join('/')

function Evolucao({ serie }: { serie: Dia[] }) {
  if (!serie.length) return <p>As novas visualizações aparecem a partir da segunda coleta.</p>
  const dias = [...serie].sort((a, b) => a.dia.localeCompare(b.dia))
  const pico = Math.max(...dias.map(d => d.views))
  const passo = 480 / dias.length
  const largura = Math.min(36, passo * .75)
  return <>
    <div className="linha-valor">Novas visualizações <b>Pico de {compacto(pico)}</b></div>
    <svg className="dp-grafico" role="img" viewBox="0 0 480 120" preserveAspectRatio="none">
      <title>Novas visualizações por dia entre coletas. Valores na tabela abaixo.</title>
      {[1, 60, 119].map(y => <path key={y} d={'M0 ' + y + 'h480'} stroke="var(--linha)" />)}
      {dias.map(({ dia, views }, i) => {
        const altura = 118 * views / (pico || 1)
        return <rect key={dia} x={passo * (i + .5) - largura / 2} y={119 - altura} width={largura} height={altura} rx="2">
          <title>{data(dia)} · {views.toLocaleString('pt-BR')} visualizações</title>
        </rect>
      })}
    </svg>
    <div className="linha-valor"><span>{data(dias[0].dia)}</span>{dias.length > 1 && data(dias[dias.length - 1].dia)}</div>
    <details><summary>Ver tabela diária</summary>
      <table aria-label="Novas visualizações por dia"><thead><tr><th>Dia</th><th>Novas visualizações</th></tr></thead>
        <tbody>{dias.map(d => <tr key={d.dia}><th scope="row">{data(d.dia)}</th><td>{d.views.toLocaleString('pt-BR')}</td></tr>)}</tbody>
      </table>
    </details>
  </>
}

function Selo({ rede, nome }: { rede: string; nome: string }) {
  const provider = rede.startsWith('YOUTUBE') ? 'GOOGLE' : /^(IG_|FACEBOOK|INSTAGRAM)/.test(rede) ? 'META' : rede
  return <span className="dp-selo"><MarcaIntegracao provider={provider} />{nome}</span>
}

function Redes({ redes }: { redes: Rede[] }) {
  const pico = redeLider(redes)?.views
  return <>
    <p className="nota">Visualizações acumuladas</p>
    {redes.map(r => <div key={r.rede}>
      <div className="linha-valor"><Selo rede={r.rede} nome={r.nome} />
        <b>{compacto(r.views)}{r.views == null && ' aguardando coleta'}</b></div>
      {r.views != null && <div className="dp-barra"><div style={{ width: (pico ? r.views * 100 / pico : 0) + '%' }} /></div>}
    </div>)}
  </>
}

function Vendas({ vendas }: { vendas: Desempenho['vendas'] }) {
  if (!vendas.pedidos) return <p>A comissão aparece quando a loja confirmar as vendas.</p>
  return <>
    <strong className="valor">{reais(vendas.comissao)}</strong>
    <p>Comissão sobre {reais(vendas.valor)} em vendas · {vendas.pedidos} {vendas.pedidos === 1 ? 'pedido' : 'pedidos'}</p>
    {vendas.porLoja.map(l => <div className="linha-valor" key={l.loja}>
      <span>{l.loja.replaceAll('_', ' ')} · {l.pedidos} {l.pedidos === 1 ? 'pedido' : 'pedidos'}</span><b>{reais(l.comissao)}</b>
    </div>)}
  </>
}

function Ranking({ videos, nomeRede }: { videos: Desempenho['porVideo']; nomeRede: (codigo: string) => string }) {
  const ordem = [...videos].sort((a, b) => (b.views ?? -1) - (a.views ?? -1))
  const retencao = videos.some(v => v.retencao != null)
  return <>
    <p className="nota">Visualizações acumuladas até a última coleta. Novas visualizações mostram a diferença entre as duas últimas coletas.</p>
    <small className="dp-dica">Role a tabela para o lado para ver todas as métricas →</small>
    <div className="dp-rolagem" role="region" aria-label="Ranking de vídeos" tabIndex={0}>
      <table><thead><tr><th>Vídeo</th><th>Rede</th><th>Visualizações</th><th>Engajamento</th>
        {retencao && <th>Retenção</th>}<th>Novas visualizações</th></tr></thead>
        <tbody>{ordem.map(v => <tr key={v.publicacaoId}>
          <th scope="row"><a href={'#/projeto/' + v.projetoId}>{v.titulo}</a>
            {v.views == null && <small>aguardando coleta</small>}</th>
          <td>{nomeRede(v.rede)}</td><td>{v.views?.toLocaleString('pt-BR') ?? '—'}</td>
          <td>{percentual(v.engajamento)}</td>{retencao && <td>{percentual(v.retencao)}</td>}
          <td>{v.novasViews?.toLocaleString('pt-BR') ?? '—'}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </>
}

function SugestoesVideo() {
  const { dados, erro, repetir } = useConsulta(api.sugestoes)
  if (erro) return <>
    <p role="alert" className="erro">Não consegui carregar as sugestões. {erro}</p>
    <button className="botao" onClick={repetir}>Tentar de novo</button>
  </>
  if (!dados) return <p role="status" className="nota">Carregando sugestões…</p>

  const { medidos, minimo, mensagem, padroes, sugestoes } = dados
  if (!dados.pronto) return <>
    <p>{mensagem}</p>
    <strong>{medidos} / {minimo} vídeos com métrica</strong>
    <div className="dp-barra" role="progressbar" aria-label="Vídeos com métrica"
      aria-valuemin={0} aria-valuemax={minimo} aria-valuenow={Math.min(minimo, Math.max(0, medidos))}>
      <div style={{ width: progressoSugestoes(medidos, minimo) + '%' }} />
    </div>
  </>

  return <>
    <p className="nota">{mensagem}</p>
    {sugestoes.length > 0 && <ul className="dp-ideias">
      {sugestoes.map(({ tipo, titulo, motivo }, i) => <li key={i}>
        <span className="dp-selo">{rotuloTipo(tipo)}</span>
        <h4>{titulo}</h4>
        <p>{motivo}</p>
      </li>)}
    </ul>}
    {(padroes.porNicho.length > 0 || padroes.porRede.length > 0) &&
      <small className="dp-dica">Role as tabelas para o lado para ver todas as métricas →</small>}
    <TabelaPadroes titulo="Por nicho" coluna="Nicho" grupos={padroes.porNicho} />
    <TabelaPadroes titulo="Por rede" coluna="Rede" grupos={padroes.porRede} />
  </>
}

function TabelaPadroes({ titulo, coluna, grupos }: {
  titulo: string; coluna: string; grupos: (Padrao & ({ nicho: string } | { rede: string }))[]
}) {
  if (!grupos.length) return null
  return <div className="dp-rolagem" role="region" aria-label={titulo} tabIndex={0}>
    <table>
      <caption>{titulo}</caption>
      <thead><tr><th>{coluna}</th><th>Vídeos</th><th>Visualizações médias</th>
        <th>Engajamento</th><th>Comparação</th></tr></thead>
      <tbody>{grupos.map(g => {
        const nome = 'nicho' in g ? g.nicho : g.rede
        return <tr key={nome}>
          <th scope="row">{nome}</th>
          <td>{g.videos.toLocaleString('pt-BR')}</td>
          <td>{g.viewsMedia.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}</td>
          <td>{percentual(g.engajamentoMedio)}</td>
          <td>{formatarVsGeral(g.vsGeral)}</td>
        </tr>
      })}</tbody>
    </table>
  </div>
}
