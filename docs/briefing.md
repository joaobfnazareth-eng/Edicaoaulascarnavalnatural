# Briefing: edição das aulas do curso Carnaval Natural (Escola Corpo Botânico)

## 1. Objetivo

Editar as gravações brutas do mini curso **Carnaval Natural** e entregar **um MP4 final por aula**, pronto para subir na plataforma. Uma aula pode exigir juntar partes de arquivos diferentes, e um arquivo pode conter mais de uma aula.

A edição tem que ficar natural: parecer uma gravação bem conduzida, não uma colagem de cortes. **Não cortar só porque detectou silêncio.**

## 2. Materiais

- **Vídeos brutos (Google Drive):** https://drive.google.com/drive/folders/1tnFIIAPU0WMjq_tVDyE9gMKxiJt0oQbg
  Baixe para uma pasta local, por exemplo `~/carnaval-natural/brutos/`, e trabalhe sempre em cópias.
- **Roteiro (Notion):** https://app.notion.com/p/Carnaval-Natural-3f70fed8ef5580e0adbfdc0b8649f820
  Use a seção "Roteiro aulas". **Atenção:** o roteiro "Roteiro em módulos" é de outro curso (Meus Primeiros Cosméticos Naturais) e **não deve ser usado**. Se você não tiver acesso ao Notion, peça para eu exportar a página em Markdown e colocar na pasta.

### Arquivos na pasta (nomes automáticos do iPhone, a ordem não diz nada)

| Arquivo | Tamanho |
|---|---|
| 384FA130-30A4-4516-85DB-8246A3BB212B.MP4 | 132 MB |
| B042602F-42A8-4566-8509-F0646BE18746.MP4 | 339 MB |
| F93DCE5C-F6EF-4542-8B5E-668A2BF07143.MP4 | 379 MB |
| 0CE79673-112C-47E4-BD6D-27242E2EDFF6.MP4 | 564 MB |
| F1AB16F0-733B-46B6-BDEA-883767F477A4.MP4 | 683 MB |
| E9F338EE-704B-46D7-8C62-A37F6259D6CB.MP4 | 1,17 GB |

### Aulas esperadas (11 em vídeo)

**Módulo 1 – Preparação**
1. Introdução
2. Como tirar o melhor proveito do curso
3. Utensílios e matérias-primas

**Módulo 2 – Mão na massa**
4. Pigmentos: de onde vêm as cores e o brilho?
5. Como ler as fórmulas
6. Bioglitter
7. Sombra multifuncional
8. Iluminador corporal líquido
9. Gloss

**Módulo 3 – Finalização**
10. Cuidados, armazenamento e validade
11. Próximos passos

(O "Grupo de WhatsApp para dúvidas" está no roteiro, mas não é vídeo.)

São 6 arquivos para 11 aulas, então alguns arquivos devem ter várias aulas seguidas. Identifique pelo conteúdo da fala comparado com o roteiro.

## 3. Critérios editoriais (obrigatórios)

Prioridades, em ordem:
1. Conteúdo e precisão.
2. Naturalidade.
3. Remover erros e repetições acidentais.
4. Ritmo.
5. Qualidade de áudio e imagem.

- **Frases refeitas:** quando eu erro, paro e repito a frase. Mantenha **só a última versão** e remova a tentativa anterior e a pausa entre as duas.
- **Pausas:** remova pausas longas e momentos de espera. Mantenha pausas curtas naturais e respirações. Não cole uma fala na outra.
- **Repetições:** remova as acidentais (erro, frase interrompida, tentativa refeita). Mantenha as didáticas (reforço intencional de um conceito).
- **Demonstrações práticas** (pesar, misturar, banho-maria, espalhar o bioglitter): muitas vezes não têm fala. Não corte esses trechos por estarem em silêncio. Encurte só esperas claramente mortas e sinalize para mim.
- **Conteúdo:** não resumir, não reescrever, não mudar a ordem lógica, não remover informação técnica e não inventar nada.
- **Na dúvida, preserve o trecho e registre** para eu aprovar.

