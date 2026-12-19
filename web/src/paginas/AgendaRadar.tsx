import { useEffect, useState } from 'react'
import { api, type ConfigAgendaRadar, type RadarAgenda } from '../api'
import { fontesRadar, intervaloAgenda, statusAgenda, validarHorarios } from '../radar'
import { useSondagem } from '../rota'

function EstadoAgenda({ agenda }: { agenda: RadarAgenda }) {
  const resumo = Object.entries(agenda.ultimaResumo ?? {})
  return <>
    <div className="agenda-estado" role="status" data-rodando={!!agenda.rodandoDesde}>
      {statusAgenda(agenda).map(texto => <span key={texto}>{texto}</span>)}
    </div>
    {resumo.length > 0 && <details>
      <summary>Última busca por fonte</summary>
      {resumo.map(([fonte, r]) => <p className="nota" key={fonte}>
        <strong>{fontesRadar[fonte] ?? fonte}</strong> · {r.status === 'PULADA' ? 'sem credencial no .env' : r.status}
        {r.s != null && <> · {(r.s / 60).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} min</>}
        {r.motivo && r.status !== 'PULADA' && <> · {r.motivo}</>}
      </p>)}
    </details>}
  </>
}

export default function AgendaRadar() {
  const [agenda, setAgenda] = useState<RadarAgenda | null>(null)
  const [rodada, atualizar] = useState(0)
  const { dados, erro: falha } = useSondagem(api.agendaRadar, intervaloAgenda, [rodada])
  useEffect(() => { if (dados) setAgenda(dados) }, [dados])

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
        <button className="botao" disabled={!!agenda.rodandoDesde || agenda.pedirAgora} onClick={() => executar(true)}>Rodar agora</button>
      </div>
    </fieldset>
  </section>
}
