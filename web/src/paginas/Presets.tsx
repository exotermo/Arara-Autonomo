import { PRESETS } from '../presets'

export function Presets() {
  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Presets de animação</h1>
          <p className="lide">Modelos de cena, câmera e reações reaproveitados entre vídeos. O preset pronto roda sem o Claude e só chama o Claude se o teste reprovar.</p>
        </div>
      </header>
      <div className="grade">
        {PRESETS.map((p) => (
          <div key={p.id} className={`cartao preset ${p.pronto ? '' : 'em-breve'}`}>
            <div className="preset-emoji" aria-hidden="true">{p.emoji}</div>
            <h3>{p.nome}</h3>
            <p className="nota">{p.desc}</p>
            <div className="cartao-topo">
              <span className={`selo ${p.pronto ? '' : 'amarelo'}`}>{p.pronto ? 'Disponível' : 'Em breve'}</span>
              {p.pronto && <span className="nota">Claude: {p.claude}</span>}
            </div>
            {p.pronto && <a className="botao" href="#/novo">Usar em um vídeo</a>}
          </div>
        ))}
      </div>
    </section>
  )
}
