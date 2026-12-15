import { useRota } from './rota'
import { Painel } from './paginas/Painel'
import { NovoVideo } from './paginas/NovoVideo'
import { Projeto } from './paginas/Projeto'

export function App() {
  const rota = useRota()
  return (
    <div className="app">
      <header className="topo">
        <a href="#/" className="marca"><span className="marca-ico">🦜</span> Arara <small>estúdio 3D</small></a>
        <nav>
          <a href="#/" className={rota.pagina === 'painel' ? 'ativo' : ''}>Projetos</a>
          <a href="#/novo" className="botao primario">+ Novo vídeo</a>
        </nav>
      </header>
      <main>
        {rota.pagina === 'painel' && <Painel />}
        {rota.pagina === 'novo' && <NovoVideo />}
        {rota.pagina === 'projeto' && <Projeto id={rota.id} />}
      </main>
    </div>
  )
}
