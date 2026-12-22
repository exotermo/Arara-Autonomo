import { useState } from 'react'
import { api, type ConfigIdeiasRadar, type ModeloIdeias } from '../api'
import { configIdeias, limitesIdeias, validarIdeias } from '../radar'
import { useSondagem } from '../rota'

const modelos: Record<ModeloIdeias, string> = {
  haiku: 'Haiku · mais barato',
  sonnet: 'Sonnet · recomendado',
  opus: 'Opus · mais criativo e mais caro',
}
const notaSemana = 'Vale na próxima busca. Produtos que já viraram vídeo ficam como estão.'

export default function IdeiasRadar({ rodada }: { rodada: number }) {
  const [consulta, atualizar] = useState(0)
  const { dados, erro: falha } = useSondagem(api.ideiasRadar, 60000, [rodada, consulta])
  const [rascunho, definir] = useState<ConfigIdeiasRadar | null>(null)
  const [acao, ocupar] = useState<'salvar' | 'refazer' | null>(null)
  const [erro, falhar] = useState('')
  const [aviso, avisar] = useState('')
  const config = rascunho ?? dados

  function editar(campos: Partial<ConfigIdeiasRadar>) {
    if (!config) return
    definir({ ...configIdeias(config), ...campos })
    falhar('')
    avisar('')
  }

  async function executar(tipo: 'salvar' | 'refazer') {
    if (!config || acao) return
    if (tipo === 'refazer' && !confirm(`Apagar as ideias dos últimos 7 dias para refazê-las?\n\n${notaSemana}`)) return
    falhar('')
    avisar('')
    if (tipo === 'salvar') {
      const problema = validarIdeias(config)
      if (problema) return falhar(problema)
    }
    ocupar(tipo)
    try {
      if (tipo === 'salvar') {
        await api.salvarIdeiasRadar(configIdeias(config))
        avisar('Configurações salvas.')
      } else {
        const { apagadas } = await api.refazerIdeiasSemana()
        avisar(apagadas === 1 ? '1 ideia apagada.' : `${apagadas} ideias apagadas.`)
      }
      atualizar(n => n + 1)
    } catch (e) { falhar((e as Error).message) }
    finally { ocupar(null) }
  }

  return <section className="cartao agenda-radar ideias-radar" aria-labelledby="titulo-ideias">
    <h2 id="titulo-ideias">Ideias de vídeo (IA)</h2>
    {falha && <div className="agenda-linha">
      <p className="erro" role="alert">{falha}</p>
      <button className="botao" onClick={() => atualizar(n => n + 1)}>Tentar de novo</button>
    </div>}
    {!dados && !falha && <p role="status">Carregando configurações de ideias…</p>}
    {dados && config && <>
      <p className="nota">{dados.comIdeia === 1 ? '1 produto' : `${dados.comIdeia.toLocaleString('pt-BR')} produtos`} com ideia · {dados.semIdeia.toLocaleString('pt-BR')} esperando</p>
      <form noValidate onSubmit={e => { e.preventDefault(); executar('salvar') }}>
        <fieldset disabled={!!acao}>
          <label className="agenda-chave">
            <input type="checkbox" role="switch" checked={config.ativo} onChange={e => editar({ ativo: e.target.checked })} />
            Gerar ideia de vídeo olhando a foto do produto
          </label>
          <div className="agenda-campos">
            <div>
              <label htmlFor="ideias-quantidade">Produtos por busca</label>
              <input id="ideias-quantidade" type="number" inputMode="numeric" min={1} max={limitesIdeias.produtos}
                required aria-describedby="ideias-custo" value={Number.isNaN(config.maxPorRodada) ? '' : config.maxPorRodada}
                onChange={e => editar({ maxPorRodada: e.target.valueAsNumber })} />
              <small className="nota" id="ideias-custo">Cada produto usa uma chamada do Claude.</small>
            </div>
            <div>
              <label htmlFor="ideias-modelo">Modelo</label>
              <select id="ideias-modelo" value={config.modelo} onChange={e => editar({ modelo: e.target.value as ModeloIdeias })}>
                {dados.modelosDisponiveis.map(m => <option key={m} value={m}>{modelos[m]}</option>)}
              </select>
            </div>
          </div>
          <div className="ideias-campo">
            <label htmlFor="ideias-tom">Tom do vídeo</label>
            <span className="nota" id="contagem-tom">{config.tom.length}/{limitesIdeias.tom}</span>
            <input id="ideias-tom" aria-describedby="contagem-tom" maxLength={limitesIdeias.tom} value={config.tom}
              onChange={e => editar({ tom: e.target.value })} />
          </div>
          <div className="ideias-campo">
            <label htmlFor="ideias-orientacoes">Orientações</label>
            <span className="nota" id="contagem-orientacoes">{config.orientacoes.length}/{limitesIdeias.orientacoes}</span>
            <textarea id="ideias-orientacoes" rows={4} maxLength={limitesIdeias.orientacoes} aria-describedby="contagem-orientacoes"
              placeholder="Evite humor com crianças. Prefira situações de cozinha."
              value={config.orientacoes} onChange={e => editar({ orientacoes: e.target.value })} />
          </div>
          <div className="agenda-linha">
            <button className="botao primario" type="submit">{acao === 'salvar' ? 'Salvando…' : 'Salvar'}</button>
            <button className="botao" type="button" onClick={() => executar('refazer')} aria-describedby="ideias-semana">
              {acao === 'refazer' ? 'Apagando…' : 'Refazer as ideias da última semana'}
            </button>
          </div>
          <p className="nota" id="ideias-semana">{notaSemana}</p>
        </fieldset>
      </form>
      {erro && <p role="alert" className="erro">{erro}</p>}
      {aviso && <p role="status">{aviso}</p>}
    </>}
  </section>
}
