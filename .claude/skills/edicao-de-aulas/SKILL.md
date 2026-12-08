---
name: edicao-de-aulas
description: Edita gravações brutas de videoaulas (falando para a câmera, celular/iPhone) em aulas finais naturais — remove refeitas mantendo a última versão, encurta pausas, deixa os cortes justos na fala, endireita o quadro, converte HDR para SDR e normaliza o áudio, gerando MP4 + EDL + lista de dúvidas. Use sempre que o pedido envolver editar, cortar, limpar ou montar aulas, cursos, mini cursos, videoaulas, gravações de "talking head", tirar erros/repetições/gaguejos de vídeos falados, ou processar uma pasta de brutos de curso (Hotmart, Kiwify, YouTube etc.), mesmo que a pessoa não diga "skill" nem "edição".
---

# Edição de aulas

Transforma brutos de aula (uma pessoa falando para a câmera, com várias tentativas por frase) em um vídeo que soa
como se tivesse sido falado de uma vez. O padrão de qualidade veio de uma rodada real de ajustes com a cliente; as
lições estão em `references/criterios.md` — leia antes de decidir cortes.

## Princípios (por que cada um importa)

- **Natural, não "picotado".** O público percebe corte por respiração cortada, pausa irregular e pulo de imagem. Por
  isso os cortes são feitos *na fala* (início/fim reais da voz), não em silêncio detectado.
- **Última versão completa fica.** Quando a pessoa refaz uma frase, a última costuma ser a boa. Exceção: se a 1ª tem
  um pedaço que a última não tem, emende (começo da 1ª + resto da última) e registre em `duvidas.md`.
- **Não reescrever a aula.** Não resumir, não reordenar, não tirar informação técnica, não cortar demonstração em
  silêncio, manter repetições didáticas. Na dúvida, preserve e anote.
- **Nunca mexer nos brutos.** Tudo é gerado em pastas separadas.

## Estrutura do projeto

```
<raiz>/brutos/        originais (só leitura)
<raiz>/audio/         <nome_do_bruto>.wav 16 kHz mono (gerado)
<raiz>/transcricoes/  <cod>_regioes.json, <cod>_refeitas.txt
<raiz>/cortes/        <cod>_fala.json, EDLs (<Aula>.edl.json/.csv)
<raiz>/configs/       <Aula>.json  (decisões de edição)
<raiz>/finais/        MP4 entregues
<raiz>/duvidas.md     tudo que precisa de aprovação
```

Scripts em `scripts/` (desta skill). Dependências: ffmpeg com zscale, python3 + numpy, opencv-python,
faster-whisper (modelo `large-v3`, roda em CPU int8; o download precisa dos hosts do Hugging Face liberados).

## Fluxo

### 1. Inventário e mapa (pedir aprovação)
- `ffprobe` cada bruto: duração, resolução, fps, HDR (`color_transfer` = arib-std-b67/smpte2084).
- Identifique qual bruto é qual aula comparando a transcrição com o roteiro. Roteiros costumam ser aproximados:
  case pelo conteúdo, não pela letra. Apresente a tabela bruto → aula antes de editar.

### 2. Preparar cada bruto
```
scripts/preparar.sh <raiz> <cod> <raiz>/brutos/<arquivo>
```
Gera áudio 16 kHz, regiões de fala (`fala.py`, limiar relativo frouxo) e transcreve **cada região separadamente**
(`por_regiao.py`). Isso é essencial: transcrevendo o arquivo inteiro, o Whisper funde tentativas repetidas e as
refeitas somem. Em CPU de 4 núcleos leva ~0,5–1× a duração do bruto; rode em segundo plano e em lote.

`refeitas.py` lista as regiões numeradas, com a pausa antes de cada uma, marcando `[refeita de #k]` e
`<- provável descarte`. É uma sugestão: leia o texto e decida. Regiões "E aí"/"Obrigado" curtas são alucinação do
Whisper em ruído — ignore.

