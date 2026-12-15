import { useState } from 'react'
import { api, type SessaoInfo, type Usuario } from '../api'
import { quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'

const GB = 1024 ** 3
export const formatarBytes = (n: number) => n >= GB ? `${(n / GB).toFixed(n % GB ? 1 : 0)} GB` : `${Math.round(n / 1024 ** 2)} MB`

export function Conta({ usuario, aoSair }: { usuario: Usuario; aoSair: () => void }) {
  const [rodada, setRodada] = useState(0)
  const { dados: sessoes } = useSondagem(api.sessoes, 15000, [rodada])
  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Minha conta</h1>
          <p className="lide">Perfil, senha, verificação em duas etapas e onde você está conectado.</p>
        </div>
        <button className="botao" onClick={aoSair}>Sair</button>
      </header>

      <div className="blocos-2">
        <div className="bloco">
          <h2>Perfil</h2>
          <dl className="resumo">
            <dt>Nome</dt><dd>{usuario.nome}</dd>
            <dt>E-mail</dt><dd>{usuario.email}</dd>
            <dt>Papel</dt><dd>{usuario.role === 'ADMIN' ? 'Administrador' : 'Usuário'}</dd>
            <dt>Armazenamento</dt><dd>{formatarBytes(usuario.quotaBytes)} de cota</dd>
          </dl>
        </div>
        <TrocaSenha aoMudar={() => setRodada((r) => r + 1)} />
      </div>

      <div className="blocos-2">
        <Recuperacao restantes={usuario.recuperacaoRestantes} />
        <div className="bloco">
          <h2>Onde você está conectado</h2>
          {!sessoes && <p className="nota">Carregando…</p>}
          <ul className="aprovacoes">
            {(sessoes ?? []).map((s) => <LinhaSessao key={s.id} s={s} aoEncerrar={() => setRodada((r) => r + 1)} />)}
          </ul>
        </div>
      </div>
    </section>
  )
}

function LinhaSessao({ s, aoEncerrar }: { s: SessaoInfo; aoEncerrar: () => void }) {
  return (
    <li className="aprovacao">
      <span><strong>{s.atual ? 'Este dispositivo' : (s.agent ?? 'Dispositivo').slice(0, 40)}</strong>
        <span className="nota"> · {quando(s.ultimoUso)}</span></span>
      {!s.atual && <button className="botao pequeno" onClick={() => api.encerrarSessao(s.id).then(aoEncerrar)}>Encerrar</button>}
    </li>
  )
}

function useAcao() {
  const [erro, setErro] = useState<string | null>(null)
  const [ok, setOk] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const rodar = (f: () => Promise<string | void>) => async (e: React.FormEvent) => {
    e.preventDefault(); setOcupado(true); setErro(null); setOk(null)
    try { setOk((await f()) ?? 'Pronto.') } catch (x) { setErro((x as Error).message) } finally { setOcupado(false) }
  }
  return { erro, ok, ocupado, rodar }
}

function TrocaSenha({ aoMudar }: { aoMudar: () => void }) {
  const [atual, setAtual] = useState(''); const [nova, setNova] = useState(''); const [codigo, setCodigo] = useState('')
  const a = useAcao()
  return (
    <form className="bloco" onSubmit={a.rodar(async () => {
      await api.trocarSenha(atual, nova, codigo); setAtual(''); setNova(''); setCodigo(''); aoMudar()
      return 'Senha trocada. Os outros dispositivos foram desconectados.'
    })}>
      <h2>Trocar a senha</h2>
      <label>Senha atual<input type="password" autoComplete="current-password" required value={atual} onChange={(e) => setAtual(e.target.value)} /></label>
      <label>Nova senha<input type="password" autoComplete="new-password" required minLength={12} value={nova} onChange={(e) => setNova(e.target.value)} /></label>
      <label>Código do app<input inputMode="numeric" autoComplete="one-time-code" required maxLength={11} value={codigo} onChange={(e) => setCodigo(e.target.value)} /></label>
      {a.erro && <p className="erro" role="alert">{a.erro}</p>}{a.ok && <p className="ok" role="status">{a.ok}</p>}
      <button className="botao primario" disabled={a.ocupado}>Trocar senha</button>
    </form>
  )
}

function Recuperacao({ restantes }: { restantes: number }) {
  const [senha, setSenha] = useState(''); const [codigo, setCodigo] = useState('')
  const [novos, setNovos] = useState<string[] | null>(null)
  const a = useAcao()
  return (
    <form className="bloco" onSubmit={a.rodar(async () => { const r = await api.novosCodigos(senha, codigo); setNovos(r.codigosDeRecuperacao); setSenha(''); setCodigo('') })}>
      <h2>Códigos de recuperação</h2>
      <p className="nota">{restantes} código(s) restante(s). Gerar novos apaga os anteriores.</p>
      {novos ? (
        <>
          <ul className="codigos">{novos.map((c) => <li key={c} className="mono">{c}</li>)}</ul>
          <p className="nota">Guarde agora: eles não aparecem de novo.</p>
        </>
      ) : (
        <>
          <label>Senha<input type="password" autoComplete="current-password" required value={senha} onChange={(e) => setSenha(e.target.value)} /></label>
          <label>Código do app<input inputMode="numeric" autoComplete="one-time-code" required maxLength={11} value={codigo} onChange={(e) => setCodigo(e.target.value)} /></label>
          {a.erro && <p className="erro" role="alert">{a.erro}</p>}
          <button className="botao" disabled={a.ocupado}>Gerar novos códigos</button>
        </>
      )}
    </form>
  )
}
