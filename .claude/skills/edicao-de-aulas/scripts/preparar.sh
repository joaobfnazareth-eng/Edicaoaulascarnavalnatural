#!/usr/bin/env bash
# uso: preparar.sh <raiz_do_projeto> <codigo_curto> <arquivo_bruto>
# Extrai áudio 16 kHz, detecta regiões de fala e transcreve cada região separadamente.
# Saídas: audio/<nome>.wav, cortes/<codigo>_fala.json, transcricoes/<codigo>_regioes.json
set -euo pipefail
R="$1"; C="$2"; SRC="$3"; S="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$R"/{audio,cortes,transcricoes,configs,finais,tmp}
N="$(basename "${SRC%.*}")"
[ -f "$R/audio/$N.wav" ] || ffmpeg -v error -y -i "$SRC" -vn -ac 1 -ar 16000 -c:a pcm_s16le "$R/audio/$N.wav"
python3 "$S/fala.py" "$R/audio/$N.wav" "$R/cortes/${C}_fala.json" > "$R/cortes/${C}_fala.txt"
python3 "$S/por_regiao.py" "$R/audio/$N.wav" "$R/cortes/${C}_fala.json" "$R/transcricoes/${C}_regioes.json"
python3 "$S/refeitas.py" "$R/transcricoes/${C}_regioes.json" > "$R/transcricoes/${C}_refeitas.txt"
echo "OK $C -> $R/transcricoes/${C}_refeitas.txt"
