import { Esqueleto } from '../componentes/Basicos'
import { useState } from 'react'
import { api, NOME_FRENTE, type ContaAdmin, type PedidoAdmin, type Frente, type SessaoInfo, type Uso, type Usuario } from '../api'
import { BarraCota } from './Arquivos'
import { quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'

const GB = 1024 ** 3
export const formatarBytes = (n: number) => n >= GB ? `${(n / GB).toFixed(n % GB ? 1 : 0)} GB` : `${Math.round(n / 1024 ** 2)} MB`

export function Conta({ usuario, aoSair }: { usuario: Usuario; aoSair: () => void }) {
  const [aba, setAba] = useState<'conta' | 'uso' | 'contas' | 'pedidos'>('conta')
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

      <div className="chips" role="tablist" aria-label="Seções da conta">
        <button role="tab" aria-selected={aba === 'conta'} className={`chip ${aba === 'conta' ? 'ativo' : ''}`} onClick={() => setAba('conta')}>Perfil e segurança</button>
        <button role="tab" aria-selected={aba === 'uso'} className={`chip ${aba === 'uso' ? 'ativo' : ''}`} onClick={() => setAba('uso')}>Uso e custos</button>
        {usuario.role === 'ADMIN' && <button role="tab" aria-selected={aba === 'contas'} className={`chip ${aba === 'contas' ? 'ativo' : ''}`} onClick={() => setAba('contas')}>Usuários e frentes</button>}
        {usuario.role === 'ADMIN' && <button role="tab" aria-selected={aba === 'pedidos'} className={`chip ${aba === 'pedidos' ? 'ativo' : ''}`} onClick={() => setAba('pedidos')}>Pedidos</button>}
      </div>
      {aba === 'uso' && <UsoECustos />}
      {aba === 'contas' && <UsuariosEFrentes />}
      {aba === 'pedidos' && <Pedidos />}
      {aba === 'conta' && <><div className="blocos-2">
        <div className="bloco">
          <h2>Perfil</h2>
          <dl className="resumo">
            <dt>Nome</dt><dd>{usuario.nome}</dd>
            <dt>E-mail</dt><dd>{usuario.email}</dd>
            <dt>Papel</dt><dd>{usuario.role === 'ADMIN' ? 'Administrador' : 'Usuário'}</dd>
            {usuario.creditosVideo != null && <><dt>Créditos de vídeo</dt><dd>{usuario.creditosVideo}</dd></>}
            <dt>Frentes</dt><dd>{usuario.frentes.length ? usuario.frentes.map((f) => NOME_FRENTE[f]).join(' · ') : 'Nenhuma contratada'}</dd>
            <dt>Armazenamento</dt><dd>{formatarBytes(usuario.quotaBytes)} de cota</dd>
          </dl>
        </div>
        <TrocaSenha aoMudar={() => setRodada((r) => r + 1)} />
      </div>

      <div className="blocos-2">
        <Recuperacao restantes={usuario.recuperacaoRestantes} />
        <div className="bloco">
          <h2>Onde você está conectado</h2>
          {!sessoes && <Esqueleto n={1} />}
          <ul className="aprovacoes">
            {(sessoes ?? []).map((s) => <LinhaSessao key={s.id} s={s} aoEncerrar={() => setRodada((r) => r + 1)} />)}
          </ul>
        </div>
      </div></>}
    </section>
  )
}

const mesAtual = () => new Date().toISOString().slice(0, 7)
const USD = (n: number) => `US$ ${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: n < 1 ? 4 : 2 })}`
const BRL = (n: number) => n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const ROTULO_TIPO: Record<string, string> = { CLAUDE: 'Claude (cenas e roteiros)', GPU: 'Render (GPU)', API_CHAMADA: 'Chamadas de API' }

