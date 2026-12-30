import { useEffect, useState } from 'react'
import { api, type FormatoCapa, type PostagemProjeto } from '../api'
import { prazoCapa } from '../postagem'
import { ProgressoKit, type EstimativaKit } from './ProgressoKit'

export function Capa({ projetoId, dados, formato, progresso }: {
  projetoId: string; dados: PostagemProjeto; formato: FormatoCapa; progresso: EstimativaKit | null
}) {
  if (dados.capaEstado === 'preparando') {
    if (!progresso) return <Preparando formato={formato} />
    if (progresso.decorrido * 1000 >= prazoCapa) return <CapaAtrasada />
    return <span className={`ed-capa ${formato}`}><ProgressoKit progresso={progresso} formato={formato} /></span>
  }
  if (dados.capaEstado !== 'pronta' || !dados.capas?.[formato]) {
    return formato === 'vertical' ? <span className="ed-muted">Aguardando a capa</span> : null
  }
  return <Imagem projetoId={projetoId} formato={formato} />
}

function CapaAtrasada() {
  return <span role="status">A capa não saiu. Tente de novo mais tarde.</span>
}

function Preparando({ formato }: { formato: FormatoCapa }) {
  const [expirou, expirar] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => expirar(true), prazoCapa)
    return () => clearTimeout(timer)
  }, [])
  return expirou ? <CapaAtrasada />
    : <span className={`ed-capa ${formato}`} role="status">Gerando a capa…</span>
}

function Imagem({ projetoId, formato }: { projetoId: string; formato: FormatoCapa }) {
  const [url, definir] = useState('')
  const [erro, falhar] = useState(false)
  const [tentativa, tentar] = useState(0)
  useEffect(() => {
    const controle = new AbortController()
    let objeto: string | undefined
    api.capaPostagem(projetoId, formato, controle.signal).then(blob => {
      if (controle.signal.aborted) return
      objeto = URL.createObjectURL(blob)
      definir(objeto)
    }).catch(() => { if (!controle.signal.aborted) falhar(true) })
    return () => {
      controle.abort()
      if (objeto) URL.revokeObjectURL(objeto)
    }
  }, [projetoId, formato, tentativa])

  if (erro) return <button onClick={() => { definir(''); falhar(false); tentar(n => n + 1) }}>Recarregar capa</button>
  return url ? <img className={`ed-capa ${formato}`} src={url} alt={`Capa ${formato} do vídeo`} onError={() => falhar(true)} />
    : <span className={`ed-capa ${formato}`} role="status">Carregando capa…</span>
}
