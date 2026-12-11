# Worker de pesquisa — protótipo

Coleta dados de uma página permitida usando Python + Playwright/Chromium. **Não consulta Shopee, não usa contas, não gera links, não envia WhatsApp e não armazena dados no PostgreSQL.** A VM de isolamento ainda precisa ser criada. Testar inicialmente em ambiente de laboratório; nunca executar com credenciais reais no host.

## Instalação no ambiente de teste/VM

```bash
cd worker-pesquisa
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

O download instala navegador e pode consumir espaço. Dependências de sistema na VM podem ser necessárias; use a documentação do Playwright. No projeto, `.venv/` é ignorada pelo Git.

## Testes

Em um terminal, após ativar o ambiente:

```bash
cd worker-pesquisa
python -m unittest discover -s tests -v
python -m http.server 8765 --bind 127.0.0.1 --directory tests
```

Em outro terminal, na pasta `worker-pesquisa`, com o ambiente ativado:

```bash
ARARA_ALLOWED_HOSTS=127.0.0.1 python -m arara_pesquisa.worker tests/tarefa.json --test-loopback
```

A saída JSON mostra dois candidatos fictícios, fontes e timestamps. `--test-loopback` só é para laboratório; produção exige HTTPS e lista explícita de hosts. O coletor não verifica se o texto corresponde à realidade, não decide elegibilidade e não valida compras ou comissões. Bloqueia URLs privadas na resolução e rotas fora da lista; essa checagem não impede todos os ataques DNS rebinding nem substitui regras de saída da VM, isolamento de rede e revisão das URLs. Não use com sites reais sem revisar seus termos, permissão de automação e política de privacidade.

## Integração seguinte

A API Java 21, PostgreSQL e callbacks Pombo v2 possuem um protótipo separado; a integração ao worker ainda é parcial e não está habilitada para uso real. A aprovação do produto deve preceder a entrada manual de link afiliado e a aprovação final. A conta Shopee e os requisitos do TikTok Shop são pré-condições ainda não verificadas. Não há qualquer capacidade de publicação neste protótipo.

O módulo `elegibilidade.py` registra as pré-condições em código e testa o requisito inicial de 1.000 seguidores para TikTok Shop. É apenas uma função ainda não conectada ao worker nem às plataformas; portanto, **não bloqueia ações por si só**. Antes da integração real, conectar a checagem ao fluxo, obter dados confiáveis e atualizar regras da plataforma. As confirmações de autorização devem vir do usuário/operador, não do LLM.

## Enviar candidato selecionado para a API local

Depois da aprovação do tema, gere JSON com o worker e selecione manualmente o índice do candidato. Com a API local ativa e `ARARA_API_TOKEN` no ambiente privado:

```bash
python -m arara_pesquisa.submeter resultado.json UUID_DO_PROJETO --index 0
```

O comando aponta deliberadamente para a API no loopback do host; ao mudar para VM será necessário um canal autenticado, restrito e testado. A API exige URLs HTTPS, por isso o fixture HTTP local não pode ser submetido: é apenas para testar extração. Este envio ainda não é um consumidor automático da fila. Nenhuma URL de afiliado é criada pelo worker.

## Pesquisa de tendências

O coletor e sua documentação estão em [TENDENCIAS.md](TENDENCIAS.md). Google Trends funciona sem credenciais; YouTube e GA4 exigem suas próprias credenciais e autorizações.

## Verificar uma oferta da Shopee

Com Chromium instalado no ambiente Playwright e o Lumi local configurado conforme o [guia do modelo](../docs/arquitetura/lumi.md), execute na raiz:

```bash
PYTHONPATH=worker-pesquisa worker-pesquisa/.venv/bin/python -m arara_pesquisa.verificar_produto \
  'https://shopee.com.br/product/ID_DA_LOJA/ID_DO_ITEM' 'nome esperado'
```

Substitua os IDs por números. O JSON informa o horário, a evidência e o motivo de revisão. O código de saída 0 indica candidato pronto para aprovação humana; 2 indica revisão manual. O navegador abre o anúncio em sessão anônima e procura um título visível, uma única oferta Product/Offer em JSON-LD, preço BRL compatível com o texto visível e indicação de estoque. O Lumi compara os nomes. A leitura pode falhar em páginas dinâmicas, ofertas com variantes, desafios de acesso ou anúncios sem esses metadados. Estoque é uma declaração da página no momento da coleta.

O comando Python de submissão aplica a verificação às URLs dos hosts shopee.com.br e www.shopee.com.br antes de criar o candidato. O endpoint Java de cadastro manual continua independente. O verificador não confere atribuição de afiliado. No piloto, o link direto exigiu revisão manual; a comparação positiva com o Lumi real usou dados fictícios.

## Conversão assistida de link afiliado Shopee

O conector `python -m arara_pesquisa.afiliado` usa Playwright e um perfil próprio em
`~/.local/share/arara/shopee/`. Use um Python com Playwright/Chromium instalados.
O modo `--login` abre o navegador para login e MFA humanos. A pasta contém cookies
privados e fica com acesso exclusivo do usuário. A VM permanece pendente.

Antes da primeira conversão, confira a aprovação da conta e os campos reais da tela.
Crie um JSON privado com três seletores CSS únicos, nas chaves `input`, `generate`
e `output`, correspondentes ao campo da URL, botão e resultado. Os seletores reais
e o caminho /custom_link precisam ser validados na conta.

Com a API atualizada e ARARA_API_TOKEN exportado, execute na raiz:

```bash
PYTHONPATH=worker-pesquisa python -m arara_pesquisa.afiliado --login
PYTHONPATH=worker-pesquisa python -m arara_pesquisa.afiliado \
  --project UUID_DO_PROJETO --selectors /caminho/seletores.json --account-approved
```

O conector lê `GET /api/v1/projects/{id}/affiliate-context`, que exige aprovação
do candidato atual. Após converter, envia url, candidateId e projectVersion para
affiliate-link. A API confere candidato e versão na mesma transação. A aprovação
do link segue pela fila Pombo. Confira o destino, a variante e a atribuição à conta
antes de aprovar. O formato s.shopee.com.br sozinho não comprova comissão.

A tentativa é registrada em SQLite antes do clique. PENDING exige reconciliação
manual no portal. GENERATED reaproveita o link salvo. Uma falha antes do clique
permite nova tentativa. Depois de resultado remoto incerto, o conector interrompe
a repetição. Login, CAPTCHA e mudanças de interface pedem intervenção humana.

A automação deve ser compatível com as condições da conta e do programa.
Foram testados formulário fictício, Chromium e PostgreSQL descartável.
Geração e atribuição em conta Shopee real continuam pendentes.

Guia oficial consultado em 11/12/2026:
https://help.shopee.com.br/portal/10/article/128461-Passo-a-Passo-para-Gerar-Seus-Links-de-Afiliado
