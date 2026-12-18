import { Icone } from '../componentes/Icones'
import { useState } from 'react'
import { api, type EntregaWebhook, type WebhookCfg } from '../api'
import { useSondagem } from '../rota'

const quando = (iso: string | null) => iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—'
const copiar = (t: string) => navigator.clipboard?.writeText(t).catch(() => undefined)

const NOME_ESCOPO: Record<string, string> = {
  'projects:read': 'Ver projetos', 'projects:write': 'Criar vídeos', 'files:read': 'Baixar o vídeo final', 'events:read': 'Consultar eventos',
  'presets:read': 'Consultar presets (presets:read)', 'presets:write': 'Gerenciar presets (presets:write)',
  'radar:read': 'Ver produtos do Radar', 'radar:write': 'Aprovar/descartar produtos',
}
const NOME_EVENTO: Record<string, string> = {
  'project.created': 'Projeto criado', 'project.status_changed': 'Etapa do projeto mudou', 'script.approval_requested': 'Roteiro aguarda aprovação', 'video.ready': 'Vídeo pronto para aprovar',
  'video.approved': 'Vídeo aprovado', 'video.rejected': 'Vídeo rejeitado', 'production.finished': 'Produção terminou', 'production.failed': 'Produção falhou',
  'radar.product.approved': 'Produto do Radar aprovado', 'plan.activated': 'Plano ativado',
}

/** Segredo ou chave mostrados uma única vez, com cópia. */
function MostrarUmaVez({ titulo, valor, aoFechar }: { titulo: string; valor: string; aoFechar: () => void }) {
  const [copiado, setCopiado] = useState(false)
  return (
    <div className="bloco segredo-unico" role="status">
      <strong>{titulo}</strong>
      <p className="nota">Copie agora e guarde num lugar seguro: por segurança, não conseguimos mostrar de novo.</p>
      <code className="segredo">{valor}</code>
      <p><button className="botao pequeno" onClick={() => { copiar(valor); setCopiado(true) }}>{copiado ? 'Copiado ✓' : 'Copiar'}</button> <button className="botao pequeno" onClick={aoFechar}>Já guardei</button></p>
    </div>
  )
}