### 3. Escrever a config da aula
`configs/<Aula>.json`:
```json
{
 "fonte": "brutos/XXXX.MP4",
 "saida": "M1-02_Nome.mp4",
 "cabeca": 0.15, "cauda": 0.6,
 "rotacao": 2.0,
 "falas": [[26.82, 30.02, "manter"], [30.44, 34.10, "frase", 0.65], [108.0, 115.94, "junta"]],
 "sem_comprimir": [[400.0, 412.0]],
 "remocoes": [{"inicio": 76.4, "fim": 107.9, "tipo": "refeita", "justificativa": "3 versões anteriores; mantida a última", "texto": "São milhões..."}]
}
```
- `falas`: os trechos mantidos, em ordem, com tempos das regiões. O 3º campo descreve a junção **depois** da fala:
  - `"junta"` — mesma frase continua no próximo trecho → folga total ~0,08 s (sem respiro);
  - `"lista"` — itens de enumeração → ~0,12 s;
  - `"frase"` — fim de frase → ~0,14 s;
  - `"manter"` — mantém a pausa original inteira (use quando o próximo trecho é contínuo/respiro natural);
  - `"fim"` — última fala.
- 4º campo opcional = folga exata depois da fala, em segundos. Use `0.0` numa emenda no meio de uma tomada (o fim
  vira corte exato e não é reajustado) e ~`0.65` para segurar um sorriso/gesto (~0,5 s a mais que o normal).
- Pausas ≤ 1 s entre falas consecutivas mantidas ficam como estão; silêncios internos > 0,35 s viram ~0,18 s
  (`sem_comprimir` protege demonstrações em silêncio).
- **Pausas longas (> ~8 s) entre falas mantidas:** antes de cortar, olhe os quadros com
  `scripts/ver_pausas.sh <bruto> <raiz>/tmp/<cod> ini-fim ...`. Só preserve a pausa se ela estiver *fazendo* algo que
  o aluno precisa ver (pesar, misturar, aplicar). Mostrar um objeto que acabou de citar NÃO justifica segurar:
  a cliente achou 1,5 s depois de "vai ficar manchada" uma pausa grande demais — use o corte normal de frase
  (no máximo ~0,5 s a mais, como no sorriso). Olhando anotações, pensando, limpando as mãos → corte. Liste em
  `duvidas.md` com timecode do bruto.
- `remocoes` só anota a EDL (por quê saiu, texto removido).
- `rotacao`: rode `scripts/medir_rotacao.py <bruto>` e confira num quadro. Positivo = gira anti-horário (lado direito
  estava mais baixo). Abaixo de ~0,4° deixe 0. O script amplia o mínimo para não aparecer canto preto.
- **Emenda precisa no meio de uma tomada** (o ponto mais arriscado — a cliente pegou 3 palavras comidas):
  1. `scripts/trecho.py <wav16> ini-fim` dá o tempo aproximado de cada palavra (o Whisper erra 0–0,7 s).
  2. `scripts/fronteira.py <wav16> ini fim` mostra energia e formantes a cada 20 ms. O fim da palavra é onde
     começa a consoante da palavra seguinte, depois da última vogal. Uma queda de energia no meio da palavra é
     oclusiva interna ("t" de estru-tu-ra), não fim. Na dúvida, corte mais tarde, no começo da oclusão seguinte.
  3. **Não confie em transcrição para validar o ponto exato**: o Whisper completa palavras truncadas
     ("compr…" vira "comprar", "estru…" vira "estrutura") e normaliza emendas. `testar_corte.py` só serve para
     localizar a região, não para cravar.
  Prefira emendar onde há pausa real (silêncio ≥ 0,15 s) ou onde a fala recomeça igual.
- Abertura inteira gravada duas vezes (ela "reseta" e recomeça a aula): fica a última; anote a 1ª em `duvidas.md`
  com o que ela tinha de diferente.

### 4. Conferir a EDL e renderizar
```
python3 scripts/editar.py <raiz>/configs/<Aula>.json --so-edl   # só EDL: confira duração e cortes
python3 scripts/editar.py <raiz>/configs/<Aula>.json            # render final
```
O render (detalhes em `references/tecnico.md`):
- bordas de cada fala refinadas com limiar firme (voz real), alinhadas a quadro (1/30 s);
- áudio montado por amostra com crossfade de 20 ms em cada junção (sem estalo, sem mudar duração);
- vídeo: uma única decodificação selecionando quadros por número (sincronia exata), HDR→SDR (hable, BT.709)
  automático, rotação; cortes que removem ≥ 0,8 s ganham "corte macio" de 2 quadros, os demais são secos;
- loudnorm −16 LUFS, H.264 crf 18, AAC 192k, faststart.

### 5. Verificar antes de entregar
- Transcreva o final (`transcrever.py large-v3 <wav_do_final> <saida>`) e leia de ponta a ponta: frase cortada,
  palavra comida no fim ("fazendo" → "fazen"), refeita que sobrou, ordem errada.
