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
