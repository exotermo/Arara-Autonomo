import { useRef, useState } from 'react'
import { api, type Arquivo, type EnvioTikTok, type PainelTikTok } from '../api'
import { rotuloEnvio, ultimosEnvios } from '../tiktok'
import { quando } from '../componentes/Etapas'
import { useSondagem } from '../rota'
import { formatarBytes } from '../uso'

export function BarraCota({ usados, cota }: { usados: number; cota: number | null }) {
  if (!cota) return <p className="nota">{formatarBytes(usados)} guardados (sem cota: conta de serviço).</p>
  const pct = Math.min(100, (usados / cota) * 100)
  const nivel = pct >= 100 ? 'cheia' : pct >= 80 ? 'alerta' : ''
  return (
    <div className={`cota ${nivel}`}>
      <div className="cota-barra" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100} aria-label="Espaço usado"><i style={{ width: `${pct}%` }} /></div>
      <p><b>{formatarBytes(usados)}</b> de {formatarBytes(cota)} ({pct.toFixed(pct < 10 ? 1 : 0)}%)</p>
      {nivel === 'alerta' && <p className="nota">Você usou mais de 80% do espaço. Exclua vídeos que já baixou.</p>}
      {nivel === 'cheia' && <p className="erro">Sem espaço: novos vídeos ficam só na máquina que os renderizou até você liberar espaço aqui. Nada é perdido.</p>}
    </div>
  )
}

export function Arquivos() {
  const [rodada, setRodada] = useState(0)
  const { dados, erro } = useSondagem(api.arquivos, 20000, [rodada])
  const [consulta, atualizar] = useState(0)
  const tiktok = useSondagem(api.tiktok, 15000, [consulta])
  const ultimos = ultimosEnvios(tiktok.dados?.envios ?? [])
  const [alvo, setAlvo] = useState<Arquivo | null>(null)
  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Biblioteca</p>
          <h1>Arquivos</h1>
          <p className="lide">Seus vídeos finais aprovados. Baixe seus vídeos ou envie para a caixa de entrada do TikTok.</p>
        </div>
        {tiktok.dados?.conectado && <a className="botao" href="#/arquivos/tiktok">Meus vídeos no TikTok</a>}
      </header>
      {tiktok.erro && <p className="erro" role="alert">TikTok · {tiktok.erro} <button className="botao pequeno" onClick={() => atualizar(n => n + 1)}>Tentar de novo</button></p>}
      {dados && <div className="bloco"><h2>Armazenamento</h2><BarraCota usados={dados.usadosBytes} cota={dados.cotaBytes} /></div>}
      {erro && <p className="erro" role="alert">{erro}</p>}
      {dados && dados.items.length === 0 && (
        <div className="bloco vazio"><p>Nenhum vídeo guardado ainda.</p><p className="nota">Quando você aprovar o vídeo final de um projeto, ele aparece aqui.</p></div>
      )}
      <ul className="arquivos">
        {(dados?.items ?? []).map((a) => (
          <LinhaArquivo key={a.id} a={a} painel={tiktok.dados} ultimo={ultimos.get(a.id)}
            atualizar={() => atualizar(n => n + 1)} excluir={() => setAlvo(a)} />
        ))}
      </ul>
      {alvo && <ConfirmarExclusao arquivo={alvo} aoFechar={(feito) => { setAlvo(null); if (feito) setRodada((r) => r + 1) }} />}
    </section>
  )
}

