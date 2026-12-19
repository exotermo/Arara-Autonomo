import { useEffect, useRef, useState } from 'react'
import { api, type ConfigAgendaRadar, type RadarAgenda } from '../api'
import {
  duracaoEtapa, etapasColeta, fontesRadar, intervaloAgenda, statusAgenda,
  tempoDecorrido, textoEtapa, totalAtualizados, validarHorarios,
} from '../radar'
import { useSondagem } from '../rota'

const situacoes = {
  OK: ['✓', 'Concluída'], ERRO: ['✕', 'Erro'], TEMPO: ['✕', 'Tempo esgotado'],
  SEM_TEMPO: ['–', 'Sem tempo'], PULADA: ['–', 'pulada · sem credencial'],
  ATUAL: ['', 'Em andamento'], PENDENTE: ['○', 'Aguardando'],
}

function ProgressoColeta({ agenda }: { agenda: RadarAgenda }) {
  const { progresso, fontes, atualizadosPorLoja: lojas } = agenda
  return <div className="coleta-progresso">
    {progresso && <>
      <div className="agenda-linha">
        <strong id="radar-etapa" role="status">{textoEtapa(progresso)}</strong>
        {progresso.lumi && <span className="coleta-lumi">Lumi ligado</span>}
      </div>
      <progress aria-labelledby="radar-etapa" value={progresso.indice} max={progresso.total} />
      <ol aria-label="Etapas da coleta">
        {etapasColeta(fontes, progresso).map(p => {
          const [icone, rotulo] = situacoes[p.status]
          const detalhe = ['PULADA', 'SEM_TEMPO', 'ERRO', 'TEMPO'].includes(p.status)
          return <li key={p.id} data-passo={p.status} aria-current={p.status === 'ATUAL' ? 'step' : undefined}>
            <span className="coleta-icone" role="img" aria-label={rotulo}>{icone}</span>
            <span>{p.nome}{detalhe && <small title={p.motivo}> · {rotulo}</small>}</span>
            {p.segundos != null && <span className="nota">{duracaoEtapa(p.segundos)}</span>}
          </li>
        })}
      </ol>
    </>}
    <div className="coleta-contadores" role="status">
      <strong>Produtos atualizados nesta coleta:</strong>{' '}
      <span>Amazon <b>{lojas?.AMAZON ?? 0}</b></span> · <span>Shopee <b>{lojas?.SHOPEE ?? 0}</b></span> · <span>Mercado Livre <b>{lojas?.MERCADO_LIVRE ?? 0}</b></span>
    </div>
  </div>
}

function EstadoAgenda({ agenda }: { agenda: RadarAgenda }) {
  const resumo = Object.entries(agenda.ultimaResumo ?? {})
  return <>
    <div className="agenda-estado" role="status" data-rodando={!!agenda.rodandoDesde}>
      {statusAgenda(agenda).map(texto => <span key={texto}>{texto}</span>)}
      {agenda.rodandoDesde && <span>{tempoDecorrido(agenda.rodandoDesde)}</span>}
    </div>
    {agenda.rodandoDesde && <ProgressoColeta agenda={agenda} />}
    {!agenda.rodandoDesde && resumo.length > 0 && <details>
      <summary>Última busca por fonte</summary>
      {resumo.map(([fonte, r]) => <p className="nota" key={fonte}>
        <strong>{fontesRadar[fonte] ?? fonte}</strong> · {r.status === 'PULADA' ? 'sem credencial no .env' : r.status}
        {r.s != null && <> · {(r.s / 60).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} min</>}
        {r.motivo && r.status !== 'PULADA' && <> · {r.motivo}</>}
      </p>)}
    </details>}
  </>
}

