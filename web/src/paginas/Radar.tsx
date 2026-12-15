import { SeloStatus } from '../componentes/Basicos'
import { Icone, type NomeIcone } from '../componentes/Icones'

const FONTES: { nome: string; icone: NomeIcone; estado: string }[] = [
  { nome: 'Google Trends', icone: 'radar', estado: 'Coleta manual hoje' },
  { nome: 'YouTube', icone: 'play', estado: 'Coleta manual hoje' },
  { nome: 'Mercado Livre e Amazon', icone: 'busca', estado: 'Planejado' },
  { nome: 'Shopee (busca e ranking)', icone: 'link', estado: 'Planejado, com cautela' },
]

export function Radar() {
  return (
    <section>
      <header className="pagina-topo">
        <div>
          <p className="sobretitulo">Frente 3</p>
          <h1>Radar de produtos <SeloStatus status="breve" /></h1>
          <p className="lide">Produtos em alta por nicho, com a evidência de onde vieram. Você escolhe, o Arara cria o vídeo.</p>
        </div>
      </header>
      <div className="blocos-2">
        <div className="bloco">
          <h2>Como vai funcionar</h2>
          <ol className="passos-radar">
            <li><b>Coleta</b> em várias fontes, por nicho, guardada em banco para comparar dia a dia.</li>
            <li><b>Lumi</b> extrai o produto de cada título, separa o que não é produto e agrupa variações.</li>
            <li><b>Pontuação</b> por demanda, preço, comissão estimada e concorrência, sempre como hipótese.</li>
            <li><b>Você aprova</b> o candidato; o projeto nasce pronto e segue pelo fluxo normal.</li>
          </ol>
        </div>
        <div className="bloco">
          <h2>Fontes</h2>
          <ul className="fontes">
            {FONTES.map((f) => <li key={f.nome}><Icone nome={f.icone} /><span>{f.nome}</span><em>{f.estado}</em></li>)}
          </ul>
          <p className="nota">TikTok, Instagram e Kwai não têm API aberta de tendências: entram como termo que você cola.</p>
        </div>
      </div>
      <p className="nota">Hoje a pesquisa roda por linha de comando e entrega temas, não produtos. O banco e os candidatos chegam nos próximos marcos.</p>
    </section>
  )
}