## 4. Fluxo técnico sugerido

1. **Inventário:** rode `ffprobe` em cada arquivo para ver duração, codec, resolução, fps e se o fps é variável.
2. **Transcrição:** use `faster-whisper` ou `whisper.cpp` em português, com **marcação de tempo por palavra**. O modelo `medium` ou `large-v3` é o mais indicado para PT-BR. Salve em JSON e SRT por arquivo.
3. **Mapeamento:** compare cada transcrição com o texto do roteiro e marque onde cada aula começa e termina, com timecodes. **Me mostre esse mapa antes de editar.**
4. **Detecção de candidatos a corte:**
   - Frases refeitas: trechos com texto muito parecido em sequência curta (n-gramas repetidos ou similaridade alta), separados por uma pausa. Mantenha o último.
   - Pausas: silêncios acima de ~1,2–1,5 s fora de demonstrações. Reduza para ~0,4–0,6 s em vez de zerar.
5. **Lista de cortes (EDL):** gere um JSON/CSV com início, fim, tipo (refeita / pausa / erro), justificativa e o texto removido.
6. **Render com ffmpeg:**
   - Deixe ~150–250 ms de folga antes e depois da fala em cada corte.
   - Faça crossfade de áudio curto (10–30 ms) em cada junção para não dar estalo.
   - Arquivos do iPhone costumam ser HEVC com fps variável. Converta para fps constante antes de cortar, para o áudio não sair de sincronia.
   - Saída: H.264 + AAC, mesma resolução do original, `-movflags +faststart`.
7. **Conferência:** assista ou escute as junções, confira que nenhuma informação do roteiro sumiu e compare a duração antes e depois.

## 5. Ordem de trabalho

1. **Etapa 1:** inventário e mapa arquivo → aula. Espere minha aprovação.
2. **Etapa 2: aula piloto.** Sugiro uma aula curta (o arquivo de 132 MB provavelmente é curto). Entregue o MP4, a EDL e a lista de dúvidas. Espere minha aprovação do nível de corte.
3. **Etapa 3:** demais aulas, seguindo o padrão aprovado.
4. **Etapa 4: entrega.**

## 6. Entrega

- Pasta `finais/`, com um MP4 por aula, nomeado assim:
  `M1-01_Introducao.mp4`, `M1-02_Como-tirar-o-melhor-proveito.mp4`, `M2-06_Bioglitter.mp4` etc.
- `cortes/`: a EDL de cada aula.
- `duvidas.md`: os trechos duvidosos, com arquivo, timecode, o que foi dito e a pergunta.
- Não sobrescreva nem apague os arquivos brutos.

## 7. Dificuldades encontradas até agora (no Claude em nuvem)

- **Sem acesso aos vídeos:** o conector do Google Drive só lista arquivos e lê arquivos pequenos. Ele não baixa vídeos de 130 MB a 1,2 GB. O ambiente em nuvem também é bloqueado para downloads diretos do Drive. Por isso **nenhum vídeo foi assistido ainda**, e as durações são desconhecidas.
- **Sem transcrição:** os modelos de transcrição (Hugging Face / OpenAI) também estavam bloqueados no ambiente em nuvem. Rodando localmente no Claude Code, isso deve funcionar. Instale o `faster-whisper` ou o `whisper.cpp`.
- **Roteiro errado no briefing original:** o primeiro link do Notion era do curso Meus Primeiros Cosméticos Naturais. O roteiro correto é o do link acima.
- **Estrutura diferente do esperado:** 6 arquivos para 11 aulas. O trabalho envolve **separar** aulas dentro dos arquivos, além de juntar partes.
- **Mapeamento ainda não feito:** depende de transcrever os vídeos primeiro.

**Regra principal:** manter a última versão das frases corrigidas, remover pausas e erros desnecessários, e preservar a naturalidade e a integridade das explicações.
