import { useEffect, useRef, useState } from 'react'
import { api, type DestinoPublicacao } from '../api'
import { avisarAuditoria, confirmarAoVivo, destinosConfiguraveis, nomesDestinos } from '../postagem'

export default function Publicacao() {
  const [redes, definir] = useState<DestinoPublicacao[]>()
  const [erro, falhar] = useState('')
  const [tentativa, tentar] = useState(0)
  useEffect(() => {
    let ativo = true
    api.destinosPublicacao().then(({ items }) => { if (ativo) definir(destinosConfiguraveis(items)) })
      .catch(e => { if (ativo) falhar(e.message) })
    return () => { ativo = false }
  }, [tentativa])

  return <section className="cartao config-publicacao">
    <h2>Destinos de publicação</h2>
    <p className="nota">O ensaio simula a postagem. Ao vivo, cada rede publica depois do seu APROVAR no WhatsApp.</p>
    {erro ? <><p role="alert" className="erro">{erro}</p>
      <button className="botao" onClick={() => { falhar(''); tentar(n => n + 1) }}>Tentar de novo</button></>
      : !redes ? <p role="status">Carregando redes…</p>
      : !redes.length ? <p>Nenhuma rede disponível.</p>
      : redes.map(rede => <Linha key={rede.code} inicial={rede} />)}
  </section>
}

function Linha({ inicial }: { inicial: DestinoPublicacao }) {
  const [rede, definir] = useState(inicial)
  const [pendente, confirmar] = useState<DestinoPublicacao | null>(null)
  const [tentativa, registrar] = useState<DestinoPublicacao | null>(null)
  const [salvando, ocupar] = useState(false)
  const [erro, falhar] = useState('')
  const [salvo, avisar] = useState(false)
  const dialogo = useRef<HTMLDialogElement>(null)
  const nome = nomesDestinos[rede.code] ?? rede.code

  function mudar(campos: Partial<DestinoPublicacao>) {
    const nova = { ...rede, ...campos }
    if (confirmarAoVivo(rede, nova)) {
      confirmar(nova)
      dialogo.current?.showModal()
    } else void salvar(nova)
  }

  async function salvar(nova: DestinoPublicacao) {
    registrar(nova)
    ocupar(true)
    falhar('')
    avisar(false)
    try {
      await api.salvarDestino(nova)
      definir(nova)
      avisar(true)
    } catch (e) { falhar((e as Error).message) }
    finally { ocupar(false) }
  }

  return <div className="config-rede" role="group" aria-label={nome}>
    <label className="config-chave">
      <input type="checkbox" role="switch" checked={rede.enabled} disabled={salvando}
        onChange={e => mudar({ enabled: e.target.checked })} />
      {nome}
    </label>
    <label>Modo
      <select value={rede.mode} disabled={salvando} onChange={e => mudar({ mode: e.target.value as DestinoPublicacao['mode'] })}>
        <option value="DRY_RUN">Ensaio</option>
        <option value="LIVE">Ao vivo</option>
      </select>
    </label>
    <label>Visibilidade
      <select value={rede.visibility} disabled={salvando} onChange={e => mudar({ visibility: e.target.value as DestinoPublicacao['visibility'] })}>
        <option value="PRIVATE">Privada</option>
        <option value="UNLISTED">Não listada</option>
        <option value="PUBLIC">Pública</option>
      </select>
    </label>
    {(avisarAuditoria(rede) || (tentativa && avisarAuditoria(tentativa))) &&
      <p className="nota">Até a auditoria da YouTube API, o YouTube só aceita vídeo privado</p>}
    {erro ? <p role="alert" className="erro">{erro}</p>
      : (salvando || salvo) && <p role="status" className="nota">{salvando ? 'Salvando…' : 'Alteração salva.'}</p>}
    <dialog ref={dialogo} aria-label={`Ao vivo em ${nome}`} onClose={() => confirmar(null)}>
      <div className="modal">
        <h2>Ao vivo em {nome}?</h2>
        <p>Isso posta de verdade depois do seu APROVAR.</p>
        <div className="acoes">
          <button className="botao" onClick={() => dialogo.current?.close()}>Cancelar</button>
          <button className="botao primario" onClick={() => { dialogo.current?.close(); if (pendente) void salvar(pendente) }}>Confirmar</button>
        </div>
      </div>
    </dialog>
  </div>
}