function LinhaArquivo({ a, painel, ultimo, atualizar, excluir }: {
  a: Arquivo; painel: PainelTikTok | null; ultimo?: EnvioTikTok; atualizar: () => void; excluir: () => void
}) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const [enviando, setEnviando] = useState(false)
  const [mensagem, setMensagem] = useState('')
  const [erro, setErro] = useState('')
  const estado = ultimo?.estado
  const ocupado = enviando || estado === 'ENVIANDO' || estado === 'PROCESSANDO'

  async function enviar() {
    dialogo.current?.close()
    setEnviando(true)
    setErro('')
    setMensagem('')
    try {
      const resultado = await api.enviarTikTok(a.id)
      setMensagem(resultado.mensagem)
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      setEnviando(false)
      atualizar()
    }
  }

  return (
    <li className="arquivo">
      <span className="arquivo-ico" aria-hidden="true">🎬</span>
      <div className="arquivo-corpo">
        <strong>{a.titulo ?? a.topic}</strong>
        <span className="nota">{formatarBytes(a.bytes)} · {quando(a.criadoEm)} · <a href={`#/projeto/${a.projectId}`}>projeto</a></span>
        {estado && <span className="nota">TikTok · <b>{rotuloEnvio[estado]}</b></span>}
        {mensagem && <span className="nota" role="status">{mensagem}</span>}
        {erro && <span className="erro" role="alert">{erro}</span>}
        {a.emPublicacao && <span className="nota">Em publicação: não dá para excluir agora.</span>}
      </div>
      <div className="arquivo-acoes">
        {painel?.conectado ? (
          <button className="botao primario pequeno" disabled={ocupado} onClick={() => dialogo.current?.showModal()}>
            {enviando || estado === 'ENVIANDO' ? 'Enviando…' : estado === 'PROCESSANDO' ? 'Processando…' : 'Enviar para o TikTok'}
          </button>
        ) : painel && <a className="botao pequeno" href="#/integracoes">Conecte o TikTok</a>}
        <a className="botao pequeno" href={`/api/v1/dashboard/files/${a.id}/download`} download>Baixar</a>
        <button className="botao pequeno" disabled={a.emPublicacao || enviando} onClick={excluir}>Excluir</button>
      </div>
      {painel?.conectado && <dialog key={painel.conta} ref={dialogo} className="confirmar-tiktok" aria-labelledby={a.id}>
        <div className="modal">
          <h2 id={a.id}>Enviar para o TikTok?</h2>
          <p>O vídeo <b>{a.titulo ?? a.topic}</b> chegará à caixa de entrada da conta <b>{painel.conta}</b> no app do TikTok.</p>
          <p>Abra o app para revisar e publicar o vídeo. <b>Nada é publicado automaticamente.</b></p>
          <div className="acoes">
            <button className="botao" onClick={() => dialogo.current?.close()}>Cancelar</button>
            <button className="botao primario" disabled={ocupado} onClick={enviar}>Confirmar envio</button>
          </div>
        </div>
      </dialog>}
    </li>
  )
}

function ConfirmarExclusao({ arquivo, aoFechar }: { arquivo: Arquivo; aoFechar: (feito: boolean) => void }) {
  const [texto, setTexto] = useState('')
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const excluir = async () => {
    setOcupado(true); setErro(null)
    try { await api.excluirArquivo(arquivo.id); aoFechar(true) } catch (e) { setErro((e as Error).message) } finally { setOcupado(false) }
  }
  return (
    <div className="modal-fundo" role="dialog" aria-modal="true" aria-labelledby="t-excluir">
      <div className="modal">
        <h2 id="t-excluir">Excluir este vídeo?</h2>
        <p><b>{arquivo.titulo ?? arquivo.topic}</b> ({formatarBytes(arquivo.bytes)}) será apagado do armazenamento. <b>Isso não pode ser desfeito.</b></p>
        <label>Digite <b>EXCLUIR</b> para confirmar<input autoFocus value={texto} onChange={(e) => setTexto(e.target.value)} autoComplete="off" /></label>
        {erro && <p className="erro" role="alert">{erro}</p>}
        <div className="acoes">
          <button className="botao" onClick={() => aoFechar(false)}>Cancelar</button>
          <button className="botao perigo" disabled={texto.trim().toUpperCase() !== 'EXCLUIR' || ocupado} onClick={excluir}>Excluir de vez</button>
        </div>
      </div>
    </div>
  )
}
