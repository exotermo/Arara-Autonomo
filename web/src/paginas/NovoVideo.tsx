import { useEffect, useState } from 'react'
import { api, type Brief } from '../api'
import { ir, parametros } from '../rota'
import { creditos, presetInicial, referencia } from '../editorPreset'
import { motores, type Catalogo } from '../presets'

const TONS: { valor: Brief['tom']; nome: string; desc: string; emoji: string }[] = [
  { valor: 'caotico', nome: 'Caótico', desc: 'Exagero, gritaria, câmera tremida', emoji: '🌀' },
  { valor: 'absurdo', nome: 'Absurdo', desc: 'Lógica de sonho, objetos com vida', emoji: '🦄' },
  { valor: 'fofo', nome: 'Fofo', desc: 'Leve, carinhoso, final feliz', emoji: '🧸' },
  { valor: 'serio', nome: 'Sério', desc: 'Demonstração direta, sem piada', emoji: '🎯' },
]

const VAZIO: Brief = { produto: '', uso: '', ideia: '', apelido: '', tom: 'caotico', formato: '9:16', duracao: 30, preset: 'padrao' }
const PASSOS = ['Produto', 'História', 'Formato', 'Revisar']

export function validar(b: Brief, passo: number): string | null {
  if (passo >= 0) {
    if (!b.produto.trim()) return 'Diga qual é o produto.'
    if (b.uso.trim().length < 10) return 'Descreva onde e como o produto é usado (mín. 10 letras).'
  }
  if (passo >= 1 && b.ideia.trim().length < 10) return 'Conte a ideia ou o problema da história (mín. 10 letras).'
  return null
}

export function NovoVideo({ aoCriar }: { aoCriar: () => void }) {
  const [catalogo, setCatalogo] = useState<Catalogo>()
  const [erro, setErro] = useState('')
  useEffect(() => {
    api.presets().then(setCatalogo).catch(e => setErro(e.message))
  }, [])
  if (erro) return <p role="alert" className="erro">Não foi possível carregar os presets. {erro}</p>
  if (!catalogo) return <p role="status">Carregando presets…</p>
  return <Assistente catalogo={catalogo} aoCriar={aoCriar} />
}

