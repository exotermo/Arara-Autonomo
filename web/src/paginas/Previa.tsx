import { Esqueleto } from '../componentes/Basicos'
import { useCallback, useEffect, useState } from 'react'
import { api, type PreviaVisao } from '../api'

const GUARDA = 'arara_previa'

/** Prévia gratuita: o visitante pede, confirma o e-mail, espera na fila e vê o vídeo com marca d'água antes de pagar. */
export function Previa({ token }: { token?: string }) {
  return (
    <main className="auth comprar demo">
      <h1>Prévia gratuita do seu produto</h1>
      <p className="nota"><a href="#/demo">Voltar à vitrine</a> · <a href="#/termos">Termos</a></p>
      {token ? <Acompanhar token={token} /> : <Pedido />}
    </main>
  )
}

function Pedido() {
  const [estado, setEstado] = useState<{ disponivel: boolean; vagasRestantes: number; vagasDia: number } | null>(null)
  const [f, setF] = useState({ email: '', produto: '', uso: '', aceite: false })
  const [erro, setErro] = useState<string | null>(null)
  const [enviado, setEnviado] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  useEffect(() => { api.previaEstado().then(setEstado).catch(() => setEstado({ disponivel: false, vagasRestantes: 0, vagasDia: 0 })) }, [])
  const enviar = (e: React.FormEvent) => {
    e.preventDefault(); setErro(null); setOcupado(true)
    api.previaPedir({ email: f.email, produto: f.produto, uso: f.uso, aceiteTermos: f.aceite }).then(() => setEnviado(true)).catch((x: Error) => setErro(x.message)).finally(() => setOcupado(false))
  }
  if (enviado) return <div className="bloco"><h2>Confira o seu e-mail</h2><p>Enviamos um link para <b>{f.email}</b>. Abra-o para confirmar o pedido: é por ele que você acompanha e assiste à prévia. Se não chegar em alguns minutos, olhe o spam.</p></div>
  return (
    <form className="bloco" onSubmit={enviar}>
      <p>Conte o que você vende. Se houver vaga hoje, produzimos uma prévia curta do seu produto em vídeo 3D, com marca d’água, sem custo. Gostou? Aí você paga e recebe o vídeo final. Uma prévia por e-mail.</p>
      {estado && !estado.disponivel && <p className="erro" role="status">A prévia gratuita ainda não está disponível. Volte em breve.</p>}
      {estado?.disponivel && <p className={estado.vagasRestantes === 0 ? 'erro' : 'nota'} role="status">{estado.vagasRestantes === 0 ? 'As vagas de hoje acabaram. Você pode pedir e confirmar amanhã.' : `Vagas hoje: ${estado.vagasRestantes} de ${estado.vagasDia}`}</p>}
      <label>E-mail<input type="email" required maxLength={200} value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} autoComplete="email" /></label>
      <label>Nome do produto<input required minLength={2} maxLength={120} value={f.produto} onChange={(e) => setF({ ...f, produto: e.target.value })} /></label>
      <label>Como ele é usado (10 a 300 letras)<textarea required minLength={10} maxLength={300} rows={3} value={f.uso} onChange={(e) => setF({ ...f, uso: e.target.value })} /></label>
      <label className="aceite"><input type="checkbox" checked={f.aceite} onChange={(e) => setF({ ...f, aceite: e.target.checked })} /> Li e aceito os <a href="#/termos" target="_blank" rel="noopener">termos e a política de privacidade</a>.</label>
      {erro && <p className="erro" role="alert">{erro}</p>}
      <button className="botao primario" disabled={ocupado || !f.aceite || estado?.disponivel === false}>{ocupado ? 'Enviando…' : 'Receber o link por e-mail'}</button>
    </form>
  )
}

function Acompanhar({ token }: { token: string }) {
  const [v, setV] = useState<PreviaVisao | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const carregar = useCallback(() => api.previaVer(token).then((x) => { setV(x); setErro(null) }).catch((e: Error) => setErro(e.message)), [token])
  useEffect(() => { localStorage.setItem(GUARDA, token); carregar(); const t = setInterval(carregar, 15000); return () => clearInterval(t) }, [token, carregar])
  const iniciar = () => { setOcupado(true); api.previaIniciar(token).then(setV).catch((e: Error) => setErro(e.message)).finally(() => setOcupado(false)) }
  if (erro && !v) return <div className="bloco"><p className="erro" role="alert">Link inválido ou vencido. Peça uma nova prévia.</p><p><a className="botao" href="#/previa">Pedir prévia</a></p></div>
  if (!v) return <Esqueleto n={1} />
  const validade = v.expiraEm ? new Date(v.expiraEm).toLocaleDateString('pt-BR') : null
  return (
    <div className="bloco">
      <h2>{v.produto}</h2>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {v.status === 'AGUARDANDO_EMAIL' && <>
        <p>E-mail confirmado ao abrir este link. Falta um clique para entrar na fila de hoje.</p>
        <button className="botao primario" onClick={iniciar} disabled={ocupado}>{ocupado ? 'Entrando…' : 'Confirmar e entrar na fila'}</button>
        <p className="nota">{v.vagasRestantes === 0 ? 'As vagas de hoje acabaram; se confirmar agora, você entra na lista de espera.' : `Vagas hoje: ${v.vagasRestantes} de ${v.vagasDia}`}</p></>}
      {v.status === 'ESGOTADO' && <>
        <p>As vagas de hoje acabaram e nada foi cobrado. Volte amanhã e toque em “Tentar de novo” (este link continua valendo).</p>
        <button className="botao" onClick={iniciar} disabled={ocupado || v.vagasRestantes === 0}>Tentar de novo</button></>}
      {v.status === 'NA_FILA' && <>
        <p role="status">Sua prévia está em produção. O roteiro passa pela aprovação da nossa equipe e o vídeo é renderizado depois; pode levar algumas horas. Guarde este link e volte quando quiser.</p>
        {v.progressoPct != null && <p className="nota">{v.progressoTexto} ({v.progressoPct}%)</p>}</>}
      {v.status === 'PRONTO' && v.videoDisponivel && <>
        <video className="previa-video" controls playsInline preload="metadata" src={`/api/v1/public/previas/${token}/video`} aria-label={`Prévia de ${v.produto}`} />
        <p className="nota">Prévia reduzida e com marca d’água{validade ? `, disponível até ${validade}` : ''}. O vídeo final sai em HD, sem marca, depois do pagamento.</p>
        <p><a className="botao primario" href="#/comprar">Gostei: ver planos e pagar</a></p></>}
      {v.status === 'PRONTO' && !v.videoDisponivel && <p>Esta prévia venceu. <a href="#/comprar">Veja os planos</a> para produzir o vídeo final.</p>}
    </div>
  )
}
