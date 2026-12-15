import { useState } from 'react'
import { api, type Brief } from '../api'
import { ir } from '../rota'

const TONS: { valor: Brief['tom']; nome: string; desc: string; emoji: string }[] = [
  { valor: 'caotico', nome: 'Caótico', desc: 'Exagero, gritaria, câmera tremida', emoji: '🌀' },
  { valor: 'absurdo', nome: 'Absurdo', desc: 'Lógica de sonho, objetos com vida', emoji: '🦄' },
  { valor: 'fofo', nome: 'Fofo', desc: 'Leve, carinhoso, final feliz', emoji: '🧸' },
  { valor: 'serio', nome: 'Sério', desc: 'Demonstração direta, sem piada', emoji: '🎯' },
]

// Presets de animação (producao-audiovisual/presets/*.json). Os "pronto: true" precisam ter arquivo lá
// (testes/test_presets.py confere). Os outros chegam com a biblioteca de cenas do marco 057.
const PRESETS = [
  { id: 'padrao', nome: 'Episódio padrão', desc: 'Problema, tentativas desastradas, produto em uso em close e olhar para a câmera no fim', pronto: true },
  { id: 'caos_total', nome: 'Caos total', desc: 'Reações exageradas, câmera tremendo e produto que sai da mão logo', pronto: true },
  { id: 'demonstracao_calma', nome: 'Demonstração calma', desc: 'Poucas reações, câmera firme, produto mais tempo em close e final comemorando', pronto: true },
  { id: 'claude_livre', nome: 'Cena sob medida (Claude)', desc: 'O Claude escreve a cena do zero para o roteiro: mais personalizado, mais lento e mais caro', pronto: true },
  { id: 'unboxing', nome: 'Unboxing maluco', desc: 'Caixa que reage, produto saindo em câmera lenta', pronto: false },
  { id: 'antes-depois', nome: 'Antes e depois', desc: 'Cenário bagunçado que se arruma em timelapse', pronto: false },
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

export function NovoVideo() {
  const [b, setB] = useState<Brief>(VAZIO)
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
      if (pedirAprovacao) await api.pedirAprovacaoTema(id)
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
              <legend>Preset de animação</legend>
              <div className="opcoes">
                {PRESETS.map((p) => (
                  <button key={p.id} type="button" disabled={!p.pronto}
                    className={`opcao larga ${b.preset === p.id ? 'escolhida' : ''}`} onClick={() => muda('preset', p.id)}>
                    <strong>{p.nome}</strong><small>{p.pronto ? p.desc : 'Em breve · ' + p.desc}</small>
                  </button>
                ))}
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
              <dt>Formato</dt><dd>{b.formato} · {b.duracao} s · {PRESETS.find((p) => p.id === b.preset)?.nome}</dd>
            </dl>
            <label className="caixa">
              <input type="checkbox" checked={pedirAprovacao} onChange={(e) => setPedirAprovacao(e.target.checked)} />
              Enviar o tema para aprovação no WhatsApp agora
            </label>
            <p className="nota">Depois do tema: pesquisa do produto → link → roteiro (você aprova cada um no WhatsApp) → cena 3D →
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
