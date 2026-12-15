import { useState } from 'react'
import { api } from '../api'

/** Login em duas etapas: e-mail e senha, depois o código do autenticador (ou um código de recuperação). */
export function Login({ aoEntrar }: { aoEntrar: () => void }) {
  const [email, setEmail] = useState('')
  const [senha, setSenha] = useState('')
  const [mfa, setMfa] = useState<string | null>(null)
  const [codigo, setCodigo] = useState('')
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)

  const rodar = (f: () => Promise<void>) => async (e: React.FormEvent) => {
    e.preventDefault(); setOcupado(true); setErro(null)
    try { await f() } catch (x) { setErro((x as Error).message) } finally { setOcupado(false) }
  }
  const primeira = rodar(async () => { const r = await api.login(email, senha); setMfa(r.mfaToken); setSenha('') })
  const segunda = rodar(async () => { await api.totp(mfa!, codigo); aoEntrar() })

  return (
    <main className="auth" id="conteudo">
      <div className="auth-cartao">
        <p className="marca"><img src="/icone.svg" alt="" width="30" height="30" /> <span>Arara</span><small>estúdio 3D</small></p>
        {mfa === null ? (
          <form onSubmit={primeira}>
            <h1>Entrar</h1>
            <p className="lide">Use a conta que você recebeu por convite.</p>
            <label>E-mail
              <input type="email" autoComplete="username" autoFocus required value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label>Senha
              <input type="password" autoComplete="current-password" required value={senha} onChange={(e) => setSenha(e.target.value)} />
            </label>
            {erro && <p className="erro" role="alert">{erro}</p>}
            <button className="botao primario" disabled={ocupado}>{ocupado ? 'Verificando…' : 'Continuar'}</button>
          </form>
        ) : (
          <form onSubmit={segunda}>
            <h1>Confirme que é você</h1>
            <p className="lide">Digite o código de 6 dígitos do seu app autenticador. Sem o celular, use um código de recuperação.</p>
            <label>Código
              <input inputMode="text" autoComplete="one-time-code" autoFocus required maxLength={11} placeholder="123456"
                value={codigo} onChange={(e) => setCodigo(e.target.value)} />
            </label>
            {erro && <p className="erro" role="alert">{erro}</p>}
            <button className="botao primario" disabled={ocupado}>{ocupado ? 'Verificando…' : 'Entrar'}</button>
            <button type="button" className="botao" onClick={() => { setMfa(null); setCodigo(''); setErro(null) }}>Voltar</button>
          </form>
        )}
      </div>
    </main>
  )
}
