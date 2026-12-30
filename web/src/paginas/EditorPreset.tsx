import { useEffect, useMemo, useRef, useState } from 'react'
import { api, ErroApi } from '../api'
import { ajustarMotor, creditos, errosPorCampo, estilos } from '../editorPreset'
import type { Gerado, Motor, PresetApi, SchemaPreset, Spec, Validacao } from '../presets'
import { ir, parametros } from '../rota'
import { CamposPreset } from './CamposPreset'
import './editorPreset.css'

export function EditorPreset({ id }: { id: string }) {
  const [gerado, setGerado] = useState<Gerado>()
  const gerar = id === 'novo' && parametros(location.hash).has('gerar') && !gerado
  const [dados, setDados] = useState<{ schema: SchemaPreset; preset?: PresetApi }>()
  const [erro, setErro] = useState('')
  useEffect(() => {
    let ativo = true
    Promise.all([api.presetSchema(), id === 'novo' ? undefined : api.preset(id)])
      .then(([schema, preset]) => { if (ativo) setDados({ schema, preset }) })
      .catch(e => { if (ativo) setErro(e.message) })
    return () => { ativo = false }
  }, [id])

  return <section className="editor-preset">
    <a href="#/presets">← Voltar aos presets</a>
    <h1>{gerar ? 'Gerar preset' : id === 'novo' ? 'Criar preset' : 'Editar preset'}</h1>
    {erro ? <p className="erro" role="alert">{erro}</p>
      : !dados ? <p>Carregando editor…</p>
      : dados.preset?.sistema ? <p>Os presets do Arara são somente leitura. Duplique este preset na biblioteca para editar sua cópia.</p>
      : gerar ? <Gerador schema={dados.schema} abrir={setGerado} />
      : <Formulario {...dados} gerado={gerado} />}
  </section>
}

function interpretar(texto: string): Spec | undefined {
  try {
    const valor = JSON.parse(texto)
    if (valor && typeof valor === 'object' && !Array.isArray(valor)) return valor.motor === '25d_camadas' ? ajustarMotor(valor) : valor
  } catch { /* Durante a digitação, o JSON pode estar incompleto. */ }
}

