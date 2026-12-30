import { Esqueleto } from '../componentes/Basicos'
import { lazy, Suspense, useEffect, useState } from 'react'
import { api, ErroApi, type Aprovacao, type DetalheProjeto, type PostagemProjeto } from '../api'
import { etapas, posicao, progressoGeral, proximaAcao } from '../etapas'
import { Icone } from '../componentes/Icones'
import { Barra, LinhaEtapas, quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'
import { codigoCurto } from '../roteiroModelo'
import { RoteiroModelo } from './RoteiroModelo'

const CartaoPostagemProjeto = lazy(() => import('../componentes/PostagemProjeto'))

const TIPO: Record<string, string> = { TOPIC: 'Tema', PRODUCT: 'Produto', LINK: 'Link', SCRIPT: 'Roteiro', VIDEO: 'Vídeo', PUBLICATION: 'Publicação' }
const STATUS: Record<string, string> = { PENDING: 'pendente', APPROVED: 'aprovado', REJECTED: 'rejeitado', EXPIRED: 'expirado' }

export function Projeto({ id, anterior, lembrar }: { id: string; anterior?: DetalheProjeto; lembrar: (p: DetalheProjeto) => void }) {
  const [versao, setVersao] = useState(0)
  const { dados, erro } = useSondagem(() => api.projeto(id), 4000, [id, versao])
  useEffect(() => { if (dados) lembrar(dados) }, [dados, lembrar])
  const p = dados ?? (erro ? undefined : anterior)
  if (erro && !p) return <p className="erro">{erro}</p>
  if (!p) return <Esqueleto n={3} />
  const recarregar = () => setVersao((v) => v + 1)

  return (
    <section className="projeto">
      <a href="#/estudio" className="voltar">← Vídeos 2D e 3D</a>
      <div className="cabecalho">
        <div>
          <h1>{p.titulo || p.topic}</h1>
          <CodigoProjeto id={id} />
          <p className="sub">
            {p.apelido && <>“{p.apelido}” · </>}{p.product && <>{p.product} · </>}v{p.version} · {p.origin === 'CLIENTE' ? 'cliente' : 'afiliado'} · atualizado {quando(p.updatedAt)}
          </p>
        </div>
        <Acoes p={p} aoMudar={recarregar} />
      </div>

      <EdicaoRoteiro id={id} recarregar={recarregar} />

      {p.status === 'VIDEO_APPROVED'
        ? <AposAprovacao key={p.packageId ?? p.version} p={p} />
        : <Andamento p={p} />}

      {p.hasPreview && p.packageId && ['WAITING_VIDEO_APPROVAL', 'VIDEO_APPROVED', 'VIDEO_REJECTED'].includes(p.status) && <section className="cartao editar-video">
        <div><h2>Editar vídeo</h2><p>Música, cortes, zoom, texto e correções no 3D, numa tela de edição própria.</p></div>
        <a className="botao primario" href={`#/projeto/${p.id}/editor`}>Abrir o editor <span aria-hidden="true">→</span></a>
      </section>}

      <div className="colunas">
        <div className="bloco">
          <h2>Prévia</h2>
          {p.hasPreview && p.packageId
            ? <video className="previa" src={api.previa(p.packageId)} controls playsInline preload="metadata" />
            : <div className="previa vazia">A prévia aparece aqui quando o render terminar.</div>}
        </div>
        <div className="bloco">
          <h2>Pedido</h2>
          {p.brief ? (
            <dl className="resumo">
              <dt>Produto</dt><dd>{p.brief.produto}</dd>
              <dt>Uso</dt><dd>{p.brief.uso}</dd>
              <dt>Ideia</dt><dd>{p.brief.ideia}</dd>
              {p.brief.apelido && (<><dt>Apelido sugerido</dt><dd>{p.brief.apelido}</dd></>)}
              <dt>Tom · formato</dt><dd>{p.brief.tom} · {p.brief.formato} · {p.brief.duracao} s · {p.brief.preset}</dd>
            </dl>
          ) : <p className="nota">Tema: {p.topic}{p.scriptBriefing && <><br />Briefing: {p.scriptBriefing}</>}</p>}
          <h2>Aprovações</h2>
          <ul className="aprovacoes">
            {p.approvals.length === 0 && <li className="nota">Nenhuma ainda.</li>}
            {p.approvals.map((a) => <LinhaAprovacao key={a.id} a={a} projeto={p.id} aoMudar={recarregar} />)}
          </ul>
          <details>
            <summary>Histórico ({p.events.length})</summary>
            <ul className="eventos">
              {p.events.map((e, i) => <li key={i}><span className="mono">{e.type}</span> {quando(e.createdAt)}</li>)}
            </ul>
          </details>
        </div>
      </div>
    </section>
  )
}

function CodigoProjeto({ id }: { id: string }) {
  const codigo = codigoCurto(id)
  const [aviso, avisar] = useState('')
  async function copiar() {
    try {
      await navigator.clipboard.writeText(codigo)
      avisar('Código copiado.')
    } catch { avisar('Selecione e copie o código acima.') }
  }
  return <div className="acoes-projeto">
    <span>Projeto <code>{codigo}</code></span>
    <button className="botao pequeno" onClick={copiar}>Copiar código</button>
    <span role="status" className="nota">{aviso}</span>
  </div>
}

function EdicaoRoteiro({ id, recarregar }: { id: string; recarregar: () => void }) {
  const [texto, guardar] = useState<string>()
  const [aberto, abrir] = useState(false)
  const [tentativa, tentar] = useState(0)
  const [erro, falhar] = useState('')
  const [aviso, avisar] = useState('')
  useEffect(() => {
    let ativo = true
    api.roteiroProjeto(id).then(r => { if (ativo) guardar(r.texto) })
      .catch(e => {
        if (ativo && !(e instanceof ErroApi && e.status === 404)) falhar(e.message)
      })
    return () => { ativo = false }
  }, [id, tentativa])

  if (erro) return <div role="alert" className="erro">{erro}{' '}
    <button className="botao" onClick={() => { falhar(''); tentar(n => n + 1) }}>Tentar de novo</button>
  </div>
  if (texto == null) return null
  return <div className="edicao-roteiro">
    {aberto ? <RoteiroModelo edicao={{
      id, texto, cancelar: () => abrir(false),
      concluir: novo => {
        guardar(novo)
        abrir(false)
        avisar('Roteiro reenviado. Você receberá um novo pedido de aprovação no WhatsApp.')
        recarregar()
      },
    }} /> : <button className="botao" onClick={() => { avisar(''); abrir(true) }}>Editar roteiro</button>}
    {aviso && <p role="status">{aviso}</p>}
  </div>
}

function AposAprovacao({ p }: { p: DetalheProjeto }) {
  const [tentativa, tentar] = useState(0)
  const consulta = useSondagem(() => api.postagem(p.id), 5000, [p.id, tentativa])
  return <Andamento p={p} consulta={{ ...consulta, repetir: () => tentar(n => n + 1) }} />
}

function Andamento({ p, consulta }: {
  p: DetalheProjeto
  consulta?: { dados: PostagemProjeto | null; erro: string | null; repetir: () => void }
}) {
  const postagem = consulta?.dados
  const rejeitado = p.status === 'REJECTED' ? p.approvals.find((a) => a.status === 'REJECTED')?.kind : undefined
  const pos = posicao(p, rejeitado, postagem)
  const linha = etapas(p, rejeitado, postagem)
  return <>
    <div className={`agora ${pos.estado}`} role="status">
      <Icone nome={pos.estado === 'feito' ? 'check' : pos.estado === 'falhou' ? 'alerta' : pos.estado === 'espera' ? 'relogio' : 'zap'} />
      <span>{proximaAcao(p) ? `Sua vez: ${proximaAcao(p)}` : pos.detalhe}</span>
    </div>
    <div className="bloco progresso-projeto" data-aprovado={!!consulta}>
      <LinhaEtapas etapas={linha} />
      <div className="andamento">
        <Barra pct={progressoGeral(p, postagem)} animada={pos.estado === 'atual'} />
        {!consulta && <p className={`situacao ${pos.estado}`}>{pos.detalhe}</p>}
        {p.progressText && p.status === 'SCRIPT_APPROVED' && <p className="mono">{p.progressText} · {quando(p.progressAt)}</p>}
      </div>
    </div>
    {consulta && <Suspense fallback={<Esqueleto n={1} />}>
      <CartaoPostagemProjeto id={p.id} {...consulta}
        detalhes={linha.filter((e, i) => i !== pos.i && !!e.detalhe)} />
    </Suspense>}
  </>
}

const ZAP: Record<string, string> = {
  NA_FILA: 'indo para o WhatsApp…',
  TENTANDO: 'tentando entregar no WhatsApp (internet ou Pombo fora)…',
  ENVIADO: 'enviada ao WhatsApp',
  FALHOU: 'não chegou ao WhatsApp',
}

export function LinhaAprovacao({ a, projeto, aoMudar }: { a: Aprovacao; projeto: string; aoMudar: () => void }) {
  const [enviando, setEnviando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const zap = a.status === 'PENDING' && a.whatsapp ? a.whatsapp : null
  const reenviar = async () => {
    setEnviando(true); setErro(null)
    try { await api.reenviarAprovacao(projeto, a.id); aoMudar() } catch (e) { setErro((e as Error).message) } finally { setEnviando(false) }
  }
  return (
    <li className={`aprovacao ${a.status.toLowerCase()}`}>
      <strong>{TIPO[a.kind] ?? a.kind}</strong> v{a.projectVersion}
      <span className="estado">{STATUS[a.status]}</span>
      <span className="quando">{quando(a.decidedAt ?? a.createdAt)}</span>
      {zap && <span className={`zap ${zap.toLowerCase()}`} role="status">{ZAP[zap]}</span>}
      {zap === 'FALHOU' && <button className="botao" disabled={enviando} onClick={reenviar}>{enviando ? 'Reenviando…' : 'Reenviar'}</button>}
      {erro && <span className="erro">{erro}</span>}
    </li>
  )
}

export function Acoes({ p, aoMudar }: { p: DetalheProjeto; aoMudar: () => void }) {
  const [ocupado, setOcupado] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const rodar = (f: () => Promise<unknown>) => async () => {
    setOcupado(true); setErro(null)
    try { await f(); aoMudar() } catch (e) { setErro((e as Error).message) } finally { setOcupado(false) }
  }
  const expirada = p.approvals.find((a) => a.status === 'EXPIRED' && a.projectVersion === p.version && a.kind !== 'SCRIPT')
  const pendente = p.approvals.some((a) => a.status === 'PENDING')
  return (
    <div className="acoes-projeto">
      {p.status === 'DRAFT' && (
        <button className="botao primario" disabled={ocupado} onClick={rodar(() => api.pedirAprovacaoTema(p.id))}>Enviar tema ao WhatsApp</button>
      )}
      {expirada && !pendente && p.status === `WAITING_${expirada.kind}_APPROVAL` && (
        <button className="botao" disabled={ocupado}
          onClick={() => {
            // Produto e link: a API exige que o operador confirme que revisou produto, condições e link.
            const revisar = expirada.kind === 'PRODUCT' || expirada.kind === 'LINK'
            if (revisar && !confirm('Você revisou o produto, as condições e o link antes de reenviar?')) return
            rodar(() => api.renovar(p.id, expirada.id, revisar))()
          }}>
          Reenviar aprovação de {TIPO[expirada.kind].toLowerCase()}
        </button>
      )}
      {erro && <p className="erro">{erro}</p>}
    </div>
  )
}
