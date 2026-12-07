# Gitflow e assinatura

- `main`: versões estáveis; `develop`: integração do trabalho.
- `feature/<descricao>`: parte de develop e volta por pull request para develop.
- `release/<versao>`: parte de develop; após validação, integra em main e develop e recebe tag assinada.
- `hotfix/<descricao>`: parte de main e integra em main e develop.
- Commits e tags locais são assinados por padrão com SSH. A configuração local não muda as preferências globais do usuário. A obrigatoriedade no servidor depende de regras do GitHub e só estará efetiva depois de configuradas e verificadas no repositório remoto.
- Antes do push: cadastrar a chave pública SSH como **Signing key** no GitHub (chave de autenticação e assinatura são registros diferentes), verificar o e-mail da conta e conferir o selo `Verified`. Não enviar a chave privada.
- Habilitar regras de commits assinados e proteção de `main` e `develop`, se suportadas pelo plano e visibilidade do repositório. A criação de regras exige acesso à API/conta e ainda não foi feita.
- Dependabot monitora GitHub Actions semanalmente para `develop`. Maven e pip serão acrescentados assim que existirem manifestos versionados; não há manifestos de dependências desses componentes ainda. CI valida sintaxe dos scripts; não equivale a teste de render ou integração.

Comandos de trabalho após configurar o remoto:

```bash
git switch develop
git switch -c feature/minha-tarefa
# editar e testar
git add <arquivos>
git commit -m "feat: descrever mudança"
git push -u origin feature/minha-tarefa
```

Abrir pull request para develop. A assinatura é exigida por configuração local; opções explícitas podem sobrescrevê-la, portanto a proteção do servidor permanece necessária para impor a regra a todos.
