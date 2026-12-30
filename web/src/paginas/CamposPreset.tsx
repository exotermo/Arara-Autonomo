import type { ReactNode } from 'react'
import { ajustarMotor, alterar, amostras, aparencia, descricao25d, semFigurinoETremor } from '../editorPreset'
import { motores, previas, rotulos, type CampoSchema, type Motor, type SchemaPreset, type Spec } from '../presets'

const nome = (s: string) => rotulos[s] ?? s.charAt(0).toUpperCase() + s.slice(1).replaceAll('_', ' ')
function Grupo({ titulo, children }: { titulo: string; children: ReactNode }) {
  return <section className="grupo-preset"><h2>{titulo}</h2><div>{children}</div></section>
}

interface Props {
  spec: Spec
  schema: SchemaPreset
  erros: Record<string, string>
  mudar: (s: Spec) => void
}

export function CamposPreset({ spec, schema, erros, mudar }: Props) {
  const opcoes = schema['x-motores']
  const motor = typeof spec.motor === 'string' && Object.hasOwn(motores, spec.motor) && Object.hasOwn(opcoes, spec.motor) ? spec.motor : '3d_cartoon'
  const camadas = motor === '25d_camadas'
  const semFigurino = semFigurinoETremor(motor)
  const campos = schema.properties
  const efetivo = aparencia(motor, spec)
  function definir(path: string, valor: unknown) {
    let novo = alterar(spec, path, valor)
    if (path === 'claude' && valor !== 'sempre') novo = alterar(novo, 'instrucoes_claude', undefined)
    if (path === 'motor' && novo.motor) {
      if (novo.cenario && !opcoes[novo.motor].cenarios.includes(novo.cenario)) novo = alterar(novo, 'cenario', undefined)
      novo = ajustarMotor(novo)
    }
    mudar(novo)
  }

  function aviso(path: string) {
    return erros[path] && <small className="erro-campo" id={`erro-${path}`}>{erros[path]}</small>
  }

  function campo(path: string, titulo: string, tipo: 'texto' | 'area' | 'lista' | 'cor' | 'switch' | number = 'lista') {
    const partes = path.split('.')
    const regra = partes.reduce<CampoSchema>((r, k) => r.properties![k], schema)
    const ler = (obj: unknown) => partes.reduce<unknown>((v, k) => v && typeof v === 'object' ? (v as Record<string, unknown>)[k] : undefined, obj)
    const definido = ler(spec)
    const valor = definido === undefined ? ler(efetivo) : definido
    const texto = typeof valor === 'string' ? valor : ''
    const props = { id: path, 'aria-invalid': !!erros[path], 'aria-describedby': erros[path] ? `erro-${path}` : undefined }
    const gravar = (v: unknown) => definir(path, v)
    const lista = path === 'cenario' ? [null, ...opcoes[motor].cenarios] : regra.enum
    let controle: ReactNode
    if (typeof tipo === 'number') {
      controle = <input {...props} type="range" min={regra.minimum} max={regra.maximum} step={tipo}
        value={typeof valor === 'number' ? valor : (regra.minimum! + regra.maximum!) / 2}
        aria-valuetext={typeof valor === 'number' ? String(valor) : 'Padrão'}
        onChange={e => gravar(e.target.valueAsNumber)} />
    } else if (tipo === 'switch') {
      controle = <input {...props} type="checkbox" role="switch" checked={valor === true} onChange={e => gravar(e.target.checked)} />
    } else if (tipo === 'cor') {
      controle = <input {...props} type="color" value={/^#[\da-f]{6}$/i.test(texto) ? texto : '#6034e9'} onChange={e => gravar(e.target.value)} />
    } else if (tipo === 'lista') {
      controle = <select {...props} value={valor === null ? 'null' : texto || (path === 'claude' ? 'so_se_falhar' : '')}
        onChange={e => gravar(e.target.value === 'null' ? null : e.target.value || undefined)}>
        {path !== 'claude' && <option value="">Padrão</option>}
        {lista?.map(v => <option key={String(v)} value={String(v)}>{v === null ? 'O roteiro escolhe' : nome(v)}</option>)}
      </select>
    } else {
      const entrada = { ...props, maxLength: regra.maxLength, value: texto, onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => gravar(e.target.value || undefined) }
      controle = tipo === 'area' ? <textarea {...entrada} /> : <input {...entrada} required={path === 'titulo'} />
    }
    const indicador = typeof tipo === 'number' || tipo === 'cor' || tipo === 'switch'
    return <div className={`campo-preset ${tipo === 'area' ? 'inteiro' : ''}`}>
      <label htmlFor={path}>{titulo}</label>
      {indicador && (definido === undefined ? <small>{tipo === 'switch' ? 'Padrão' : String(valor)}</small> :
        <button type="button" className="restaurar" aria-label={`Restaurar padrão de ${titulo}`} onClick={() => gravar(undefined)}>
          {tipo === 'switch' ? (valor ? 'Sim' : 'Não') : String(valor)} ↺
        </button>)}
      {controle}
      {aviso(path)}
    </div>
  }

  const regraReacoes = campos.gags.properties!.reacoes
  const reacoes = Array.isArray(efetivo.gags.reacoes) ? efetivo.gags.reacoes : []
  const legenda = efetivo.legendas
  const posicao = legenda?.posicao === 'topo' ? 'start' : legenda?.posicao === 'meio' ? 'center' : 'end'
  return <>
    <Grupo titulo="Motor">
      <div className="motores-preset inteiro">
        {(campos.motor.enum as Motor[]).map(m => {
          const pronto = opcoes[m].pronto
          const previa = previas[amostras[m]]
          return <button key={m} disabled={!pronto} aria-pressed={motor === m} onClick={() => definir('motor', m)}>
            <span aria-hidden="true">{previa?.emoji ?? '🎬'}
              {previa && <img alt="" src={previa.poster} onError={e => { e.currentTarget.hidden = true }} />}
            </span>
            {motores[m]}{!pronto && <small>Em breve</small>}
          </button>
        })}
      </div>
      {camadas && <p className="inteiro nota">{descricao25d}</p>}
      {aviso('motor')}
    </Grupo>
    <Grupo titulo="Básico">
      {campo('titulo', 'Título *', 'texto')}
      {!camadas && campo('claude', 'Quando chamar o Claude')}
      {campo('descricao', 'Descrição', 'area')}
    </Grupo>
    <Grupo titulo="Cena">
      {campo('cenario', 'Cenário')}
      {!semFigurino && campo('figurino', 'Figurino')}
      {campo('abertura.plano', 'Plano de abertura')}
      {campo('gags.plano', 'Plano das reações')}
      <div className="inteiro">
        <strong>Reações</strong>
        {spec.gags?.reacoes && <button className="restaurar" onClick={() => definir('gags.reacoes', undefined)}>Restaurar padrão ↺</button>}
        <div className="reacoes-preset" role="group" aria-label="Reações">
          {regraReacoes.items?.enum?.map(v => v && <button key={v} className="botao" aria-pressed={reacoes.includes(v)}
            disabled={!reacoes.includes(v) && reacoes.length >= regraReacoes.maxItems!}
            onClick={() => {
              const novas = reacoes.includes(v) ? reacoes.filter(x => x !== v) : [...reacoes, v]
              definir('gags.reacoes', novas.length ? novas : undefined)
            }}>{nome(v)}</button>)}
        </div>
        {aviso('gags.reacoes')}
      </div>
      {campo('produto.baixa_apos_s', 'Baixar produto após (s)', 0.1)}
      {campo('produto.ocupacao_close', 'Fração da tela no close', 0.01)}
      {campo('final', 'Final')}
    </Grupo>
    <Grupo titulo="Câmera">
      {campo('camera.corte_s', 'Corte a cada (s)', 0.1)}
      {campo('camera.zoom_lento', 'Zoom lento', 0.005)}
      {!semFigurino && <>
        {campo('gags.tremor.ativo', 'Tremor', 'switch')}
        {campo('gags.tremor.intensidade', 'Intensidade', 0.001)}
        {campo('gags.tremor.velocidade', 'Velocidade do tremor', 0.1)}
      </>}
    </Grupo>
    <Grupo titulo="Visual">
      {campo('visual.paleta.fundo', 'Cor do fundo', 'cor')}
      {campo('visual.paleta.primaria', 'Cor primária', 'cor')}
      {campo('visual.paleta.destaque', 'Destaque', 'cor')}
      {campo('visual.paleta.contorno', 'Cor do contorno', 'cor')}
      {campo('visual.contorno_px', 'Contorno (px)', 0.5)}
      {campo('visual.fundo', 'Fundo')}
      {motor === '2d_papel' && <>
        {campo('personagem.pele', 'Pele', 'cor')}
        {campo('personagem.cabelo', 'Cabelo', 'cor')}
        {campo('personagem.roupa', 'Roupa', 'cor')}
        {campo('personagem.calca', 'Calça', 'cor')}
      </>}
    </Grupo>
    <Grupo titulo="Gráficos">
      {campo('graficos.etiqueta_tema', 'Etiqueta do tema', 'switch')}
      {campo('graficos.icones_certo_errado', 'Ícones de certo e errado', 'switch')}
      {campo('graficos.lupa', 'Lupa', 'switch')}
      {campo('graficos.passos_numerados', 'Passos numerados', 'switch')}
      {campo('graficos.rastro_queda', 'Rastro de queda', 'switch')}
      {campo('graficos.quiz.ativo', 'Quiz', 'switch')}
      {campo('graficos.quiz.contagem_s', 'Contagem do quiz (s)', 1)}
    </Grupo>
    <Grupo titulo="Legendas">
      <div className="celular-preset" style={{ alignItems: posicao }} aria-label="Exemplo de legenda">
        <b style={{ color: typeof legenda?.cor_destaque === 'string' ? legenda.cor_destaque : undefined,
          background: legenda?.caixa_palavra_chave ? '#19162d' : undefined }}>{legenda?.maiusculas ? 'EXEMPLO' : 'Exemplo'}</b>
      </div>
      {campo('legendas.posicao', 'Posição')}
      {campo('legendas.palavras_por_bloco', 'Palavras por bloco', 1)}
      {campo('legendas.cor_destaque', 'Cor de destaque', 'cor')}
      {campo('legendas.caixa_palavra_chave', 'Caixa na palavra-chave', 'switch')}
      {campo('legendas.maiusculas', 'Maiúsculas', 'switch')}
    </Grupo>
    <Grupo titulo="Narração">
      {campo('narracao.voz', 'Voz')}
      {campo('narracao.velocidade', 'Velocidade da voz', 0.05)}
    </Grupo>
    {!camadas && spec.claude === 'sempre' && <Grupo titulo="Instruções ao Claude">
      {campo('instrucoes_claude', 'Preferências para a cena', 'area')}
      <small className="inteiro">O Claude lê isto como gosto do cliente; não muda regras nem créditos.</small>
    </Grupo>}
  </>
}
