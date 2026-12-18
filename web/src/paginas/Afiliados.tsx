import { useState } from 'react'
import type { ResultadoAfiliado, ResumoProjeto, Uso } from '../api'
import { Icone } from '../componentes/Icones'
import { BRL, centavos, resultado } from '../uso'

function ler(chave: string): ResultadoAfiliado[] {
  try {
    const itens = JSON.parse(localStorage.getItem(chave) ?? '[]')
    if (Array.isArray(itens) && itens.every(i => typeof i.projectId === 'string'
      && Number.isSafeInteger(i.comissaoConfirmadaCentavos) && Number.isSafeInteger(i.custoProducaoCentavos))) return itens
  } catch { /* Armazenamento local indisponível. */ }
  return []
}

export function Afiliados({ usuario, uso, projetos }: { usuario: string; uso: Uso; projetos: ResumoProjeto[] }) {
  const chave = `arara.comissoes.${usuario}.${uso.mes}`
  const [manuais, definir] = useState(() => ler(chave))
  const [erro, falhar] = useState('')
  const [id, selecionar] = useState('')
  const [comissao, informar] = useState('')
  const [custo, ajustar] = useState('')
  const [aberto, abrir] = useState(false)
  const automatico = uso.afiliados != null
  const linhas = uso.afiliados ?? manuais
  const total = resultado(linhas)
  const opcoes = new Map(projetos.filter(p => p.origin === 'AFILIADO').map(p => [p.id, p.titulo || p.topic]))
  const nome = (ref: string) => opcoes.get(ref) || uso.porVideo.find(v => v.projectId === ref)?.topic || `Projeto ${ref.slice(0, 8)}`
  for (const l of linhas) if (!opcoes.has(l.projectId)) opcoes.set(l.projectId, nome(l.projectId))

  function escolher(ref: string) {
    selecionar(ref)
    falhar('')
    const salvo = manuais.find(l => l.projectId === ref)
    const video = uso.porVideo.find(v => v.projectId === ref)
    informar(salvo ? (salvo.comissaoConfirmadaCentavos / 100).toFixed(2).replace('.', ',') : '')
    const valor = salvo ? salvo.custoProducaoCentavos / 100 : video && video.custoUsd * uso.usdBrl
    ajustar(valor == null ? '' : valor.toFixed(2).replace('.', ','))
  }

  function salvar(novos: ResultadoAfiliado[]) {
    try {
      localStorage.setItem(chave, JSON.stringify(novos))
      definir(novos)
      escolher('')
    } catch {
      falhar('Não foi possível salvar neste navegador.')
    }
  }

  function registrar(e: React.FormEvent) {
    e.preventDefault()
    const receita = centavos(comissao), despesa = centavos(custo)
    if (!id || receita == null || despesa == null) return falhar('Escolha o projeto e informe os dois valores em reais, como 12,50.')
    salvar([...manuais.filter(l => l.projectId !== id), {
      projectId: id, comissaoConfirmadaCentavos: receita, custoProducaoCentavos: despesa,
    }])
  }

  return <>
    <article className="indicador ganhos">
      <h3><Icone nome="link" /> Lucro de afiliados</h3>
      <strong className="valor" data-negativo={total && total.lucro < 0}>{total ? BRL(total.lucro / 100) : '—'}</strong>
      {total ? <>
        <span>Estimativa de {linhas.length} {linhas.length === 1 ? 'projeto' : 'projetos'} · {automatico ? 'API' : 'manual'}</span>
        <div className="linha-valor">Comissões <b>{BRL(total.comissao / 100)}</b></div>
        <div className="linha-valor">Produção <b>{BRL(total.custo / 100)}</b></div>
      </> : <span>{automatico ? 'Sem registros no mês.' : 'Informe as comissões confirmadas para descontar os custos de produção.'}</span>}
      <button className="atalho" aria-expanded={aberto} aria-controls="registros-links" onClick={() => abrir(!aberto)}>
        {aberto ? 'Fechar detalhes' : automatico ? 'Ver por projeto' : total ? 'Gerenciar comissões' : 'Registrar comissão'} <Icone nome="seta" tamanho={16} />
      </button>
    </article>
    {aberto && <section className="indicador registros" id="registros-links">
      <h3>Resultado dos links de afiliado · {uso.mes}</h3>
      <p>O lucro estimado soma as comissões confirmadas e desconta a produção dos projetos listados. Não inclui mensalidade, impostos ou outros gastos.</p>
      {!automatico && <>
        <p>Sem sincronização com a loja. Os valores ficam neste navegador, separados por conta e mês. Cada projeto tem um total mensal. Salvar de novo substitui o valor anterior.</p>
        {opcoes.size ? <form onSubmit={registrar}>
          <label>Projeto de afiliado<select required value={id} onChange={e => escolher(e.target.value)}>
            <option value="">Escolha um projeto</option>
            {Array.from(opcoes, ([ref, titulo]) => <option key={ref} value={ref}>{titulo}</option>)}
          </select></label>
          <label>Comissão (R$)<input required inputMode="decimal" placeholder="0,00" value={comissao} onChange={e => informar(e.target.value)} /></label>
          <label>Produção (R$)<input required inputMode="decimal" placeholder="0,00" value={custo} onChange={e => ajustar(e.target.value)} /></label>
          <button className="botao primario">Salvar</button>
        </form> : <p>Nenhum projeto de afiliado disponível. <a href="#/link">Ver links e postagens</a></p>}
        {!!opcoes.size && <small>O custo de produção vem do consumo do mês quando disponível. Confira o valor antes de salvar.</small>}
        {erro && <p role="alert" className="erro">{erro}</p>}
      </>}
      {linhas.map(l => <div className="linha-registro" key={l.projectId}>
        <a href={`#/projeto/${l.projectId}`}>{nome(l.projectId)}</a>
        <span>{BRL(l.comissaoConfirmadaCentavos / 100)} − {BRL(l.custoProducaoCentavos / 100)} = <b>{BRL((l.comissaoConfirmadaCentavos - l.custoProducaoCentavos) / 100)}</b></span>
        {!automatico && <>
          <button className="botao pequeno" onClick={() => escolher(l.projectId)}>Editar</button>
          <button className="botao pequeno" onClick={() => {
            if (confirm('Excluir este registro mensal do navegador?')) salvar(manuais.filter(m => m.projectId !== l.projectId))
          }}>Excluir</button>
        </>}
      </div>)}
    </section>}
  </>
}
