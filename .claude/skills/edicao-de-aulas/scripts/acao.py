"""Sugere o trecho de AÇÃO (mais movimento) dentro de uma pausa longa de processo.

uso: acao.py <bruto> ini-fim [ini-fim ...] [--janela 3]
Para cada pausa imprime o movimento por segundo (diferença média entre quadros, 0-100) e a janela de
`janela` s com mais movimento — candidata a "manter_trechos". Confira na folha de contato: movimento
alto também pode ser a mão saindo do quadro.
"""
import sys, subprocess
import numpy as np
args = [a for a in sys.argv[2:] if not a.startswith("--")]
jan = 3.0
if "--janela" in sys.argv: jan = float(sys.argv[sys.argv.index("--janela") + 1]); args = [a for a in args if a != str(sys.argv[sys.argv.index("--janela") + 1])]
W, H, F = 160, 90, 10
for g in args:
    a, b = map(float, g.split("-"))
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", sys.argv[1],
                          "-vf", f"fps={F},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    if len(fr) < 2: print(g, "curto"); continue
    m = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    m = np.concatenate([[m[0]], m])
    k = int(jan * F)
    if len(m) > k:
        c = np.convolve(m, np.ones(k), "valid"); i = int(c.argmax())
        best = (a + i / F, a + (i + k) / F)
    else:
        best = (a, b)
    seg = [m[j:j + F].mean() for j in range(0, len(m), F)]
    print(f"{g}: melhor janela {best[0]:.2f}-{best[1]:.2f} | por s: " + " ".join(f"{v:.0f}" for v in seg))
