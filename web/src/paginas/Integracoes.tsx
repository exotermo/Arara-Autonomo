import { useCallback, useEffect, useState } from 'react'
import { api, type IntegracaoGoogle } from '../api'
import { parametros } from '../rota'
import { SeloStatus } from '../componentes/Basicos'
import { Automacao } from './Automacao'

const ERROS: Record<string, string> = {
  negado: 'Você cancelou no Google. Nada foi conectado.',
  permissao: 'A permissão de postar vídeos não foi marcada. Conecte de novo e deixe-a marcada: sem ela não conseguimos publicar.',
  expirado: 'A tentativa expirou. Clique em Conectar de novo.',
  invalido: 'Não consegui concluir a conexão. Tente de novo.',
  falha: 'O Google não respondeu como esperado. Tente de novo em instantes.',
}

/** Catálogo honesto: o que depende de aprovação de terceiros aparece como "Em breve", com o motivo; "via automação" já dá para ligar hoje. */
interface Item { nome: string; texto: string; via?: boolean }
const CATALOGO: { categoria: string; itens: Item[] }[] = [
  { categoria: 'Redes sociais', itens: [
    { nome: 'TikTok', texto: 'Permissão de postagem (Content Posting). Depende da aprovação do nosso app pelo TikTok.' },
    { nome: 'Instagram e Facebook', texto: 'Conta profissional ligada a uma Página. Depende da revisão do nosso app pela Meta.' },
    { nome: 'Kwai', texto: 'Postagem assistida pelo navegador.' },
  ] },
  { categoria: 'Avisos', itens: [
    { nome: 'Telegram', texto: 'Aviso de vídeo pronto e aprovações. Já dá para ligar por webhook (modelo n8n pronto).', via: true },
    { nome: 'Slack e Discord', texto: 'Avisos no canal da equipe. Já dá para ligar por webhook (modelo n8n pronto para Discord).', via: true },
    { nome: 'E-mail resumido', texto: 'Resumo diário do que ficou pronto e do que espera você.' },
  ] },
  { categoria: 'Entrega e armazenamento', itens: [
    { nome: 'Google Drive e Dropbox', texto: 'Enviar o vídeo final para a sua pasta. Hoje: use o evento de vídeo aprovado mais o download pela API.', via: true },
    { nome: 'S3, R2 e Backblaze', texto: 'Exportar para o seu bucket. Hoje: pela API aberta.', via: true },
  ] },
  { categoria: 'Afiliados e lojas', itens: [
    { nome: 'Shopee', texto: 'Geração automática do link de afiliado a partir do produto aprovado.' },
    { nome: 'Mercado Livre, Amazon e Magalu', texto: 'Links e comissões dos seus programas de afiliados.' },
    { nome: 'Hotmart e Kiwify', texto: 'Produtos digitais com comissão.' },
  ] },
  { categoria: 'Dados', itens: [
    { nome: 'Google Sheets', texto: 'Produtos aprovados do Radar e pedidos de vídeo em planilha (modelos n8n prontos).', via: true },
    { nome: 'Calendário (iCal)', texto: 'Suas postagens agendadas no calendário do celular.' },
    { nome: 'YouTube Analytics', texto: 'Desempenho dos vídeos alimentando a nota do Radar.' },
  ] },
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
      <h2>Redes e avisos conectados</h2>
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
        <div className="bloco destino">
          <strong>WhatsApp (Pombo) <SeloStatus status="disponivel" /></strong>
          <p className="nota">Aprovações e barra de progresso. Já funciona neste ambiente.</p>
          <button className="botao" disabled>Conectado no servidor</button>
        </div>
      </div>
      <Automacao />
      {CATALOGO.map((c) => (
        <section key={c.categoria} aria-label={c.categoria}>
          <h2>{c.categoria}</h2>
          <div className="destinos">
            {c.itens.map((i) => (
              <div key={i.nome} className="bloco destino">
                <strong>{i.nome} {i.via ? <span className="selo">Via automação</span> : <SeloStatus status="breve" />}</strong>
                <p className="nota">{i.texto}</p>
                <button className="botao" disabled>{i.via ? 'Use Automação e API' : 'Em breve'}</button>
              </div>
            ))}
          </div>
        </section>
      ))}
      <p className="nota">Os acessos das suas contas ficam cifrados, nunca aparecem em tela nem em log, e login, 2FA e CAPTCHA são sempre feitos por você, no site da rede.</p>
    </section>
  )
}
