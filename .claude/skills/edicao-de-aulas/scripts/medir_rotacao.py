"""Mede a inclinação do quadro por linhas quase horizontais (prateleiras, mesa, rodapé).

uso: medir_rotacao.py <video> [n_quadros=6]
Saída: inclinação medida e o valor sugerido para cfg["rotacao"] (graus; + = girar anti-horário).
Confira sempre olhando um quadro: linhas de perspectiva (laterais da mesa) enganam.
"""
import sys, subprocess, tempfile, os, json
import numpy as np, cv2

src = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]))
tmp = tempfile.mkdtemp()
angs, pesos = [], []
for k in range(n):
    t = dur * (k + 1) / (n + 1); f = os.path.join(tmp, f"{k}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1",
                    "-vf", "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable,zscale=t=bt709:m=bt709:r=tv,format=yuv420p", f],
                   check=False)
    if not os.path.exists(f):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", f], check=True)
    g = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(g, 50, 150)
    L = cv2.HoughLinesP(e, 1, np.pi / 1800, 120, minLineLength=g.shape[1] // 6, maxLineGap=8)
    if L is None: continue
    for x1, y1, x2, y2 in L.reshape(-1, 4):
        a = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        if abs(a) < 6:   # só quase-horizontais
            angs.append(a); pesos.append(np.hypot(x2 - x1, y2 - y1))
if not angs:
    print("nenhuma linha horizontal encontrada; avalie no olho"); sys.exit(1)
angs, pesos = np.array(angs), np.array(pesos)
o = np.argsort(angs); c = np.cumsum(pesos[o]); med = angs[o][np.searchsorted(c, c[-1] / 2)]
# ângulo positivo em coordenadas de imagem (y para baixo) = lado direito mais baixo
print(json.dumps({"linhas": int(len(angs)), "inclinacao_graus": round(float(med), 2),
                  "lado_mais_baixo": "direito" if med > 0 else "esquerdo",
                  "rotacao_sugerida": round(float(med), 1) if abs(med) >= 0.4 else 0}))
