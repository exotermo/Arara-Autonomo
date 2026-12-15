import { useMemo, useState } from 'react'
import { api, type ResumoProjeto } from '../api'
import { etapas, posicao, precisaAcao, progressoGeral } from '../etapas'
import { Barra, LinhaEtapas, quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'

type Filtro = 'todos' | 'andamento' | 'acao' | 'prontos'

function filtrar(p: ResumoProjeto, f: Filtro) {
  if (f === 'todos') return true
  if (f === 'prontos') return p.status === 'VIDEO_APPROVED'
  if (f === 'acao') return precisaAcao(p) || posicao(p).estado === 'espera'
  return p.status !== 'VIDEO_APPROVED' && posicao(p).estado !== 'falhou'
}

export function Painel() {
  const { dados, erro } = useSondagem(api.projetos, 5000, [])
  const [filtro, setFiltro] = useState<Filtro>('todos')
  const lista = useMemo(() => (dados ?? []).filter((p) => filtrar(p, filtro)), [dados, filtro])
  const n = (f: Filtro) => (dados ?? []).filter((p) => filtrar(p, f)).length

  return (
    <section>
      <div className="cabecalho">
        <h1>Projetos</h1>
        <div className="abas">
          {(['todos', 'andamento', 'acao', 'prontos'] as Filtro[]).map((f) => (
            <button key={f} className={filtro === f ? 'ativo' : ''} onClick={() => setFiltro(f)}>
              {{ todos: 'Todos', andamento: 'Em andamento', acao: 'Esperando você', prontos: 'Prontos' }[f]}
              <span className="contagem">{n(f)}</span>
            </button>
          ))}
        </div>
      </div>
      {erro && <p className="erro">Não consegui ler a API: {erro}</p>}
      {!dados && !erro && <p className="vazio">Carregando…</p>}
      {dados && lista.length === 0 && (
        <div className="vazio">
          <p>Nenhum projeto aqui.</p>
          <a className="botao primario" href="#/novo">Criar o primeiro vídeo</a>
        </div>
      )}
      <div className="grade">
        {lista.map((p) => <Cartao key={p.id} p={p} />)}
      </div>
    </section>
  )
}

function Cartao({ p }: { p: ResumoProjeto }) {
  const pos = posicao(p)
  const titulo = p.titulo || p.topic
  return (
    <a className="cartao" href={`#/projeto/${p.id}`}>
      <div className="cartao-topo">
        <span className={`selo ${p.origin === 'CLIENTE' ? 'cliente' : ''}`}>{p.origin === 'CLIENTE' ? 'Cliente' : 'Afiliado'}</span>
        <span className="versao">v{p.version}</span>
        <span className="quando">{quando(p.progressAt ?? p.updatedAt)}</span>
      </div>
      <h3>{titulo}</h3>
      {p.apelido && <p className="apelido">“{p.apelido}”</p>}
      <LinhaEtapas etapas={etapas(p)} compacta />
      <p className={`situacao ${pos.estado}`}>{pos.detalhe}</p>
      <Barra pct={progressoGeral(p)} animada={pos.estado === 'atual'} />
    </a>
  )
}
