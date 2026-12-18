import { useCallback, useEffect, useState } from 'react'
import { api, type IntegracaoGoogle } from '../api'
import { parametros } from '../rota'
import { Icone } from '../componentes/Icones'
import './integracoes.css'
import { Automacao } from './Automacao'

const ERROS: Record<string, string> = {
  negado: 'Você cancelou no Google. Nada foi conectado.',
  permissao: 'A permissão de postar vídeos não foi marcada. Conecte de novo e deixe-a marcada: sem ela não conseguimos publicar.',
  expirado: 'A tentativa expirou. Tente conectar novamente.',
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
  const [google, setGoogle] = useState<IntegracaoGoogle | null>()
  const [erro, setErro] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const carregar = useCallback(() => api.integracoes().then((r) => setGoogle(r.items[0] ?? null)).catch((e: Error) => { setGoogle(null); setErro(e.message) }), [])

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

  const revogada = google?.status === 'REVOGADA'
  const estado = google === undefined ? 'Verificando…' : !google ? 'Indisponível'
    : google.conectado ? 'Conectado' : !google.configurado ? 'Aguardando configuração'
    : revogada ? 'Acesso revogado' : 'Não conectado'

  return (
    <section className="integracoes">
      <header className="pagina-topo">
        <div>
          <h1>Integrações</h1>
          <p className="lide">Gerencie onde publicar seus vídeos e receber avisos.</p>
        </div>
      </header>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {aviso && <p className="aviso-ok" role="status">{aviso}</p>}

      <h2>Canais</h2>
      <div className="canais">
        <article className="cartao canal">
          <div className="canal-topo">
            <svg aria-hidden="true" width="38" height="38" viewBox="0 0 40 40">
              <rect x="1" y="7" width="38" height="26" rx="7" fill="#ef233c" />
              <path fill="white" d="M17 14v12l10-6z" />
            </svg>
            <h3>YouTube</h3>
            <span className="canal-estado" data-ativo={google?.conectado} role="status">{estado}</span>
          </div>
          <p>Publique Shorts no seu canal pelo Arara.</p>
          {google?.conectado && <p className="nota"><strong>{google.conta}</strong>
            {google.desde && <> · desde {new Date(google.desde).toLocaleDateString('pt-BR')}</>}</p>}
          {google && !google.configurado && <p className="nota">O administrador precisa configurar as credenciais do Google para liberar a conexão.</p>}
          {revogada && google?.configurado && <p className="nota">Reconecte sua conta para voltar a publicar.</p>}
          <div className="canal-acoes">
            {google?.conectado
              ? <button className="botao" onClick={desconectar} disabled={ocupado}>{ocupado ? 'Desconectando…' : 'Desconectar'}</button>
              : google?.configurado && <button className="botao primario" onClick={conectar} disabled={ocupado}>
                {ocupado ? 'Abrindo o Google…' : revogada ? 'Reconectar com Google' : 'Conectar com Google'}
              </button>}
            {google === null && <button className="botao" onClick={() => { setErro(null); setGoogle(undefined); carregar() }}>Tentar novamente</button>}
            <details>
              <summary>Permissões</summary>
              <p className="nota">O Arara pode identificar a conta e enviar vídeos. Não lê nem apaga o conteúdo do canal. Você pode revogar o acesso a qualquer momento.</p>
            </details>
          </div>
        </article>

        <article className="cartao canal">
          <div className="canal-topo">
            <svg aria-hidden="true" width="38" height="38" viewBox="0 0 40 40">
              <path fill="#16ad60" d="M4 36l2-8a17 17 0 1 1 6 6z" />
              <path fill="white" d="M14 11q-4 2-2 7 4 8 12 10 5 1 6-5l-6-3-2 3q-4-2-6-6l2-2-2-4z" />
            </svg>
            <h3>WhatsApp</h3>
            <span className="canal-estado" data-ativo="true">Conectado</span>
          </div>
          <p>Acompanhe o progresso dos vídeos e responda a pedidos de aprovação.</p>
          <div className="canal-origem"><Icone nome="check" /> Gerenciado pelo servidor via Pombo</div>
        </article>
      </div>

      <Automacao />
      <article className="cartao api-presets">
        <h3>Presets pela API</h3>
        <p>Use <code>presets:read</code> para listar e consultar presets e <code>presets:write</code> para criar, editar, duplicar ou apagar os seus.</p>
        <a href="/api/v1/public/preset-schema.json">Consultar o schema JSON</a>
        <pre><code>{`curl -X POST ${location.origin}/api/v1/open/presets \\
  -H "Authorization: Bearer $ARARA_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"titulo":"Meu 2D rápido","motor":"2d_papel","camera":{"corte_s":1.2}}'`}</code></pre>
      </article>
      <h2>Outras integrações</h2>
      <div className="grupo-integracoes">
        <Catalogo via />
        <Catalogo via={false} />
      </div>
    </section>
  )
}

function Catalogo({ via }: { via: boolean }) {
  const grupos = CATALOGO.map(c => ({ ...c, itens: c.itens.filter(i => !!i.via === via) }))
  const total = grupos.reduce((n, c) => n + c.itens.length, 0)
  return (
    <details>
      <summary>
        <span className="integracao-icone"><Icone nome={via ? 'conta' : 'relogio'} /></span>
        <span>{via ? 'Disponíveis por automação' : 'Em breve'}</span>
        <span className="integracao-quantidade">{total}</span>
      </summary>
      <div className="integracao-conteudo">
        {via && <p className="nota">Use as chaves de API ou os webhooks acima. Os modelos para n8n ficam em <code>docs/integracoes/n8n</code> no projeto.</p>}
        {grupos.filter(c => c.itens.length > 0).map(c => (
          <section key={c.categoria} className="catalogo-grupo">
            <h3>{c.categoria}</h3>
            {c.itens.map(i => <div key={i.nome}><strong>{i.nome}</strong><p className="nota">{i.texto}</p></div>)}
          </section>
        ))}
      </div>
    </details>
  )
}
