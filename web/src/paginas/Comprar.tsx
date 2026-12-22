import { Esqueleto } from '../componentes/Basicos'
import { useEffect, useState } from 'react'
import { api, type Confianca, type ExtraPublico, type PedidoPublico, type PlanoPublico } from '../api'
import { extrasDoPlano, limiteExtras, totalPedido } from '../comprar'
import './comprar.css'

export const BRL = (centavos: number) => (centavos / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
export function unidadePlano(p: Pick<PlanoPublico, 'creditos' | 'precoCentavos'>) {
  if (!p.creditos || p.creditos <= 1) return null
  return `${p.creditos} vídeos · ≈ ${BRL(Math.round(p.precoCentavos / p.creditos))} por vídeo`
}

const CHAVE = 'arara_pedido'
const DOMINIO = typeof location !== 'undefined' ? location.host : ''

/** (11) 91234-5678 enquanto digita. */
export function mascararCelular(v: string): string {
  const d = v.replace(/\D/g, '').replace(/^55(?=\d{11})/, '').slice(0, 11)
  if (d.length <= 2) return d.length ? `(${d}` : ''
  if (d.length <= 7) return `(${d.slice(0, 2)}) ${d.slice(2)}`
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`
}
export const celularValido = (v: string) => /^[1-9]\d9\d{8}$/.test(v.replace(/\D/g, '').replace(/^55(?=\d{11})/, ''))

export const dataHora = (iso?: string | null) => iso ? new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : ''
export const zapLink = (n: string) => `https://wa.me/${n.replace(/\D/g, '')}`
export const zapBonito = (n: string) => { const d = n.replace(/\D/g, '').replace(/^55/, ''); return d.length === 11 ? `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}` : n }

export function Cadeado({ tamanho = 16 }: { tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </svg>
  )
}

/** Faixa do topo: marca, pagamento seguro, endereço do site (o comprador confere onde está). */
export function TopoSeguro() {
  return (
    <header className="ck-topo">
      <a className="ck-marca" href="#/">Arara <span>estúdio 3D</span></a>
      <span className="ck-selo"><Cadeado /> Pagamento seguro · processado pelo Mercado Pago</span>
      <span className="ck-dominio" title="Confira se você está neste endereço"><Cadeado tamanho={12} /> {DOMINIO}</span>
    </header>
  )
}

/** Quem vende e como falar com alguém. */
export function Vendedor({ c }: { c: Partial<Confianca> | null }) {
  if (!c) return null
  return (
    <div className="ck-vendedor">
      <p className="ck-vendedor-quem">
        <span className="ck-quem">{c.vendedor ? <>Vendido por <strong>{c.vendedor}</strong> (Arara)</> : <>Vendido pela <strong>Arara</strong></>}</span>
        <span className="ck-proc">Pagamento processado pelo <strong>{c.processador ?? 'Mercado Pago'}</strong></span>
      </p>
      {(c.suporteEmail || c.suporteWhatsapp) && (
        <p className="ck-vendedor-suporte">
          <span>Dúvidas antes ou depois de pagar? Fale com a gente:</span>
          {c.suporteWhatsapp && <a className="botao" href={zapLink(c.suporteWhatsapp)} target="_blank" rel="noopener noreferrer">WhatsApp {zapBonito(c.suporteWhatsapp)}</a>}
          {c.suporteEmail && <a className="botao" href={`mailto:${c.suporteEmail}`}>{c.suporteEmail}</a>}
        </p>
      )}
    </div>
  )
}

function Passos({ atual }: { atual: 1 | 2 | 3 }) {
  const itens = ['Escolha o plano', 'Pague o Pix', 'Receba o acesso']
  return (
    <ol className="ck-passos" aria-label="Etapas da compra">
      {itens.map((t, i) => <li key={t} className={i + 1 < atual ? 'feito' : i + 1 === atual ? 'atual' : ''} aria-current={i + 1 === atual ? 'step' : undefined}><span>{i + 1}</span>{t}</li>)}
    </ol>
  )
}

function Avisos() {
  return (
    <section className="ck-avisos" aria-label="Para sua segurança">
      <h2><Cadeado tamanho={18} /> Para sua segurança</h2>
      <ul>
        <li><strong>Só pague o Pix gerado nesta página</strong>, no endereço <span className="ck-url">{DOMINIO}</span>.</li>
        <li><strong>Nunca pedimos senha, código de verificação ou pagamento pelo WhatsApp.</strong></li>
        <li><strong>A confirmação é automática</strong>, direto com o Mercado Pago. Não precisa mandar comprovante.</li>
      </ul>
    </section>
  )
}

function Rodape() {
  return <p className="ck-rodape"><a href="#/termos" target="_blank" rel="noopener">Termos de uso</a> · <a href="#/termos" target="_blank" rel="noopener">Política de reembolso</a> · <a href="#/termos" target="_blank" rel="noopener">Privacidade</a></p>
}

/** Tempo até o Pix vencer (mm:ss), atualizado a cada segundo. */
function useContagem(ate: string | null | undefined) {
  const [agora, setAgora] = useState(() => Date.now())
  useEffect(() => { if (!ate) return; const t = setInterval(() => setAgora(Date.now()), 1000); return () => clearInterval(t) }, [ate])
  if (!ate) return null
  const s = Math.max(0, Math.floor((new Date(ate).getTime() - agora) / 1000))
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

const restanteZerou = (p: PedidoPublico | null) => !!p?.expiraEm && new Date(p.expiraEm).getTime() <= Date.now()

/** Compra pública: escolhe o plano, paga o Pix e acompanha a confirmação. Não exige conta; o convite vem depois do pagamento. */
export function Comprar() {
  const [planos, setPlanos] = useState<PlanoPublico[] | null>(null)
  const [extras, setExtras] = useState<ExtraPublico[]>([])
  const [codigos, selecionar] = useState<string[]>([])
  const [confianca, setConfianca] = useState<Confianca | null>(null)
  const [disponivel, setDisponivel] = useState(true)
  const [vagas, setVagas] = useState<{ restantes: number; dia: number } | null>(null)
  const [plano, setPlano] = useState('')
  const [email, setEmail] = useState('')
  const [telefone, setTelefone] = useState('')
  const [querZap, setQuerZap] = useState(true)
  const [aceite, setAceite] = useState(false)
  const [pedido, setPedido] = useState<PedidoPublico | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [copiado, setCopiado] = useState(false)

  useEffect(() => {
    api.planosPublicos().then((r) => {
      setExtras(r.extras ?? [])
      setPlanos(r.items); setDisponivel(r.pagamentoDisponivel); setVagas({ restantes: r.vagasRestantes, dia: r.vagasDia }); setPlano((p) => p || (r.items.find((x) => x.destaque) ?? r.items[0])?.code || '')
      setConfianca({ vendedor: r.vendedor, suporteEmail: r.suporteEmail, suporteWhatsapp: r.suporteWhatsapp, processador: r.processador, emailAtivo: r.emailAtivo, whatsappAtivo: r.whatsappAtivo })
    }).catch((e: Error) => setErro(e.message))
    const guardado = sessionStorage.getItem(CHAVE)
    if (guardado) api.statusPedido(guardado).then(setPedido).catch(() => sessionStorage.removeItem(CHAVE))
  }, [])

  useEffect(() => {   // enquanto o Pix está aberto, confere a cada 4 s
    const token = sessionStorage.getItem(CHAVE)
    if (!token || pedido?.status !== 'PENDENTE') return
    const vencido = () => !!pedido?.expiraEm && new Date(pedido.expiraEm).getTime() <= Date.now()
    const t = setInterval(() => api.statusPedido(token).then(setPedido).catch(() => {}), vencido() ? 2000 : 4000)
    return () => clearInterval(t)
  }, [pedido?.status, pedido?.expiraEm, restanteZerou(pedido)])

  const restante = useContagem(pedido?.status === 'PENDENTE' ? pedido.expiraEm : null)
  const escolhido = planos?.find((p) => p.code === plano)
  const opcoes = extrasDoPlano(plano, extras)
  const selecionados = opcoes.filter(extra => codigos.includes(extra.code))
  const total = totalPedido(escolhido?.precoCentavos ?? 0, selecionados)
  const telOk = celularValido(telefone)

  const gerar = (e: React.FormEvent) => {
    e.preventDefault()
    if (!telOk) { setErro('Informe o seu WhatsApp com DDD, por exemplo (11) 91234-5678.'); return }
    setOcupado(true); setErro(null)
    api.criarPedido(email.trim(), plano, aceite, telefone, querZap, selecionados.map(extra => extra.code))
      .then((r) => { if (r.token) sessionStorage.setItem(CHAVE, r.token); setPedido(r) })
      .catch((x: Error & { status?: number }) => setErro(x.status === 429 ? 'Muitos pedidos seguidos. Espere alguns minutos e tente de novo.' : x.message))
      .finally(() => setOcupado(false))
  }
  const copiar = () => pedido?.copiaECola && navigator.clipboard.writeText(pedido.copiaECola).then(() => { setCopiado(true); setTimeout(() => setCopiado(false), 2500) })
  const novo = () => { sessionStorage.removeItem(CHAVE); setPedido(null); setAceite(false); selecionar([]) }
  const c = pedido ?? confianca

  return (
    <main className="ck">
      <TopoSeguro />
      {!pedido && (
        <form onSubmit={gerar} className="ck-cartao">
          <Passos atual={1} />
          <h1>Escolha o seu plano</h1>
          <p className="nota">Quer ver o resultado antes de pagar? <a href="#/demo">Veja exemplos</a> ou <a href="#/previa">peça uma prévia grátis do seu produto</a>.</p>
          {vagas && <p className={vagas.restantes === 0 ? 'erro' : 'ck-vagas'} role="status">{vagas.restantes === 0 ? 'As vagas de hoje acabaram. Você pode entrar na lista de espera e voltar amanhã.' : `Vagas hoje: ${vagas.restantes} de ${vagas.dia}`}</p>}
          {!planos && !erro && <Esqueleto n={1} />}
          <div className="ck-planos" role="radiogroup" aria-label="Planos">
            {(planos ?? []).map((p) => {
              const unidade = unidadePlano(p)
              return (
                <label key={p.code} className={`ck-plano ${plano === p.code ? 'ativo' : ''} ${p.destaque ? 'destaque' : ''}`}>
                  <input type="radio" name="plano" value={p.code} checked={plano === p.code} disabled={ocupado}
                    onChange={() => { setPlano(p.code); if (!extrasDoPlano(p.code, extras).length) selecionar([]) }} />
                  {p.destaque && <span className="ck-plano-selo">Mais escolhido</span>}
                  <strong className="ck-plano-nome">{p.nome}</strong>
                  <span className="ck-plano-preco">{BRL(p.precoCentavos)}<small>{p.unidade === 'MES' ? '/mês' : (p.creditos ?? 0) > 0 ? ' por vídeo' : ''}</small></span>
                  {unidade && <span className="ck-plano-unit">{unidade}</span>}
                  {p.inclui && p.inclui.length > 0
                    ? <ul className="ck-plano-inclui">{p.inclui.map((i) => <li key={i}>{i}</li>)}</ul>
                    : <span className="nota">{p.descricao}</span>}
                </label>
              )
            })}
          </div>
          <p className="ck-regras">{(escolhido?.creditos ?? 0) > 0 && <>Cada vídeo gasta <strong>1 crédito</strong>. A <strong>cena sob medida</strong> (o Claude cria do zero) gasta <strong>2</strong>. A <strong>1ª correção</strong> de cada vídeo é grátis. As seguintes gastam 1 crédito. Créditos não usados não passam para o mês seguinte. </>}O pagamento é feito por Pix avulso. Não há renovação nem cobrança automática.</p>
          {opcoes.length > 0 && <section className="ck-extras" aria-labelledby="titulo-extras">
            <h2 id="titulo-extras">Turbine o seu vídeo (opcional)</h2>
            <p className="nota">Entregamos os extras junto com o seu vídeo. Reembolso em até 7 dias vale para tudo.</p>
            <div className="ck-opcoes">
              {opcoes.map(extra => {
                const marcado = codigos.includes(extra.code)
                return <label className="ck-extra" key={extra.code}>
                  <input type="checkbox" checked={marcado} disabled={ocupado || (!marcado && codigos.length >= limiteExtras)}
                    onChange={() => selecionar(marcado ? codigos.filter(c => c !== extra.code) : [...codigos, extra.code])} />
                  <span><strong>{extra.nome}</strong><small>{extra.descricao}</small></span>
                  <b>{BRL(extra.precoCentavos)}</b>
                </label>
              })}
            </div>
            {opcoes.length > limiteExtras && <p className="nota">Escolha até {limiteExtras} extras.</p>}
          </section>}
          <div className="ck-campos">
            <label>Seu e-mail<input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} maxLength={200} autoComplete="email" placeholder="voce@email.com" /></label>
            <label>Seu WhatsApp<input type="tel" required inputMode="tel" value={telefone} onChange={(e) => setTelefone(mascararCelular(e.target.value))} autoComplete="tel-national" placeholder="(11) 91234-5678" aria-invalid={telefone.length > 0 && !telOk} /></label>
          </div>
          <p className="nota">O comprovante e o acesso chegam no e-mail{querZap ? ' e no WhatsApp' : ''}. Usamos o seu contato só para este pedido.</p>
          <label className="aceite"><input type="checkbox" checked={querZap} onChange={(e) => setQuerZap(e.target.checked)} /><span>Quero receber o comprovante no WhatsApp.</span></label>
          <label className="aceite"><input type="checkbox" checked={aceite} onChange={(e) => setAceite(e.target.checked)} /><span>Li e aceito os <a href="#/termos" target="_blank" rel="noopener">termos, a política de privacidade e a política de reembolso</a>.</span></label>
          {!disponivel && <p className="erro" role="alert">O pagamento ainda não está disponível. Volte em breve.</p>}
          {erro && <p className="erro" role="alert">{erro}</p>}
          {escolhido && <section className="ck-pedido" aria-label="Resumo do pedido">
            <ul>
              <li><span>Plano {escolhido.nome}</span><span>{BRL(escolhido.precoCentavos)}</span></li>
              {selecionados.map(extra => <li key={extra.code}><span>+ {extra.nome}</span><span>{BRL(extra.precoCentavos)}</span></li>)}
            </ul>
            <strong aria-live="polite">Total {BRL(total)}</strong>
            <button className="botao primario ck-pagar" type="submit" disabled={ocupado || !disponivel || !aceite}>
              <Cadeado /> {ocupado ? 'Gerando o Pix…' : vagas?.restantes === 0 ? 'Entrar na lista de espera' : `Pagar ${BRL(total)} no Pix`}
            </button>
          </section>}
          <Vendedor c={c} />
          <Avisos />
        </form>
      )}

      {pedido?.status === 'PENDENTE' && (
        <div className="ck-cartao" aria-live="polite">
          <Passos atual={2} />
          <div className="ck-resumo">
            <div>
              <span className="ck-codigo">Pedido <strong>{pedido.codigo}</strong></span>
              <h1>{pedido.plano}</h1>
              {pedido.descricao && <p className="ck-descricao">{pedido.descricao}</p>}
              <ul className="ck-destino" aria-label="Onde você recebe o comprovante">
                <li><span>E-mail</span><strong>{pedido.emailMascarado}</strong></li>
                {pedido.telefoneMascarado && <li><span>WhatsApp</span><strong>{pedido.telefoneMascarado}</strong></li>}
              </ul>
            </div>
            <strong className="ck-valor">{BRL(pedido.valorCentavos)}</strong>
          </div>
          <div className="ck-pix">
            {pedido.qrCodeBase64 && <img className="qr-pix" alt="QR code do Pix" width="216" height="216" src={`data:image/png;base64,${pedido.qrCodeBase64}`} />}
            <div className="ck-pix-texto">
              <p><strong>Abra o app do seu banco</strong>, escolha Pix e leia o QR code, ou copie o código abaixo.</p>
              {restante && restante !== '00:00' && <p className={`ck-tempo ${restante < '05:00' ? 'pouco' : ''}`} role="timer">Este Pix vale por mais <strong>{restante}</strong></p>}
              {restante === '00:00' && <p className="erro" role="alert">Este Pix venceu e <strong>não deve mais ser pago</strong>. Estamos cancelando no Mercado Pago…</p>}
              <div className="ck-copia">
                <input readOnly value={pedido.copiaECola ?? ''} aria-label="Pix copia e cola" onFocus={(e) => e.currentTarget.select()} />
                <button type="button" className="botao" onClick={copiar}>{copiado ? 'Copiado ✓' : 'Copiar código'}</button>
              </div>
            </div>
          </div>
          <div className="ck-confira">
            <strong>Antes de confirmar no app do banco, confira:</strong>
            <span>valor <b>{BRL(pedido.valorCentavos)}</b>{pedido.vendedor ? <> · recebedor <b>{pedido.vendedor}</b></> : null} · via <b>Mercado Pago</b></span>
          </div>
          <div className="ck-status" role="status">
            <p className="ck-esperando"><span className="ck-pulso" aria-hidden="true" /> Aguardando o pagamento</p>
            <p>Esta página confirma sozinha em poucos segundos, não precisa atualizar.</p>
            <p>Depois de pago, você recebe o <strong>comprovante com código de verificação</strong> no e-mail{pedido.comprovanteWhatsapp ? ' e no WhatsApp' : ''}, e o <strong>link para criar a sua conta</strong>.</p>
          </div>
          <Vendedor c={c} />
          <Avisos />
        </div>
      )}

      {pedido?.status === 'PAGO' && (
        <div className="ck-cartao ck-recibo" role="status">
          <Passos atual={3} />
          <div className="ck-ok"><span aria-hidden="true">✓</span><h1>Pagamento confirmado</h1></div>
          <dl className="ck-dados">
            <dt>Plano</dt><dd>{pedido.plano}</dd>
            <dt>Total</dt><dd>{BRL(pedido.valorCentavos)}</dd>
            <dt>Data</dt><dd>{dataHora(pedido.pagoEm)}</dd>
            <dt>Pedido</dt><dd className="mono">{pedido.codigo}</dd>
            <dt>Operação no Mercado Pago</dt><dd className="mono">{pedido.operacaoMercadoPago}</dd>
            <dt>Código de verificação</dt><dd className="mono">{pedido.verificacao}</dd>
          </dl>
          <p>Enviamos o comprovante e o convite para criar a sua conta para <strong>{pedido.emailMascarado}</strong>{pedido.comprovanteWhatsapp && pedido.telefoneMascarado ? <> e o comprovante para o WhatsApp <strong>{pedido.telefoneMascarado}</strong></> : null}. Se o e-mail não chegar em alguns minutos, olhe o spam.</p>
          <div className="ck-acoes">
            <button type="button" className="botao" onClick={() => print()}>Imprimir / salvar PDF</button>
            {pedido.codigo && <a className="botao" href={`#/recibo/${pedido.codigo}`}>Ver recibo verificável</a>}
          </div>
          <Vendedor c={c} />
        </div>
      )}

      {(pedido?.status === 'CANCELADO' || pedido?.status === 'ESGOTADO' || pedido?.status === 'REEMBOLSADO') && (
        <div className="ck-cartao" role="status">
          <h1>{pedido.status === 'REEMBOLSADO' ? 'Pedido reembolsado' : pedido.status === 'ESGOTADO' ? 'Você está na lista de espera' : 'Pix expirado ou cancelado'}</h1>
          {pedido.status === 'ESGOTADO' && <p>As vagas de hoje acabaram e nada foi cobrado. Guardamos o seu e-mail: volte amanhã para garantir a sua.</p>}
          {pedido.status === 'CANCELADO' && (
            <div className="ck-cancelado">
              <p className="ck-cancelado-titulo"><span aria-hidden="true">✓</span> Nada foi cobrado</p>
              <p>O prazo de <strong>30 minutos</strong> do Pix acabou e ele foi <strong>cancelado</strong>. O código antigo não funciona mais.</p>
              <div className="ck-cancelado-pagou">
                <strong>Pagou no último instante?</strong>
                <span>Fique tranquilo: o pagamento é <strong>reconhecido sozinho</strong> e o comprovante chega por e-mail{pedido.comprovanteWhatsapp ? ' e WhatsApp' : ''}. Se não chegar em <strong>1 hora</strong>, fale com o suporte informando o pedido <span className="ck-url">{pedido.codigo}</span>.</span>
              </div>
            </div>
          )}
          <button className="botao primario" onClick={novo}>Fazer um novo pedido</button>
          <Vendedor c={c} />
        </div>
      )}
      <Rodape />
    </main>
  )
}
