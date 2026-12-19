import { useState } from 'react'
import { api, type FiltrosRadar, type PreferenciasRadar as Preferencias, type RadarNicho } from '../api'
import { alternarLoja, lojasRadar, padraoRadar, validarPreferencias } from '../radar'

const normalizar = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').trim()
const decimal = (n: number | null) => n == null ? '' : String(n).replace('.', ',')
function numero(texto: string) {
  const s = texto.trim()
  if (!s) return null
  return /^\d+(?:[.,]\d{1,2})?$/.test(s) ? Number(s.replace(',', '.')) : NaN
}

function formulario(p: FiltrosRadar) {
  return {
    lojas: p.lojas, nichos: p.nichos, achadosPorDia: p.achadosPorDia,
    precoMin: decimal(p.precoMin), precoMax: decimal(p.precoMax), comissaoMinPct: decimal(p.comissaoMinPct),
  }
}

interface Props {
  salvo: Preferencias
  opcoes: RadarNicho[] | null
  erroNichos: string | null
  aoSalvar: (p: Preferencias) => void
  fechar: () => void
}

export default function PreferenciasRadar({ salvo, opcoes, erroNichos, aoSalvar, fechar }: Props) {
  const [p, definir] = useState(() => formulario(salvo))
  const [busca, buscar] = useState('')
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const termo = normalizar(busca)
  const encontrados = opcoes?.filter(n => normalizar(n.nome).includes(termo))
  const pct = numero(p.comissaoMinPct)

  function editar(campos: Partial<typeof p>) {
    definir({ ...p, ...campos })
    setErro('')
  }

  function restaurar() {
    editar(formulario(padraoRadar(salvo.lojasDisponiveis)))
    buscar('')
  }

  async function salvar() {
    const filtros = { ...p, precoMin: numero(p.precoMin), precoMax: numero(p.precoMax), comissaoMinPct: pct }
    const problema = validarPreferencias(filtros)
    if (problema) return setErro(problema)
    setOcupado(true)
    try { aoSalvar(await api.salvarPreferenciasRadar(filtros)) }
    catch (e) { setErro((e as Error).message) }
    finally { setOcupado(false) }
  }

  return <form className="cartao radar-prefs" onSubmit={e => { e.preventDefault(); salvar() }}>
    <p className="nota">Estas escolhas valem para o painel, a lista RADAR do WhatsApp e os achados do resumo das 20h.</p>
    <fieldset disabled={ocupado}>
      <div className="prefs-coluna">
        <div role="group" aria-label="Lojas">
          <strong>Lojas</strong>
          <div className="chips">
            {salvo.lojasDisponiveis.map(l => {
              const ativa = p.lojas.includes(l)
              return <button type="button" key={l} className={'chip' + (ativa ? ' ativo' : '')} aria-pressed={ativa}
                disabled={ativa && p.lojas.length === 1} onClick={() => editar({ lojas: alternarLoja(p.lojas, l) })}>
                {ativa && <span aria-hidden="true">✓ </span>}{lojasRadar[l]}</button>
            })}
          </div>
          {p.lojas.length === 1 && <p className="nota">Mantenha pelo menos uma loja selecionada.</p>}
        </div>
        <label>Nichos
          <input type="search" value={busca} onChange={e => buscar(e.target.value)} placeholder="Buscar nichos"
            onKeyDown={e => { if (e.key === 'Enter') e.preventDefault() }} />
        </label>
        <div className="prefs-nichos" role="group" aria-label="Seleção de nichos">
          {erroNichos && <p className="erro">Não foi possível atualizar os nichos.</p>}
          {!opcoes && !erroNichos && <p className="nota">Carregando nichos…</p>}
          {encontrados?.length === 0 && <p className="nota">Nenhum nicho encontrado.</p>}
          {encontrados?.map(n => <label key={n.slug}>
            <input type="checkbox" checked={p.nichos.includes(n.slug)} onChange={e => editar({
              nichos: e.target.checked ? [...p.nichos, n.slug] : p.nichos.filter(s => s !== n.slug),
            })} />{n.nome}
          </label>)}
        </div>
        <div className="prefs-acoes">
          <span className="nota" role="status">{p.nichos.length ? 'Selecionados: ' + p.nichos.length : 'Todos os nichos'}</span>
          {!!p.nichos.length && <button type="button" className="chip" onClick={() => editar({ nichos: [] })}>Limpar seleção</button>}
        </div>
      </div>
      <div className="prefs-coluna">
        <div className="prefs-precos">
          <label>Mínimo (R$)<input inputMode="decimal" placeholder="Sem mínimo" value={p.precoMin} onChange={e => editar({ precoMin: e.target.value })} /></label>
          <label>Máximo (R$)<input inputMode="decimal" placeholder="Sem máximo" value={p.precoMax} onChange={e => editar({ precoMax: e.target.value })} /></label>
        </div>
        <label>Comissão mínima (%)
          <input inputMode="decimal" aria-describedby="dica-comissao" placeholder="Sem mínimo" value={p.comissaoMinPct}
            onChange={e => editar({ comissaoMinPct: e.target.value })} />
        </label>
        {pct != null && pct >= 0 && pct <= 100 && <strong className="prefs-exemplo" role="status">
          {decimal(pct)}% = R$ {(50 * pct / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} num produto de R$ 50
        </strong>}
        <p className="nota" id="dica-comissao">Produtos sem comissão conhecida (ex.: Shopee sem a API) não aparecem com este filtro.</p>
        <label>Achados por dia no resumo das 20h
          <input type="range" min={0} max={10} value={p.achadosPorDia} onChange={e => editar({ achadosPorDia: Number(e.target.value) })} />
        </label>
        <output>{p.achadosPorDia === 0 ? '0 · não mandar achados' : p.achadosPorDia === 1 ? '1 achado' : p.achadosPorDia + ' achados'}</output>
      </div>
      {erro && <p role="alert" className="erro">{erro}</p>}
      <div className="prefs-acoes">
        <button className="botao primario">{ocupado ? 'Salvando…' : 'Salvar'}</button>
        <button className="botao" type="button" onClick={restaurar}>Restaurar padrão</button>
        <button className="botao" type="button" onClick={fechar}>Cancelar</button>
      </div>
    </fieldset>
  </form>
}
