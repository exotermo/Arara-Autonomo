import { SeloStatus } from '../componentes/Basicos'

const INTEGRACOES = [
  { nome: 'Google e YouTube', texto: 'Login e permissão para postar Shorts no seu canal.' },
  { nome: 'TikTok', texto: 'Permissão de postagem (Content Posting).' },
  { nome: 'Instagram', texto: 'Conta profissional ligada a uma Página do Facebook.' },
  { nome: 'WhatsApp (Pombo)', texto: 'Aprovações e barra de progresso. Já funciona neste ambiente.' },
]

export function Integracoes() {
  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Integrações <SeloStatus status="breve" /></h1>
          <p className="lide">Conecte as redes onde o Arara pode postar. Cada permissão é mínima e pode ser revogada em um clique.</p>
        </div>
      </header>
      <div className="destinos">
        {INTEGRACOES.map((i) => (
          <div key={i.nome} className="bloco destino">
            <strong>{i.nome}</strong>
            <p className="nota">{i.texto}</p>
            <button className="botao" disabled>{i.nome.startsWith('WhatsApp') ? 'Conectado no servidor' : 'Conectar (em breve)'}</button>
          </div>
        ))}
      </div>
      <p className="nota">Os acessos das suas contas nunca aparecem em tela nem em log. Login, 2FA e CAPTCHA são sempre feitos por você.</p>
    </section>
  )
}