function ChavesApi() {
  const [rodada, setRodada] = useState(0)
  const { dados, erro } = useSondagem(api.chavesApi, 30000, [rodada])
  const [nome, setNome] = useState('')
  const [escopos, setEscopos] = useState<string[]>([])
  const [dias, setDias] = useState('')
  const [problema, setProblema] = useState<string | null>(null)
  const [nova, setNova] = useState<string | null>(null)
  const alternar = (e: string) => setEscopos((x) => x.includes(e) ? x.filter((y) => y !== e) : [...x, e])
  const criar = (ev: React.FormEvent) => {
    ev.preventDefault(); setProblema(null)
    api.criarChaveApi({ nome, escopos, ...(dias ? { expiraDias: Number(dias) } : {}) }).then((r) => { setNova(r.chave); setNome(''); setEscopos([]); setRodada((x) => x + 1) }).catch((e: Error) => setProblema(e.message))
  }
  const revogar = (id: string, n: string) => { if (confirm(`Revogar a chave "${n}"? Tudo que usa essa chave para de funcionar na hora.`)) api.revogarChaveApi(id).then(() => setRodada((x) => x + 1)).catch((e: Error) => setProblema(e.message)) }
  return (
    <details>
      <summary>
        <span className="integracao-icone"><Icone nome="link" /></span>
        <span>Chaves de API
          <small>Permita que outros aplicativos consultem dados ou criem vídeos.</small>
          {erro && <small className="integracao-alerta">Falha ao consultar chaves</small>}
        </span>
        {dados && <span className="integracao-quantidade">{dados.items.length}</span>}
      </summary>
      <div className="integracao-conteudo">
        <p className="nota">Escolha as permissões de cada chave para n8n, Zapier, Make ou scripts. Você pode revogar uma chave a qualquer momento.</p>
        {(erro || problema) && <p className="erro" role="alert">{problema ?? erro}</p>}
        {nova && <MostrarUmaVez titulo="Sua nova chave de API" valor={nova} aoFechar={() => setNova(null)} />}
        <ul className="aprovacoes">
          {(dados?.items ?? []).map((k) => (
            <li key={k.id}>
              <div><strong>{k.nome}</strong> <code>ak_{k.prefixo}…</code>
                <p className="nota">{k.escopos.split(',').map((e) => NOME_ESCOPO[e] ?? e).join(' · ')} · criada {quando(k.criadaEm)} · último uso {quando(k.ultimoUsoEm)}{k.expiraEm ? ` · vence ${quando(k.expiraEm)}` : ''}</p></div>
              <button className="botao pequeno" onClick={() => revogar(k.id, k.nome)}>Revogar</button>
            </li>
          ))}
        </ul>
        {dados && dados.items.length === 0 && <p className="nota">Nenhuma chave ainda.</p>}
        <form onSubmit={criar} className="form-linha">
          <label>Nome<input required maxLength={60} value={nome} onChange={(e) => setNome(e.target.value)} placeholder="n8n, Zapier…" /></label>
          <fieldset><legend>O que a chave pode fazer</legend>
            {(dados?.escopos ?? []).map((e) => <label key={e} className="aceite"><input type="checkbox" checked={escopos.includes(e)} onChange={() => alternar(e)} /> {NOME_ESCOPO[e] ?? e}</label>)}
          </fieldset>
          <label>Validade<select value={dias} onChange={(e) => setDias(e.target.value)}><option value="">Sem vencimento</option><option value="30">30 dias</option><option value="90">90 dias</option><option value="365">1 ano</option></select></label>
          <button className="botao primario" disabled={!nome.trim() || escopos.length === 0}>Criar chave</button>
        </form>
        <details><summary>Como usar</summary>
          <pre className="codigo">{`curl https://SEU-DOMINIO/api/v1/open/projects \\\n  -H "Authorization: Bearer ak_SUA_CHAVE"`}</pre>
          <p className="nota">Especificação completa: <a href="/api/v1/open/openapi.yaml" target="_blank" rel="noopener">openapi.yaml</a>. Limite de 60 pedidos por minuto por chave.</p>
        </details>
      </div>
    </details>
  )
}

function Entregas({ id }: { id: string }) {
  const { dados } = useSondagem(() => api.entregasWebhook(id), 8000, [id])
  const cor = (e: EntregaWebhook) => e.status === 'ENVIADO' ? 'ok' : e.status === 'FALHOU' ? 'erro' : 'nota'
  return (
    <ul className="entregas">
      {(dados?.items ?? []).map((e) => <li key={e.id} className={cor(e)}>{quando(e.criadoEm)} · {e.tipo} · {e.status === 'ENVIADO' ? `entregue (${e.httpStatus})` : e.status === 'FALHOU' ? `falhou: ${e.erro}` : `tentativa ${e.tentativas}${e.erro ? ` (${e.erro})` : ''}, próxima ${quando(e.proximoEnvio)}`}</li>)}
      {dados && dados.items.length === 0 && <li className="nota">Nenhuma entrega ainda. Use “Enviar teste”.</li>}
    </ul>
  )
}

