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
