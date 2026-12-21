import { useRef, useState } from 'react'
import { api, type Arquivo } from '../api'
import { useSondagem } from '../rota'
import { rotuloEnvio, ultimosEnvios } from '../tiktok'

export function usePainelTikTok() {
  const [consulta, atualizar] = useState(0)
  const tiktok = useSondagem(api.tiktok, 15000, [consulta])
  const ultimos = ultimosEnvios(tiktok.dados?.envios ?? [])
  const recarregar = () => atualizar(n => n + 1)
  const aviso = tiktok.erro && <p className="erro" role="alert">
    TikTok · {tiktok.erro} <button className="botao pequeno" onClick={recarregar}>Tentar de novo</button>
  </p>
  return { painel: tiktok.dados, ultimos, recarregar, aviso }
}

export function EnvioTikTok({ arquivo, tiktok, pequeno, aoEnviar }: {
  arquivo: Arquivo
  tiktok: ReturnType<typeof usePainelTikTok>
  pequeno?: boolean
  aoEnviar?: (enviando: boolean) => void
}) {
  const { painel, ultimos, recarregar } = tiktok
  const tamanho = pequeno ? ' pequeno' : ''
  const dialogo = useRef<HTMLDialogElement>(null)
  const [enviando, setEnviando] = useState(false)
  const [mensagem, setMensagem] = useState('')
  const [erro, setErro] = useState('')
  const estado = ultimos.get(arquivo.id)?.estado
  const ocupado = enviando || estado === 'ENVIANDO' || estado === 'PROCESSANDO'

  async function enviar() {
    dialogo.current?.close()
    setEnviando(true)
    aoEnviar?.(true)
    setErro('')
    setMensagem('')
    try {
      const resultado = await api.enviarTikTok(arquivo.id)
      setMensagem(resultado.mensagem)
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      setEnviando(false)
      aoEnviar?.(false)
      recarregar()
    }
  }

  return <div className="envio-tiktok">
    {painel?.conectado ? (
      <button className={`botao primario${tamanho}`} disabled={ocupado} onClick={() => dialogo.current?.showModal()}>
        {enviando || estado === 'ENVIANDO' ? 'Enviando…' : estado === 'PROCESSANDO' ? 'Processando…' : 'Enviar para o TikTok'}
      </button>
    ) : painel && <a className={`botao${tamanho}`} href="#/integracoes">Conecte o TikTok</a>}
    {estado && <span className="nota">TikTok · <b>{rotuloEnvio[estado]}</b></span>}
    {mensagem && <span className="nota" role="status">{mensagem}</span>}
    {erro && <span className="erro" role="alert">{erro}</span>}
    {painel?.conectado && <dialog key={painel.conta} ref={dialogo} className="confirmar-tiktok" aria-labelledby={arquivo.id}>
      <div className="modal">
        <h2 id={arquivo.id}>Enviar para o TikTok?</h2>
        <p>O vídeo <b>{arquivo.titulo ?? arquivo.topic}</b> chegará à caixa de entrada da conta <b>{painel.conta}</b> no app do TikTok.</p>
        <p>Abra o app para revisar e publicar o vídeo. <b>Nada é publicado automaticamente.</b></p>
        <div className="acoes">
          <button className="botao" onClick={() => dialogo.current?.close()}>Cancelar</button>
          <button className="botao primario" disabled={ocupado} onClick={enviar}>Confirmar envio</button>
        </div>
      </div>
    </dialog>}
  </div>
}
