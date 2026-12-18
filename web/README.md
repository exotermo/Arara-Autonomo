# Painel Arara (web)

Painel do estúdio 3D (marco 058a): lista de projetos com as etapas, assistente **Novo vídeo** e acompanhamento de
cada projeto (etapas, progresso da produção, prévia, aprovações e histórico). React + TypeScript + Vite.

```bash
cd web && npm install
npm run dev        # http://127.0.0.1:5173 — usa ARARA_API_URL (padrão http://127.0.0.1:8085) e ARARA_API_TOKEN
npm test           # vitest: etapas e validação do assistente
npm run build      # typecheck + dist/
```

O token da API é lido do ambiente ou do `.env` da raiz e só existe no proxy do servidor de desenvolvimento
(`vite.config.ts`); o navegador nunca o recebe. Por isso o painel, por enquanto, é só local (`127.0.0.1`). Contas de
cliente, pagamento e hospedagem chegam no marco 058b.

Endpoints usados (`api/.../DashboardController.java`):

| Método | Caminho | Para quê |
|---|---|---|
| GET | `/api/v1/dashboard/projects` | cartões do painel (etapa, aprovação pendente, último progresso) |
| GET | `/api/v1/dashboard/projects/{id}` | detalhe: pedido, aprovações, tarefas de roteiro, histórico |
| POST | `/api/v1/dashboard/projects` | assistente: cria o rascunho com `brief`, tema e briefing do roteiro |
| GET | `/api/v1/dashboard/packages/{id}/preview` | prévia MP4 para o player |
| POST | `/api/v1/projects/{id}/topic-approval` | envia o tema ao WhatsApp (já existia) |
| POST | `/api/v1/projects/{id}/approvals/{a}/renew` | reenvia aprovação expirada (já existia) |

O assistente só oferece o que a esteira já faz: 9:16, 20–45 s e o preset padrão. 16:9, vídeos de 3 min (marco 056)
e outros presets (marco 057) aparecem como "em breve".

## Central de criação e comissões de afiliados

A tela inicial lê o consumo mensal e o armazenamento atual de `GET /api/v1/me/uso?mes=AAAA-MM`.
O painel aceita uma extensão opcional dessa resposta para integrar as comissões dos links.
Exemplo de campo proposto para a API, com valores fictícios em centavos de real:

```json
{
  "afiliados": [
    {
      "projectId": "2fa340bc-b19f-4f2b-bcb2-72518b932131",
      "comissaoConfirmadaCentavos": 4500,
      "custoProducaoCentavos": 1200
    }
  ]
}
```

O servidor deve consolidar uma linha por projeto da conta no mês, atribuindo as conversões
pelo identificador de rastreamento do link e descontando estornos. Inclua projetos com custo
e comissão zero. Vendas gerais do produto no Radar não representam vendas atribuídas ao usuário.

- Sem o campo, a tela usa os valores que a pessoa registrou por projeto, conta e mês no armazenamento local do navegador.
- Com o campo, a tela usa exclusivamente a lista da API. Uma lista vazia indica que não há registros no período.
- O lucro estimado corresponde às comissões confirmadas menos o custo de produção dos projetos listados.
  No exemplo, R$ 45,00 de comissão e R$ 12,00 de produção resultam em R$ 33,00. Mensalidade, impostos e outros gastos ficam de fora.
