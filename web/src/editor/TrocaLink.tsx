import { useState } from 'react'
import { linkValido, trocaConfirmada } from '../postagem'

type Props = {
  original: string | null
  salvando: boolean
  cancelar: () => void
  trocar: (url: string, confirmo: true) => void
}

export function TrocaLink({ original, salvando, cancelar, trocar }: Props) {
  const [url, escrever] = useState('')
  const [confirmo, confirmar] = useState(false)
  const endereco = url.trim()
  const invalido = !!endereco && !linkValido(endereco)

  return <form className="ed-troca" noValidate onSubmit={e => {
    e.preventDefault()
    if (confirmo && trocaConfirmada(endereco, confirmo)) trocar(endereco, confirmo)
  }}>
    <div>Link original<code>{original || 'Sem link original'}</code></div>
    <label>Link novo
      <input type="url" required autoFocus autoComplete="off" spellCheck={false} placeholder="https://"
        value={url} aria-invalid={invalido} aria-describedby={invalido ? 'erro-endereco' : undefined}
        onChange={e => { escrever(e.target.value); confirmar(false) }} />
    </label>
    {invalido && <p id="erro-endereco" className="ed-erro">Informe um endereço HTTPS válido.</p>}
    <p className="ed-aviso">Só use um link de afiliado seu. O Arara não confere a comissão de links colados à mão. O texto das redes será refeito com este link.</p>
    <label className="ed-consentimento">
      <input type="checkbox" required checked={confirmo} onChange={e => confirmar(e.target.checked)} />
      Entendo que o link original será substituído neste vídeo
    </label>
    <div className="ed-acoes-link">
      <button type="submit" className="ed-primary" disabled={!trocaConfirmada(endereco, confirmo) || salvando}>
        {salvando ? 'Trocando…' : 'Trocar o link'}
      </button>
      <button type="button" onClick={cancelar}>Cancelar</button>
    </div>
  </form>
}
