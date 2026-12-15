import { Vazio } from '../componentes/Basicos'

/** Termos, privacidade e reembolso. Texto-base do produto; sujeito à revisão jurídica antes de abrir as vendas. */
export function Termos() {
  return (
    <main className="auth comprar">
      <h1>Termos, privacidade e reembolso</h1>
      <p className="nota">Versão de rascunho, ainda sujeita à revisão jurídica. <a href="#/comprar">Voltar à compra</a></p>
      <div className="bloco">
        <h2>O que você compra</h2>
        <p>Vídeo 3D de até 3 minutos a partir do seu roteiro (R$ 80) ou com busca de produto pela IA, link de afiliado e postagem nas redes conectadas (R$ 120). O Radar autônomo (R$ 100 por mês) dá acesso por 30 dias à pesquisa de tendências e produtos. O vídeo é gerado com ajuda de inteligência artificial; nada é publicado sem a sua aprovação.</p>
        <h2>Prazo e ajustes</h2>
        <p>O vídeo é entregue em até 24 horas depois que você aprova o roteiro. Duas rodadas de ajuste estão incluídas.</p>
        <h2>Reembolso</h2>
        <p>Reembolso total, pelo mesmo meio de pagamento, se o vídeo não for entregue em até 24 horas após a aprovação do roteiro, se reprovar na verificação automática de qualidade ou se divergir do roteiro aprovado. Nesses casos o acesso comprado deixa de valer no ato do reembolso.</p>
        <h2>Vagas</h2>
        <p>Atendemos um número limitado de pedidos por dia. Se as vagas acabarem, nada é cobrado: guardamos o seu e-mail para o dia seguinte.</p>
        <h2>Seus dados</h2>
        <p>Usamos o seu e-mail para enviar o convite e avisos do pedido, e o necessário para operar a conta (senha com hash, verificação em duas etapas, arquivos que você envia). Não vendemos dados. Os dados do pagamento ficam com o Mercado Pago; não guardamos número de cartão. Você pode pedir a exclusão da conta e dos arquivos a qualquer momento (LGPD).</p>
        <h2>Resultados</h2>
        <p>A nota do Radar é uma hipótese de potencial de venda, não uma promessa de resultado. Comissões de afiliado dependem dos programas de cada loja.</p>
      </div>
      <Vazio icone="usuario" titulo="Dúvidas?" texto="Escreva para o contato informado na página de compra." />
    </main>
  )
}
