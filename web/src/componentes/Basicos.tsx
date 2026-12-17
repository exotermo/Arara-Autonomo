import type { ReactElement, ReactNode } from 'react'
import { Icone, type NomeIcone } from './Icones'

export type StatusFrente = 'disponivel' | 'construcao' | 'breve'
const ROTULO: Record<StatusFrente, string> = { disponivel: 'Disponível', construcao: 'Em construção', breve: 'Em breve' }

/** Selo de status: a mesma regra da landing (nada aparece como pronto se não está). */
export function SeloStatus({ status }: { status: StatusFrente }) {
  return <span className={`selo-status ${status}`}>{ROTULO[status]}</span>
}

export function CartaoFrente(props: {
  href: string; frente: 'roteiro' | 'link' | 'radar'; numero: number; titulo: string; texto: string
  icone: NomeIcone; status: StatusFrente; rodape?: ReactNode
}) {
  return (
    <a className="cartao-frente" data-frente={props.frente} href={props.href}>
      <div className="cf-topo">
        <span className="cf-icone"><Icone nome={props.icone} tamanho={22} /></span>
        <span className="cf-numero">Frente {props.numero}</span>
        <SeloStatus status={props.status} />
      </div>
      <h3>{props.titulo}</h3>
      <p>{props.texto}</p>
      {props.rodape && <div className="cf-rodape">{props.rodape}</div>}
    </a>
  )
}

export function Metrica({ valor, rotulo, tom }: { valor: number | string; rotulo: string; tom?: 'alerta' | 'ok' }) {
  return (
    <div className={`metrica ${tom ?? ''}`}>
      <strong>{valor}</strong>
      <span>{rotulo}</span>
    </div>
  )
}

export function Vazio({ icone, titulo, texto, acao }: { icone: NomeIcone | ReactElement; titulo: string; texto?: string; acao?: ReactNode }) {
  return (
    <div className="vazio-card">
      <span className="vazio-ico">{typeof icone === 'string' ? <Icone nome={icone} tamanho={26} /> : icone}</span>
      <h3>{titulo}</h3>
      {texto && <p>{texto}</p>}
      {acao}
    </div>
  )
}

export function Esqueleto({ n = 6 }: { n?: number }) {
  return (
    <div className="grade" aria-busy="true" aria-label="Carregando">
      {Array.from({ length: n }, (_, i) => <div key={i} className="cartao esqueleto" />)}
    </div>
  )
}
