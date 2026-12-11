# Termos de uso dos componentes da esteira (conferido em 2026-12-10)

Resumo: tudo o que a esteira usa hoje é de código aberto e permite uso comercial dos vídeos gerados.
Há **um risco residual** (licença dos voicepacks do Kokoro) e **duas pendências de plataforma** para a
frente de publicação (rótulo de IA e identificação de publicidade). Isto é um levantamento técnico,
não parecer jurídico.

## Componentes

| Componente | Licença | Uso comercial do vídeo | Observação |
|---|---|---|---|
| Kokoro-82M (pesos do modelo, hexgrad) | Apache-2.0 | Sim | O cartão do modelo cita uso em produção e em APIs comerciais e diz que o treino usou só áudio permissivo ou sem proteção autoral. |
| Voicepacks do Kokoro (`pm_santa`, `pf_dora`, `pm_alex`) | Sem licença própria declarada | Provável (presume-se Apache-2.0, como o repositório) | **Risco residual:** não há declaração explícita por voz. Se surgir licença própria, revisar. Não imitamos voz de pessoa real. |
| kokoro-onnx (thewh1teagle) | MIT | Sim | `kokoro-v1.0.onnx` e `voices-v1.0.bin` vêm do release `model-files-v1.1`, que é um **reempacotamento de terceiros** dos pesos oficiais. Conferir o SHA-256 contra o release ao reinstalar. |
| espeak-ng + phonemizer-fork | GPL-3.0 | Sim | A GPL rege a distribuição do **programa**. A seção 2 da GPL-3.0 diz que a saída só é coberta se ela mesma for uma obra coberta, e áudio sintetizado não é. Não redistribuímos o espeak-ng. |
| Noto Sans (legendas) | SIL OFL 1.1 | Sim | Pode ser embutida e renderizada; não vender a fonte isolada. |
| Blender 5.2 | GPL-2.0+ | Sim | A licença não se aplica às imagens renderizadas nem aos `.blend` de cena feitos por nós. |
| FFmpeg (build Fedora, libopenh264) | LGPL/GPL; OpenH264 BSD-2 com licença de patente da Cisco | Sim | O vídeo H.264 gerado é nosso. A licença de patente do binário OpenH264 é da Cisco. |
| FilmCraft 0.21.1 | MIT / Apache-2.0 | Sim | Roda local; nada enviado à nuvem. |
| ArtCraft Studio | MIT / Apache-2.0 (código) | — | **Não usado**: os modelos são de nuvem e pagos (exigiria autorização). |
| Efeitos sonoros | Sintetizados pela própria esteira (`audio.sfx`) | Sim | Sem banco de sons de terceiros. |
| Ativos 3D (`blender/acervo`) | Procedurais, feitos aqui | Sim | Sem modelos baixados; objetos genéricos e sem marca. |

## Pendências de plataforma (frente de publicação; não é desta esteira)

1. **Rótulo de conteúdo gerado ou alterado por IA.** TikTok e YouTube exigem o rótulo para
   conteúdo *realista* que possa enganar. Animação cartoon com narrador sintético provavelmente não
   exige, mas é recomendável marcar no TikTok, porque a voz é sintética. Decidir na publicação.
2. **Publicidade e afiliado.** O CONAR e as regras de cada plataforma pedem identificação clara de
   conteúdo publicitário ou de afiliado ("#publi", ferramenta de conteúdo de marca). O roteiro e as
   legendas não afirmam preço, disponibilidade nem benefícios sem fonte (`AFIRMACAO_SEM_FONTE`).
3. **Palavrão.** Fica bipado e mascarado na legenda. Confira as diretrizes de cada plataforma sobre
   linguagem e monetização.

## Fontes consultadas

- https://huggingface.co/hexgrad/Kokoro-82M (cartão do modelo, licença Apache-2.0)
- https://github.com/thewh1teagle/kokoro-onnx (LICENSE MIT; releases `model-files-v1.1`)
- https://github.com/espeak-ng/espeak-ng (COPYING, GPL-3.0) e https://www.gnu.org/licenses/gpl-3.0.html §2
- https://github.com/notofonts (OFL 1.1)
- https://www.blender.org/about/license/ (FAQ: as renderizações são do usuário)
- https://github.com/storytold/filmcraft (LICENSE-MIT, LICENSE-APACHE)
