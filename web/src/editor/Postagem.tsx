import { AcoesPostagem } from '../componentes/AcoesPostagem'
import { useEffect, useState, type ReactNode } from 'react'
import { api, ErroApi, type DestinoPostagem, type JobEdicao, type PostagemProjeto } from '../api'
import { intervaloPostagem, atalhoDestino, destinosMarcados, podeMarcar, podePedirPostagem, permiteTrocarLink, rotuloPostagem } from '../postagem'
import { TrocaLink } from './TrocaLink'
import { Capa } from './Capa'
import { ProgressoKit, useProgressoKit } from './ProgressoKit'
import { useSondagem } from '../rota'

type Props = { projetoId: string; admin: boolean; job: JobEdicao; duracao: number | null }

export default function Postagem({ projetoId, admin, job, duracao }: Props) {
  const [segundos, definirDuracao] = useState(duracao)
  const [rodada, atualizar] = useState(0)
  const { dados, erro } = useSondagem(() => api.postagem(projetoId), intervaloPostagem, [projetoId, rodada])
  const arquivo = dados?.videoExportadoId
  const diferente = job.arquivoId && arquivo && arquivo !== job.arquivoId
  return <div className="ed-postagem">
    <div className="ed-info-postagem">
      {erro && <div className="ed-erro" role="alert">{erro} <button onClick={() => atualizar(n => n + 1)}>Tentar de novo</button></div>}
      {!dados && !erro && <p role="status">Conferindo a postagem…</p>}
      {dados && <>
        {arquivo && !diferente
          ? <p className="ed-arquivo">Vídeo exportado
            {segundos != null && <> · {segundos.toFixed(1).replace('.', ',')} s</>}
            {duracao == null && <video hidden preload="metadata" src={api.videoEditado(projetoId, job.id)}
              onLoadedMetadata={e => definirDuracao(e.currentTarget.duration)} />}
            <code>{arquivo}</code>
          </p>
          : <p className="ed-aviso" role="status">{diferente ? 'A exportação disponível mudou. Confira o arquivo antes de postar.' : 'Aguardando o arquivo exportado…'}</p>}
        {!dados.videoAprovado && <p className="ed-aviso" role="status">O vídeo ainda precisa da sua aprovação no WhatsApp</p>}
      </>}
    </div>
    {dados && <Opcoes key={arquivo} dados={dados} projetoId={projetoId} admin={admin}
      bloqueado={!!erro || !!diferente || !arquivo || !dados.videoAprovado} atualizar={() => atualizar(n => n + 1)} />}
  </div>
}

type Acao = 'link' | 'pedido' | 'restaurar' | 'trocar'

