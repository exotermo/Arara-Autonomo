# Conector Cloudflare do Arara no Fedora

Este Compose inicia somente o conector do túnel dedicado; não cria o túnel, o proxy nem a API Arara. Ele usa a rede do host para alcançar o proxy do callback em `127.0.0.1:18085`. O token fica no `.env` ignorado pelo Git e na configuração do contêiner, acessível a administradores do Docker.

No diretório desta pasta, copie o modelo sem sobrescrever um arquivo existente, defina `TUNNEL_TOKEN` com o token **do túnel dedicado** e restrinja as permissões:

```bash
cp -n .env.example .env
chmod 600 .env
nano .env
```

Em seguida, `docker compose up -d`, `docker compose ps` e `docker compose logs --tail=30 cloudflared`. Se já existir contêiner chamado `arara-cloudflared`, inspecione sua origem antes de tentar recriá-lo; não remova automaticamente. `docker compose stop` para o conector; o proxy e a API precisam estar ativos separadamente. A imagem `latest` acompanha o padrão usado no servidor e não fixa versão: planejar pinagem por digest para implantação reproduzível.

Criar previamente Access Service Auth e rota para o proxy como descrito em [Cloudflare Pombo](../../docs/arquitetura/cloudflare-pombo.md). Não imprimir o `.env`, compartilhar token, nem colocar credenciais no Git.