function Webhooks() {
  const [rodada, setRodada] = useState(0)
  const { dados, erro } = useSondagem(api.webhooks, 15000, [rodada])
  const [url, setUrl] = useState('')
  const [eventos, setEventos] = useState<string[]>([])
  const [problema, setProblema] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const [segredo, setSegredo] = useState<string | null>(null)
  const [aberto, setAberto] = useState<string | null>(null)
  const alternar = (e: string) => setEventos((x) => x.includes(e) ? x.filter((y) => y !== e) : [...x, e])
  const acao = (f: () => Promise<unknown>, ok?: string) => { setProblema(null); setAviso(null); f().then(() => { if (ok) setAviso(ok); setRodada((x) => x + 1) }).catch((e: Error) => setProblema(e.message)) }
  const criar = (ev: React.FormEvent) => { ev.preventDefault(); setProblema(null); api.criarWebhook({ url, eventos }).then((r) => { setSegredo(r.segredo); setUrl(''); setEventos([]); setRodada((x) => x + 1) }).catch((e: Error) => setProblema(e.message)) }
  const remover = (w: WebhookCfg) => { if (confirm(`Remover o webhook ${w.url}?`)) acao(() => api.removerWebhook(w.id)) }
  return (
    <details>
      <summary>
        <span className="integracao-icone"><Icone nome="zap" /></span>
        <span>Webhooks
          <small>Avise outros sistemas sobre eventos como a aprovação de um vídeo.</small>
          {erro ? <small className="integracao-alerta">Falha ao consultar webhooks</small>
            : dados?.items.some(w => w.ativo ? w.falhasSeguidas > 0 : w.desativadoMotivo) &&
              <small className="integracao-alerta">Verifique as falhas de entrega</small>}
        </span>
        {dados && <span className="integracao-quantidade">{dados.items.length}</span>}
      </summary>
      <div className="integracao-conteudo">
        <p className="nota">Cadastre uma URL pública HTTPS e escolha os eventos. Os avisos assinados incluem apenas identificadores e status. Consulte os detalhes pela API.</p>
        {(erro || problema) && <p className="erro" role="alert">{problema ?? erro}</p>}
        {aviso && <p className="aviso-ok" role="status">{aviso}</p>}
        {segredo && <MostrarUmaVez titulo="Segredo de assinatura deste webhook" valor={segredo} aoFechar={() => setSegredo(null)} />}
        <ul className="aprovacoes">
          {(dados?.items ?? []).map((w) => (
            <li key={w.id}>
              <div><strong>{w.url}</strong> <span className="selo">{w.ativo ? 'Ativo' : 'Desativado'}</span>
                <p className="nota">{w.eventos === '*' ? 'Todos os eventos' : w.eventos.split(',').map((e) => NOME_EVENTO[e] ?? e).join(' · ')}</p>
                {!w.ativo && w.desativadoMotivo && <p className="erro">{w.desativadoMotivo}</p>}
                {w.ativo && w.falhasSeguidas > 0 && <p className="erro">{w.falhasSeguidas} entrega(s) seguida(s) falharam.</p>}
                {aberto === w.id && <Entregas id={w.id} />}</div>
              <div className="acoes">
                {w.ativo && <button className="botao pequeno" onClick={() => acao(() => api.testarWebhook(w.id), 'Teste enviado: veja nas entregas.')}>Enviar teste</button>}
                <button className="botao pequeno" onClick={() => setAberto(aberto === w.id ? null : w.id)}>{aberto === w.id ? 'Ocultar entregas' : 'Entregas'}</button>
                <button className="botao pequeno" onClick={() => acao(() => api.mudarWebhook(w.id, { ativo: !w.ativo }))}>{w.ativo ? 'Pausar' : 'Reativar'}</button>
                <button className="botao pequeno" onClick={() => remover(w)}>Remover</button>
              </div>
            </li>
          ))}
        </ul>
        {dados && dados.items.length === 0 && <p className="nota">Nenhum webhook ainda.</p>}
        <form onSubmit={criar} className="form-linha">
          <label>Endereço (HTTPS)<input type="url" required maxLength={500} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://n8n.seudominio.com/webhook/arara" /></label>
          <fieldset><legend>Eventos</legend>
            <label className="aceite"><input type="checkbox" checked={eventos.includes('*')} onChange={() => setEventos(eventos.includes('*') ? [] : ['*'])} /> Todos</label>
            {!eventos.includes('*') && (dados?.eventosDisponiveis ?? []).map((e) => <label key={e} className="aceite"><input type="checkbox" checked={eventos.includes(e)} onChange={() => alternar(e)} /> {NOME_EVENTO[e] ?? e}</label>)}
          </fieldset>
          <button className="botao primario" disabled={!url || eventos.length === 0}>Criar webhook</button>
        </form>
      </div>
    </details>
  )
}

/** Automação e API: chaves e webhooks, a porta de entrada para n8n, Zapier, Make e scripts. */
export function Automacao() {
  return (
    <section aria-labelledby="automacao">
      <h2 id="automacao">Automação e API</h2>
      <div className="grupo-integracoes">
        <ChavesApi />
        <Webhooks />
      </div>
    </section>
  )
}
