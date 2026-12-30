import { useEffect, useId, useRef, useState } from 'react'
import { api, type DestinoPostagem } from '../api'

type Acao = 'EVITAR' | 'THUMB' | 'DESCRICAO'

export function AcoesPostagem({ projetoId, destino, atualizar }: {
  projetoId: string; destino: DestinoPostagem; atualizar: () => void
}) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const titulo = useId()
  const [acao, escolher] = useState<Acao | null>(null)
  const [pedido, escrever] = useState('')
  const [ocupado, ocupar] = useState(false)
  const [mensagem, avisar] = useState('')
  const [erro, falhar] = useState('')
  const { codigo, nome, estado, correcaoPendente } = destino
  const aguardando = estado === 'WAITING_APPROVAL'
  const disponivel = !correcaoPendente && (aguardando || estado === 'REJECTED')
  const evitar = acao === 'EVITAR'
  const texto = pedido.trim()
  const valido = evitar ? aguardando : texto.length >= 3 && texto.length <= 600

  useEffect(() => {
    if (!disponivel) escolher(null)
    else if (acao) dialogo.current?.showModal()
  }, [acao, disponivel])

  function abrir(tipo: Acao) {
    escolher(tipo)
    escrever('')
    avisar('')
    falhar('')
  }

  async function enviar() {
    if (!acao || ocupado || !disponivel || !valido) return
    ocupar(true)
    falhar('')
    try {
      const resposta = acao === 'EVITAR'
        ? await api.evitarPostagem(projetoId, codigo)
        : await api.corrigirPostagem(projetoId, codigo, acao, texto)
      dialogo.current?.close()
      avisar(resposta.mensagem)
    } catch (e) {
      falhar((e as Error).message)
    } finally {
      ocupar(false)
      atualizar()
    }
  }

  return <>
    {disponivel && <div className="acoes-postagem">
      {aguardando && <button type="button" className="botao" disabled={ocupado} onClick={() => abrir('EVITAR')}>Evitar</button>}
      <button type="button" className="botao" disabled={ocupado} onClick={() => abrir('THUMB')}>Corrigir thumb</button>
      <button type="button" className="botao" disabled={ocupado} onClick={() => abrir('DESCRICAO')}>Corrigir descrição</button>
      {acao && <dialog ref={dialogo} aria-labelledby={titulo} onClose={e => {
        // A exportação também é um diálogo e deve continuar aberta.
        e.stopPropagation()
        escolher(null)
      }}>
        <form onSubmit={e => { e.preventDefault(); void enviar() }}>
          <h3 id={titulo}>{evitar ? `Evitar postagem em ${nome}?` : `Corrigir ${acao === 'THUMB' ? 'thumb' : 'descrição'} em ${nome}`}</h3>
          {evitar
            ? <p>{aguardando ? 'Isso cancela o pedido apenas nesta rede.' : 'Este pedido já foi recusado.'}</p>
            : <label>O que mudar? (3 a 600 caracteres)
              <textarea required minLength={3} maxLength={600} rows={4} value={pedido}
                disabled={ocupado} onChange={e => escrever(e.target.value)} />
            </label>}
          {erro && <span role="alert" className="erro ed-erro">{erro}</span>}
          <div className="acoes">
            <button type="button" className="botao" onClick={() => dialogo.current?.close()}>Cancelar</button>
            <button type="submit" className="botao primario ed-primary" disabled={ocupado || !valido}>
              {ocupado ? 'Enviando…' : evitar ? 'Confirmar' : 'Pedir correção'}
            </button>
          </div>
        </form>
      </dialog>}
    </div>}
    {mensagem && <p role="status">{mensagem}</p>}
    {erro && (!acao || !disponivel) && <span role="alert" className="erro ed-erro">{erro}</span>}
  </>
}