- Para cada emenda `junta`/`0.0`, ouça ±2 s (`scripts/mapa_tempo.py <edl.json> <t_bruto>` converte tempos).
- **Cor:** o log do render diz `cor: HDR -> SDR …` — se disser SDR num bruto de iPhone, pare. Rode
  `scripts/conferir_cor.py <aula_aprovada.mp4> <final.mp4>` em toda aula nova (mesmo cenário = mesma saturação;
  final lavado/acinzentado = tone mapping não rodou). Olhe também 1 quadro: pele, nível do horizonte, bordas.
- Atualize `duvidas.md` com timecodes do **final** e do **bruto**.

### 6. Entrega
`finais/<Aula>.mp4`, `cortes/<Aula>.edl.csv/.json`, `duvidas.md`. Faça um piloto e espere aprovação antes do
lote; depois aplique a mesma régua às demais aulas, uma de cada vez, avisando ao fim de cada uma.

## Aula gravada em vários brutos ("partes")
Muitas aulas vêm em vários arquivos (apresentação, utensílios, pesagem, mistura, fechamento, demonstração no dia
seguinte). Na config, use `"partes": [{...}, {...}]`: cada parte tem `fonte`, `falas` e opcionalmente `rotacao`,
`cabeca`, `cauda`, `hdr`, `sem_comprimir`, `remocoes`, `manter_trechos`; o que faltar herda do topo. O render faz
cada parte em `tmp/<aula>/parteNN`, concatena, e normaliza o áudio uma vez só. A EDL ganha a coluna `fonte`.
**Meça a rotação por enquadramento** (mesa, selfie, bancada mudam entre brutos).

**Processos (mãos trabalhando, ela fora de quadro):** "corte os processos junto com as falas" — fala sobre o
processo fica, e a ação em silêncio que o aluno precisa ver (pesar, derreter, mexer, envasar) entra como
`manter_trechos: [[ini, fim]]` (vira trecho mantido sem compressão de silêncio). Use `scripts/acao.py <bruto>
ini-fim --janela 3` para achar onde há movimento de verdade e encurtar esperas paradas (fogo, esfriando) para a
janela mais ativa de ~3–6 s. Andar até a câmera/desligar → corta.

### Integridade (downloads lentos podem faltar pedaços)
- Ordene os brutos por data de criação e liste **lacunas na numeração** (IMG_4644, 4645…): podem ser a pesagem ou o
  fechamento que não subiu. Confira se a aula tem começo (apresentação) e fim (frase de fechamento).
- Mesmo bruto em duas pastas (hash/duração iguais) → baixe uma vez; confira pelo conteúdo a qual aula pertence.
- Refeita **entre arquivos** (a mesma fala gravada inteira em 2 brutos seguidos) → fica o último.
- Um bruto pode servir duas aulas (complemento de uma + início de outra): use partes com recorte por tempo.
- Bruto que começa no meio de frase → anote, pode estar faltando o início.
Tudo isso vai para `duvidas.md`.

## Legendas
Plataformas como a Hotmart geram legenda automática; só faça se pedirem. `scripts/legendar.py` gera SRT/VTT a partir
da transcrição do final + um texto revisado (uma frase por linha), com 2 linhas × 42 caracteres e quebras em
fronteiras naturais.

**Legenda só nos processos (pedido aprovado):** quando ela não aparece e está mostrando o processo.
1. `scripts/sem_rosto.py <final.mp4> <sem_rosto.json>` (YuNet, `modelos/yunet.onnx`; OpenCV 5 não tem Haar) dá os
   intervalos sem rosto.
2. Transcreva o final, escreva o texto revisado só dessas falas, `legendar.py` → SRT.
3. `scripts/legenda_processos.py <final_sem_legenda.mp4> <srt> <sem_rosto.json> <saida.mp4> 11 380` queima
   (libass, DejaVu Sans 11 em PlayResY 288 = pequena) só as legendas que caem ≥50% em trecho sem rosto, e limita o
   bitrate para o arquivo caber em 380 MB (limite de envio no chat ~400 MiB). Guarde a versão sem legenda.

## Entrega por Drive / chat
- O conector do Google Drive não sobe vídeo (recusa até ~50 MB): mande pelo chat (≤ 400 MiB) e peça para a
  pessoa subir; texto (`duvidas.md`) sobe pelo conector.
- Aula nova vai primeiro para aprovação; só depois para a pasta "aulas editadas".
