import { useState } from 'react'
import { api, type Arquivo, type DetalheProjeto, type ResumoProjeto } from '../api'
import { EnvioTikTok, usePainelTikTok } from '../componentes/EnvioTikTok'
import { Miniatura } from '../componentes/Projetos'
import { Esqueleto, Vazio } from '../componentes/Basicos'
import { Icone } from '../componentes/Icones'
import { parametros, useSondagem } from '../rota'
import { arquivoFinal, linkValido, montarLegenda, pendencia } from '../postagem'
import { Acoes, LinhaAprovacao } from './Projeto'
import './link.css'

export function Link({ usuario }: { usuario: string }) {
  const id = parametros(location.hash).get('video')
  if (id && !/^[a-f0-9-]{36}$/i.test(id)) return <a href="#/link">Vídeo inválido. Voltar para Links e postagens</a>
  return <section className="postagens">
    {id ? <Detalhe key={id} id={id} usuario={usuario} /> : <Lista />}
  </section>
}

function Lista() {
  const { dados, erro } = useSondagem(api.projetos, 10000, [])
  const pendentes = dados?.filter(pendencia) ?? []
  const prontos = dados?.filter(p => p.status === 'VIDEO_APPROVED') ?? []
  return <>
    <header className="pagina-topo">
      <div>
        <h1>Links e postagens</h1>
        <p className="lide">Escolha um vídeo aprovado, prepare a legenda e baixe o arquivo para postar nas suas redes.</p>
      </div>
      <a className="botao" href="#/integracoes"><Icone nome="conta" />Gerenciar redes</a>
    </header>
    {erro && <p className="erro" role="alert">{erro}</p>}
    {!dados && !erro && <Esqueleto n={2} />}
    {dados && <>
      <h2>Vídeos aprovados ({prontos.length})</h2>
      {prontos.length ? <div className="grade">{prontos.map(p => <CartaoPostagem key={p.id} p={p} />)}</div>
        : <Vazio icone="play" titulo="Ainda não há vídeos aprovados" texto="Depois da aprovação no WhatsApp, seu vídeo aparece aqui." acao={<a className="botao" href="#/novo">Criar vídeo</a>} />}
      {!!pendentes.length && <>
        <h2>Produto e link pendentes ({pendentes.length})</h2>
        <div className="grade">{pendentes.map(p => <CartaoPostagem key={p.id} p={p} />)}</div>
      </>}
    </>}
    <Redes />
  </>
}

export function CartaoPostagem({ p }: { p: ResumoProjeto }) {
  const etapa = pendencia(p)
  return <a className="cartao card-postagem" href={`#/link?video=${encodeURIComponent(p.id)}`}>
    <Miniatura p={p} />
    <div>
      <small>{p.origin === 'AFILIADO' ? 'Afiliado' : 'Cliente'} · v{p.version}</small>
      <h3>{p.titulo || p.topic}</h3>
      {etapa && <p className="nota">{etapa}</p>}
      <strong>{etapa ? 'Ver pendência' : 'Preparar postagem'} <Icone nome="seta" tamanho={16} /></strong>
    </div>
  </a>
}

function Detalhe({ id, usuario }: { id: string; usuario: string }) {
  const [rodada, atualizar] = useState(0)
  const { dados: p, erro } = useSondagem(() => api.projeto(id), 15000, [id, rodada])
  const recarregar = () => atualizar(n => n + 1)
  return <>
    <a className="voltar" href="#/link">← Links e postagens</a>
    {erro ? <p role="alert" className="erro">{erro}</p> : !p ? <Esqueleto n={1} /> : <>
      <p className="sobretitulo">{p.status === 'VIDEO_APPROVED' ? 'Preparar postagem' : 'Produto e link'}</p>
      <h1>{p.titulo || p.topic}</h1>
      {p.status === 'VIDEO_APPROVED'
        ? <Preparar key={p.packageId ?? p.version} p={p} usuario={usuario} />
        : <div className="bloco pendencia-link">
          <h2>{pendencia(p) ?? 'Este vídeo ainda não está disponível para postagem'}</h2>
          {p.product && <p>{p.product}</p>}
          {pendencia(p) && <>
            <p>{p.status === 'PRODUCT_APPROVED' ? 'Acompanhe o pedido do link no WhatsApp.' : 'Confira os dados e responda ao pedido de aprovação no WhatsApp.'}</p>
            <ul className="aprovacoes">
              {p.approvals.filter(a => a.projectVersion === p.version && (a.kind === 'PRODUCT' || a.kind === 'LINK'))
                .map(a => <LinhaAprovacao key={a.id} a={a} projeto={p.id} aoMudar={recarregar} />)}
            </ul>
            <Acoes p={p} aoMudar={recarregar} />
          </>}
        </div>}
    </>}
  </>
}

