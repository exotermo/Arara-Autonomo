# Briefing para o Codex: menu lateral recolhível e página Configurações (marco 102)

Contexto: painel web do Arara Estúdio (`web/`, React + TypeScript + Vite, rotas por hash, vitest). Você pega duas tarefas de interface que **não dependem do editor de vídeo**. O Claude está reescrevendo o editor em paralelo.

## Regras
- **Não tocar** em `web/src/editor/**`, `web/src/editor.ts`, `web/src/editor.test.ts`, `web/src/paginas/Projeto.tsx`, nem em vídeo, animação ou `producao-audiovisual/**` (AGENTS.md).
- Arquivos que você pode mexer: `web/src/App.tsx` (só o trecho do `<aside className="lateral">`, o `NAV` e o roteamento de `#/configuracoes`), `web/src/rota.ts` (+ `rota.test.ts`), `web/src/estilo.css` (blocos `.lateral`, `.nav-*`, `.app`, e um bloco novo de tema), `web/src/componentes/Icones.tsx`, novo `web/src/paginas/Configuracoes.tsx` e novos arquivos de apoio (ex.: `web/src/tema.ts` + teste).
- Sem dependências novas, sem segredos, sem endpoint novo no backend. Não imprimir `.env`, tokens ou cookies. Não ler nem commitar o arquivo `I.a que ira buscar trends de com` (tem chave) e preserve `experimentos/roteiros/`.
- Estados de carregando, erro, vazio e sucesso em toda tela nova. Acessível: foco visível, alvos de toque ≥ 40 px, `aria-label`, contraste AA, navegação por teclado, `prefers-reduced-motion`.
- Validar: `cd web && npx tsc -b && npx vitest run`. Testar em 1440, 1024 e 390 px (Chromium via Playwright do `publicacao/.venv/bin/python`, API simulada).
- Commit assinado (`git commit -S`), `git add` explícito dos seus arquivos, trailer `Co-Authored-By` com o seu nome. **Não dar push.** Não commitar `web/tsconfig.tsbuildinfo`.

## Tarefa A: menu lateral recolhível
Hoje: `web/src/App.tsx` (`<aside className="lateral">`, 264 px, `--lateral` em `estilo.css`).
- Botão no topo da lateral (ícone de hambúrguer ou três pontinhos) que recolhe e expande o menu. Recolhido: só ícones (~72 px), com tooltip e `aria-label` com o nome; o item "Novo vídeo" vira botão de ícone; o chip do usuário vira só o avatar. O conteúdo (`main`) ocupa o espaço liberado, com transição suave (desligada com `prefers-reduced-motion`).
- Guardar a escolha em `localStorage` (chave `arara.menu`), com valor padrão expandido; tolerar `localStorage` indisponível.
- **Dar ênfase à página atual:** item ativo com fundo da cor da frente (`data-frente`), barra lateral de 3–4 px, texto em negrito e `aria-current="page"`; os demais ficam mais discretos. No modo recolhido, o ativo continua inconfundível.
- Em telas ≤ 760 px, o comportamento atual se mantém (ou vira gaveta com o mesmo botão), sem estourar a largura da página: hoje o menu causa rolagem horizontal em tablet e celular, corrija isso.
- Teste (vitest) para a lógica de leitura/gravação do estado.

## Tarefa B: Configurações (grupo Biblioteca)
- Novo item no `NAV`: "Configurações" (ícone de engrenagem, novo em `Icones.tsx`), rota `#/configuracoes`, grupo "Biblioteca", sem `contrato`.
- Página `Configuracoes.tsx` com abas acessíveis (`role="tablist"`):
  1. **Pagamento:** plano e créditos atuais do usuário (`api.eu()` já traz `creditosVideo`, `frentes`, `quotaBytes`); botão para comprar mais, levando a `#/comprar` (fluxo Pix do Mercado Pago que já existe, ver `paginas/Comprar.tsx`). **Histórico de pagamentos e forma de pagamento salva não existem no backend**: mostre "Em breve" com explicação curta, sem dados inventados. Não crie rota na API.
  2. **Aparência:** tema **claro / escuro / automático** (segue `prefers-color-scheme`) e **cor de destaque** (4 a 6 paletas, incluindo a atual roxa `--marca: #6034e9`). Implementar trocando variáveis CSS em `:root` (`--marca`, `--fundo`, `--cartao`, `--tinta`, `--suave`, `--linha` etc., definidas no topo de `estilo.css`) via atributo `data-tema` e `data-destaque` no `<html>`, persistido em `localStorage` (`arara.tema`, `arara.destaque`) e aplicado antes da primeira renderização para não piscar. Pré-visualização ao vivo e botão "Restaurar padrão". Verifique contraste das paletas.
  3. **Conta:** atalho para `#/conta` (perfil e segurança).
- O editor de vídeo tem tema escuro próprio; não o altere. Exponha os tokens de tema com nomes estáveis (documente no cabeçalho de `web/src/tema.ts`) para o Claude ligar o editor a eles depois.

## Entrega
Resumo curto com: arquivos alterados, o que ficou "em breve" por falta de backend, capturas ou descrição das três larguras, e resultado de `tsc` e `vitest`.
