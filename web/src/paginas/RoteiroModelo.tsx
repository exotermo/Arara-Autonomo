import { useEffect, useState } from 'react'
import { api } from '../api'
import { nomeDaVoz, resumoValidacao, type Dublador, type Leitura } from '../elenco'
import { ir } from '../rota'
import { definirEstilo, estiloNoTexto, filtrarEstilos, type Estilo } from '../roteiroModelo'
import { Falha, useElenco } from './Elenco'
import { NovoAtor } from './NovoAtor'

const cenarios = {
  CATALOGO: 'Catálogo', SUGERIDO: 'Parecido', SOB_MEDIDA: 'Sob medida', NAO_INFORMADO: 'Não informado',
}

export function DicaFalas() {
  return <div id="el-dica-falas" className="nota">
    <p>Junto de Atores, Voz e Cenário, você pode indicar o título ou o código do estilo. Exemplo: <strong>Estilo: Ator 2.5D</strong>.</p>
    <p>Para usar o Protagonista, escreva <strong>Atores: Protagonista</strong> e use <strong>Protagonista: "texto"</strong> nas cenas.</p>
    <p>Para cada fala, escreva o nome do ator, dois-pontos e a fala entre aspas.
      Exemplo: <strong>Lia: "Eu resolvo com um organizador de cabos!"</strong></p>
    <p>O resto da cena descreve o que acontece. Escreva os números por extenso, sem preço e sem link.</p>
    <p>Com duas ou mais falas, o vídeo usa suas falas diretamente, sem o agente de texto. Sem falas, o agente escreve.</p>
  </div>
}

function SeletorEstilo({ texto, atores, mudar, ocupado }: {
  texto: string; atores: Leitura['atores']; mudar: (texto: string) => void; ocupado: boolean
}) {
  const [lista, receber] = useState<Estilo[]>()
  const [erro, falhar] = useState('')
  const [tentativa, tentar] = useState(0)
  useEffect(() => {
    let ativo = true
    api.estilosRoteiro().then(d => { if (ativo) receber(d) }).catch(e => { if (ativo) falhar(e.message) })
    return () => { ativo = false }
  }, [tentativa])

  if (erro) return <Falha erro={erro} repetir={() => { falhar(''); tentar(n => n + 1) }} />
  if (!lista) return <p role="status">Carregando estilos…</p>
  const opcoes = filtrarEstilos(lista, atores)
  const linha = estiloNoTexto(texto)
  const atual = opcoes.find(e => e.slug === linha || e.titulo.toLowerCase() === linha.toLowerCase())
  return <label>Estilo
    <select disabled={ocupado} value={atual?.slug ?? linha} onChange={e => {
      const escolhido = opcoes.find(o => o.slug === e.target.value)
      mudar(definirEstilo(texto, escolhido?.titulo ?? ''))
    }}>
      <option value="">Padrão do elenco</option>
      {linha && !atual && <option disabled value={linha}>{linha} (confira o estilo)</option>}
      {opcoes.map(e => <option key={e.slug} value={e.slug}>{e.titulo}</option>)}
    </select>
  </label>
}

type Props = { aoCriar: () => void; edicao?: never } | {
  aoCriar?: never
  edicao: { id: string; texto: string; cancelar: () => void; concluir: (texto: string) => void }
}