function Formulario({ schema, preset, gerado }: { schema: SchemaPreset; preset?: PresetApi; gerado?: Gerado }) {
  const [json, setJson] = useState(false)
  const [texto, setTexto] = useState(() => JSON.stringify(gerado?.spec ?? preset?.spec ?? {}, null, 2))
  const spec = useMemo(() => interpretar(texto), [texto])
  const [validacao, setValidacao] = useState<Validacao | undefined>(gerado && { custo: gerado.custo, ok: true, erros: [] })
  const [falha, setFalha] = useState('')
  const [errosSalvar, setErrosSalvar] = useState<string[]>([])
  const alerta = useRef<HTMLDivElement>(null)
  const [salvando, setSalvando] = useState(false)

  useEffect(() => {
    if (!spec) return
    let ativo = true
    const timer = setTimeout(() => {
      api.validarPreset(spec).then(v => { if (ativo) setValidacao(v) })
        .catch(() => { if (ativo) setFalha('Não foi possível validar o preset agora.') })
    }, 400)
    return () => { ativo = false; clearTimeout(timer) }
  }, [spec])

  function mudar(novo: string) {
    setTexto(novo)
    setFalha('')
    setErrosSalvar([])
    if (novo !== texto) setValidacao(undefined)
  }

  useEffect(() => {
    if (errosSalvar.length || falha) alerta.current?.scrollIntoView({ block: 'center' })
  }, [errosSalvar, falha])

  async function salvar() {
    if (!spec) return
    if (typeof spec.titulo !== 'string' || !spec.titulo.trim()) {
      setErrosSalvar(['titulo: Informe o título.'])
      return
    }
    setSalvando(true)
    setFalha('')
    try {
      if (preset) await api.editarPreset(preset.id, spec)
      else await api.criarPreset(spec)
      ir('#/presets')
    } catch (e) {
      if (e instanceof ErroApi && e.status === 400) setErrosSalvar([e.message])
      else setFalha((e as Error).message)
      setSalvando(false)
    }
  }

  const erros = errosPorCampo([...(validacao?.erros ?? []), ...errosSalvar])
  const resumo = Object.entries(erros)
  return <>
    {gerado && <aside className="notas-gerador">
      <strong>O que entendi da sua descrição</strong>
      <ul>{gerado.notas.map((nota, i) => <li key={i}>{nota}</li>)}</ul>
    </aside>}
    <p className="lide">Personalize só o que quiser. Os outros campos seguem o padrão do motor.</p>
    <div className="barra-preset">
      <div role="group" aria-label="Modo de edição">
        <button className="botao" aria-pressed={!json} disabled={!spec} onClick={() => setJson(false)}>Controles</button>
        <button className="botao" aria-pressed={json} onClick={() => setJson(true)}>JSON avançado</button>
      </div>
      <span role="status">{validacao && `Este preset gasta ${creditos(validacao.custo)} por vídeo`}</span>
      <button className="botao primario" disabled={!spec || salvando} onClick={salvar}>{salvando ? 'Salvando…' : 'Salvar'}</button>
    </div>
    {(falha || resumo.length > 0 || !spec) && <div ref={alerta} role="alert" className="erro erros-preset">
      {!spec && <div>JSON inválido. Informe um objeto entre chaves.</div>}
      {falha}
      {resumo.map(([campo, mensagem]) => <div key={campo}>{campo} — {mensagem}</div>)}
    </div>}
    <fieldset disabled={salvando} className="corpo-preset">
      {json ? <label>Spec do preset
        <textarea spellCheck={false} value={texto} onChange={e => mudar(e.target.value)} />
      </label> : spec && <CamposPreset spec={spec} schema={schema} erros={erros} mudar={s => mudar(JSON.stringify(s, null, 2))} />}
    </fieldset>
  </>
}

function Gerador({ schema, abrir }: { schema: SchemaPreset; abrir: (g: Gerado) => void }) {
  const [descricao, descrever] = useState('')
  const [motor, selecionar] = useState<Motor>()
  const [erro, falhar] = useState('')
  const [ocupado, ocupar] = useState(false)

  async function gerar(e: React.FormEvent) {
    e.preventDefault()
    if (!descricao.trim()) return falhar('Descreva o preset que deseja criar.')
    ocupar(true)
    falhar('')
    try {
      const resultado = await api.gerarPreset(descricao.trim(), motor)
      abrir(resultado)
      window.scrollTo(0, 0)
    } catch (e) {
      falhar((e as Error).message)
      ocupar(false)
    }
  }

  return <form onSubmit={gerar} className="gerador-preset">
    <p>Descreva o vídeo e revise o preset antes de salvar. O gerador usa regras locais, sem IA, e não gasta créditos.</p>
    <label>Como você imagina o vídeo?
      <textarea rows={5} maxLength={500} value={descricao} onChange={e => descrever(e.target.value)}
        placeholder="Ex.: desenho 2D bem rápido, na cozinha, com voz feminina, legenda no topo em laranja, ele leva susto e fica bravo" />
      <small>{descricao.length}/500</small>
    </label>
    <fieldset>
      <legend>Estilo sugerido (opcional)</legend>
      <div className="reacoes-preset">
        {(schema.properties.motor.enum as Motor[]).filter(m => schema['x-motores'][m].pronto).map(m =>
          <button type="button" key={m} className="botao" aria-pressed={motor === m}
            onClick={() => selecionar(motor === m ? undefined : m)}>{estilos[m]}</button>)}
      </div>
    </fieldset>
    {erro && <p className="erro" role="alert">{erro}</p>}
    <button className="botao primario" disabled={ocupado}>{ocupado ? 'Gerando…' : '✨ Gerar preset'}</button>
  </form>
}