function AcoesArquivo({ arquivo }: { arquivo: Arquivo }) {
  const tiktok = usePainelTikTok()
  return <>
    <a className="botao primario" href={`/api/v1/dashboard/files/${arquivo.id}/download`} download>Baixar vídeo final</a>
    {tiktok.aviso}
    <EnvioTikTok arquivo={arquivo} tiktok={tiktok} />
  </>
}

function Preparar({ p, usuario }: { p: DetalheProjeto; usuario: string }) {
  const { dados, erro } = useSondagem(api.arquivos, 30000, [])
  const arquivo = arquivoFinal(p, dados?.items ?? [])
  const [semPrevia, falhou] = useState(false)
  const [aviso, avisar] = useState('')
  const [memoria, soMemoria] = useState(false)
  const chave = `arara.postagem.${usuario}.${p.id}.${p.version}.${p.packageId}`
  const [rascunho, definir] = useState(() => {
    try {
      const salvo = JSON.parse(sessionStorage.getItem(chave) ?? 'null')
      if (typeof salvo?.texto === 'string' && typeof salvo?.link === 'string') return { texto: String(salvo.texto), link: String(salvo.link) }
    } catch { /* O navegador pode bloquear o armazenamento. */ }
    return { texto: p.titulo || p.topic, link: '' }
  })
  function mudar(campos: Partial<typeof rascunho>) {
    const novo = { ...rascunho, ...campos }
    definir(novo)
    avisar('')
    try { sessionStorage.setItem(chave, JSON.stringify(novo)) } catch { soMemoria(true) }
  }
  const link = rascunho.link.trim()
  const invalido = !!link && !linkValido(link)
  const legenda = montarLegenda(rascunho.texto, link)
  const afiliado = p.origin === 'AFILIADO'
  async function copiar() {
    try {
      await navigator.clipboard.writeText(legenda)
      avisar('Legenda copiada. Cole na rede em que vai postar.')
    } catch {
      avisar('Selecione e copie o texto na prévia da legenda.')
    }
  }
  return <>
    <div className="preparar-postagem">
      <div className="bloco arquivo-postagem">
        <h2>Vídeo aprovado · v{p.version}</h2>
        {p.hasPreview && p.packageId && !semPrevia
          ? <video controls playsInline preload="metadata" src={api.previa(p.packageId)} onError={() => falhou(true)} />
          : <p className="nota">Prévia indisponível.</p>}
        {erro ? <p className="erro" role="alert">Não foi possível consultar os arquivos.</p>
          : arquivo ? <AcoesArquivo key={arquivo.id} arquivo={arquivo} />
          : <p className="nota">{dados ? 'Arquivo final indisponível para esta versão.' : 'Buscando arquivo final…'}</p>}
      </div>
      <div className="bloco texto-postagem">
        <h2>Texto da postagem</h2>
        <label>Legenda<textarea rows={4} value={rascunho.texto} onChange={e => mudar({ texto: e.target.value })} /></label>
        <label>Link de afiliado{!afiliado && ' (opcional)'}
          <input type="url" placeholder="https://…" value={rascunho.link} aria-invalid={invalido}
            onChange={e => mudar({ link: e.target.value })} />
          <small>{invalido ? 'Use um link HTTPS válido.' : afiliado ? 'Cole o link aprovado no WhatsApp. Ele será usado apenas nesta legenda.' : 'Ao adicionar o link, incluímos o aviso de comissão.'}</small>
        </label>
        <div className="previa-texto">{legenda}</div>
        <button className="botao primario" disabled={!rascunho.texto.trim() || invalido || (afiliado && !link)} onClick={copiar}>
          {link ? 'Copiar legenda com link' : 'Copiar legenda'}
        </button>
        <small role="status">{aviso || (memoria ? 'Rascunho temporário. Copie antes de sair.' : 'O rascunho fica apenas nesta aba.')}</small>
      </div>
    </div>
    <Redes />
  </>
}

function Redes() {
  const { dados, erro } = useSondagem(api.integracoes, 60000, [])
  const canais = dados?.items.filter(c => c.tipo === 'oauth') ?? []
  return <section className="bloco redes-postagem">
    <h2>Redes sociais</h2>
    <p>No TikTok, revise o vídeo na caixa de entrada do app e cole a legenda antes de publicar. Para as outras redes, baixe o vídeo e copie a legenda.</p>
    {erro && <p role="alert" className="erro">Não foi possível consultar as conexões.</p>}
    {canais.map(c => <div key={c.provider}>
      <strong>{c.provider === 'GOOGLE' ? 'YouTube' : c.nome ?? c.provider}</strong>
      <span>{!c.conectado ? 'Não conectado' : c.faltando?.length ? 'Revisar permissões' : 'Conectado'}{c.conectado && c.conta && ` · ${c.conta}`}</span>
    </div>)}
    <a className="botao" href="#/integracoes">Gerenciar redes</a>
  </section>
}
