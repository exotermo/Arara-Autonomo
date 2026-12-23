# Contas de desenvolvedor das integrações

Os botões "Conectar" do `#/integracoes` só funcionam depois que o app do Arara está cadastrado em cada plataforma. Este guia é feito uma vez, pelo administrador.

As chaves vão para o `.env` da raiz e **nunca entram no git**. Depois de mexer no `.env`, recrie a API:

```
docker compose -p arara-dev up -d api
```

**Endereço público:** `ARARA_PUBLIC_URL=https://arara.xandehome.api.br`. As URIs de retorno abaixo usam esse endereço e precisam ser copiadas **exatamente**: com https, sem barra no fim.

| Provedor | URI de retorno (redirect URI) |
|---|---|
| Google | `https://arara.xandehome.api.br/api/v1/public/integracoes/google/retorno` |
| TikTok | `https://arara.xandehome.api.br/api/v1/public/integracoes/tiktok/retorno` |
| Meta | `https://arara.xandehome.api.br/api/v1/public/integracoes/meta/retorno` |

## 1. Google Cloud (YouTube, Drive e Analytics num botão só)

1. Abra https://console.cloud.google.com/ e crie um projeto chamado **Arara**.
2. Em **APIs e serviços → Biblioteca**, ative estas três APIs:
   - **YouTube Data API v3**
   - **YouTube Analytics API**
   - **Google Drive API**
3. Configure a **tela de consentimento OAuth** (Google Auth Platform → Branding / Público-alvo):
   - tipo **Externo**;
   - nome **Arara**, com e-mail de suporte e e-mail do desenvolvedor;
   - domínio autorizado `xandehome.api.br`;
   - páginas de política de privacidade e de termos: as páginas públicas da landing.
4. Em **Acesso a dados (escopos)**, adicione estes escopos:
   - `openid`, `https://www.googleapis.com/auth/userinfo.email` (escreva o endereço completo, com `https://`: a forma abreviada com `...` é recusada)
   - `https://www.googleapis.com/auth/youtube.upload`
   - `https://www.googleapis.com/auth/drive.file`
   - `https://www.googleapis.com/auth/yt-analytics.readonly`
5. Em **Público-alvo**, deixe o **Status de publicação** em **Em produção** (não clique em "Voltar para o teste").
   - Em Produção qualquer conta Google conecta, sem cadastrar e-mail, e o token de renovação não expira em 7 dias (no modo Teste expira, e a postagem pararia).
   - Enquanto o app não for verificado, o limite é de **100 usuários** durante toda a vida do projeto (cada conta que conecta gasta uma vaga, inclusive a sua). A tela mostra o contador.
   - Os usuários veem o aviso "o Google não verificou este app". Para seguir, clicam em **Avançado → Continuar**.
6. Em **Clientes → Criar cliente**, preencha:
   - tipo **Aplicativo da Web**;
   - em **URIs de redirecionamento autorizados**, a URI do Google da tabela acima.
7. Copie o ID e a chave secreta do cliente para o `.env`:

```
ARARA_GOOGLE_CLIENT_ID=...apps.googleusercontent.com
ARARA_GOOGLE_CLIENT_SECRET=GOCSPX-...
```

**Depois do beta:** pedir a **verificação do app**, porque `youtube.upload` e `yt-analytics.readonly` são escopos sensíveis. Pedir também a **auditoria da YouTube API**. Sem a auditoria, os envios ficam privados (o Google trava os vídeos de projetos não auditados). Quando a auditoria sair, ligue `YOUTUBE_AUDITADO=true`.

## 2. TikTok for Developers (postagem e métricas)

1. Abra https://developers.tiktok.com/ e entre com uma conta TikTok. Em **Manage apps → Connect an app**, crie o app **Arara**.
2. Em **App details**, preencha:
   - ícone, descrição e categoria;
   - URLs de termos e de privacidade;
   - plataforma **Web**, com o site `https://arara.xandehome.api.br`.
3. Em **Products**, adicione os três:
   - **Login Kit**: em Redirect URI, a URI do TikTok da tabela acima;
   - **Content Posting API**: ative só **Upload** (deixe **Direct Post** desligado);
   - **Display API**, que dá as métricas dos vídeos (`video.list`).
4. Em **Scopes**, marque `user.info.basic`, `video.upload` e `video.list`.
5. Em **Sandbox**, adicione as contas TikTok de teste (as suas e as dos clientes do beta).
6. Copie o **Client key** e o **Client secret** para o `.env`:

