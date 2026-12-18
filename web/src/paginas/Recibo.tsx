import { useEffect, useState } from 'react'
import { api, type ReciboPublico } from '../api'
import { BRL, TopoSeguro, Vendedor, dataHora } from './Comprar'
import './comprar.css'

/** Recibo público de um pedido pago: prova o pagamento sem mostrar e-mail nem telefone, e confere o código de verificação. */
export function Recibo({ codigo }: { codigo: string }) {
  const [r, setR] = useState<ReciboPublico | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [v, setV] = useState('')
  const [conferido, setConferido] = useState<boolean | null>(null)

  useEffect(() => { api.reciboPublico(codigo).then(setR).catch((e: Error) => setErro(e.message)) }, [codigo])

  const conferir = (e: React.FormEvent) => {
    e.preventDefault(); setConferido(null)
    api.reciboPublico(codigo, v).then((x) => setConferido(x.verificacaoConfere === true)).catch(() => setConferido(false))
  }

  return (
    <main className="ck">
      <TopoSeguro />
      <div className="ck-cartao ck-recibo">
        {erro && <><h1>Comprovante não encontrado</h1><p>Não há pagamento confirmado com o código <strong className="mono">{codigo}</strong>. Confira o código no e-mail ou no WhatsApp que você recebeu.</p></>}
        {!erro && !r && <p className="nota" role="status">Conferindo o comprovante…</p>}
        {r && <>
          <div className={`ck-ok ${r.status === 'REEMBOLSADO' ? 'reembolsado' : ''}`}>
            <span aria-hidden="true">{r.status === 'PAGO' ? '✓' : '↺'}</span>
            <h1>{r.status === 'PAGO' ? 'Comprovante válido' : 'Pagamento reembolsado'}</h1>
          </div>
          <dl className="ck-dados">
            <dt>Pedido</dt><dd className="mono">{r.codigo}</dd>
            <dt>Plano</dt><dd>{r.plano}</dd>
            <dt>Valor</dt><dd>{BRL(r.valorCentavos)}</dd>
            <dt>Pago em</dt><dd>{dataHora(r.pagoEm)}</dd>
            {r.reembolsadoEm && <><dt>Reembolsado em</dt><dd>{dataHora(r.reembolsadoEm)}</dd></>}
            {r.operacaoFinal && <><dt>Operação no Mercado Pago</dt><dd className="mono">final {r.operacaoFinal}</dd></>}
          </dl>
          <form className="ck-conferir" onSubmit={conferir}>
            <label>Código de verificação do seu comprovante
              <input value={v} onChange={(e) => setV(e.target.value.toUpperCase())} placeholder="XXXX-XXXX-XXXX-XXXX" maxLength={19} className="mono" />
            </label>
            <button className="botao" type="submit" disabled={v.replace(/[^0-9A-F]/g, '').length !== 16}>Conferir</button>
            {conferido === true && <p className="ck-bom" role="status">O código confere: este comprovante é autêntico.</p>}
            {conferido === false && <p className="erro" role="alert">O código não confere com este pedido. Confira se digitou certo ou fale com o suporte.</p>}
          </form>
          <Vendedor c={r} />
        </>}
      </div>
    </main>
  )
}
