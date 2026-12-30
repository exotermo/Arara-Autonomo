import { useLayoutEffect, useRef, useState } from 'react'
import { api } from '../api'
import { Dialogo } from '../componentes/DialogoElenco'
import { nomeDaVoz, rotuloTipo, tiposAtor, type Elenco, type TipoAtor } from '../elenco'

const campos = [
  ['nome', 'Nome', 'Como o ator se chama?'],
  ['descricao', 'Descrição', 'Quem é o ator e qual é o papel dele?'],
  ['aparencia', 'Aparência', 'Como ele se veste? Quais são os traços marcantes?'],
  ['personalidade', 'Personalidade', 'Como ele fala e se comporta?'],
] as const
const passos = [...campos.map(c => c[1]), 'Voz', 'Tipo', 'Resumo']

export function NovoAtor({ dados, nome = '', fechar, concluir }: {
  dados: Elenco; nome?: string; fechar: () => void; concluir: () => void
}) {
  const [passo, ir] = useState(0)
  const [ficha, preencher] = useState({ nome, descricao: '', aparencia: '', personalidade: '' })
  const [voz, escolher] = useState('')
  const [tipo, selecionar] = useState<TipoAtor>()
  const [ocupado, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  const campo = campos[passo]
  const resumo = passo === passos.length - 1
  const titulo = useRef<HTMLHeadingElement>(null)
  const vozes = dados.dubladores.filter(d => d.status === 'PRONTO')
  const valido = ficha.nome.trim().length >= 2 && ficha.nome.trim().length <= 60 && (passo < 5 || !!tipo)

  useLayoutEffect(() => {
    const el = titulo.current
    const foco = el?.parentElement?.querySelector<HTMLElement>('input:checked, input:not([type=radio]), textarea, select')
    const primeiroTipo = el?.parentElement?.querySelector<HTMLInputElement>('input[type=radio]')
    if (foco) foco.focus()
    else if (primeiroTipo) primeiroTipo.focus()
    else el?.focus()
  }, [passo])

  async function avancar() {
    if (!valido || ocupado) return
    if (!resumo) { ir(passo + 1); return }
    if (!tipo) return
    ocupar(true)
    falhar('')
    try {
      await api.criarAtor({
        nome: ficha.nome.trim(), descricao: ficha.descricao.trim() || undefined,
        aparencia: ficha.aparencia.trim() || undefined, personalidade: ficha.personalidade.trim() || undefined,
        tipo, voz: voz || undefined,
      })
      concluir()
    } catch (e) { falhar((e as Error).message) }
    finally { ocupar(false) }
  }

  return <Dialogo titulo="Novo ator" fechar={fechar} ocupado={ocupado}>
    <form onSubmit={e => { e.preventDefault(); avancar() }}>
      <h3 ref={titulo} tabIndex={-1} aria-live="polite">Passo {passo + 1} de {passos.length} · {passos[passo]}</h3>
      {campo && <label key={campo[0]}>{campo[2]}
        {campo[0] === 'nome'
          ? <><input aria-label="Nome" value={ficha.nome} minLength={2} maxLength={60} required
              onChange={e => preencher({ ...ficha, nome: e.target.value })} />
            <small>De 2 a 60 letras.</small></>
          : <><textarea aria-label={campo[1]} rows={4} value={ficha[campo[0]]}
              onChange={e => preencher({ ...ficha, [campo[0]]: e.target.value })} />
            <small>Opcional. Você pode seguir sem preencher.</small></>}
      </label>}
      {passo === 4 && <label>Escolha a voz do ator
        <select value={voz} onChange={e => escolher(e.target.value)}>
          <option value="">Decidir depois</option>
          {vozes.map(d => <option key={d.id} value={d.slug}>{d.nome}</option>)}
        </select>
        {!vozes.length && <small>Ainda não há vozes prontas.</small>}
      </label>}
      {passo === 5 && <fieldset className="el-tipos">
        <legend>Como o ator será criado?</legend>
        {tiposAtor.map(codigo => {
          const info = dados.tipos.find(t => t.codigo === codigo)
          return <label key={codigo}>
            <span><input type="radio" name="tipo" value={codigo} checked={tipo === codigo} onChange={() => selecionar(codigo)} />
              {info?.rotulo || rotuloTipo(codigo)}</span>
            {codigo === 'IA' && <small>O Arara gera imagens por IA e pede o seu OK antes de gastar.</small>}
            {info?.etapas.map((e, i) => <small key={e.codigo}>{i + 1}. {e.rotulo} · {e.quem}</small>)}
          </label>
        })}
      </fieldset>}
      {resumo && tipo && <>
        <dl>{campos.map(([id, rotulo]) => <div key={id}><dt>{rotulo}</dt><dd>{ficha[id].trim() || '—'}</dd></div>)}
          <div><dt>Voz</dt><dd>{nomeDaVoz(voz, vozes)}</dd></div>
          <div><dt>Tipo</dt><dd>{dados.tipos.find(t => t.codigo === tipo)?.rotulo || rotuloTipo(tipo)}</dd></div>
        </dl>
        {erro && <p role="alert" className="erro">{erro}</p>}
      </>}
      <div className="acoes">
        {passo > 0 && <button type="button" className="botao" disabled={ocupado} onClick={() => { falhar(''); ir(passo - 1) }}>Voltar</button>}
        {resumo && <button type="button" className="botao" disabled={ocupado} onClick={() => { falhar(''); ir(0) }}>Editar nome</button>}
        <button className="botao primario" disabled={!valido || ocupado}>{ocupado ? 'Criando…' : resumo ? 'Criar ator' : 'Continuar'}</button>
      </div>
    </form>
  </Dialogo>
}
