"""LOCALIZA (só aproximado) onde uma palavra termina/começa, transcrevendo o áudio cortado em pontos candidatos.

uso: testar_corte.py <audio16k.wav> <inicio> <fim1> [fim2 ...]          # testa fins: [inicio, fimN]
     testar_corte.py <audio16k.wav> --inicio <fim> <ini1> [ini2 ...]   # testa começos: [iniN, fim]
ATENÇÃO: o Whisper completa palavras truncadas ("compr..." vira "comprar"). Escolha o ÚLTIMO ponto antes de a
próxima palavra aparecer, num vale de energia, e confirme com --inicio que o trecho seguinte começa limpo.
"""
import sys, wave, numpy as np
from faster_whisper import WhisperModel
w = wave.open(sys.argv[1]); sr = w.getframerate()
a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
m = WhisperModel("large-v3", device="cpu", compute_type="int8", cpu_threads=4)
if sys.argv[2] == "--inicio":
    fim = float(sys.argv[3]); pares = [(float(x), fim) for x in sys.argv[4:]]
else:
    ini = float(sys.argv[2]); pares = [(ini, float(x)) for x in sys.argv[3:]]
for s, e in pares:
    seg, _ = m.transcribe(a[int(s * sr):int(e * sr)], language="pt", beam_size=5, without_timestamps=True,
                          condition_on_previous_text=False)
    print(f"{s:8.2f}-{e:8.2f} | {' '.join(x.text.strip() for x in seg)}", flush=True)