export default function AgendaRadar({ aoTerminar }: { aoTerminar: () => void }) {
  const [agenda, setAgenda] = useState<RadarAgenda | null>(null)
  const [rodada, atualizar] = useState(0)
  const { dados, erro: falha } = useSondagem(api.agendaRadar, intervaloAgenda, [rodada])
  useEffect(() => { if (dados) setAgenda(dados) }, [dados])

  // A resposta final já vem sem contadores. Guarde a última amostra da coleta ativa.
  const anterior = useRef<RadarAgenda | null>(null)
  const [conclusao, setConclusao] = useState('')
  useEffect(() => {
    if (!agenda) return
    const ultima = anterior.current
    anterior.current = agenda
    if (agenda.rodandoDesde) {
      setConclusao('')
    } else if (ultima?.rodandoDesde) {
      const total = totalAtualizados(ultima.atualizadosPorLoja ?? {})
      const quantidade = total === 1 ? '1 produto atualizado' : total.toLocaleString('pt-BR') + ' produtos atualizados'
      setConclusao('Coleta terminada: ' + (agenda.ultimaStatus ?? 'sem status') + ' · ' + quantidade)
      aoTerminar()
    }
  }, [agenda, aoTerminar])

  // A sondagem atualiza o andamento sem sobrescrever edições ainda não salvas.
  const [rascunho, setRascunho] = useState<ConfigAgendaRadar | null>(null)
  const [hora, setHora] = useState('')
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const config = rascunho ?? agenda
  if (!agenda || !config) return <p className={falha ? 'erro' : 'nota'}>{falha || 'Carregando agenda…'}</p>
  const { ativo, horarios, fontes, lumi } = config

  function editar(campos: Partial<ConfigAgendaRadar>) {
    setRascunho({ ativo, horarios, fontes, lumi, ...campos })
    setErro('')
    setAviso('')
  }

  function adicionar() {
    const lista = [...horarios, hora]
    const problema = validarHorarios(lista)
    if (problema) return setErro(problema)
    editar({ horarios: lista.sort() })
    setHora('')
  }

  async function executar(agora: boolean) {
    setAviso('')
    setErro('')
    if (!agora) {
      const problema = validarHorarios(horarios)
      if (problema) return setErro(problema)
      if (!fontes.length) return setErro('Selecione pelo menos uma fonte.')
      if (hora) return setErro('Adicione o horário digitado ou limpe o campo antes de salvar.')
    }
    setOcupado(true)
    try {
      const resposta = agora ? await api.rodarRadarAgora() : await api.salvarAgendaRadar({ ativo, horarios, fontes, lumi })
      setAgenda(resposta)
      atualizar(n => n + 1)
      if (!agora) {
        setRascunho(null)
        setAviso('Agenda salva.')
      }
    } catch (e) { setErro((e as Error).message) }
    finally { setOcupado(false) }
  }

  return <section className="cartao agenda-radar" aria-labelledby="titulo-agenda">
    <h2 id="titulo-agenda">Agenda da busca</h2>
    <EstadoAgenda agenda={agenda} />
    {conclusao && <p className="coleta-conclusao" role="status">{conclusao}</p>}
    {falha && <p className="erro" role="alert">{falha}</p>}
    <fieldset disabled={ocupado}>
      <label className="agenda-chave"><input type="checkbox" role="switch" checked={ativo}
        onChange={e => editar({ ativo: e.target.checked })} />Busca automática ligada</label>
      <div className="agenda-campos">
        <div>
          <strong>Horários <small>(Brasília)</small></strong>
          <div className="agenda-linha">
            {horarios.map(h => <button key={h} className="chip ativo" aria-label={'Remover ' + h}
              onClick={() => editar({ horarios: horarios.filter(x => x !== h) })}>{h} ×</button>)}
          </div>
          {horarios.length < 6 && <div className="agenda-linha">
            <input type="time" aria-label="Novo horário" value={hora} onChange={e => setHora(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') adicionar() }} />
            <button className="botao" onClick={adicionar}>Adicionar</button>
          </div>}
          <label><input type="checkbox" checked={lumi} onChange={e => editar({ lumi: e.target.checked })} />
            Classificar com o Lumi (IA local, mais lento)</label>
        </div>
        <div role="group" aria-label="Fontes">
          <strong>Fontes</strong>
          {agenda.fontesDisponiveis.map(f => <label key={f}><input type="checkbox" checked={fontes.includes(f)}
            onChange={e => editar({ fontes: e.target.checked ? [...fontes, f] : fontes.filter(x => x !== f) })} />
            {fontesRadar[f] ?? f}</label>)}
        </div>
      </div>
      {erro && <p className="erro" role="alert">{erro}</p>}
      {aviso && <p role="status">{aviso}</p>}
      {rascunho && <p className="nota">“Rodar agora” usa as configurações salvas.</p>}
      <div className="agenda-linha">
        <button className="botao primario" onClick={() => executar(false)}>Salvar</button>
        <button className="botao" disabled={!!agenda.rodandoDesde || agenda.pedirAgora}
          title={agenda.rodandoDesde ? 'Já existe uma coleta em andamento' : undefined} onClick={() => executar(true)}>Rodar agora</button>
      </div>
    </fieldset>
  </section>
}
