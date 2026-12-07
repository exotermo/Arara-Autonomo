# API Arara — marco inicial

Java 21, Spring Boot e PostgreSQL. Cria projeto e pedido de aprovação de tema, registrando auditoria e uma tarefa `NOTIFY_APPROVAL` na mesma transação. **Ainda não envia WhatsApp nem processa decisões ou filas**; não conectar a contas reais até implementar e validar o próximo marco.

## Executar localmente

Na raiz, ative Java 21 com `sdk env`. Defina `ARARA_DATABASE_PASSWORD` e `ARARA_API_TOKEN` (este com pelo menos 32 caracteres) em variáveis privadas no seu terminal; não salve ou imprima segredos. Use credenciais exclusivas de desenvolvimento. Em seguida:

```bash
docker compose -p arara-dev up -d
mvn -f api/pom.xml spring-boot:run
```

PostgreSQL escuta somente em `127.0.0.1:55432` e a API em `127.0.0.1:8085`. Flyway cria as tabelas na primeira partida. Variáveis `ARARA_DATABASE_URL`, `ARARA_DATABASE_USER` e `ARARA_PORT` podem ajustar os padrões. Não reutilize o banco do Pombo. `docker compose -p arara-dev stop` interrompe o banco preservando o volume; **não use `down -v` em dados que queira preservar**.

Todas as rotas exigem `Authorization: Bearer <ARARA_API_TOKEN>`. Contrato inicial:

- `POST /api/v1/projects` com JSON `{"topic":"..."}` cria rascunho.
- `GET /api/v1/projects/{id}` consulta.
- `POST /api/v1/projects/{id}/topic-approval` cria uma aprovação pendente e um job de notificação; só permite transição a partir de `DRAFT`.

`QUEUED_NOT_DELIVERED` significa somente que o trabalho foi persistido; nenhum WhatsApp foi enviado. Aprovação humana, autenticação do Pombo, webhook, idempotência externa, tratamento de expiração, retries/leases e criação de links não estão implementados neste marco. O endereço loopback e token único são para desenvolvimento local; revisar segurança antes de expor serviços à VM ou a outras máquinas.

Testes unitários: `mvn -f api/pom.xml test`. A integração com PostgreSQL também deve ser testada antes de considerar o marco validado.
