"""Compara a cor de um final com a aula de referência aprovada (mesmo cenário).

uso: conferir_cor.py <referencia.mp4> <final.mp4> [segundo=30]
Imagem lavada/acinzentada (saturação bem menor que a referência) = o tone mapping HDR->SDR não rodou.
"""
import sys, subprocess, numpy as np, cv2
def quadro(f, t):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(t), "-i", f, "-frames:v", "1",
                                   "-vf", "scale=320:180", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"])
    return np.frombuffer(raw, np.uint8).reshape(180, 320, 3)
t = float(sys.argv[3]) if len(sys.argv) > 3 else 30
r, f = quadro(sys.argv[1], t), quadro(sys.argv[2], t)
sat = lambda im: cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1].mean()
sr, sf = sat(r), sat(f)
print(f"saturação: referência {sr:.0f} | final {sf:.0f}  |  BGR médio ref {r.reshape(-1,3).mean(0).round(0)} final {f.reshape(-1,3).mean(0).round(0)}")
if sf < sr * 0.8:
    print("PROBLEMA: final bem menos saturado que a referência — provável tone mapping ausente"); sys.exit(1)
print("ok")
