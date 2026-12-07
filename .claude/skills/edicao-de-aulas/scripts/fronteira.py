"""Mostra energia e formantes (F1, F2) a cada 20 ms para achar onde uma palavra termina de verdade.

uso: fronteira.py <audio16k.wav> <ini> <fim>
Como ler:
- Oclusivas (p, t, k, b, d, g) = queda funda de energia (dB baixo) por 20–60 ms. Uma queda dentro da palavra
  (o "t" de "estru-tu-ra") NÃO é o fim dela.
- Vogais: "a" F1 alto (600–900) e F2 ~1100–1500; "e/é/i" F2 alto (1800–2500); "o/u" F2 baixo (800–1100).
- O fim da palavra é o começo da consoante da palavra SEGUINTE (ex.: a oclusão do "k" de "que"),
  depois da última vogal dela. Corte ali.
Exemplo real: "estrutura | que" -> 583.96 era o "t" (corte errado, comeu "-tura"); "u" 584.00–584.12,
"ra" 584.14–584.34, oclusão do "k" 584.36 -> corte certo em 584.35.
"""
import sys, wave, numpy as np
w = wave.open(sys.argv[1]); sr = w.getframerate()
a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
hop = sr // 100; db = 20 * np.log10(np.sqrt(np.mean(a[:len(a) // hop * hop].reshape(-1, hop) ** 2, axis=1)) + 1e-9)
fl = np.percentile(db, 10)
def formantes(t):
    x = a[int(t * sr):int((t + 0.025) * sr)]
    if len(x) < 50: return []
    x = np.append(x[0], x[1:] - 0.97 * x[:-1]) * np.hamming(len(x))
    r = np.correlate(x, x, "full")[len(x) - 1:len(x) + 13]
    A = np.array([[r[abs(i - j)] for j in range(12)] for i in range(12)])
    c = np.concatenate([[1], np.linalg.solve(A + 1e-9 * np.eye(12), -r[1:13])])
    f = sorted(np.angle([q for q in np.roots(c) if np.imag(q) > 0]) * sr / (2 * np.pi))
    return [int(v) for v in f if 200 < v < 3500][:2]
for t in np.arange(float(sys.argv[2]), float(sys.argv[3]), 0.02):
    d = db[int(t * 100)] - fl
    print(f"{t:8.2f}  dB {d:4.0f} {'#' * max(0, int(d / 4)):<16} F1/F2 {formantes(t)}")
