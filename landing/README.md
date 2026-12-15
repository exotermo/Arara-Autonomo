# Landing da Arara

Requer Node.js 24 ou superior. O servidor de prévia usa Python 3. Não há dependências npm para instalar.

```sh
cd landing
npm test
npm run build
npm run preview
```

Abra http://127.0.0.1:4173/. Repita o build após mudanças. O Node remove as anotações de TypeScript no build e pode emitir um aviso experimental. Não há verificação estática de tipos nessa etapa.

Sirva somente `dist/` na raiz do domínio. Gere em diretório limpo para evitar manter mídias antigas. O build produz HTML completo, CSS, módulos JS, robots.txt e sitemap.xml. A fonte Plus Jakarta Sans é local, sob licença OFL em `public/jakarta-LICENSE.txt`.

## Edição

- Em `src/config.ts`, troque DOMINIO, nome, e-mail, URLs, opções e prazo de retenção. Confira o endereço do encarregado e o domínio HTTPS antes de publicar. A constante de retenção informa o prazo na página. A exclusão efetiva depende do backend.
- Em `src/page.mjs`, edite textos, perguntas, políticas, metadados e estrutura. Em `src/style.css`, ajuste o visual. Os textos inseridos no template devem ser confiáveis e próprios para HTML.
- A esteira do Claude fornece `public/demo.mp4` vertical e as legendas em português em `public/demo.vtt`. Rode o build novamente. Sem MP4 aparece a claquete estática. Verifique as legendas antes de publicar. Não versione o vídeo.
- Mantenha `launched` falso até a liberação e a implementação de `/pedido`. Quando verdadeiro, o primeiro selo muda para Disponível e a seção de preço aponta para o pedido. As outras frentes continuam em breve. O checkout é externo à landing.

## Integração e testes

`src/form.ts` controla o diálogo. `src/waitlist.ts` valida e envia JSON a POST /api/v1/waitlist no mesmo domínio. Combine com a API os valores de frente `roteiro`, `postagem` e `itens`. O contrato pressupõe sucesso em 2xx sem redirecionamento ou HTML. A prévia estática não implementa a rota. Em erro, os campos permanecem na memória até recarregar a página. Não há armazenamento local nem analytics.

`test.mjs` cobre configuração, validação, consentimento, honeypot, corpo da requisição e falha HTTP. Para conferir no navegador, abra cada cartão, confirme a opção selecionada e tente enviar sem consentimento. Depois simule 503 e 201 e verifique a preservação dos campos e a confirmação. Teste também Tab, Escape, zoom e a largura de 320 px.

## Pendências antes da publicação

- Busque `<!-- REVISAR COM ADVOGADO -->` em `src/page.mjs` para revisar os rascunhos de reembolso, privacidade e termos. Defina titularidade e licença do vídeo e ajuste a FAQ. Confirme identificação do controlador, retenção da lista e bases legais.
- O TODO em `src/page.mjs` trata de treinamento de modelos. Confira contratos, salvaguardas internacionais, criptografia e descarte com os operadores antes de liberar o serviço.
- Implemente a rota com validação e proteção contra abuso no servidor. O honeypot do navegador é apenas uma primeira barreira.
- Valide a prévia Open Graph no domínio final. Algumas redes exigem imagem raster no lugar do SVG. Repita o Lighthouse com o vídeo e o servidor definitivos.
