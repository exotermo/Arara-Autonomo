import { useEffect, useState } from 'react'
import { api, type Avisos, type IntegracoesConta, type ItemCredencial, type ItemIntegracao, type LinkAfiliado } from '../api'
import { estadoIntegracao, permiteDrive, retornoOAuth } from '../integracoes'
import { parametros } from '../rota'
import { Icone } from '../componentes/Icones'
import { MarcaIntegracao } from '../componentes/MarcaIntegracao'
import { Automacao } from './Automacao'
import './integracoes.css'

const descricoes: Record<string, string> = {
  GOOGLE: 'Envie vídeos ao YouTube, receba arquivos no Drive e acompanhe o desempenho do canal.',
  TIKTOK: 'Envie vídeos ao TikTok e acompanhe as métricas das publicações.',
  INSTAGRAM: 'Publique Reels e Stories na sua conta profissional do Instagram (Criador ou Empresa). Não precisa de Página do Facebook.',
  META: 'Use uma Página do Facebook e a conta profissional do Instagram ligada a ela.',
}

export function Integracoes({ radar }: { radar: boolean }) {
  const [dados, definir] = useState<IntegracoesConta>()
  const [erro, falhar] = useState('')
  const [rodada, repetir] = useState(0)
  const [retorno, limpar] = useState(() => parametros(location.hash))

  useEffect(() => {
    if (retorno.has('conectado') || retorno.has('erro')) history.replaceState(history.state, '', '#/integracoes')
  }, [retorno])

  useEffect(() => {
    let ativo = true
    falhar('')
    api.integracoes().then(r => { if (ativo) definir(r) }).catch(e => { if (ativo) falhar(e.message) })
    return () => { ativo = false }
  }, [rodada])

  function atualizar(item: ItemIntegracao) {
    limpar(new URLSearchParams())
    definir(d => d && { ...d, items: d.items.map(i => i.slug === item.slug ? item : i) })
  }
  const aviso = dados && retornoOAuth(retorno, dados.items)
  const canais = dados?.items.filter(i => i.tipo !== 'credencial') ?? []
  const lojas = dados?.items.filter(i => i.tipo === 'credencial') ?? []
  const conversores = lojas.filter(i => i.geraLink && i.conectado)
  return (
    <section className="integracoes">
      <header className="pagina-topo">
        <div>
          <h1>Integrações</h1>
          <p className="lide">Conecte seus canais e lojas e escolha como receber vídeos e avisos.</p>
        </div>
      </header>
      {erro && <div className="erro" role="alert">{erro} <button className="botao" onClick={() => repetir(n => n + 1)}>Tentar novamente</button></div>}
      {aviso && <p className={aviso.erro ? 'erro' : 'aviso-ok'} role={aviso.erro ? 'alert' : 'status'}>{aviso.texto}</p>}
      {!dados && !erro && <p role="status">Verificando conexões…</p>}
      <h2>Canais de publicação</h2>
      <div className="canais">
        {canais.map(i => <Provedor key={i.slug} item={i} atualizar={atualizar} />)}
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

      {dados && <>
        <h2>Afiliados e lojas</h2>
        <div className="canais">
          {lojas.map(i => <Provedor key={i.slug} item={i} atualizar={atualizar} />)}
        </div>
        {conversores.length > 0 && <Conversor key={JSON.stringify(conversores.map(i => [i.slug, i.conta]))} />}
        <h2>Avisos</h2>
        <Preferencias radar={radar} inicial={dados.avisos} drive={permiteDrive(dados.items)} />
      </>}
      <Automacao />
      <article className="cartao api-presets">
        <h3>Presets pela API</h3>
        <p>Use <code>presets:read</code> para listar e consultar presets e <code>presets:write</code> para criar, editar, duplicar ou apagar os seus.</p>
        <a href="/api/v1/public/preset-schema.json" target="_blank" rel="noopener">Consultar o schema JSON</a>
        <pre><code>{`curl -X POST ${location.origin}/api/v1/open/presets \\
  -H "Authorization: Bearer $ARARA_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"titulo":"Meu 2D rápido","motor":"2d_papel","camera":{"corte_s":1.2}}'`}</code></pre>
      </article>
      <article className="cartao canal documentos-api">
        <h3>Documentação da API</h3>
        <a href="/api/docs" target="_blank" rel="noopener">Swagger da API e dos webhooks</a>
        <a href="/api/v1/open/openapi.yaml" target="_blank" rel="noopener">OpenAPI (YAML)</a>
        <a href="/api/v1/public/preset-schema.json" target="_blank" rel="noopener">Schema do preset</a>
      </article>
    </section>
  )
}