export function RoteiroModelo({ aoCriar, edicao }: Props) {
  const [tentativa, tentar] = useState(0)
  const [falha, falhar] = useState('')
  const [maximo, limitar] = useState<number>()
  const inicial = edicao?.texto
  const [texto, editar] = useState(inicial ?? '')
  const [atores, reconhecer] = useState<Leitura['atores']>()
  const [resposta, receber] = useState<Leitura>()
  const [acao, ocupar] = useState<'criar' | 'conferir'>()
  const [erro, informar] = useState('')
  const [ator, abrir] = useState<string>()
  const elenco = useElenco()

  useEffect(() => {
    let ativo = true
    api.modeloRoteiro().then(d => {
      if (!ativo) return
      editar(inicial ?? d.modelo)
      limitar(d.maximo)
    }).catch(e => { if (ativo) falhar(e.message) })
    return () => { ativo = false }
  }, [tentativa, inicial])

  function mudarTexto(novo: string) {
    editar(novo)
    receber(undefined)
    informar('')
  }

  const podeCriar = resposta && resumoValidacao(resposta).podeCriar
  async function enviar(criar: boolean) {
    if (acao || (criar && !podeCriar)) return
    if (!criar) receber(undefined)
    ocupar(criar ? 'criar' : 'conferir')
    informar('')
    try {
      const leitura = criar && edicao
        ? await api.reenviarRoteiro(edicao.id, texto)
        : await api.lerRoteiro(texto, criar)
      receber(leitura)
      reconhecer(leitura.atores)
      if (!criar || !leitura.pronto) return
      if (edicao) {
        if (leitura.reenviado && leitura.projetoId) edicao.concluir(texto)
        else informar('Não consegui confirmar o reenvio. Confira o projeto antes de tentar de novo.')
      } else if (leitura.projetoId) {
        aoCriar()
        ir('#/projeto/' + leitura.projetoId)
      } else informar('Não recebi o projeto. Confira seus projetos antes de tentar de novo.')
    } catch (e) { informar((e as Error).message) }
    finally { ocupar(undefined) }
  }

  return <section className="assistente el-roteiro">
    {edicao ? <div className="el-linha">
      <h2>Editar roteiro</h2>
      <button className="botao" disabled={!!acao} onClick={edicao.cancelar}>Cancelar</button>
    </div> : <h1>Roteiro em modelo</h1>}
    <p className="el-nota">Nada é gasto até você escolher o estilo do vídeo.</p>
    {falha ? <Falha erro={falha} repetir={() => { falhar(''); tentar(tentativa + 1) }} />
      : maximo == null ? <p role="status">Carregando modelo…</p> : <>
        <DicaFalas />
        <SeletorEstilo texto={texto} atores={atores} mudar={mudarTexto} ocupado={!!acao} />
        <label>Edite o roteiro
          <textarea rows={14} maxLength={maximo} value={texto} readOnly={!!acao} aria-describedby="el-dica-falas el-contagem"
            onChange={e => mudarTexto(e.target.value)} />
        </label>
        <div className="el-linha">
          <span id="el-contagem" className="nota">{texto.length} / {maximo} caracteres</span>
          <button className="botao" disabled={!!acao || !texto.trim() || texto.length > maximo}
            onClick={() => enviar(false)}>{acao === 'conferir' ? 'Conferindo…' : edicao ? 'Validar' : 'Conferir'}</button>
        </div>
        {!texto.trim() && <p>Preencha o roteiro para conferir.</p>}
        {elenco.erro && <Falha erro={elenco.erro} repetir={elenco.recarregar} />}
        {resposta && <Resultado resposta={resposta} vozes={elenco.dados?.dubladores}
          abrir={abrir} ocupado={!!acao} />}
        {erro && <p className="erro" role="alert">{erro}</p>}
        {edicao && <p id="aviso-reenvio" className="el-avisos">A aprovação de roteiro pendente será cancelada.</p>}
        <button className="botao primario" disabled={!!acao || !podeCriar} aria-describedby={edicao ? 'aviso-reenvio' : undefined}
          onClick={() => enviar(true)}>
          {edicao ? (acao === 'criar' ? 'Reenviando…' : 'Reenviar para aprovação')
            : (acao === 'criar' ? 'Criando…' : 'Criar vídeo')}
        </button>
      </>}
    {ator && elenco.dados && <NovoAtor nome={ator} dados={elenco.dados} fechar={() => abrir(undefined)}
      concluir={() => {
        abrir(undefined)
        elenco.recarregar()
        enviar(false)
      }} />}
  </section>
}

export function Resultado({ resposta, vozes, abrir, ocupado }: {
  resposta: Leitura; vozes?: Dublador[]; abrir: (nome: string) => void; ocupado: boolean
}) {
  const { modelo, atores, cenario, avisos, falas } = resposta
  const resumo = resumoValidacao(resposta)
  return <div className="cartao">
    <h2 aria-live="polite">{resumo.podeCriar ? 'Roteiro conferido' : 'Revise o roteiro'}</h2>
    {resumo.bloqueios.length > 0 && <div className="erro" role="alert">
      <strong>O que precisa de ajuste</strong>
      {resumo.bloqueios.map((b, i) => <p key={i}>{b}</p>)}
    </div>}
    {!!avisos?.length && <div className="el-avisos">
      <strong>Avisos ({resumo.avisos})</strong>
      {avisos.map((a, i) => <p key={i}>{a}</p>)}
    </div>}
    {resposta.estilo && <p>Estilo: {resposta.estilo.titulo}</p>}
    {modelo && <>
      <h3>{modelo.titulo}</h3>
      <p>{resumo.cenas} {resumo.cenas === 1 ? 'cena' : 'cenas'} · Atores encontrados: {resumo.encontrados} de {resumo.atores}</p>
      {atores?.map((a, i) => <div className="el-papel" key={i}>
        <strong>{a.nome}{a.papel && ' · ' + a.papel}</strong>
        {a.encontrado ? <p>✓ Encontrado · {a.tipo} · {a.status === 'PRONTO' ? 'Pronto' : 'Em criação'} · Voz: {vozes ? nomeDaVoz(a.voz, vozes) : '—'}</p>
          : <div className="el-linha"><span>✘ Não existe</span>
            <button className="botao" disabled={ocupado || !vozes} onClick={() => abrir(a.nome)}>Criar este ator</button>
          </div>}
      </div>)}
      {cenario && <p><strong>Cenário</strong> · {cenarios[cenario.tipo]}
        {(cenario.nome || cenario.texto) && ' · ' + (cenario.nome || cenario.texto)}</p>}
    </>}
    {!!falas?.length && <section className="el-falas">
      <h3>Falas ({falas.length})</h3>
      <ol>{falas.map((fala, i) => <li key={i}><strong>{fala.ator}:</strong> "{fala.texto}"</li>)}</ol>
    </section>}
  </div>
}
