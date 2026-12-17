import { useMemo, useState } from 'react'
import { api, type ResumoProjeto } from '../api'
import { posicao, precisaAcao } from '../etapas'
import { Cartao } from '../componentes/Projetos'
import { Lottie } from '../componentes/Lottie'
import pasta from '../animacoes/pasta.json'
import { Esqueleto, Vazio } from '../componentes/Basicos'
import { Icone } from '../componentes/Icones'
import { useSondagem } from '../rota'

type Filtro = 'todos' | 'andamento' | 'acao' | 'prontos'
const ROTULOS: Record<Filtro, string> = { todos: 'Todos', andamento: 'Em andamento', acao: 'Esperando você', prontos: 'Prontos' }

export function filtrar(p: ResumoProjeto, f: Filtro) {
  if (f === 'todos') return true
  if (f === 'prontos') return p.status === 'VIDEO_APPROVED'
  if (f === 'acao') return precisaAcao(p) || posicao(p).estado === 'espera'
  return p.status !== 'VIDEO_APPROVED' && posicao(p).estado !== 'falhou'
}

export function Estudio() {
  const [arquivados, setArquivados] = useState(false)
  const [rodada, setRodada] = useState(0)
  const { dados, erro } = useSondagem(() => api.projetos(arquivados), 5000, [arquivados, rodada])
  const [filtro, setFiltro] = useState<Filtro>('todos')
  const arquivar = (p: ResumoProjeto) => api.arquivar(p.id, !arquivados).then(() => setRodada((r) => r + 1)).catch(() => setRodada((r) => r + 1))
  const [busca, setBusca] = useState('')
  const lista = useMemo(() => {
    const q = busca.trim().toLowerCase()
    return (dados ?? []).filter((p) => filtrar(p, filtro)
      && (!q || `${p.titulo ?? ''} ${p.topic} ${p.apelido ?? ''}`.toLowerCase().includes(q)))
  }, [dados, filtro, busca])
  const n = (f: Filtro) => (dados ?? []).filter((p) => filtrar(p, f)).length

  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Frente 1</p>
          <h1>Roteiro → Vídeo 3D</h1>
          <p className="lide">Você traz a ideia ou o roteiro, escolhe um preset e acompanha cada etapa até o vídeo aprovado.</p>
        </div>
        <a className="botao primario" href="#/novo"><Icone nome="mais" tamanho={16} /> Novo vídeo</a>
      </header>
      <div className="barra-filtros">
        <div className="abas" role="tablist">
          {(Object.keys(ROTULOS) as Filtro[]).map((f) => (
            <button key={f} role="tab" aria-selected={filtro === f} className={filtro === f ? 'ativo' : ''} onClick={() => setFiltro(f)}>
              {ROTULOS[f]}<span className="contagem">{n(f)}</span>
            </button>
          ))}
        </div>
        <button className={`botao pequeno ${arquivados ? 'ativo' : ''}`} type="button" aria-pressed={arquivados}
          onClick={() => { setArquivados(!arquivados); setFiltro('todos') }}><Icone nome="arquivo" tamanho={14} /> Arquivados</button>
        <label className="busca"><Icone nome="busca" tamanho={16} />
          <input type="search" placeholder="Buscar projeto" value={busca} onChange={(e) => setBusca(e.target.value)} aria-label="Buscar projeto" />
        </label>
      </div>
      {erro && <p className="erro">Não consegui ler a API: {erro}</p>}
      {!dados && !erro && <Esqueleto />}
      {dados && lista.length === 0 && (
        <Vazio icone={<Lottie src={pasta} />} titulo={busca || filtro !== 'todos' ? 'Nada com esse filtro' : 'Nenhum vídeo ainda'}
          texto="Crie o primeiro e acompanhe cada etapa por aqui e pelo WhatsApp."
          acao={<a className="botao primario" href="#/novo">Criar vídeo</a>} />
      )}
      <div className="grade">{lista.map((p) => <Cartao key={p.id} p={p} arquivado={arquivados} aoArquivar={arquivar} />)}</div>
    </section>
  )
}
