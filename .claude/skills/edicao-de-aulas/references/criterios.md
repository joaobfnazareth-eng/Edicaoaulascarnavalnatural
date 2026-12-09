# Critérios aprendidos com a cliente (piloto Carnaval Natural, M1-01)

Cada item é uma reclamação real e o ajuste que resolveu. Use como régua.

| Feedback | Causa | O que ficou valendo |
|---|---|---|
| "Os cortes parecem cortes, não continuidade" | Pedaços da mesma frase separados por pausa de fim de frase | Mesma frase = junção `junta` (~0,08 s total), sem respiro entre os pedaços |
| "Ainda tem pulos; o tempo entre falas está longo" | Folgas de 0,25 s + pausas originais longas | Alvos curtos (junta 0,08 / lista 0,12 / frase 0,14 s) e compressão de silêncios internos > 0,35 s para 0,18 s |
| "O corte depois do sorriso está bruto" | Corte logo após a última palavra, no meio de uma expressão | Segurar ~0,5 s a mais em sorrisos/gestos de fechamento (4º campo ≈ 0,65) |
| "Zooms ficaram ruins" | Zoom alternado (punch-in) para disfarçar jump cut | **Sem zoom.** Corte direto |
| "O dissolve ficou estranho, mais seco" | Dissolve de 6 quadros | Corte macio de 2 quadros, só quando o corte remove ≥ 0,8 s |
| "Início e fim de cada trecho com muito espaço" | Bordas pelo limiar frouxo de detecção | Refinar bordas com limiar firme (frac 0,45) — corte justo na voz |
| "Cortou o final de 'fazendo'" | Emenda com folga 0 colocada cedo demais (cauda da palavra é fraca) | Em emendas exatas, posicionar o fim pelo decaimento da energia, ouvindo; conferir toda palavra final de emenda |
| "Está um pouco torto" | Celular inclinado ~2° | Medir por prateleiras/mesa (`medir_rotacao.py`) e corrigir com zoom mínimo |
| "Faltou o ajuste de cor que você fez no primeiro" | Detecção de HDR falhou (ffprobe em csv devolve "arib-std-b67," com vírgula quando há Dolby Vision) e o tone mapping não rodou: imagem lavada | Detecção corrigida, log `cor:` no render e `conferir_cor.py` contra a aula aprovada antes de entregar |
| "Cortou 'comprar' no final" (M2-05) | Ponto de emenda escolhido pelo 1º corte em que o Whisper "lia" a palavra inteira — ele completa palavras truncadas | Cortar no último ponto antes da próxima palavra, no vale de energia após a vogal final; conferir o áudio logo depois do corte |
| "Ficou muito tempo no 'vai ficar manchada…', pausa grande" (M1-03) | Segurei 1,5 s mostrando a esponja | Mostrar objeto não justifica pausa; só preservar silêncio com ação didática; seguras de no máximo ~0,5 s |
| "Cortando a palavra 'estrutura'" (M2-04) | Corte na queda de energia do "t" interno, validado por transcrição (que completa a palavra) | Fronteira por formantes/oclusivas (`fronteira.py`); transcrição não valida ponto exato |
| (legendas) "A Hotmart tem legenda automática" | — | Legenda só se pedirem |
| "Quando não estou aparecendo e sim mostrando processos, quero legenda, pequena" | — | Legenda queimada só nos trechos sem rosto, fonte 11 (`legenda_processos.py`) |
| "Corte os processos junto com as falas" | — | Ação didática em silêncio entra (`manter_trechos`), espera parada é encurtada para a janela mais ativa |
| "Fique atento se estiver faltando alguma parte" | Downloads lentos | Checar lacunas de numeração, abertura e fechamento; anotar em `duvidas.md` |

## Decisões editoriais padrão (aprovadas)
- Fala final sussurrada fora do conteúdo ("Vamos lá." indo desligar) sai.
- Várias versões de uma frase: fica a última completa, mesmo que uma anterior use outra palavra; diferença de
  conteúdo vai para `duvidas.md`.
- Palavra trocada sem outra tomada (ex.: "formas" no lugar de "fórmulas") fica como foi dita e é anotada.
- Áudio normalizado a −16 LUFS; HDR do iPhone convertido para SDR.

