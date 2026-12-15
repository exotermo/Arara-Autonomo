import { useCallback, useEffect, useState } from 'react'
import { api, type IntegracaoGoogle } from '../api'
import { parametros } from '../rota'
import { SeloStatus } from '../componentes/Basicos'

const ERROS: Record<string, string> = {
  negado: 'Você cancelou no Google. Nada foi conectado.',
  permissao: 'A permissão de postar vídeos não foi marcada. Conecte de novo e deixe-a marcada: sem ela não conseguimos publicar.',
  expirado: 'A tentativa expirou. Clique em Conectar de novo.',
  invalido: 'Não consegui concluir a conexão. Tente de novo.',
  falha: 'O Google não respondeu como esperado. Tente de novo em instantes.',
}

const EM_BREVE = [
  { nome: 'TikTok', texto: 'Permissão de postagem (Content Posting). Depende da aprovação do nosso app pelo TikTok.' },
  { nome: 'Instagram e Facebook', texto: 'Conta profissional ligada a uma Página. Depende da revisão do nosso app pela Meta.' },
]

export function Integracoes() {
  const [google, setGoogle] = useState<IntegracaoGoogle | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const carregar = useCallback(() => api.integracoes().then((r) => setGoogle(r.items[0] ?? null)).catch((e: Error) => setErro(e.message)), [])

  useEffect(() => {
    const p = parametros(location.hash)   // o Google devolve o usuário para #/integracoes?conectado=google ou ?erro=…
    if (p.get('conectado') === 'google') setAviso('Google conectado. Já podemos postar no seu YouTube.')
    else if (p.get('erro')) setErro(ERROS[p.get('erro')!] ?? ERROS.invalido)
    if (p.size) history.replaceState(null, '', '#/integracoes')
    carregar()
  }, [carregar])

  const conectar = () => {
    setOcupado(true); setErro(null)
    api.integracaoGoogleIniciar().then((r) => { location.href = r.url }).catch((e: Error) => { setErro(e.message); setOcupado(false) })
  }
  const desconectar = () => {
    if (!confirm('Desconectar o Google? Revogamos o acesso e paramos de postar no seu YouTube. Você pode conectar de novo quando quiser.')) return
    setOcupado(true); setErro(null); setAviso(null)
    api.integracaoGoogleDesconectar().then((r) => { setAviso(r.revogadoNoGoogle ? 'Desconectado e revogado no Google.' : 'Desconectado aqui. Não consegui avisar o Google: se quiser, remova o acesso em myaccount.google.com/permissions.'); return carregar() })
      .catch((e: Error) => setErro(e.message)).finally(() => setOcupado(false))
  }

  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Integrações</h1>
          <p className="lide">Conecte as redes onde o Arara pode postar. Cada permissão é mínima e pode ser revogada em um clique.</p>
        </div>
      </header>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {aviso && <p className="aviso-ok" role="status">{aviso}</p>}
      <div className="destinos">
        <div className="bloco destino">
          <strong>Google e YouTube {google?.conectado ? <SeloStatus status="disponivel" /> : google && !google.configurado ? <SeloStatus status="construcao" /> : null}</strong>
          <p className="nota">Posta Shorts no seu canal. Pedimos só duas permissões: enviar vídeos e saber qual conta foi ligada. Não lemos nem apagamos nada do seu canal.</p>
          {google?.conectado && <p>Conta: <b>{google.conta}</b>{google.desde && <span className="nota"> · desde {new Date(google.desde).toLocaleDateString('pt-BR')}</span>}</p>}
          {google && google.status === 'REVOGADA' && <p className="erro">O acesso foi removido no Google. Conecte de novo para voltar a postar.</p>}
          {google && !google.configurado && <p className="nota">A conexão com o Google ainda não foi configurada neste ambiente (falta o administrador cadastrar as credenciais).</p>}
          {google?.conectado
            ? <button className="botao" onClick={desconectar} disabled={ocupado}>Desconectar</button>
            : <button className="botao primario" onClick={conectar} disabled={ocupado || !google?.configurado}>{ocupado ? 'Abrindo o Google…' : 'Conectar com Google'}</button>}
        </div>
        {EM_BREVE.map((i) => (
          <div key={i.nome} className="bloco destino">
            <strong>{i.nome} <SeloStatus status="breve" /></strong>
            <p className="nota">{i.texto}</p>
            <button className="botao" disabled>Em breve</button>
          </div>
        ))}
        <div className="bloco destino">
          <strong>WhatsApp (Pombo) <SeloStatus status="disponivel" /></strong>
          <p className="nota">Aprovações e barra de progresso. Já funciona neste ambiente.</p>
          <button className="botao" disabled>Conectado no servidor</button>
        </div>
      </div>
      <p className="nota">Os acessos das suas contas ficam cifrados, nunca aparecem em tela nem em log, e login, 2FA e CAPTCHA são sempre feitos por você, no site da rede.</p>
    </section>
  )
}