function Opcoes({ dados: recebidos, projetoId, admin, bloqueado, atualizar }: {
  dados: PostagemProjeto; projetoId: string; admin: boolean; bloqueado: boolean; atualizar: () => void
}) {
  const [marcadas, marcar] = useState<string[]>([])
  // O bloqueio local só cobre o intervalo entre o POST e a próxima leitura do servidor.
  const [enviadas, registrar] = useState<string[]>([])
  const [acao, ocupar] = useState<Acao | null>(null)
  const [editando, editar] = useState(false)
  const [alteracao, alterar] = useState<PostagemProjeto['link'] | null>()
  // O kit da resposta anterior não pode ser usado depois de trocar ou restaurar o link.
  useEffect(() => { alterar(undefined); registrar([]) }, [recebidos])
  const atualizando = alteracao !== undefined
  const dados: PostagemProjeto = atualizando ? {
    ...recebidos, link: alteracao ?? recebidos.link, kitPronto: false, kitDesde: null, capas: null, capaEstado: 'preparando',
    destinos: recebidos.destinos.map(d => ({ ...d, titulo: null, texto: null })),
  } : recebidos
  const permiteTroca = !enviadas.length && permiteTrocarLink(dados.destinos)
  useEffect(() => { if (!permiteTroca) editar(false) }, [permiteTroca])
  const [falha, falhar] = useState<{ texto: string; link: boolean; integrar: boolean } | null>(null)
  const [aviso, avisar] = useState('')
  const [copia, informarCopia] = useState('')
  const { link, kitPronto } = dados
  const progresso = useProgressoKit(dados)
  const destinos = destinosMarcados(dados, marcadas)
  const desativado = bloqueado || !!acao || atualizando
  const habilitado = podePedirPostagem(dados, marcadas, desativado || editando)

  async function copiar() {
    if (!link.url) return
    try {
      await navigator.clipboard.writeText(link.url)
      informarCopia('Link copiado.')
    } catch { informarCopia('Selecione o endereço e copie o link.') }
  }

  async function executar(pedido: Exclude<Acao, 'trocar'> | { url: string; confirmo: true }) {
    const tipo = typeof pedido === 'string' ? pedido : 'trocar'
    if ((tipo === 'trocar' || tipo === 'restaurar') && !permiteTroca) return
    if (desativado || (tipo === 'pedido' && !habilitado)) return
    ocupar(tipo)
    falhar(null)
    avisar('')
    informarCopia('')
    try {
      if (typeof pedido !== 'string') {
        alterar(await api.trocarLinkPostagem(projetoId, pedido.url, pedido.confirmo))
        editar(false)
      } else if (tipo === 'restaurar') {
        await api.restaurarLinkPostagem(projetoId)
        alterar(null)
      } else if (tipo === 'link') {
        await api.gerarLinkPostagem(projetoId)
        informarCopia('Link gerado.')
      } else {
        await api.pedirPostagem(projetoId, destinos)
        registrar(destinos)
        marcar([])
        avisar('Pedido enviado. Você vai receber uma mensagem no WhatsApp para cada rede; só sobe depois do seu APROVAR.')
      }
      atualizar()
    } catch (e) {
      if (e instanceof ErroApi && e.status === 409) atualizar()
      falhar({ texto: (e as Error).message, link: tipo !== 'pedido', integrar: tipo === 'link' && e instanceof ErroApi && e.status === 409 })
    } finally { ocupar(null) }
  }

  const desabilitar = { disabled: desativado, inert: !dados.videoAprovado }
  return <>
    <fieldset {...desabilitar} className="ed-link-capa" aria-label="Capa e link de afiliado">
      <Capa progresso={progresso} projetoId={projetoId} dados={dados} formato="vertical" />
      <div className="ed-afiliado">
        <h3>Link de afiliado</h3>
        {editando && permiteTroca ? (
          <TrocaLink key={link.linkOriginal} original={link.linkOriginal} salvando={acao === 'trocar'}
            cancelar={() => { editar(false); falhar(null) }}
            trocar={(url, confirmo) => executar({ url, confirmo })} />
        ) : alteracao === null ? <span role="status">Restaurando o link original…</span> : <>
          {link.trocado ? <>
            <span className="ed-selo-postagem">Link trocado por você</span>
            <div className="ed-enderecos">
              <div>Link original<code>{link.linkOriginal || 'Sem link original'}</code></div>
              <div>Link novo<code>{link.url}</code></div>
            </div>
          </> : link.url && <code>{link.url}</code>}
          {!link.valido && <p className="ed-erro">{link.motivo || 'O link de afiliado é inválido.'}</p>}
          <div className="ed-acoes-link">
            {link.valido
              ? <button onClick={copiar} disabled={!link.url}>Copiar link</button>
              : <button onClick={() => executar('link')}>{acao === 'link' ? 'Gerando…' : 'Gerar o link de novo'}</button>}
            {permiteTroca && <>
              <button onClick={() => { editar(true); falhar(null); informarCopia('') }}>Usar outro link</button>
              {link.trocado && <button onClick={() => executar('restaurar')}>
                {acao === 'restaurar' ? 'Restaurando…' : 'Voltar ao link original'}
              </button>}
            </>}
          </div>
          {copia && <span role="status">{copia}</span>}
        </>}
        {falha?.link && <p className="ed-erro" role="alert">{falha.texto} {falha.integrar && <a href="#/integracoes">Abrir integrações</a>}</p>}
      </div>
    </fieldset>
    <fieldset {...desabilitar} className="ed-redes" aria-labelledby="titulo-postagem">
      <h3 id="titulo-postagem">Enviar para aprovação e postar</h3>
      <p>Nada é publicado sem a sua aprovação no WhatsApp, rede por rede.</p>
      {!kitPronto && <div className="ed-aviso">
        {progresso ? <ProgressoKit progresso={progresso} /> : <span role="status">Preparando os textos e as capas…</span>}
      </div>}
      {!dados.destinos.length && <p className="ed-muted">Nenhuma rede disponível.</p>}
      <ul>
        {dados.destinos.map(d => <Rede projetoId={projetoId} atualizar={atualizar} key={d.codigo} destino={d} admin={admin}
          capa={d.codigo === 'YOUTUBE_SHORTS' && <Capa progresso={progresso} projetoId={projetoId} dados={dados} formato="horizontal" />} enviada={enviadas.includes(d.codigo)}
          marcada={destinos.includes(d.codigo)} alterar={valor => marcar(lista => valor ? [...lista, d.codigo] : lista.filter(c => c !== d.codigo))} />)}
      </ul>
    </fieldset>
    <fieldset {...desabilitar} className="ed-enviar" aria-label="Pedido de aprovação">
      {falha && !falha.link && <p className="ed-erro" role="alert">{falha.texto}</p>}
      {aviso && <p role="status" className="ed-aviso">{aviso}</p>}
      <button className="ed-primary" disabled={!habilitado} onClick={() => executar('pedido')}>
        {acao === 'pedido' ? 'Enviando…' : `Pedir aprovação (${destinos.length} ${destinos.length === 1 ? 'rede' : 'redes'})`}
      </button>
    </fieldset>
  </>
}