function Provedor({ item, atualizar }: { item: ItemIntegracao; atualizar: (i: ItemIntegracao) => void }) {
  const [ocupado, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  const [aviso, avisar] = useState('')
  const [trocar, editar] = useState(false)
  const [instagram, definirInstagram] = useState<boolean>()
  const estado = estadoIntegracao(item)
  const descricao = item.tipo === 'credencial' ? item.descricao : descricoes[item.provider]
  const paginas = item.tipo === 'oauth' && item.provider === 'META' && item.conectado ? item.paginas ?? [] : []
  const pagina = paginas.find(p => p.escolhida)
  const falta = estado === 'Falta permissão'

  async function executar(acao: () => Promise<void>) {
    ocupar(true)
    falhar('')
    avisar('')
    try { await acao() }
    catch (e) { falhar((e as Error).message) }
    finally { ocupar(false) }
  }

  function desconectar() {
    const motivo = item.tipo === 'oauth' ? 'Revogamos o acesso e paramos de postar nessa conta.' : 'As credenciais salvas serão removidas.'
    if (!confirm(`Desconectar ${item.nome}? ${motivo} Você pode conectar de novo quando quiser.`)) return
    executar(async () => {
      const r = await api.integracaoDesconectar(item.slug)
      if (!r.desconectado) throw new Error('Não foi possível desconectar a conta.')
      const limpo = { conectado: false, status: undefined, conta: undefined, desde: undefined }
      if (item.tipo === 'oauth') atualizar({ ...item, ...limpo, faltando: [], paginas: [] })
      if (item.tipo === 'credencial') atualizar({ ...item, ...limpo, erro: undefined })
      avisar(r.revogadoNoProvedor === false
        ? `Desconectado no Arara. Remova também o acesso no site de ${item.nome}.`
        : `${item.nome} desconectado.`)
    })
  }

  return <article className="cartao canal" data-provedor={item.slug} aria-busy={ocupado}>
    <div className="canal-topo">
      <MarcaIntegracao provider={item.provider} />
      <h3>{item.provider === 'GOOGLE' ? 'YouTube, Drive e Analytics' : item.nome}</h3>
      <span role="status" className="canal-estado" data-ativo={estado === 'Conectado'} data-falta={falta}>{estado}</span>
    </div>
    {descricao && <p>{descricao}</p>}
    {item.provider === 'TIKTOK' && item.conectado && <a href="#/arquivos/tiktok">Meus vídeos no TikTok</a>}
    {item.limite && <p className="nota">{item.limite}</p>}
    {item.tipo === 'credencial' && <>
      <div className="capacidades">
        {item.geraLink && <span>Gera o link de afiliado</span>}
        {item.leVendas && <span>Lê vendas e comissões</span>}
      </div>
      {item.erro && <p className="erro" role="alert">{item.erro}</p>}
    </>}
    {item.conectado && item.conta && <p className="nota"><strong>{item.conta}</strong>
      {item.desde && <> · desde {new Date(item.desde).toLocaleDateString('pt-BR')}</>}</p>}
    {erro && <p className="erro" role="alert">{erro}</p>}
    {aviso && <p className="nota" role="status">{aviso}</p>}
    {item.tipo !== 'assistido' && (!item.configurado
      ? <p className="nota">O administrador precisa configurar o app de {item.nome} (veja docs/integracoes/credenciais.md)</p>
      : item.tipo === 'oauth' ? <>
        {falta && <p className="falta-permissao">Falta autorizar {Array.from(new Set(item.faltando)).join(' e ')}.</p>}
        {paginas.length > 1 && <label>Postar na Página
          <select value={pagina?.id ?? ''} disabled={ocupado} onChange={e => {
            const id = e.target.value
            executar(async () => {
              const r = await api.integracaoPaginaMeta(id)
              definirInstagram(r.instagram)
              atualizar({ ...item, conta: r.conta, paginas: paginas.map(p => ({ ...p, escolhida: p.id === r.paginaId })) })
            })
          }}>
            {!pagina && <option disabled value="">Escolha a Página</option>}
            {paginas.map(p => <option key={p.id} value={p.id}>{p.nome}{p.instagram && ` · ${p.instagram}`}</option>)}
          </select>
        </label>}
        {pagina && !(instagram ?? pagina.instagram) && <p className="nota" role="status">Esta Página não tem Instagram profissional ligado: só posta no Facebook</p>}
        <div className="canal-acoes">
          {(!item.conectado || falta) && <button className="botao primario" disabled={ocupado}
            onClick={() => executar(async () => {
              const r = await api.integracaoIniciar(item.slug)
              location.href = r.url
            })}>{falta || item.status === 'REVOGADA' ? 'Reconectar' : 'Conectar'}</button>}
          {item.conectado && <button className="botao" disabled={ocupado} onClick={desconectar}>Desconectar</button>}
        </div>
      </> : item.conectado && !trocar
        ? <div className="canal-acoes">
          <button className="botao primario" disabled={ocupado} onClick={() => { editar(true); falhar(''); avisar('') }}>Trocar credenciais</button>
          <button className="botao" disabled={ocupado} onClick={desconectar}>Desconectar</button>
        </div>
        : <Credenciais item={item} ocupado={ocupado} cancelar={() => { editar(false); falhar('') }}
          enviar={campos => executar(async () => {
            const r = await api.integracaoCredenciais(item.slug, campos)
            atualizar({ ...item, conectado: r.conectado, conta: r.conta, erro: undefined, desde: undefined })
            editar(false)
            avisar('Credenciais testadas e salvas.')
          })} />)}
  </article>
}

function Credenciais({ item, ocupado, cancelar, enviar }: {
  item: ItemCredencial; ocupado: boolean; cancelar: () => void; enviar: (campos: Record<string, string>) => void
}) {
  return <form className="credenciais" autoComplete="off" onSubmit={e => {
    e.preventDefault()
    const form = e.currentTarget
    const dados = new FormData(form)
    const campos = Object.fromEntries(item.campos.map(c => [c.nome, String(dados.get(c.nome) ?? '')]))
    form.reset()
    enviar(campos)
  }}>
    {item.campos.map(c => <label key={c.nome}>{c.rotulo}
      <input type={c.segredo ? 'password' : 'text'} name={c.nome} required disabled={ocupado}
        autoComplete="off" autoCapitalize="none" spellCheck={false} />
      {c.dica && <small>{c.dica}</small>}
    </label>)}
    <div className="canal-acoes">
      <button className="botao primario" disabled={ocupado}>{ocupado ? 'Testando…' : 'Testar e salvar'}</button>
      {item.conectado && <button type="button" className="botao" disabled={ocupado} onClick={cancelar}>Cancelar</button>}
    </div>
  </form>
}

function Conversor() {
  const [url, digitar] = useState('')
  const [resultado, mostrar] = useState<LinkAfiliado>()
  const [ocupado, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  const [copiado, marcar] = useState(false)

  async function converter(e: React.FormEvent) {
    e.preventDefault()
    ocupar(true)
    falhar('')
    mostrar(undefined)
    marcar(false)
    try { mostrar(await api.afiliadoConverter(url.trim())) }
    catch (e) { falhar((e as Error).message) }
    finally { ocupar(false) }
  }
  async function copiar() {
    if (!resultado) return
    try {
      await navigator.clipboard.writeText(resultado.url)
      marcar(true)
      falhar('')
    } catch { falhar('Selecione o endereço acima e copie manualmente.') }
  }

  return <form className="cartao canal conversor" onSubmit={converter}>
    <label>Testar com um link de produto
      <input type="url" required disabled={ocupado} value={url} placeholder="https://…" onChange={e => {
        digitar(e.target.value)
        mostrar(undefined)
        falhar('')
      }} />
    </label>
    <button className="botao primario" disabled={ocupado || !url.trim()}>{ocupado ? 'Testando…' : 'Testar link'}</button>
    {resultado && <div role="status">
      <p>{resultado.convertido ? `Link de afiliado gerado · ${resultado.loja}` : 'Sem conversão. Mantivemos o link original.'}</p>
      <code>{resultado.url}</code>
      <button type="button" className="botao" onClick={copiar}>{copiado ? 'Copiado ✓' : 'Copiar'}</button>
    </div>}
    {erro && <p role="alert" className="erro">{erro}</p>}
  </form>
}

function Preferencias({ inicial, drive, radar }: { inicial: Avisos; drive: boolean; radar: boolean }) {
  const [avisos, definir] = useState(inicial)
  const [ocupado, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  async function salvar(parcial: Partial<Avisos>) {
    const anterior = avisos
    definir({ ...anterior, ...parcial })
    ocupar(true)
    falhar('')
    try { definir(await api.salvarAvisos(parcial)) }
    catch (e) {
      definir(anterior)
      falhar((e as Error).message)
    } finally { ocupar(false) }
  }

  function interruptor(campo: Exclude<keyof Avisos, 'hora'>, titulo: string) {
    const bloqueado = campo === 'driveEntrega' && !drive
    return <label className="preferencia">{titulo}
      <input type="checkbox" role="switch" disabled={ocupado || bloqueado} checked={!bloqueado && avisos[campo]}
        onChange={e => salvar({ [campo]: e.target.checked })} />
    </label>
  }

  return <>
    <div className="canais" aria-busy={ocupado}>
      <article className="cartao canal">
        <h3>Resumo do dia</h3>
        {interruptor('resumoWhatsapp', 'WhatsApp')}
        {interruptor('resumoEmail', 'E-mail')}
        <label className="preferencia">Hora
          <select disabled={ocupado} value={avisos.hora} onChange={e => salvar({ hora: Number(e.target.value) })}>
            {Array.from({ length: 18 }, (_, i) => <option key={i} value={i + 6}>{i + 6}h</option>)}
          </select>
        </label>
      </article>
      <article className="cartao canal">
        <h3>Google Drive</h3>
        {interruptor('driveEntrega', 'Entregar o vídeo aprovado na pasta Arara do Google Drive')}
        {!drive && <p className="nota">Conecte o Google com a permissão do Drive</p>}
      </article>
      {radar && <article className="cartao canal">
        <h3>Radar</h3>
        {interruptor('alertaRadar', 'Alerta diário do Radar (WhatsApp)')}
        <p className="nota">Todo dia de manhã, os melhores achados novos com comissão e link.</p>
      </article>}
    </div>
    {erro && <p className="erro" role="alert">{erro}</p>}
  </>
}
