import { useEffect, useState, type ReactNode } from 'react'
import { guardarMenu, menuRecolhido } from '../tema'
import { Icone } from './Icones'

export function Lateral({ children, pagina }: { children: ReactNode; pagina: string }) {
  const [recolhido, definir] = useState(menuRecolhido)
  const [aberto, abrir] = useState(false)
  useEffect(() => { abrir(false) }, [pagina])

  const alternar = () => {
    guardarMenu(!recolhido)
    definir(!recolhido)
  }
  return (
    <aside className="lateral" data-recolhido={recolhido} data-aberto={aberto}
      onKeyDown={e => {
        if (e.key === 'Escape' && aberto) {
          abrir(false)
          e.currentTarget.querySelector<HTMLButtonElement>('.nav-movel')?.focus()
        }
      }}
      onClick={e => { if ((e.target as Element).closest('a')) abrir(false) }}>
      <div className="nav-topo">
        <a href="#/" className="marca" aria-label="Arara Estúdio 2D e 3D"><img src="/icone.svg" alt="" width="30" height="30" /> <span>Arara</span> <small>estúdio IA</small></a>
        <button className="nav-toggle nav-desktop" onClick={alternar} aria-expanded={!recolhido}
          aria-controls="nav-principal" aria-label={recolhido ? 'Expandir menu' : 'Recolher menu'} title={recolhido ? 'Expandir menu' : 'Recolher menu'}>
          <Icone nome="menu" />
        </button>
        <button className="nav-toggle nav-movel" onClick={() => abrir(!aberto)} aria-expanded={aberto}
          aria-controls="nav-principal" aria-label={aberto ? 'Fechar menu' : 'Abrir menu'}>
          <Icone nome="menu" />
        </button>
      </div>
      {children}
    </aside>
  )
}
