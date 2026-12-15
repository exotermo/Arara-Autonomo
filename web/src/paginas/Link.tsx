import { api } from '../api'
import { posicao } from '../etapas'
import { Cartao } from '../componentes/Projetos'
import { SeloStatus, Vazio } from '../componentes/Basicos'
import { useSondagem } from '../rota'

const DESTINOS = [
  { nome: 'YouTube Shorts', estado: 'Pausado', nota: 'Funciona na sua conta, só em modo privado. Falta a auditoria da API para público.' },
  { nome: 'TikTok', estado: 'Pausado', nota: 'Funciona em modo "Somente você". Falta divulgação comercial e rótulo de IA.' },
  { nome: 'Instagram e Facebook', estado: 'Pendente', nota: 'Precisa de app Meta, token de Página e Instagram profissional.' },
  { nome: 'Kwai', estado: 'Pendente', nota: 'Login e calibração do roteiro.' },
]

export function Link() {
  const { dados } = useSondagem(api.projetos, 5000, [])
  const noLink = (dados ?? []).filter((p) => ['PRODUCT_APPROVED', 'WAITING_LINK_APPROVAL', 'WAITING_PRODUCT_APPROVAL'].includes(p.status))
  const prontos = (dados ?? []).filter((p) => p.status === 'VIDEO_APPROVED' && posicao(p).estado === 'feito')
  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Frente 2</p>
          <h1>Vídeo 3D com link e postagem <SeloStatus status="construcao" /></h1>
          <p className="lide">O vídeo sai ligado ao link de afiliado do produto e vai para as redes, sempre com a sua aprovação.</p>
        </div>
      </header>

      <div className="trilha-frente">
        <div><b>1</b><span>Produto confirmado na Shopee</span></div>
        <div><b>2</b><span>Link de afiliado gerado e conferido</span></div>
        <div><b>3</b><span>Vídeo 3D aprovado</span></div>
        <div><b>4</b><span>Postagem nos destinos conectados</span></div>
      </div>

      <h2>Aguardando produto ou link</h2>
      {noLink.length === 0
        ? <Vazio icone="link" titulo="Nenhum projeto parado nessa etapa" texto="Projetos aparecem aqui quando o tema é aprovado e falta confirmar o produto ou o link." />
        : <div className="grade">{noLink.map((p) => <Cartao key={p.id} p={p} />)}</div>}

      <h2>Vídeos prontos para postar</h2>
      {prontos.length === 0
        ? <Vazio icone="play" titulo="Ainda não há vídeo aprovado" />
        : <div className="grade">{prontos.map((p) => <Cartao key={p.id} p={p} />)}</div>}
      <p className="nota">A publicação está pausada de propósito: nada sai sem você ligar o destino e aprovar.</p>

      <h2>Destinos</h2>
      <div className="destinos">
        {DESTINOS.map((d) => (
          <div key={d.nome} className="bloco destino">
            <strong>{d.nome}</strong>
            <span className={`selo ${d.estado === 'Pausado' ? 'amarelo' : ''}`}>{d.estado}</span>
            <p className="nota">{d.nota}</p>
          </div>
        ))}
      </div>
    </section>
  )
}
