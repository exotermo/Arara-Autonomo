import { useEffect, useState } from 'react'
import type { FormatoCapa, PostagemProjeto } from '../api'
import { progressoKit, tempoKit } from '../postagem'

export type EstimativaKit = NonNullable<ReturnType<typeof progressoKit>>

export function useProgressoKit({ kitPronto, kitDesde, kitEstimativaS }: PostagemProjeto) {
  const desde = kitPronto ? null : kitDesde
  const [agora, atualizar] = useState(Date.now)
  useEffect(() => {
    if (!desde || !Number.isFinite(Date.parse(desde))) return
    atualizar(Date.now())
    const timer = setInterval(() => atualizar(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [desde])
  return progressoKit(desde, kitEstimativaS, agora)
}

function mensagem(p: EstimativaKit, capa: boolean) {
  const tempo = tempoKit(p.decorrido)
  if (p.atrasado) return `Está demorando mais que o normal… ${tempo}`
  const titulo = capa ? 'Gerando a capa…' : 'Preparando os textos e as capas…'
  return `${titulo} ${tempo} de ~${tempoKit(p.estimativa)}`
}

function Anuncio({ progresso }: { progresso: EstimativaKit }) {
  const [ultimo, anunciar] = useState(progresso)
  useEffect(() => {
    if (progresso.decorrido - ultimo.decorrido >= 10 || progresso.decorrido < ultimo.decorrido) anunciar(progresso)
  }, [progresso, ultimo])
  return <span className="ed-kit-leitor" role="status" aria-atomic="true">{mensagem(ultimo, false)}</span>
}

export function ProgressoKit({ progresso, formato }: { progresso: EstimativaKit; formato?: FormatoCapa }) {
  const { percentual, etapa } = progresso
  return <span className="ed-kit">
    <span aria-live="off">{mensagem(progresso, !!formato)}</span>
    <span className="ed-kit-barra" role="progressbar" aria-valuenow={percentual} aria-valuemin={0} aria-valuemax={100}
      aria-label={formato ? `Progresso estimado da capa ${formato}` : 'Progresso estimado dos textos e das capas'}>
      <span style={{ width: `${percentual}%` }} />
    </span>
    {!formato && <>
      <small>~ Etapa estimada · <span data-ativa={etapa === 'quadros'}>Renderizando os quadros</span>
        {' → '}<span data-ativa={etapa === 'textos'}>escrevendo os textos</span>
        {' → '}<span data-ativa={etapa === 'capa'}>fazendo a capa</span>
      </small>
      <Anuncio progresso={progresso} />
    </>}
  </span>
}
