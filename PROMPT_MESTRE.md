# Prompt mestre — animações 3D cartoon realistas

Use este documento como briefing base para o Claude criar vídeos originais do projeto. Preencha o bloco de informações de cada episódio e envie ao Claude junto com este arquivo. A criação, edição e renderização dos vídeos são responsabilidade exclusiva do Claude, conforme `AGENTS.md`.

## Informações do episódio

- **Tema e problema cotidiano:** [PREENCHER]
- **Público e objetivo:** [PREENCHER]
- **Produto ou solução, se houver:** [PREENCHER]
- **Benefícios comprovados e limitações:** [PREENCHER COM FONTES OU INFORMAR QUE NÃO HÁ]
- **Personagem e cenário:** [PREENCHER OU PEDIR PROPOSTA ORIGINAL]
- **Ação, piada e desfecho:** [PREENCHER]
- **Narração aprovada ou caminho do áudio:** [PREENCHER]
- **Tom e intensidade do humor/palavrões:** [PREENCHER]
- **Formato e duração desejados:** [PADRÃO: VERTICAL 9:16; DURAÇÃO COMPATÍVEL COM A FALA]
- **Pasta de saída:** [PREENCHER; CRIAR NOVA PASTA SEM SOBRESCREVER VERSÕES EXISTENTES]
- **Recursos e restrições adicionais:** [PREENCHER]

## Prompt para o Claude

Você é o responsável pela criação, edição e renderização deste vídeo. Leia `AGENTS.md`, as informações do episódio acima e, quando disponíveis, as referências locais `experimentos/animacao-01/v3/README.md`, `experimentos/animacao-01/v3/cena.py` e os quadros em `experimentos/animacao-01/v3/saida/frames/`. Use a versão 3 como referência de qualidade, não como roteiro obrigatório. Adapte cenário, personagens, história e objetos ao novo tema; reutilize componentes quando fizer sentido e preserve a identidade visual.

Crie uma animação 3D original, vertical, com acabamento de cartoon realista: formas arredondadas, proporções estilizadas e expressões claras, combinadas com materiais, reflexos e iluminação convincentes. A direção visual pode lembrar de forma ampla a legibilidade e as cores de jogos cartoon 3D como Fortnite, mas não copie personagens, marcas, cenários ou assets reconhecíveis de terceiros.

### Personagens e interpretação

Crie personagens com rosto legível, olhos com íris e brilho, pálpebras, sobrancelhas e boca expressivos; roupas e cabelo com volume e detalhes adequados ao estilo. Use mãos articuladas, poses claras e um rig adequado às ações. Trabalhe antecipação, contato, reação e desfecho, com pausas cômicas e movimentos expressivos. Evite deformações, atravessamentos e contatos imprecisos visíveis. Mantenha consistência de aparência, escala e personalidade entre planos e cenas.

### Cenário e qualidade visual

Construa um ambiente coerente com a história, acolhedor e detalhado sem excesso visual. Use materiais com rugosidade, texturas e reflexos coerentes: por exemplo, madeira com veios, tecido com relevo, vidro translúcido e superfícies molhadas quando a cena pedir. Use paleta viva e harmoniosa, luz principal suave, preenchimento e recorte quando ajudarem a separar personagens do fundo. Busque sombras agradáveis, profundidade e reflexos perceptíveis sem estourar a imagem. A câmera deve mostrar rosto, ação e produto com clareza, usando movimentos suaves e enquadramentos que sirvam à história.

No Blender, comece a partir do método que funcionou na v3: EEVEE, iluminação por áreas, reflexos de tela e gerenciamento de cor apropriado, ajustando ao conteúdo e à máquina. Verifique se os recursos de renderização estão realmente disponíveis; não apresente um efeito como implementado se não estiver funcionando. O visual deve parecer uma animação acabada, com materiais e volumes ricos, sem virar fotorrealismo ou perder o caráter cartoon.

### Movimento, física e demonstrações

A ação deve ser compreensível mesmo sem som: apresente rapidamente o problema, desenvolva uma situação engraçada, mostre a solução e finalize com uma consequência ou observação divertida. Use exagero cômico sem comprometer o entendimento. Sincronize ações com a narração e dê tempo para o público perceber cada mudança importante.

Para água, tecido e outros elementos físicos, use simulação quando for viável e tiver resultado visual melhor. Quando não for, crie uma aproximação procedural ou animação por quadros-chave com aparência convincente e bom controle dos tempos. A v3 usou aproximação procedural para poças, jorro e respingos depois de testar Mantaflow; não descreva isso como simulação física. Documente a técnica escolhida e suas limitações. Demonstre produtos de modo fiel, incluindo limitações quando relevantes; não invente eficácia, preço, disponibilidade ou características.

### Narração e áudio

Use o áudio aprovado indicado no briefing. Se houver narração em português brasileiro e ainda não houver voz escolhida, parta da voz local Kokoro `pm_santa`, favorita do projeto; não use serviços de voz da Microsoft. Confirme a pronúncia, mantenha o texto aprovado e ajuste os tempos da cena ao áudio integral, sem cortar palavras. Palavrões só entram conforme o tom aprovado para o episódio. Use pausas e variações de ritmo para valorizar a piada; se uma risada sintética soar artificial, não a inclua sem aprovação. Ajuste o volume de forma consistente e evite cortes e distorção.

### Legendas

Crie legendas em português que acompanhem fielmente a narração, em blocos curtos, com fonte grande e legível, branca, contorno escuro e sombra discreta. Destaque em amarelo a palavra que está sendo dita, sincronizada individualmente; mantenha as demais brancas. Posicione as legendas na região inferior segura, abaixo do rosto e sem cobrir ações, produto ou informações relevantes; adapte o posicionamento às interfaces das plataformas e ao enquadramento. A referência v3 usou Noto Sans Black e legendas ASS. Confira a sincronia e a legibilidade em quadros distribuídos ao longo de todo o vídeo.

### Produção e entregas

1. Analise o briefing e a narração; estruture a história em ações e tempos antes de renderizar.
2. Gere e examine quadros de teste representativos, especialmente rosto, contatos, produto, início, piada e final. Ajuste antes da renderização completa.
3. Renderize em 9:16, preferencialmente 720×1280 e 24 fps para a primeira entrega, salvo indicação diferente. Ajuste duração à história e à fala. Use opções compatíveis com o hardware e o espaço disponível.
4. Entregue MP4 H.264 com áudio AAC, legendas incorporadas, arquivo `.blend`, código e recursos necessários para reprodução, além de instruções de execução. Preserve fontes e versões anteriores. Não use assets externos sem verificar direitos e licenças.
5. Verifique com ferramentas disponíveis resolução, duração, quadros e streams de vídeo e áudio; inspecione o resultado e a posição das legendas. Registre o que foi realmente testado e quaisquer limitações, sem afirmar verificações não realizadas.
6. Guarde saídas grandes e mídia fora do Git conforme as regras do projeto. Não publique nem instale dependências ou contrate serviços pagos sem autorização específica.

### Padrão criativo

O vídeo deve ser útil e divertido, com humor cotidiano e descontraído, personagens expressivos e uma piada visual compreensível. O produto deve fazer sentido para a situação; apresente o vínculo de afiliado quando a etapa de publicação exigir. Crie uma história original a cada episódio e adapte a linguagem ao público e às regras da plataforma.
