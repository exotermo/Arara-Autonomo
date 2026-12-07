# Revisão: YouTube, IA e licença do Lumi

Consulta às fontes oficiais: 07/12/2026. As regras e a elegibilidade precisam ser verificadas novamente antes da produção. Esta análise não substitui a leitura dos termos aplicáveis ao caso.

## Criação e publicação de vídeos

- [x] Revisar a [divulgação de conteúdo sintético do YouTube](https://support.google.com/youtube/answer/14328491): cenas sintéticas realistas que não ocorreram, alterações relevantes de eventos reais ou uma pessoa real aparentemente dizendo/fazendo algo que não fez exigem declaração. Animações claramente fantasiosas normalmente não exigem essa declaração apenas por serem animação. Avaliar cada vídeo, incluindo voz e música, e registrar a decisão; a ficha traz situações específicas adicionais. A divulgação em si não impede monetização automaticamente.
- [x] Revisar [monetização e conteúdo inautêntico](https://support.google.com/youtube/answer/1311392): conteúdo repetitivo ou produzido em massa sem valor original pode tornar o canal inelegível. Transformação criativa não substitui autorização de direitos autorais. A revisão considera o canal como um todo.
- [x] Revisar [linguagem e anúncios](https://support.google.com/youtube/answer/6162278): palavrões no começo ou ao longo da maior parte do vídeo podem prejudicar anúncios; palavrões fortes em título ou thumbnail podem impedir anúncios. O resultado depende do contexto e das regras vigentes.
- [x] Revisar [promoção paga](https://support.google.com/youtube/answer/154235): sinalizar no YouTube quando o conteúdo se enquadrar como promoção paga, patrocínio ou endosso segundo as regras aplicáveis. Divulgar claramente a relação de afiliado e verificar as regras específicas do programa e da legislação; não presumir que todo link isolado tenha automaticamente o mesmo enquadramento de patrocínio.
- [ ] Adicionar na aprovação humana os campos: declaração de conteúdo sintético, justificativa, promoção paga, divulgação de afiliado, palavrões e revisão de direitos de voz, música, modelos e imagens. Claude continua responsável pela produção do vídeo.
- [ ] Garantir variedade e contribuição criativa substancial em cada vídeo; validar título, thumbnail, descrição, promessa do produto e adequação ao público antes de publicar.
- [ ] Validar canal, requisitos de monetização e direitos dos recursos. Comissões de afiliado e receita do Programa de Parcerias do YouTube são coisas distintas.

## YouTube Data API e Lumi

- [x] Revisar [políticas para desenvolvedores](https://developers.google.com/youtube/terms/developer-policies): dados públicos não autorizados devem ser apagados ou atualizados em até 30 dias e conservados somente pelo tempo necessário. Pode haver exigências específicas adicionais para dados autorizados e exclusão. Incluir banco, arquivos, backups e mensagens do Pombo/WhatsApp na análise de retenção.
- [x] Revisar [política adicional para métricas derivadas](https://developers.google.com/youtube/terms/derived-metrics-policy) e [histórico oficial](https://developers.google.com/youtube/terms/revision-history): como regra geral, há proibição de criar métricas que substituam ou modifiquem dados da API. Exceções e armazenamento estatístico ampliado dependem de requisitos, incluindo auditoria, pedido explícito e aceitação para casos de analytics; não presumir elegibilidade. A pontuação de presença existente e a análise/classificação pelo Lumi precisam de avaliação específica antes de operação real; o fato de serem hipóteses não garante conformidade.
- [ ] Revisar os caminhos exatos de classificação, pontuação, prompt, armazenamento e compartilhamento para decidir se o uso pretendido é permitido ou exige autorização; até conclusão, não operar o fluxo com dados reais do YouTube em produção. Não presumir que enviar dados ao Lumi local ou ao Pombo seja automaticamente permitido.
- [ ] Implementar expiração e exclusão/atualização verificáveis, incluindo relatórios locais e tratamento de mensagens e backups; testar falhas e comprovar efetividade.
- [ ] Identificar e avaliar requisitos aplicáveis de privacidade, segurança, divulgação, revogação e remoção para o cliente da API e os dados processados.

## Licença e procedência do modelo

- [x] Conferir a [ficha do CEIA/UFG Lumi 4B](https://huggingface.co/ceia-research/lumi-4b) e a [conversão GGUF instalada](https://huggingface.co/HyperScale/lumi-4b-GGUF). Em 07/12/2026, não foi encontrada licença explícita do modelo original que confirme o uso comercial. Pesos disponíveis publicamente não são, por si só, prova dos direitos concedidos.
- [x] Registrar procedência, revisão e SHA-256 da conversão no [guia Lumi](lumi.md). O modelo deriva do Nemotron; isso não substitui os termos específicos do Lumi e da conversão.
- [ ] Obter licença publicada ou autorização escrita dos titulares do Lumi que cubra explicitamente uso comercial, pesos, saídas e conversão quantizada; conferir condições e guardar referência/versionamento. Confirmar termos do modelo base e da conversão aplicáveis. Não presumir proibição definitiva nem autorização comercial enquanto pendente.
- [ ] Se não houver confirmação, escolher outro modelo com licença comercial verificável e validar qualidade em português antes da operação comercial.

## Próxima implementação proposta

1. Implementar uma política de retenção testável para todos os locais sob controle do projeto e inventariar os que dependem do Pombo/WhatsApp.
2. Revisar e ajustar a classificação e pontuação antes de usar dados reais do YouTube em produção; requer decisão informada a partir dos termos e, se aplicável, autorização.
3. Acrescentar os campos de revisão editorial e de direitos à aprovação. Testar com dados fictícios e Pombo simulado antes de validar o WhatsApp real.
