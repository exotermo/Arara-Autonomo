import type { CatalogoEditor } from '../api'
import { EFEITOS, TEM_INTERVALO, type Item, type TipoItem } from '../editor'

const ROTULO_EFEITO: Record<string, string> = { impacto: 'Impacto (som)', ploc: 'Ploc (som)', bonk: 'Bonk (som)', boing: 'Boing (som)', whoosh: 'Whoosh (som)' }

function Num({ rotulo, valor, passo = 0.1, min, max, aoMudar }: { rotulo: string; valor: number | null | undefined; passo?: number; min: number; max: number; aoMudar: (v: number) => void }) {
  return (
    <label>{rotulo}
      <input type="number" step={passo} min={min} max={max} value={valor ?? ''}
        onChange={(e) => { const v = parseFloat(e.target.value); if (!Number.isNaN(v)) aoMudar(Math.min(max, Math.max(min, v))) }} />
    </label>
  )
}

function Faixa({ rotulo, valor, min, max, passo, formato, aoMudar }: { rotulo: string; valor: number; min: number; max: number; passo: number; formato: (v: number) => string; aoMudar: (v: number) => void }) {
  return (
    <>
      <label>{rotulo}</label>
      <div className="ed-sliderrow"><input type="range" min={min} max={max} step={passo} value={valor} aria-label={rotulo} onChange={(e) => aoMudar(Number(e.target.value))} /><b>{formato(valor)}</b></div>
    </>
  )
}

/** Campos de um item (novo ou já na timeline). `semTempo`: esconde início/fim (o item novo nasce no ponto atual). */
export function Campos({ item, tipo, dur, catalogo, semTempo, aoMudar }: {
  item: Partial<Item>; tipo: TipoItem; dur: number; catalogo: CatalogoEditor | null; semTempo?: boolean; aoMudar: (m: Partial<Item>) => void
}) {
  return (
    <>
      {!semTempo && TEM_INTERVALO(tipo) && (
        <div className="ed-fields">
          <Num rotulo="Início (s)" valor={item.de} min={0} max={dur} aoMudar={(v) => aoMudar({ de: Math.min(v, (item.ate ?? dur) - 0.3) })} />
          <Num rotulo="Fim (s)" valor={item.ate} min={0} max={dur} aoMudar={(v) => aoMudar({ ate: Math.max(v, (item.de ?? 0) + 0.3) })} />
        </div>
      )}
      {!semTempo && (tipo === 'flash' || tipo === 'sfx') && <Num rotulo="Momento (s)" valor={item.em} min={0} max={dur} aoMudar={(v) => aoMudar({ em: v })} />}
      {tipo === 'velocidade' && <Faixa rotulo="Velocidade" valor={item.fator ?? 1.5} min={0.5} max={2} passo={0.1} formato={(v) => `${v.toFixed(1).replace('.', ',')}×`} aoMudar={(v) => aoMudar({ fator: v })} />}
      {tipo === 'zoom' && <Faixa rotulo="Intensidade" valor={item.intensidade ?? 1.25} min={1.05} max={1.8} passo={0.01} formato={(v) => `${v.toFixed(2).replace('.', ',')}×`} aoMudar={(v) => aoMudar({ intensidade: v })} />}
      {tipo === 'tremida' && <Faixa rotulo="Força" valor={item.forca ?? 5} min={1} max={10} passo={1} formato={(v) => String(v)} aoMudar={(v) => aoMudar({ forca: v })} />}
      {tipo === 'sfx' && (
        <>
          <label>Som<select value={item.efeito ?? 'impacto'} onChange={(e) => aoMudar({ efeito: e.target.value })}>{EFEITOS.map((x) => <option key={x} value={x}>{ROTULO_EFEITO[x]}</option>)}</select></label>
          <Faixa rotulo="Volume" valor={item.ganho_db ?? -6} min={-30} max={6} passo={1} formato={(v) => `${v} dB`} aoMudar={(v) => aoMudar({ ganho_db: v })} />
        </>
      )}
      {tipo === 'texto' && (
        <>
          <label>Texto na tela<textarea maxLength={60} rows={2} value={item.texto ?? ''} onChange={(e) => aoMudar({ texto: e.target.value.replace(/[\r\n]/g, ' ') })} /></label>
          <label>Posição<select value={item.pos ?? 'topo'} onChange={(e) => aoMudar({ pos: e.target.value as Item['pos'] })}><option value="topo">Topo</option><option value="centro">Centro</option><option value="base">Base</option></select></label>
          <Faixa rotulo="Tamanho" valor={item.tamanho ?? 80} min={30} max={140} passo={5} formato={(v) => String(v)} aoMudar={(v) => aoMudar({ tamanho: v })} />
        </>
      )}
      {tipo === 'musica' && (
        <>
          <label>Música<select value={item.faixa ?? ''} onChange={(e) => aoMudar({ faixa: e.target.value })}>
            {(catalogo?.musicas ?? []).map((m) => <option key={m.id} value={m.id}>{m.nome}{m.bpm ? ` · ${m.bpm} bpm` : ''}</option>)}</select></label>
          <Faixa rotulo="Volume da música" valor={item.ganho_db ?? -18} min={-40} max={0} passo={1} formato={(v) => `${v} dB`} aoMudar={(v) => aoMudar({ ganho_db: v })} />
          <label className="ed-checkrow"><input type="checkbox" checked={item.ducking !== false} onChange={(e) => aoMudar({ ducking: e.target.checked })} /> Abaixar a música quando houver fala</label>
        </>
      )}
    </>
  )
}
