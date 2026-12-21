import { useEffect, useState } from 'react'
import { api, type PlanoPublico } from '../api'
import { BRL, zapBonito, zapLink } from './Comprar'
import { Vazio } from '../componentes/Basicos'

function Planos({ items }: { items: PlanoPublico[] }) {
  const planos = items.filter(p => p.code !== 'teste-1')
  if (!planos.length) return <p>Nenhum plano disponível no momento.</p>
  return <ul className="planos termos-planos">
    {planos.map(p => <li key={p.code}>
      <h3>{p.nome}</h3>
      <p><strong>{BRL(p.precoCentavos)}</strong> por {p.unidade === 'MES' ? 'mês' : 'vídeo'}</p>
      {p.validadeDias != null && <p className="nota">Validade de {p.validadeDias} {p.validadeDias === 1 ? 'dia' : 'dias'}</p>}
      {!!p.inclui?.length && <ul className="ck-plano-inclui">
        {p.inclui.map(item => <li key={item}>{item}</li>)}
      </ul>}
    </li>)}
  </ul>
}

/** Termos, privacidade e reembolso. Texto-base do produto; sujeito à revisão jurídica antes de abrir as vendas. */
export function Termos() {
  const [dados, definirDados] = useState<Awaited<ReturnType<typeof api.planosPublicos>>>()
  const [erro, falhar] = useState(false)

  useEffect(() => {
    let ativo = true
    api.planosPublicos().then(r => { if (ativo) definirDados(r) })
      .catch(() => { if (ativo) falhar(true) })
    return () => { ativo = false }
  }, [])

  const whatsapp = dados?.suporteWhatsapp?.trim()
  const email = dados?.suporteEmail?.trim()
  const contatos = (whatsapp || email) && <>
    {whatsapp && <a href={zapLink(whatsapp)} target="_blank" rel="noopener noreferrer">WhatsApp {zapBonito(whatsapp)}</a>}
    {whatsapp && email && ' ou '}
    {email && <a href={`mailto:${email}`}>e-mail {email}</a>}
  </>

  return (
    <main className="auth comprar termos">
      <h1>Termos, privacidade e reembolso</h1>
      <p className="nota">Versão de rascunho, ainda sujeita à revisão jurídica. <a href="#/comprar">Voltar à compra</a></p>
      <div className="bloco">
        <h2>O que você compra</h2>
        {erro ? <p className="erro" role="alert">Não foi possível carregar os planos e contatos. <a href="#/comprar">Ir à página de compra</a></p>
          : dados ? <Planos items={dados.items} />
          : <p role="status">Carregando planos e contatos…</p>}
        <p>O vídeo é gerado com ajuda de inteligência artificial; nada é publicado sem a sua aprovação.</p>
        <h2>Prazo e ajustes</h2>
        <p>O vídeo é entregue em até 24 horas depois que você aprova o roteiro. Duas rodadas de ajuste estão incluídas.</p>
        <h2>Reembolso</h2>
        <p><strong>Até 7 dias depois da compra</strong>, você pode desistir e receber todo o valor de volta, sem explicar o motivo, mesmo que já tenha usado o plano.</p>
        <p><strong>Depois de 7 dias</strong>, você recebe o valor integral de volta se o vídeo não for entregue em até 24 horas após a aprovação do roteiro, se reprovar na verificação automática de qualidade ou se divergir do roteiro aprovado.</p>
        <p>A devolução é feita pelo mesmo meio de pagamento. O acesso comprado deixa de valer no ato do reembolso.</p>
        <p>O pagamento é feito por Pix avulso. Não há renovação nem cobrança automática.</p>
        <p><strong>Como pedir o reembolso</strong></p>
        <p>Fale com o suporte{contatos && <> pelo {contatos}</>} e informe o número do pedido (<strong className="codigo-pedido">ARA-XXXX-XXXX</strong>), que está no comprovante. Respondemos em até 1 dia útil.</p>
        <h2>Vagas</h2>
        <p>Atendemos um número limitado de pedidos por dia. Se as vagas acabarem, nada é cobrado: guardamos o seu e-mail para o dia seguinte.</p>
        <h2>Seus dados</h2>
        <p>Usamos o seu e-mail para enviar o convite e avisos do pedido, e o necessário para operar a conta (senha com hash, verificação em duas etapas, arquivos que você envia). Não vendemos dados. Os dados do pagamento ficam com o Mercado Pago; não guardamos número de cartão. Você pode pedir a exclusão da conta e dos arquivos a qualquer momento (LGPD).</p>
        <p>Consulte os <a href="/termos.html">Termos de Serviço</a> e a <a href="/privacidade.html">Política de Privacidade</a>.</p>
        <h2>Resultados</h2>
        <p>A nota do Radar é uma hipótese de potencial de venda, não uma promessa de resultado. Comissões de afiliado dependem dos programas de cada loja.</p>
      </div>
      {contatos && <Vazio icone="usuario" titulo="Dúvidas?" acao={<p>{contatos}</p>} />}
    </main>
  )
}
