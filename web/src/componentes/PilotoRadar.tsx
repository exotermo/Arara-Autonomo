import { useEffect, useState } from 'react'
import { api, ErroApi, type ConfigPiloto, type Frente, type Piloto } from '../api'
import { alterarPiloto, dataPreparo, podeUsarPiloto } from '../piloto'
import { Esqueleto } from './Basicos'

export function PilotoRadar({ frentes }: { frentes: Frente[] }) {
  return <section className="bloco piloto" aria-labelledby="titulo-piloto">
    <div className="piloto-texto">
      <h2 id="titulo-piloto">Piloto do Radar</h2>
      <p>Todo dia eu preparo o vídeo dos melhores achados do Radar. Você aprova o tema e publica. Nada sai sem você.</p>
    </div>
    {podeUsarPiloto(frentes) ? <Controles /> : <Bloqueado />}
  </section>
}

function Bloqueado() {
  return <div className="piloto-opcoes">
    <p>Para ativar o piloto, você precisa de Radar e vídeo 3D.</p>
    <a className="botao" href="#/comprar">Ver plano Criador</a>
  </div>
}

function Controles() {
  const [piloto, definir] = useState<Piloto | null>()
  const [tentativa, tentar] = useState(0)
  const [erro, falhar] = useState<Error | null>(null)
  const [gravacao, informar] = useState<'salvando' | 'salvo' | null>(null)

  useEffect(() => {
    let ativo = true
    api.piloto().then(p => { if (ativo) definir(p) })
      .catch(e => { if (ativo) falhar(e) })
    return () => { ativo = false }
  }, [tentativa])

  if (erro instanceof ErroApi && erro.status === 403) return <Bloqueado />
  if (!piloto) {
    if (!erro && piloto === undefined) return <Esqueleto n={1} />
    return <div className="piloto-opcoes">
      {erro ? <p className="erro" role="alert">{erro.message}</p> : <p>Sem configuração do piloto no momento.</p>}
      <button className="botao" onClick={() => { falhar(null); definir(undefined); tentar(n => n + 1) }}>Tentar de novo</button>
    </div>
  }

  const salvando = gravacao === 'salvando'
  const dia = dataPreparo(piloto.ultimoDia)
  async function salvar(mudanca: Partial<ConfigPiloto>) {
    if (!piloto || salvando) return
    const config = alterarPiloto(piloto, mudanca)
    if (config.ativo === piloto.ativo && config.videosPorDia === piloto.videosPorDia) return
    falhar(null)
    informar('salvando')
    definir({ ...piloto, ...config })
    try {
      await api.salvarPiloto(config)
      informar('salvo')
    } catch (e) {
      definir(piloto)
      informar(null)
      falhar(e as Error)
    }
  }

  return <>
    <div className="piloto-opcoes">
      <label className="agenda-chave">
        <input type="checkbox" role="switch" aria-label="Piloto do Radar" checked={piloto.ativo}
          disabled={salvando} onChange={e => salvar({ ativo: e.target.checked })} />
        {piloto.ativo ? 'Ligado' : 'Desligado'}
      </label>
      <div className="piloto-limite" role="group" aria-label="Vídeos por dia">
        <span>Vídeos por dia</span>
        <div>
          {([1, 2, 3] as const).map(n => <button key={n} disabled={salvando}
            aria-pressed={piloto.videosPorDia === n} onClick={() => salvar({ videosPorDia: n })}>{n}</button>)}
        </div>
      </div>
    </div>
    <div className="piloto-estado">
      <span>{dia ? `Último preparo: ${dia}` : 'Nenhum preparo ainda.'}</span>
      <span role="status">{salvando ? 'Salvando…' : gravacao === 'salvo' ? 'Configuração salva.' : ''}</span>
      {erro && <span className="erro" role="alert">Não foi possível salvar. {erro.message}</span>}
      {!piloto.disponivel && <p>O preparo automático ainda não está liberado; você será avisado.</p>}
    </div>
  </>
}