function UsoECustos() {
  const [mes, setMes] = useState(mesAtual())
  const { dados, erro } = useSondagem<Uso>(() => api.uso(mes), 60000, [mes])
  const maxDia = Math.max(0.0001, ...(dados?.porDia ?? []).map((d) => Number(d.custoUsd)))
  const gpuSeg = dados?.porTipo.find((t) => t.kind === 'GPU')?.quantidade ?? 0
  return (
    <>
      <div className="uso-topo">
        <label>Mês<input type="month" value={mes} max={mesAtual()} onChange={(e) => e.target.value && setMes(e.target.value)} /></label>
      </div>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {dados && (
        <>
          <div className="metricas">
            <div className="metrica"><strong>{BRL(Number(dados.totalBrl))}</strong><span>{USD(Number(dados.totalUsd))} no mês (estimativa)</span></div>
            <div className="metrica"><strong>{dados.porVideo.length}</strong><span>vídeos com custo</span></div>
            <div className="metrica"><strong>{(Number(gpuSeg) / 3600).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} h</strong><span>de render na GPU</span></div>
          </div>
          <div className="blocos-2">
            <div className="bloco">
              <h2>Por tipo</h2>
              {dados.porTipo.length === 0 && <p className="nota">Sem uso neste mês.</p>}
              <ul className="uso-barras">
                {dados.porTipo.map((t) => (
                  <li key={t.kind}><span>{ROTULO_TIPO[t.kind] ?? t.kind}</span>
                    <i><b style={{ width: `${Number(dados.totalUsd) ? (Number(t.custoUsd) / Number(dados.totalUsd)) * 100 : 0}%` }} /></i>
                    <em>{USD(Number(t.custoUsd))}</em></li>
                ))}
              </ul>
            </div>
            <div className="bloco">
              <h2>Armazenamento</h2>
              <BarraCota usados={dados.armazenamento.usadosBytes} cota={dados.armazenamento.cotaBytes} />
              <p className="nota"><a href="#/arquivos">Gerenciar arquivos</a></p>
            </div>
          </div>
          {dados.porDia.length > 0 && (
            <div className="bloco">
              <h2>Custo por dia</h2>
              <div className="uso-dias" role="img" aria-label="Custo estimado por dia no mês">
                {dados.porDia.map((d) => <span key={d.dia} title={`${d.dia}: ${USD(Number(d.custoUsd))}`} style={{ height: `${Math.max(4, (Number(d.custoUsd) / maxDia) * 100)}%` }} />)}
              </div>
            </div>
          )}
          <div className="bloco">
            <h2>Por vídeo</h2>
            {dados.porVideo.length === 0 ? <p className="nota">Nenhum vídeo com custo registrado neste mês.</p> : (
              <table className="tabela-uso">
                <thead><tr><th>Projeto</th><th>Claude</th><th>Render</th><th>Custo</th></tr></thead>
                <tbody>{dados.porVideo.map((v) => (
                  <tr key={v.projectId}><td><a href={`#/projeto/${v.projectId}`}>{v.topic}</a></td><td>{v.chamadasClaude}×</td>
                    <td>{(Number(v.segundosGpu) / 60).toLocaleString('pt-BR', { maximumFractionDigits: 0 })} min</td><td>{USD(Number(v.custoUsd))}</td></tr>
                ))}</tbody>
              </table>
            )}
          </div>
          <p className="nota">{dados.nota} Câmbio usado: R$ {Number(dados.usdBrl).toLocaleString('pt-BR')} por dólar.</p>
        </>
      )}
    </>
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

const FRENTES: Frente[] = ['VIDEO3D', 'LINK', 'RADAR']

function UsuariosEFrentes() {
  const [rodada, setRodada] = useState(0)
  const { dados, erro } = useSondagem(api.contas, 30000, [rodada])
  const [problema, setProblema] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [novas, setNovas] = useState<Frente[]>(['VIDEO3D'])
  const [convite, setConvite] = useState<string | null>(null)
  const alternar = (c: ContaAdmin, f: Frente) => {
    const prox = c.frentes.includes(f) ? c.frentes.filter((x) => x !== f) : [...c.frentes, f]
    api.definirFrentes(c.id, prox).then(() => { setProblema(null); setRodada((r) => r + 1) }).catch((e: Error) => setProblema(e.message))
  }
  const convidar = (e: React.FormEvent) => {
    e.preventDefault(); setConvite(null)
    api.convidar(email.trim(), novas).then((r) => { setProblema(null); setEmail(''); setConvite(`${location.origin}/${r.caminho}`) }).catch((x: Error) => setProblema(x.message))
  }
  return (
    <div className="blocos-2">
      <div className="bloco">
        <h2>Contas e frentes</h2>
        <p className="nota">Cada frente tem uma finalidade: vídeo 3D a partir de roteiro, vídeo com link de afiliado e postagem, e o Radar de produtos. A mudança vale na próxima ação do usuário.</p>
        {(erro || problema) && <p className="erro" role="alert">{problema ?? erro}</p>}
        <ul className="aprovacoes">
          {(dados ?? []).map((c) => (
            <li key={c.id}>
              <div><strong>{c.nome}</strong> <span className="nota">{c.email} · {c.role === 'ADMIN' ? 'Administrador (todas as frentes)' : 'Usuário'}</span></div>
              <div className="chips" role="group" aria-label={`Frentes de ${c.nome}`}>
                {FRENTES.map((f) => (
                  <label key={f} className="chip">
                    <input type="checkbox" checked={c.frentes.includes(f)} disabled={c.role === 'ADMIN'} onChange={() => alternar(c, f)} /> {NOME_FRENTE[f]}
                  </label>
                ))}
              </div>
            </li>
          ))}
        </ul>
      </div>
      <form className="bloco" onSubmit={convidar}>
        <h2>Convidar usuário</h2>
        <label>E-mail<input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} maxLength={200} /></label>
        <div className="chips" role="group" aria-label="Frentes do convite">
          {FRENTES.map((f) => (
            <label key={f} className="chip"><input type="checkbox" checked={novas.includes(f)} onChange={() => setNovas((n) => n.includes(f) ? n.filter((x) => x !== f) : [...n, f])} /> {NOME_FRENTE[f]}</label>
          ))}
        </div>
        <button className="botao primario" type="submit">Gerar convite</button>
        {convite && <p className="nota">Envie este link (vale 48 h, uso único): <code>{convite}</code></p>}
      </form>
    </div>
  )
}

const ROTULO_PEDIDO: Record<string, string> = { PENDENTE: 'Aguardando Pix', PAGO: 'Pago', CANCELADO: 'Cancelado', REEMBOLSADO: 'Reembolsado', ESGOTADO: 'Lista de espera' }

function Pedidos() {
  const [rodada, setRodada] = useState(0)
  const { dados, erro } = useSondagem(api.pedidosAdmin, 15000, [rodada])
  const [problema, setProblema] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)
  const acao = (f: () => Promise<string | void>) => { setProblema(null); setAviso(null); f().then((m) => { if (m) setAviso(m); setRodada((r) => r + 1) }).catch((e: Error) => setProblema(e.message)) }
  const reembolsar = (p: PedidoAdmin) => { if (confirm(`Reembolsar ${BRL(p.valorCentavos / 100)} para ${p.email}? O valor volta pelo mesmo meio de pagamento.`)) acao(() => api.reembolsar(p.id).then(() => 'Reembolso feito.')) }
  const convidar = (p: PedidoAdmin) => acao(() => api.novoConvitePedido(p.id).then((r) => r.contaExistente ? 'A conta já existe: enviei o aviso de plano ativo.' : `Novo convite criado${dados?.emailAtivo ? ' e enviado por e-mail' : ''}: ${r.link}`))
  return (
    <div className="bloco">
      <h2>Pedidos</h2>
      {dados && <p className="nota">Hoje: <b>{dados.vagasOcupadas}</b> de {dados.vagasDia} vagas ocupadas (pagos e Pix em aberto). E-mail de convite: {dados.emailAtivo ? 'ativo' : 'sem SMTP configurado: copie o convite abaixo e envie você mesmo'}.</p>}
      {(erro || problema) && <p className="erro" role="alert">{problema ?? erro}</p>}
      {aviso && <p className="aviso-ok" role="status">{aviso}</p>}
      <ul className="aprovacoes">
        {(dados?.items ?? []).map((p) => (
          <li key={p.id}>
            <div><strong>{p.plano}</strong> · {BRL(p.valorCentavos / 100)} <span className="selo">{ROTULO_PEDIDO[p.status] ?? p.status}</span>
              <p className="nota">{p.email} · {quando(p.pagoEm ?? p.criadoEm)}</p>
              {p.convitePendente && <p className="nota">Convite ainda não enviado: <code>{p.convitePendente}</code></p>}</div>
            {p.status === 'PAGO' && <div><button className="botao pequeno" onClick={() => convidar(p)}>Novo convite</button> <button className="botao pequeno" onClick={() => reembolsar(p)}>Reembolsar</button></div>}
          </li>
        ))}
      </ul>
      {dados && dados.items.length === 0 && <p className="nota">Nenhum pedido ainda.</p>}
      <h2>Prévias gratuitas</h2>
      <ul className="aprovacoes">
        {(dados?.previas ?? []).map((p) => (
          <li key={p.id}><div><strong>{p.produto}</strong> <span className="selo">{p.status}</span>
            <p className="nota">{p.email} · {quando(p.criadoEm)}{p.projetoId && <> · <a href={`#/projeto/${p.projetoId}`}>abrir o projeto</a></>}</p></div></li>
        ))}
      </ul>
      {dados && dados.previas.length === 0 && <p className="nota">Nenhuma prévia pedida ainda.</p>}
    </div>
  )
}
