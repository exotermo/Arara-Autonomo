import { api, type ResumoProjeto } from '../api'
import { etapas, posicao, progressoGeral, proximaAcao } from '../etapas'
import { Barra, LinhaEtapas, quando } from './Etapas'
import { Icone } from './Icones'

export function Cartao({ p, aoArquivar, arquivado = false }: { p: ResumoProjeto; aoArquivar?: (p: ResumoProjeto) => void; arquivado?: boolean }) {
  const pos = posicao(p)
  const acao = proximaAcao(p)
  return (
    <div className="cartao-envoltorio">
    <a className={`cartao projeto-cartao ${acao && !arquivado ? 'pede-acao' : ''}`} href={`#/projeto/${p.id}`}>
      <Miniatura p={p} />
      <div className="pc-corpo">
        <div className="cartao-topo">
          <span className={`selo ${p.origin === 'CLIENTE' ? 'cliente' : ''}`}>{p.origin === 'CLIENTE' ? 'Cliente' : 'Afiliado'}</span>
          <span className="versao">v{p.version}</span>
          <span className="quando">{quando(p.progressAt ?? p.updatedAt)}</span>
        </div>
        <h3>{p.titulo || p.topic}</h3>
        {p.apelido && <p className="apelido">“{p.apelido}”</p>}
        <LinhaEtapas etapas={etapas(p)} compacta />
        <p className={`situacao ${pos.estado}`}>{pos.detalhe}</p>
        <Barra pct={progressoGeral(p)} animada={pos.estado === 'atual'} />
        {acao && <p className="proxima"><Icone nome="zap" tamanho={14} /> {acao}</p>}
      </div>
    </a>
    {aoArquivar && (
      <button className="arquivar" type="button" title={arquivado ? 'Desarquivar' : 'Arquivar (só esconde da lista)'}
        aria-label={arquivado ? 'Desarquivar projeto' : 'Arquivar projeto'} onClick={() => aoArquivar(p)}>
        <Icone nome="arquivo" tamanho={16} />
      </button>
    )}
    </div>
  )
}

/** Quadro da prévia quando existe (o navegador mostra o primeiro frame com #t); senão, um marcador. */
export function Miniatura({ p }: { p: ResumoProjeto }) {
  if (p.hasPreview && p.packageId) {
    return (
      <div className="miniatura">
        <video src={`${api.previa(p.packageId)}#t=1.5`} preload="metadata" muted playsInline tabIndex={-1} aria-hidden="true" />
        <span className="play"><Icone nome="play" tamanho={16} /></span>
      </div>
    )
  }
  return <div className="miniatura sem"><Icone nome="roteiro" tamanho={22} /></div>
}
