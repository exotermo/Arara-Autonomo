import { api } from '../api'
import { posicao, proximaAcao, progressoGeral } from '../etapas'
import { Barra, quando } from '../componentes/Etapas'
import { CartaoFrente, Esqueleto, Metrica } from '../componentes/Basicos'
import { Cartao } from '../componentes/Projetos'
import { useSondagem } from '../rota'

export function Inicio() {
  const { dados, erro } = useSondagem(api.projetos, 5000, [])
  const todos = dados ?? []
  const esperando = todos.filter((p) => proximaAcao(p) || posicao(p).estado === 'espera')
  const producao = todos.filter((p) => p.status === 'SCRIPT_APPROVED' && posicao(p).estado === 'atual')
  const prontos = todos.filter((p) => p.status === 'VIDEO_APPROVED')
  const ultimo = prontos.find((p) => p.hasPreview && p.packageId)

  return (
    <section>
      <header className="hero">
        <div>
          <p className="sobretitulo">Arara estúdio 3D</p>
          <h1>Do roteiro ao vídeo aprovado, sem sair do fluxo.</h1>
          <p className="lide">Três frentes no mesmo lugar: gerar o vídeo, ligar o link de venda e postar, e descobrir o que está em alta.</p>
          <div className="hero-acoes">
            <a className="botao primario" href="#/novo">Novo vídeo</a>
            <a className="botao" href="#/estudio">Ver projetos</a>
          </div>
        </div>
        <div className="metricas">
          <Metrica valor={dados ? esperando.length : '–'} rotulo="esperam você" tom={esperando.length ? 'alerta' : undefined} />
          <Metrica valor={dados ? producao.length : '–'} rotulo="em produção" />
          <Metrica valor={dados ? prontos.length : '–'} rotulo="vídeos prontos" tom="ok" />
        </div>
      </header>

      <div className="frentes">
        <CartaoFrente href="#/estudio" frente="roteiro" numero={1} icone="roteiro" status="disponivel"
          titulo="Vídeo 3D por roteiro"
          texto="Mande a ideia ou o roteiro, escolha um preset e receba o vídeo, com aprovações e barra de progresso no WhatsApp." />
        <CartaoFrente href="#/link" frente="link" numero={2} icone="link" status="construcao"
          titulo="Vídeo 3D com link de venda e postagem"
          texto="O vídeo sai ligado ao seu link de afiliado e é postado nas redes que você conectar, com sua aprovação." />
        <CartaoFrente href="#/radar" frente="radar" numero={3} icone="radar" status="breve"
          titulo="IA que escolhe os itens da semana"
          texto="Busca produtos em alta no Google Trends e no YouTube, gera links e programa as postagens. Você aprova tudo pelo WhatsApp." />
      </div>

      {erro && <p className="erro">Não consegui ler a API: {erro}</p>}
      {!dados && !erro && <Esqueleto n={3} />}

      {esperando.length > 0 && (
        <>
          <h2>Precisa de você</h2>
          <div className="grade">{esperando.slice(0, 6).map((p) => <Cartao key={p.id} p={p} />)}</div>
          {esperando.length > 6 && <p className="mais"><a href="#/estudio">Ver todos os {esperando.length} →</a></p>}
        </>
      )}

      {producao.length > 0 && (
        <>
          <h2>Em produção agora</h2>
          <div className="bloco lista-producao">
            {producao.slice(0, 5).map((p) => (
              <a key={p.id} href={`#/projeto/${p.id}`} className="linha-producao">
                <span>{p.titulo || p.topic}</span>
                <span className="mono">{p.progressText ?? posicao(p).detalhe} · {quando(p.progressAt)}</span>
                <Barra pct={progressoGeral(p)} animada />
              </a>
            ))}
          </div>
        </>
      )}

      {ultimo && ultimo.packageId && (
        <>
          <h2>Último vídeo aprovado</h2>
          <a className="bloco destaque-video" href={`#/projeto/${ultimo.id}`}>
            <video src={api.previa(ultimo.packageId)} preload="metadata" muted playsInline controls />
            <div>
              <h3>{ultimo.titulo || ultimo.topic}</h3>
              {ultimo.apelido && <p className="apelido">“{ultimo.apelido}”</p>}
              <p className="nota">Aprovado no WhatsApp · {quando(ultimo.updatedAt)}</p>
            </div>
          </a>
        </>
      )}
    </section>
  )
}
