import { useEffect, useState } from 'react'
import QRCode from 'qrcode'
import { api } from '../api'

type Fase = 'carregando' | 'invalido' | 'senha' | 'totp' | 'codigos'

/** Primeiro acesso: define a senha, cadastra o autenticador (QR) e guarda os códigos de recuperação. */
export function Convite({ codigo, aoConcluir }: { codigo: string; aoConcluir: () => void }) {
  const [fase, setFase] = useState<Fase>('carregando')
  const [email, setEmail] = useState('')
  const [nome, setNome] = useState('')
  const [senha, setSenha] = useState('')
  const [confirma, setConfirma] = useState('')
  const [totp, setTotp] = useState<{ segredo: string; qr: string } | null>(null)
  const [codigoTotp, setCodigoTotp] = useState('')
  const [recuperacao, setRecuperacao] = useState<string[]>([])
  const [guardei, setGuardei] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)

  useEffect(() => {
    api.convite(codigo).then((c) => { setEmail(c.email); setFase('senha') }).catch(() => setFase('invalido'))
  }, [codigo])

  const rodar = (f: () => Promise<void>) => async (e: React.FormEvent) => {
    e.preventDefault(); setOcupado(true); setErro(null)
    try { await f() } catch (x) { setErro((x as Error).message) } finally { setOcupado(false) }
  }
  const definir = rodar(async () => {
    if (senha !== confirma) throw new Error('As senhas não são iguais.')
    const r = await api.conviteSenha(codigo, nome.trim(), senha)
    setTotp({ segredo: r.segredo, qr: await QRCode.toDataURL(r.uri, { margin: 1, width: 224 }) })
    setFase('totp')
  })
  const ativar = rodar(async () => {
    const r = await api.conviteAtivar(codigo, codigoTotp.trim())
    setRecuperacao(r.codigosDeRecuperacao); setFase('codigos')
  })
  const baixar = () => {
    const url = URL.createObjectURL(new Blob([`Códigos de recuperação do Arara (${email})\nCada código vale uma vez.\n\n${recuperacao.join('\n')}\n`], { type: 'text/plain' }))
    const a = document.createElement('a'); a.href = url; a.download = 'arara-codigos-de-recuperacao.txt'; a.click(); URL.revokeObjectURL(url)
  }

  return (
    <main className="auth" id="conteudo">
      <div className="auth-cartao larga">
        <p className="marca"><img src="/icone.svg" alt="" width="30" height="30" /> <span>Arara</span><small>estúdio 3D</small></p>
        {fase === 'carregando' && <p className="lide">Conferindo o convite…</p>}
        {fase === 'invalido' && (<><h1>Convite inválido</h1><p className="lide">O convite não existe, já foi usado ou venceu (vale 48 horas). Peça um novo.</p></>)}
        {fase === 'senha' && (
          <form onSubmit={definir}>
            <h1>Criar sua conta</h1>
            <p className="lide">Convite para <strong>{email}</strong>. Passo 1 de 3: nome e senha.</p>
            <label>Seu nome<input autoFocus required maxLength={100} value={nome} onChange={(e) => setNome(e.target.value)} autoComplete="name" /></label>
            <label>Senha<small>Pelo menos 12 caracteres. Uma frase longa funciona bem.</small>
              <input type="password" required minLength={12} maxLength={128} value={senha} onChange={(e) => setSenha(e.target.value)} autoComplete="new-password" /></label>
            <label>Repita a senha<input type="password" required value={confirma} onChange={(e) => setConfirma(e.target.value)} autoComplete="new-password" /></label>
            {erro && <p className="erro" role="alert">{erro}</p>}
            <button className="botao primario" disabled={ocupado}>Continuar</button>
          </form>
        )}
        {fase === 'totp' && totp && (
          <form onSubmit={ativar}>
            <h1>Ative a verificação em duas etapas</h1>
            <p className="lide">Passo 2 de 3. Leia o QR code no Google Authenticator, Authy ou similar e digite o código de 6 dígitos que ele mostrar.</p>
            <div className="qr"><img src={totp.qr} alt="QR code para o app autenticador" width="224" height="224" /></div>
            <details><summary>Não consigo ler o QR</summary>
              <p className="nota">Digite esta chave no app (tipo “baseada em tempo”):</p><p className="mono segredo">{totp.segredo}</p></details>
            <label>Código do app<input inputMode="numeric" autoComplete="one-time-code" autoFocus required maxLength={6} pattern="\d{6}" placeholder="123456"
              value={codigoTotp} onChange={(e) => setCodigoTotp(e.target.value)} /></label>
            {erro && <p className="erro" role="alert">{erro}</p>}
            <button className="botao primario" disabled={ocupado}>Ativar</button>
          </form>
        )}
        {fase === 'codigos' && (
          <div>
            <h1>Guarde seus códigos de recuperação</h1>
            <p className="lide">Passo 3 de 3. Se perder o celular, cada código abre a conta <strong>uma vez</strong>. Eles não aparecem de novo.</p>
            <ul className="codigos">{recuperacao.map((c) => <li key={c} className="mono">{c}</li>)}</ul>
            <div className="acoes esquerda">
              <button className="botao" onClick={() => navigator.clipboard?.writeText(recuperacao.join('\n'))}>Copiar</button>
              <button className="botao" onClick={baixar}>Baixar .txt</button>
            </div>
            <label className="caixa"><input type="checkbox" checked={guardei} onChange={(e) => setGuardei(e.target.checked)} /> Guardei os códigos em lugar seguro</label>
            <button className="botao primario" disabled={!guardei} onClick={() => { location.hash = '#/'; aoConcluir() }}>Entrar no painel</button>
          </div>
        )}
      </div>
    </main>
  )
}
