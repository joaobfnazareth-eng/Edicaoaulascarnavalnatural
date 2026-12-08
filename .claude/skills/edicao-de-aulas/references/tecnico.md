# Detalhes técnicos do render (`scripts/editar.py`)

Constantes (topo do arquivo): `FPS=30`, `ALVO={"junta":0.08,"lista":0.12,"frase":0.14}`, `LIMIAR_PAUSA=1.0`,
`XF=0.020`, `PAUSA_INTERNA_MAX=0.35`, `PAUSA_INTERNA=0.18`, `SALTO_MIN=0.8`, `DISSOLVE=2`.

1. **refinar** — para cada fala, acha o primeiro/último bloco de 10 ms acima de `piso + (p95 − piso)·0,45` dentro de
   ±0,1 s. Falas com 4º campo não têm o fim mexido.
2. **montar_trechos** — junta falas consecutivas com pausa ≤ 1 s (ou `manter`) num trecho; nos demais casos corta com
   folga `pos = alvo·0,55` depois e `pre = max(0,04, alvo − pos)` antes. Alinha tudo a quadros.
3. **comprimir** — dentro de cada trecho, silêncios > 0,35 s (limiar 0,50) viram 0,18 s, exceto em `sem_comprimir`.
4. **edl** — grava faixas removidas com tipo, justificativa e texto (das `remocoes`).
5. **audio** — extrai 48 kHz estéreo e monta por amostra (1600 amostras/quadro), crossfade centrado de 20 ms em cada
   junção, fade de 20 ms nas pontas.
6. **video** — passo 1: `fps=30,select=between(n,a,b)+…,setpts=N/30/TB`, tone mapping
   (`zscale=t=linear:npl=100 … tonemap=hable … bt709`) se HDR, rotação (`rotate` + `scale` z = cos + 16/9·sin + `crop`),
   tudo para um intermediário all-intra (`-g 1`, crf 12). Passo 2: cada trecho lido com `-ss` + `trim` e unido com
   `xfade` (2 quadros, só em saltos ≥ 0,8 s) ou `concat`, `settb=1/30` após cada união. H.264 crf 18, BT.709.
7. **main** — `loudnorm=I=-16:TP=-1.5:LRA=11`, AAC 192k, `+faststart`.

Config opcional: `raiz`, `hdr` (força true/false), `largura`/`altura` (padrão 1920×1080), `dissolve`,
`normalizar` (false desliga loudnorm).

Verificação de sincronia (se mexer no render): exporte quadros do final por número e compare com os do bruto nos
mesmos índices mapeados pela EDL; o deslocamento esperado é 0.

## Partes, processos e lote
- `partes`: chaves herdadas do topo = `HERDA` em `editar.py` (cabeca, cauda, rotacao, hdr, dissolve, largura,
  altura, sem_comprimir, remocoes). `manter_trechos` vira fala `[a, b, "frase", 0.0, "silencio"]` + `sem_comprimir`
  (o refino de borda pula essas). Concat das partes: demuxer `concat` com cópia + áudio por numpy, depois loudnorm.
- Tempos começando em 0 são limitados a ≥ 0 (refinar/montar_trechos).
- **ffmpeg dentro de `while read`** consome o stdin do laço (o lote para no 1º arquivo): use `-nostdin` e
  `< /dev/null`.
- CPU de 4 núcleos: ~0,3× tempo real por render (15 min de aula ≈ 50 min); rode 2 renders juntos no máximo.
- Download do Drive por curl: `https://drive.usercontent.google.com/download?id=<ID>&export=download&confirm=t`.
- `legenda_processos.py`: `maxrate = limite_MB·8/duração − 0,25` Mbit/s, bufsize 2×, crf 18; o `.ass` fica ao lado
  da saída.
- **Fila de renders:** não espere outro render com `while pgrep -f "editar.py X"`: o próprio `bash -c` contém esse
  texto e o laço nunca termina. Encadeie com `&&` num único script, ou espere pelo PID (`wait`/`tail --pid`).