function Assistente({ catalogo, aoCriar }: { catalogo: Catalogo; aoCriar: () => void }) {
  const { items, creditos: saldo } = catalogo
  const origem = parametros(location.hash)   // vindo do Radar: #/novo?produto=…&radar=<id>
  const [b, setB] = useState<Brief>(() => ({ ...VAZIO, preset: presetInicial(items, origem.get('preset')), produto: (origem.get('produto') ?? '').slice(0, 120) }))
  const escolhido = items.find(p => referencia(p) === b.preset)
  const gasto = escolhido?.custo
  const [passo, setPasso] = useState(0)
  const [pedirAprovacao, setPedirAprovacao] = useState(true)
  const [enviando, setEnviando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const muda = <K extends keyof Brief>(k: K, v: Brief[K]) => setB((x) => ({ ...x, [k]: v }))
  const problema = validar(b, passo)

  const avancar = () => { if (!problema) { setErro(null); setPasso(passo + 1) } else setErro(problema) }
  const criar = async () => {
    setEnviando(true); setErro(null)
    try {
      const { id } = await api.criar({ ...b, apelido: b.apelido?.trim() || undefined })
      aoCriar()
      if (pedirAprovacao) await api.pedirAprovacaoTema(id)
      const radar = origem.get('radar')
      if (radar) await api.radarDecidir(radar, 'VIROU_VIDEO', id).catch(() => undefined)   // só admin marca; o vídeo nasce mesmo assim
      ir(`#/projeto/${id}`)
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <section className="assistente">
      <h1>Novo vídeo</h1>
      <ol className="passos">
        {PASSOS.map((p, i) => (
          <li key={p} className={i === passo ? 'atual' : i < passo ? 'feito' : ''}>
            <button disabled={i > passo} onClick={() => setPasso(i)}><span>{i + 1}</span>{p}</button>
          </li>
        ))}
      </ol>

      <div className="painel-form">
        {passo === 0 && (
          <>
            <label>Produto
              <input value={b.produto} maxLength={120} autoFocus placeholder="Ex.: Fita de velcro para organizar cabos"
                onChange={(e) => muda('produto', e.target.value)} />
            </label>
            <label>Onde e como é usado de verdade
              <textarea value={b.uso} maxLength={300} rows={3} placeholder="Ex.: enrolar os cabos atrás da TV e da mesa do computador"
                onChange={(e) => muda('uso', e.target.value)} />
              <small>{b.uso.length}/300 · a cena mostra exatamente este uso, em close</small>
            </label>
          </>
        )}
        {passo === 1 && (
          <>
            <label>Ideia ou problema da história
              <textarea value={b.ideia} maxLength={300} rows={3} autoFocus placeholder="Ex.: os cabos atrás da TV entram em greve e fazem um protesto"
                onChange={(e) => muda('ideia', e.target.value)} />
              <small>{b.ideia.length}/300</small>
            </label>
            <label>Apelido do personagem <em>(opcional)</em>
              <input value={b.apelido} maxLength={60} placeholder="Ex.: Zé dos Fios"
                onChange={(e) => muda('apelido', e.target.value)} />
              <small>É uma sugestão: o apelido final vem no roteiro e você aprova no WhatsApp.</small>
            </label>
            <fieldset>
              <legend>Tom</legend>
              <div className="opcoes">
                {TONS.map((t) => (
                  <button key={t.valor} type="button" className={`opcao ${b.tom === t.valor ? 'escolhida' : ''}`} onClick={() => muda('tom', t.valor)}>
                    <span className="emoji">{t.emoji}</span><strong>{t.nome}</strong><small>{t.desc}</small>
                  </button>
                ))}
              </div>
            </fieldset>
          </>
        )}
        {passo === 2 && (
          <>
            <fieldset>
              <legend>Formato</legend>
              <div className="opcoes">
                <button type="button" className="opcao escolhida"><span className="emoji">📱</span><strong>Vertical 9:16</strong><small>Reels, Shorts, TikTok</small></button>
                <button type="button" className="opcao" disabled><span className="emoji">🖥️</span><strong>Horizontal 16:9</strong><small>Em breve</small></button>
              </div>
            </fieldset>
            <label>Duração: <strong>{b.duracao} s</strong>
              <input type="range" min={20} max={45} step={5} value={b.duracao} onChange={(e) => muda('duracao', Number(e.target.value))} />
              <small>Vídeos de até 3 min (em atos) chegam no marco 056.</small>
            </label>
            <fieldset>
              <legend>Preset de animação{saldo >= 0 && ` · você tem ${creditos(saldo)}`}</legend>
              {saldo >= 0 && gasto != null && gasto > saldo && (
                <p role="alert" className="erro">Créditos insuficientes. Este preset gasta {creditos(gasto)}. <a href="#/comprar">Ver planos</a></p>
              )}
              <div className="opcoes opcoes-preset">
                {items.map((p) => {
                  const ref = referencia(p)
                  return (
                    <button key={p.id} type="button" aria-pressed={b.preset === ref}
                      className={`opcao larga ${b.preset === ref ? 'escolhida' : ''}`} onClick={() => muda('preset', ref)}>
                      <strong>{p.titulo} · {creditos(p.custo)}</strong>
                      <small>{motores[p.motor]} · {p.sistema ? 'Do Arara' : 'Meu preset'}</small>
                      <small>{p.descricao}</small>
                    </button>
                  )
                })}
              </div>
            </fieldset>
          </>
        )}
        {passo === 3 && (
          <>
            <dl className="resumo">
              <dt>Produto</dt><dd>{b.produto}</dd>
              <dt>Uso</dt><dd>{b.uso}</dd>
              <dt>Ideia</dt><dd>{b.ideia}</dd>
              {b.apelido?.trim() && (<><dt>Apelido sugerido</dt><dd>{b.apelido}</dd></>)}
              <dt>Tom</dt><dd>{TONS.find((t) => t.valor === b.tom)?.nome}</dd>
              <dt>Formato</dt><dd>{b.formato} · {b.duracao} s · {escolhido?.titulo}{gasto != null && ` · ${creditos(gasto)}`}</dd>
            </dl>
            <label className="caixa">
              <input type="checkbox" checked={pedirAprovacao} onChange={(e) => setPedirAprovacao(e.target.checked)} />
              Enviar o tema para aprovação no WhatsApp agora
            </label>
            <p className="nota">Depois do tema: pesquisa do produto → link → roteiro (você aprova cada um no WhatsApp) → cena →
              render → prévia para aprovar.</p>
          </>
        )}
        {erro && <p className="erro">{erro}</p>}
        <div className="acoes">
          {passo > 0 && <button className="botao" onClick={() => setPasso(passo - 1)}>Voltar</button>}
          {passo < 3 && <button className="botao primario" onClick={avancar}>Continuar</button>}
          {passo === 3 && <button className="botao primario" disabled={enviando} onClick={criar}>{enviando ? 'Criando…' : 'Criar vídeo'}</button>}
        </div>
      </div>
    </section>
  )
}