```
ARARA_TIKTOK_CLIENT_KEY=...
ARARA_TIKTOK_CLIENT_SECRET=...
```

**Como publica:** o vídeo aprovado vai para a caixa de entrada do app do TikTok e o cliente toca em publicar. A postagem direta (`video.publish`) ficou de fora: a auditoria dela exige escolher privacidade, comentários e duetos em cada post, e o painel ainda não faz isso. Para o envio do app, use **Submit for review** com um vídeo de demonstração do fluxo.

## 3. Meta for Developers (Instagram e Facebook)

1. Abra https://developers.facebook.com/apps e clique em **Criar app**:
   - caso de uso **Outro**, tipo **Empresa**;
   - nome **Arara**;
   - ligue a um Business Manager, se tiver.
2. Adicione os produtos **Login do Facebook para Empresas** e **API do Instagram**.
3. Em **Login do Facebook → Configurações**, preencha:
   - em **URIs de redirecionamento do OAuth válidos**, a URI da Meta da tabela acima;
   - **Login do OAuth na Web** = Sim, **Forçar HTTPS** = Sim.
4. Em **Permissões e recursos**, as permissões usadas são:
   - `pages_show_list`, `pages_read_engagement` e `pages_manage_posts`;
   - `instagram_basic`, `instagram_content_publish` e `instagram_manage_insights`;
   - `read_insights` e `business_management`.
5. Em **Funções do app → Testadores**, adicione as contas Facebook dos clientes do beta.
   - Em modo desenvolvimento, só quem tem função no app consegue conectar.
   - O Instagram precisa ser **profissional** (Criador ou Empresa) e estar **ligado a uma Página** do Facebook.
6. Em **Configurações do app → Básico**, copie o ID do app e a chave secreta para o `.env`:

```
ARARA_META_APP_ID=...
ARARA_META_APP_SECRET=...
```

### Instagram pelo login do Instagram (sem Página do Facebook)

O Instagram Reels e Stories usam o login do próprio Instagram. Não precisa de Página do Facebook nem de Provedor de Tecnologia para testar.

1. No app da Meta, abra **Casos de uso → Gerenciar mensagens e conteúdo no Instagram → Personalizar** e escolha **Configuração da API com Login do Instagram**.
2. Nessa tela aparecem o **ID do app do Instagram** e a **Chave secreta do app do Instagram**. São diferentes do ID e da chave do app do Facebook.
3. Em **Configurar o Login de Negócios do Instagram**, cole em "URLs de redirecionamento do OAuth válidos":
   `https://arara.xandehome.api.br/api/v1/public/integracoes/instagram/retorno`
4. Em **Funções do app → Funções**, adicione a conta do Instagram como **Testador do Instagram**, e aceite o convite no Instagram (Configurações → Apps e sites → Convites de testador).
5. No `.env`:

```
ARARA_INSTAGRAM_APP_ID=...
ARARA_INSTAGRAM_APP_SECRET=...
```

A conta precisa ser **profissional** (Criador ou Empresa). Para abrir a clientes de fora do beta, vale o mesmo caminho da análise do app.

**Para abrir ao público:** pedir a **Análise do app** de cada permissão (com vídeo de demonstração) e a **verificação da empresa**.

## 4. Afiliados (cada cliente cola as próprias credenciais no painel, nada no `.env`)

| Programa | O que o cliente cola | Onde encontra |
|---|---|---|
| Shopee | AppID e Secret | https://affiliate.shopee.com.br → Ferramentas → API aberta (pedir acesso; liberação pela Shopee) |
| Mercado Livre | Etiqueta (tag) de afiliado | Programa de Afiliados ML → Gerador de links (a etiqueta aparece no link gerado, `matt_word`) |
| Magalu | Nome da loja Parceiro Magalu | https://www.magazinevoce.com.br/ → o endereço `magazinevoce.com.br/<loja>/` |
| Amazon | Tag de associado (ex.: `loja-20`) | https://associados.amazon.com.br → canto superior da página |
| Hotmart | Client ID, Client Secret e Basic | https://app-vlc.hotmart.com/tools/credentials → Credenciais de desenvolvedor |
| Kiwify | Client ID, Client Secret e Account ID | Painel Kiwify → Apps → API → Criar chave |

## 5. E-mail do resumo diário

O resumo das 20h sai pelo WhatsApp (Pombo) e por e-mail. O e-mail usa o canal de e-mail do Pombo: preencha `POMBO_EMAIL_CHANNEL_ID` no `.env` com o ID do canal criado no Pombo. Enquanto estiver vazio, só o WhatsApp sai.
