import { Esqueleto } from '../componentes/Basicos'
import { useEffect, useState } from 'react'
import { api, type PedidoPublico, type PlanoPublico } from '../api'

const BRL = (centavos: number) => (centavos / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const CHAVE = 'arara_pedido'

/** Compra pública: escolhe o plano, paga o Pix e acompanha a confirmação. Não exige conta; o convite vem depois do pagamento. */
export function Comprar() {
  const [planos, setPlanos] = useState<PlanoPublico[] | null>(null)
  const [disponivel, setDisponivel] = useState(true)
  const [vagas, setVagas] = useState<{ restantes: number; dia: number } | null>(null)
  const [plano, setPlano] = useState('')
  const [email, setEmail] = useState('')
  const [aceite, setAceite] = useState(false)
  const [pedido, setPedido] = useState<PedidoPublico | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [copiado, setCopiado] = useState(false)

  useEffect(() => {
    api.planosPublicos().then((r) => { setPlanos(r.items); setDisponivel(r.pagamentoDisponivel); setVagas({ restantes: r.vagasRestantes, dia: r.vagasDia }); setPlano((p) => p || r.items[0]?.code || '') }).catch((e: Error) => setErro(e.message))
    const guardado = sessionStorage.getItem(CHAVE)
    if (guardado) api.statusPedido(guardado).then(setPedido).catch(() => sessionStorage.removeItem(CHAVE))
  }, [])

  useEffect(() => {   // enquanto o Pix está aberto, confere a cada 4 s
    const token = sessionStorage.getItem(CHAVE)
    if (!token || pedido?.status !== 'PENDENTE') return
    const t = setInterval(() => api.statusPedido(token).then(setPedido).catch(() => {}), 4000)
    return () => clearInterval(t)
  }, [pedido?.status])

  const gerar = (e: React.FormEvent) => {
    e.preventDefault(); setOcupado(true); setErro(null)
    api.criarPedido(email.trim(), plano, aceite)
      .then((r) => { if (r.token) sessionStorage.setItem(CHAVE, r.token); setPedido(r) })
      .catch((x: Error) => setErro(x.message)).finally(() => setOcupado(false))
  }
  const copiar = () => pedido?.copiaECola && navigator.clipboard.writeText(pedido.copiaECola).then(() => { setCopiado(true); setTimeout(() => setCopiado(false), 2500) })
  const novo = () => { sessionStorage.removeItem(CHAVE); setPedido(null); setAceite(false) }

  return (
    <main className="auth comprar">
      <h1>Arara · estúdio 3D</h1>
      {!pedido && (
        <form onSubmit={gerar} className="bloco">
          <h2>Escolha o plano</h2>
          <p className="nota">Quer ver o resultado antes de pagar? <a href="#/demo">Veja exemplos</a> ou <a href="#/previa">peça uma prévia grátis do seu produto</a>.</p>
          {vagas && <p className={vagas.restantes === 0 ? 'erro' : 'nota'} role="status">{vagas.restantes === 0 ? 'As vagas de hoje acabaram. Você pode entrar na lista de espera e voltar amanhã.' : `Vagas hoje: ${vagas.restantes} de ${vagas.dia}`}</p>}
          {!planos && !erro && <Esqueleto n={1} />}
          <div className="planos" role="radiogroup" aria-label="Planos">
            {(planos ?? []).map((p) => (
              <label key={p.code} className={`plano ${plano === p.code ? 'ativo' : ''}`}>
                <input type="radio" name="plano" value={p.code} checked={plano === p.code} onChange={() => setPlano(p.code)} />
                <strong>{p.nome}</strong>
                <span className="preco">{BRL(p.precoCentavos)}<small>{p.unidade === 'MES' ? ' por mês' : ' por vídeo'}</small></span>
                <span className="nota">{p.descricao}</span>
              </label>
            ))}
          </div>
          <label>Seu e-mail<input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} maxLength={200} autoComplete="email" /></label>
          <label className="aceite"><input type="checkbox" checked={aceite} onChange={(e) => setAceite(e.target.checked)} /> Li e aceito os <a href="#/termos" target="_blank" rel="noopener">termos, a política de privacidade e a política de reembolso</a>.</label>
          {!disponivel && <p className="erro" role="alert">O pagamento ainda não está disponível. Volte em breve.</p>}
          {erro && <p className="erro" role="alert">{erro}</p>}
          <button className="botao primario" type="submit" disabled={ocupado || !disponivel || !aceite || !plano}>{ocupado ? 'Gerando…' : vagas?.restantes === 0 ? 'Entrar na lista de espera' : 'Gerar Pix'}</button>
          <p className="nota">Depois do pagamento você recebe um convite para criar a sua conta, com senha e verificação em duas etapas.</p>
        </form>
      )}
      {pedido?.status === 'PENDENTE' && (
        <div className="bloco" aria-live="polite">
          <h2>Pague {BRL(pedido.valorCentavos)} por Pix</h2>
          <p className="nota">{pedido.plano}. Abra o app do seu banco, escolha Pix e leia o QR code ou use o código copia e cola. Esta página confirma sozinha.</p>
          {pedido.qrCodeBase64 && <img className="qr-pix" alt="QR code do Pix" width="224" height="224" src={`data:image/png;base64,${pedido.qrCodeBase64}`} />}
          <input readOnly value={pedido.copiaECola ?? ''} aria-label="Pix copia e cola" onFocus={(e) => e.currentTarget.select()} />
          <button className="botao" onClick={copiar}>{copiado ? 'Copiado' : 'Copiar código'}</button>
          <p className="nota">Aguardando o pagamento…</p>
        </div>
      )}
      {pedido?.status === 'PAGO' && (
        <div className="bloco" role="status">
          <h2>Pagamento confirmado</h2>
          <p>Obrigado! Enviamos para o e-mail informado o convite para criar a sua conta (ou o aviso de que o plano já está na sua conta). Se não chegar em alguns minutos, olhe o spam.</p>
        </div>
      )}
      {(pedido?.status === 'CANCELADO' || pedido?.status === 'ESGOTADO' || pedido?.status === 'REEMBOLSADO') && (
        <div className="bloco" role="status">
          <h2>{pedido.status === 'REEMBOLSADO' ? 'Pedido reembolsado' : pedido.status === 'ESGOTADO' ? 'Você está na lista de espera' : 'Pix expirado ou cancelado'}</h2>
          {pedido.status === 'ESGOTADO' && <p>As vagas de hoje acabaram e nada foi cobrado. Guardamos o seu e-mail: volte amanhã para garantir a sua.</p>}
          <button className="botao primario" onClick={novo}>Fazer um novo pedido</button>
        </div>
      )}
    </main>
  )
}
