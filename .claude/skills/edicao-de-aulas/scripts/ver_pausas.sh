#!/usr/bin/env bash
# Folha de contato (1 quadro a cada 1,5 s) das pausas longas, para ver se há demonstração em silêncio.
# uso: ver_pausas.sh <bruto> <pasta_saida> ini-fim [ini-fim ...]
set -euo pipefail
SRC="$1"; OUT="$2"; shift 2; mkdir -p "$OUT"
for g in "$@"; do
  a=${g%-*}; b=${g#*-}; d=$(python3 -c "print(max(0.5,$b-$a))")
  ffmpeg -v error -y -ss "$a" -t "$d" -i "$SRC" -vf "fps=1/1.5,scale=384:-2,tile=5x2" -frames:v 1 "$OUT/pausa_$a.jpg"
  echo "$OUT/pausa_$a.jpg"
done
