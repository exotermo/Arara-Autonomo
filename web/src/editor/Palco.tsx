import { tempo } from '../editor'
import type { ModoVideo, Player } from './usePlayer'

interface Props {
  pl: Player; dur: number; previaUrl: string; montadoUrl: string | null
  modo: ModoVideo; aoMudarModo: (m: ModoVideo) => void
  somExtra: boolean; aoSomExtra: (v: boolean) => void; avisoAudio: string | null
}

/** Prévia real (360p) com os ajustes suportados por cima, controles de reprodução e tela cheia. */
export function Palco({ pl, dur, previaUrl, montadoUrl, modo, aoMudarModo, somExtra, aoSomExtra, avisoAudio }: Props) {
  const { vis } = pl
  const total = modo === 'original' ? dur : pl.duracaoVideo
  return (
    <div className="ed-workspace">
      <div className="ed-stage-head">
        <div className="ed-stage-title">
          <strong>Prévia do vídeo</strong>
          {montadoUrl && (
            <div className="ed-seg" role="tablist" aria-label="Qual vídeo mostrar">
              <button role="tab" aria-selected={modo === 'original'} className={modo === 'original' ? 'ed-on' : ''} onClick={() => aoMudarModo('original')}>Editando</button>
              <button role="tab" aria-selected={modo === 'montado'} className={modo === 'montado' ? 'ed-on' : ''} onClick={() => aoMudarModo('montado')}>Montado</button>
            </div>
          )}
        </div>
        <select aria-label="Proporção do vídeo" defaultValue="vertical" title="O renderizador gera apenas 9:16 por enquanto">
          <option value="vertical">9:16 · Vertical</option>
          <option value="square" disabled>1:1 · Quadrado (em breve)</option>
          <option value="wide" disabled>16:9 · Horizontal (em breve)</option>
        </select>
      </div>
      <div className="ed-stage" ref={pl.palco}>
        <span className="ed-stage-tag">360p · {modo === 'original' ? 'Prévia' : 'Montado'}</span>
        <div className="ed-preview">
          <video ref={pl.ref} key={modo} src={modo === 'montado' && montadoUrl ? montadoUrl : previaUrl} playsInline preload="metadata"
            aria-label="Prévia do vídeo" onClick={pl.alternar}
            style={{ transform: `translate(${vis.tremX * 100}%, ${vis.tremY * 100}%) scale(${vis.zoom})` }} />
          {vis.flash > 0 && <div className="ed-flash" style={{ opacity: vis.flash }} />}
          {vis.textos.map((x, k) => (
            <div key={k} className={`ed-vidtext ed-pos-${x.pos}`} style={{ fontSize: `${Math.max(10, x.tamanho / 4)}px` }}>{x.texto}</div>
          ))}
        </div>
        {modo === 'original' && <span className="ed-stage-note">Prévia aproximada: câmera, texto, cortes, velocidade, música e efeitos. O volume final é equilibrado ao montar.</span>}
      </div>
      {avisoAudio && <p className="ed-aviso" role="alert">{avisoAudio}</p>}
      <div className="ed-transport">
        <button onClick={() => pl.seek(0)} aria-label="Voltar ao início" title="Voltar ao início">⏮</button>
        <button className="ed-play" onClick={pl.alternar} aria-label={pl.tocando ? 'Pausar' : 'Reproduzir'}>{pl.tocando ? 'Ⅱ' : '▶'}</button>
        <button onClick={() => pl.seek(total)} aria-label="Ir ao fim" title="Ir ao fim">⏭</button>
        <span className="ed-time">{tempo(pl.tv)}</span>
        <span className="ed-muted ed-small">/ {tempo(total)}</span>
        <input className="ed-scrub" type="range" min={0} max={total || 1} step={0.1} value={Math.min(pl.tv, total || 1)} onChange={(e) => pl.seek(Number(e.target.value))} aria-label="Posição do vídeo" />
        {modo === 'original' && <button onClick={() => aoSomExtra(!somExtra)} aria-pressed={somExtra} title={somExtra ? 'Desligar música e efeitos na prévia' : 'Ligar música e efeitos na prévia'} aria-label="Música e efeitos na prévia">{somExtra ? '♫' : '♫̸'}</button>}
        <button onClick={pl.telaCheia} aria-label={pl.cheia ? 'Sair da tela cheia' : 'Tela cheia'} title="Tela cheia">⛶</button>
      </div>
    </div>
  )
}
