import { useState } from 'react'
import { api } from '../api'
import { emProducao, nomeCamada, rotuloVisual, type Ator, type VisualAtor } from '../elenco'

function ErroVisual({ texto }: { texto: string }) {
  const [expandido, expandir] = useState(false)
  return <div className="erro">
    <p role="alert">{!expandido && texto.length > 300 ? texto.slice(0, 300) + '…' : texto}</p>
    {texto.length > 300 && <button className="botao" aria-expanded={expandido} onClick={() => expandir(!expandido)}>
      {expandido ? 'Ver menos' : 'Ver mais'}
    </button>}
  </div>
}

function Previa({ ator, visual }: { ator: Ator; visual: VisualAtor }) {
  const { arquivos, versao } = visual
  const url = (nome: string) => api.arquivoVisual(ator.id, nome, versao)
  const camadas = arquivos.filter(nome => nomeCamada(nome))
  return <>
    {arquivos.includes('previa.mp4') &&
      <video aria-label={'Prévia de ' + ator.nome} src={url('previa.mp4')} controls loop muted playsInline preload="metadata" />}
    {arquivos.includes('contato.png') &&
      <img src={url('contato.png')} alt={`Quatro quadros de ${ator.nome} com paralaxe, piscar e fala`} />}
    {camadas.length > 0 && <details>
      <summary>Ver camadas</summary>
      <div className="el-camadas">
        {camadas.map(nome => <figure key={nome}>
          <img loading="lazy" src={url(nome)} alt="" />
          <figcaption>{nomeCamada(nome)}</figcaption>
        </figure>)}
      </div>
    </details>}
  </>
}

export function Visual({ ator, visual, recarregar }: { ator: Ator; visual: VisualAtor; recarregar: () => void }) {
  const [ajustando, ajustar] = useState(false)
  const [nota, escrever] = useState('')
  const [acao, ocupar] = useState<'aprovar' | 'refazer'>()
  const [erro, falhar] = useState('')
  const [mensagem, avisar] = useState('')
  const { estado } = visual

  async function enviar(pedido: 'aprovar' | 'refazer') {
    if (acao) return
    ocupar(pedido)
    falhar('')
    avisar('')
    try {
      const resposta = pedido === 'aprovar'
        ? await api.aprovarVisual(ator.id)
        : await api.refazerVisual(ator.id, estado === 'REVISAO' ? nota.trim() || undefined : undefined)
      avisar(resposta?.message || (pedido === 'aprovar' ? 'Visual aprovado.' : 'Pedido enviado.'))
      ajustar(false)
      escrever('')
    } catch (e) { falhar((e as Error).message) }
    finally {
      ocupar(undefined)
      recarregar()
    }
  }

  return <section className="el-visual" aria-label={'Visual de ' + ator.nome}>
    <p className="el-estado" data-estado={estado} role="status">{rotuloVisual(visual)}</p>
    {emProducao(estado) && visual.nota && <p><strong>Pedido:</strong> {visual.nota}</p>}
    {estado === 'FALHOU' && <>
      {visual.erro && <ErroVisual key={visual.erro} texto={visual.erro} />}
      {!ator.sistema && <button className="botao" disabled={!!acao} onClick={() => enviar('refazer')}>
        {acao ? 'Enviando…' : 'Pedir de novo'}
      </button>}
    </>}
    {(estado === 'REVISAO' || estado === 'APROVADO') && <Previa ator={ator} visual={visual} />}
    {estado === 'REVISAO' && !ator.sistema && (ajustando
      ? <form onSubmit={e => { e.preventDefault(); enviar('refazer') }}>
          <label>O que mudar?
            <textarea autoFocus rows={3} maxLength={600} value={nota} disabled={!!acao}
              onChange={e => escrever(e.target.value)} />
          </label>
          <small>Opcional · {nota.length} / 600 caracteres</small>
          <div className="el-linha">
            <button type="button" className="botao" disabled={!!acao} onClick={() => { ajustar(false); falhar('') }}>Cancelar</button>
            <button className="botao primario" disabled={!!acao}>{acao ? 'Enviando…' : 'Enviar ajuste'}</button>
          </div>
        </form>
      : <div className="el-linha">
          <button className="botao primario" disabled={!!acao} onClick={() => enviar('aprovar')}>
            {acao === 'aprovar' ? 'Aprovando…' : 'Aprovar visual'}
          </button>
          <button className="botao" disabled={!!acao} onClick={() => { ajustar(true); falhar('') }}>Pedir ajuste</button>
        </div>)}
    {erro && <ErroVisual key={erro} texto={erro} />}
    {mensagem && <p role="status">{mensagem}</p>}
  </section>
}