function Rede({ projetoId, atualizar, destino: d, capa, admin, enviada, marcada, alterar }: {
  projetoId: string; atualizar: () => void
  destino: DestinoPostagem; capa: ReactNode; admin: boolean; enviada: boolean; marcada: boolean; alterar: (valor: boolean) => void
}) {
  const estado = enviada ? 'WAITING_APPROVAL' : d.estado
  const selecionavel = !enviada && podeMarcar(d)
  const atalho = atalhoDestino(d.motivo, admin)
  return <li className="ed-rede" data-inativa={!d.pronta}>
    <div>
      {selecionavel && estado == null
        ? <label><input type="checkbox" checked={marcada} onChange={e => alterar(e.target.checked)} />{d.nome}</label>
        : <strong>{d.nome}</strong>}
    </div>
    <div>
      <span className="ed-modo" data-modo={d.modo}>{d.modo === 'DRY_RUN' ? 'Ensaio' : 'Ao vivo'}</span>
      {estado != null || d.correcaoPendente ? <span className="ed-selo-postagem">{rotuloPostagem(estado, d.correcaoPendente)}</span>
        : <span>{d.pronta ? 'Pronta' : 'Indisponível'}</span>}
    </div>
    {!enviada && <AcoesPostagem projetoId={projetoId} destino={d} atualizar={atualizar} />}
    {!enviada && !d.correcaoPendente && d.erro && <p className="ed-erro">{d.erro}</p>}
    {estado === 'UNKNOWN' && <p>O envio pode ter sido concluído. Confira na plataforma.</p>}
    {selecionavel && estado != null && <label>
      <input type="checkbox" checked={marcada} onChange={e => alterar(e.target.checked)}
        aria-label={`Pedir de novo em ${d.nome}`} />
      Pedir de novo
    </label>}
    {capa}
    {!d.pronta && <p>{d.motivo} {atalho && <a href={atalho}>{atalho === '#/integracoes' ? 'Abrir integrações' : 'Abrir configurações'}</a>}</p>}
    {d.assistida && <p>Você posta no app; o Arara entrega o vídeo e a legenda pronta.</p>}
    {(d.titulo || d.texto) && <details>
      <summary aria-label={`Ver texto de ${d.nome}`}>Ver texto</summary>
      {d.titulo && <strong>{d.titulo}</strong>}
      {d.texto && <p>{d.texto}</p>}
    </details>}
  </li>
}
