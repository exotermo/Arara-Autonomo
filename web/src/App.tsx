import { frenteDa, useRota, type Rota } from './rota'
import { Inicio } from './paginas/Inicio'
import { Estudio } from './paginas/Estudio'
import { NovoVideo } from './paginas/NovoVideo'
import { Projeto } from './paginas/Projeto'
import { Link } from './paginas/Link'
import { Radar } from './paginas/Radar'
import { Presets } from './paginas/Presets'
import { Conta } from './paginas/Conta'
import { Icone, type NomeIcone } from './componentes/Icones'

const NAV: { href: string; rotulo: string; icone: NomeIcone; ativa: (r: Rota) => boolean; frente?: string; grupo: string }[] = [
  { href: '#/', rotulo: 'Início', icone: 'inicio', ativa: (r) => r.pagina === 'inicio', grupo: '' },
  { href: '#/estudio', rotulo: 'Roteiro → Vídeo 3D', icone: 'roteiro', frente: 'roteiro', grupo: 'Frentes',
    ativa: (r) => ['estudio', 'novo', 'projeto'].includes(r.pagina) },
  { href: '#/link', rotulo: 'Vídeo + link + postagem', icone: 'link', frente: 'link', grupo: 'Frentes', ativa: (r) => r.pagina === 'link' },
  { href: '#/radar', rotulo: 'Radar de produtos', icone: 'radar', frente: 'radar', grupo: 'Frentes', ativa: (r) => r.pagina === 'radar' },
  { href: '#/presets', rotulo: 'Presets', icone: 'presets', grupo: 'Biblioteca', ativa: (r) => r.pagina === 'presets' },
  { href: '#/conta', rotulo: 'Integrações', icone: 'conta', grupo: 'Biblioteca', ativa: (r) => r.pagina === 'conta' },
]

export function App() {
  const rota = useRota()
  let grupo = '__'
  return (
    <div className="app" data-frente={frenteDa(rota)}>
      <a className="pular" href="#conteudo" onClick={(e) => { e.preventDefault(); document.getElementById('conteudo')?.focus() }}>Pular para o conteúdo</a>
      <aside className="lateral">
        <a href="#/" className="marca"><img src="/icone.svg" alt="" width="30" height="30" /> <span>Arara</span><small>estúdio 3D</small></a>
        <a href="#/novo" className="botao primario novo"><Icone nome="mais" tamanho={16} /> Novo vídeo</a>
        <nav aria-label="Principal">
          {NAV.map((n) => {
            const cabeca = n.grupo !== grupo ? (grupo = n.grupo, n.grupo) : null
            return (
              <div key={n.href} className="nav-item-grupo">
                {cabeca && <p className="nav-grupo">{cabeca}</p>}
                <a href={n.href} data-frente={n.frente} className={n.ativa(rota) ? 'ativo' : ''} aria-current={n.ativa(rota) ? 'page' : undefined}>
                  <span className="nav-ico"><Icone nome={n.icone} /></span>{n.rotulo}
                </a>
              </div>
            )
          })}
        </nav>
        <p className="lateral-rodape">Aprovações pelo WhatsApp · publicação pausada</p>
      </aside>
      <main id="conteudo" tabIndex={-1}>
        {rota.pagina === 'inicio' && <Inicio />}
        {rota.pagina === 'estudio' && <Estudio />}
        {rota.pagina === 'novo' && <NovoVideo />}
        {rota.pagina === 'projeto' && <Projeto id={rota.id} />}
        {rota.pagina === 'link' && <Link />}
        {rota.pagina === 'radar' && <Radar />}
        {rota.pagina === 'presets' && <Presets />}
        {rota.pagina === 'conta' && <Conta />}
      </main>
    </div>
  )
}