## Armadilhas técnicas
- Nunca confie em detecção automática sem conferir o resultado contra a referência aprovada: a cor errou em 5 aulas por um detalhe de parsing.
- Whisper no arquivo inteiro funde refeitas → sempre transcrever por região.
- Whisper adianta os tempos de palavra ~0,35–0,5 s → nunca cortar pelo tempo do Whisper sem conferir a energia.
- Buscar (`-ss`) trecho a trecho num bruto VFR do iPhone desalinha 1–2 quadros → decodificação única + seleção
  por número de quadro.
- Depois de `concat`, normalizar timebase (`settb=1/30`) antes de `xfade`.
- Editar a config com Python/json, não sed (o JSON é reformatado e o sed falha calado).

## Rodada 2 (M2-07 a M3-11)
- "No 14:25 a frase está duplicada": a tomada terminava em "…opcional o uso de…" e a seguinte recomeçava em "O uso de óleo essencial". **Toda junção `junta` entre regiões precisa de conferência: o fim da 1ª repete o começo da 2ª?** Se repete, corte a 1ª antes das palavras repetidas (na pausa, com `fronteira.py`).
- Reenquadrar (zoom fixo para centralizar a pessoa e cortar prateleira): testado e **recusado**, porque "fica mais bonita a prateleira no fundo" e "mudou muito pouco". Mantenha o quadro original (só a rotação).
- Corrigir só um trecho de uma aula longa: renderize só a parte afetada (config com aquela parte), iguale o volume ao trecho antigo (`ebur128`) e emende na versão sem legenda, depois queime a legenda de novo. Leva ~35 min em vez de ~2 h.
- Pesagem: "é uma parte que entra em todos os cosméticos" e não estava no roteiro. **Toda aula de cosmético tem apresentação → pesagem → processo → resultado.** Se faltar a pesagem, procure o bruto (lacuna de numeração) antes de entregar.
- Para encaixar uma parte que chegou depois: renderize só as partes novas, emende na versão sem legenda **no quadro exato** da junção (confira com diferença de quadros, que deve dar ~0) e desloque as legendas seguintes pela duração **do vídeo** novo (não do áudio).
- "Pular a glicerina" (M2-06): saiu a explicação inteira. Para achar a ação sem fala, procure a palavra na transcrição **e** olhe os quadros de cada adição na panela. Se o processo foi gravado duas vezes (dias diferentes), compare as duas: a última versão pode já não ter o ingrediente.
- Filtro de ruído do Whisper: descarte só as regiões que são **exatamente** "E aí"/"Obrigada". Frases reais que começam com "E aí…" estavam sumindo num grep mal feito.
- Vídeo vertical gravado pelo celular dentro de quadro 16:9 (faixas pretas) e SDR: use `"hdr": false` na parte e deixe as faixas.

### Cortar frase do meio (M2-06, promessa removida)
- Para tirar uma frase que só promete algo que não acontece, termine a fala anterior num fim de frase e emende na próxima fala mantida com `"frase", 0.0`. Fica natural se a frase anterior fecha o assunto.
- **Cuidado com a última sílaba antes da pausa:** uma queda de energia curta (~40 ms) dentro de "pron-ta" parecia o fim, e o "-ta" ficou de fora. Confira transcrevendo o pedaço isolado que vai de ~1 s antes até o ponto de corte, e depois até +0,3 s. Se a palavra só aparece inteira no 2º, o corte está cedo. O fim certo é logo antes da subida da próxima palavra.

### Arquivo faltando na sequência (M2-06, IMG_4632)
- Se a numeração dos brutos pula (4631 → 4633), desconfie que falta conteúdo, mesmo quando a fala parece fechar. A cliente pegou um "por fim, vou pesar a mica" sem nenhuma pesagem antes. Liste os buracos de numeração em `duvidas.md` já na 1ª entrega e pergunte se existem.
- Para encaixar um bruto no meio de uma aula pronta: renderize só a parte nova e ache o ponto de inserção pelo `no_final` da EDL. Na emenda, abra o arquivo antigo como **dois inputs** (o 2º com `-ss`), porque usar `[0:v]` duas vezes no `filter_complex` estoura a memória (exit 137). Depois junte as legendas com uma margem de ~0,1 s no ponto de corte, para a primeira legenda depois da emenda não ficar do lado errado.
