import { useEffect, useRef, useState, type ReactNode } from 'react'
import { aparencia, creditos, descricao25d, emoji, semFigurinoETremor } from '../editorPreset'
import { motores, previas, rotulos, type PresetApi } from '../presets'

const reacoes: Record<string, string> = {
  susto: 'Leva um susto', sei_la: 'Dá de ombros', facepalm: 'Mão na testa', comemorar: 'Comemora',
  raiva: 'Fica bravo', desmaiar: 'Desmaia', cochilar: 'Cochila', olhar_camera: 'Olha para a câmera',
}
const segundos = (n: number) => n.toLocaleString('pt-BR', { minimumFractionDigits: 1 }) + ' s'

function Aparencia({ p }: { p: PresetApi }) {
  const s = aparencia(p.motor, p.spec)
  const { graficos: g, legendas: l } = s
  const camera = [
    s.camera.zoom_lento > 0 && 'zoom lento',
    !semFigurinoETremor(p.motor) && s.gags.tremor.ativo && 'tremida',
  ].filter(Boolean).join(' e ')
  const graficos = [
    g.lupa && 'lupa', g.icones_certo_errado && '✓/✗', g.passos_numerados && 'passos numerados',
    g.quiz.ativo && `quiz com contagem de ${g.quiz.contagem_s} s`, g.rastro_queda && 'rastro de queda',
    g.etiqueta_tema && 'etiqueta do tema',
  ].filter(Boolean)
  const posicao = l.posicao === 'baixo' ? 'na parte de baixo' : l.posicao === 'meio' ? 'no meio' : 'no topo'
  return <>
    <h3>Como fica o vídeo</h3>
    {p.motor === '25d_camadas' && <p>{descricao25d}</p>}
    <dl className="como-fica">
      <dt>Ritmo</dt><dd>Corte a cada {segundos(s.camera.corte_s)}</dd>
      <dt>Câmera</dt><dd>{camera || 'Fixa'}</dd>
      <dt>Reações</dt><dd>{s.gags.reacoes.map(r => reacoes[r] ?? r).join(' · ')}</dd>
      <dt>Final</dt><dd>{reacoes[s.final] ?? s.final}</dd>
      <dt>Produto</dt><dd>Fica {segundos(s.produto.baixa_apos_s)} em close</dd>
      <dt>Legenda</dt><dd>{posicao}, {l.palavras_por_bloco} {l.palavras_por_bloco === 1 ? 'palavra' : 'palavras'} por vez,
        palavra-chave em destaque{l.caixa_palavra_chave && ' com caixa'}
        <div className="amostra-legenda" style={{ textTransform: l.maiusculas ? 'uppercase' : undefined }}>
          Olha <b style={{ color: l.cor_destaque, background: l.caixa_palavra_chave ? '#14131e' : undefined }}>isso!</b>
        </div>
      </dd>
      {!!graficos.length && <><dt>Gráficos</dt><dd>{graficos.join(' · ')}</dd></>}
      <dt>Voz</dt><dd>{rotulos[s.narracao.voz]} · Kokoro</dd>
      <dt>Paleta</dt><dd className="paleta-preset">
        {Object.entries(s.visual.paleta).map(([k, cor]) => <span key={k} title={`${k} · ${cor}`} style={{ backgroundColor: cor }} />)}
      </dd>
      <dt>Cenário</dt><dd>{s.cenario ? rotulos[s.cenario] ?? s.cenario : 'O roteiro escolhe'}</dd>
      {p.motor !== '25d_camadas' && p.spec.claude === 'sempre' && <><dt>Claude</dt><dd>Cena sob medida</dd></>}
    </dl>
  </>
}

export function DetalhesPreset({ p, fechar, children }: { p: PresetApi; fechar: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [falhou, setFalhou] = useState(false)
  const previa = p.sistema && p.slug !== 'claude_livre' && previas[p.slug]
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  return <dialog className="detalhes-preset" ref={dialog} aria-labelledby="titulo-detalhes"
    onKeyDown={e => {
      if (e.key !== 'Tab') return
      const alvos = e.currentTarget.querySelectorAll<HTMLElement>('button:enabled, a[href], video[controls]')
      const inicio = alvos[0], fim = alvos[alvos.length - 1]
      if (e.shiftKey ? e.target === inicio : e.target === fim) {
        e.preventDefault()
        const proximo = e.shiftKey ? fim : inicio
        proximo.focus()
      }
    }}
    onCancel={e => { e.preventDefault(); fechar() }}
    onClick={e => { if (e.target === e.currentTarget) fechar() }}>
    <div className="detalhes-corpo">
      <button className="fechar-preset" onClick={fechar} aria-label="Fechar detalhes">×</button>
      <div className="detalhes-media">
        {previa && !falhou
          ? <video src={previa.exemplo} poster={previa.poster} muted loop playsInline controls preload="metadata" onError={() => setFalhou(true)} />
          : <span aria-hidden="true">{emoji(p)}</span>}
      </div>
      <div className="detalhes-info">
        <small>{motores[p.motor]} · {p.sistema ? 'Do Arara' : 'Meu preset'} · Versão {p.versao}</small>
        <h2 id="titulo-detalhes">{p.titulo}</h2>
        <strong>{creditos(p.custo)} por vídeo</strong>
        <p>{p.descricao}</p>
        <Aparencia p={p} />
      </div>
      <footer>{children}</footer>
    </div>
  </dialog>
}
