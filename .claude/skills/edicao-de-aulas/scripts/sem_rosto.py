"""Acha os trechos do vídeo em que o rosto NÃO aparece (mãos/processo em close).

uso: sem_rosto.py <video> <saida.json> [fps_amostra=2] [min_dur=1.5]
Saída: {"sem_rosto": [[ini, fim], ...], "amostras": [[t, 0/1], ...]}
Detecção: YuNet (cv2.FaceDetectorYN; OpenCV 5 não tem Haar). Modelo: env YUNET ou
<raiz>/modelos/yunet.onnx — baixe de huggingface.co/opencv/face_detection_yunet (face_detection_yunet_2023mar.onnx); suaviza com mediana de 5 amostras e
descarta trechos menores que min_dur. Confira sempre com ver_pausas.sh/quadros — mão na frente do rosto
ou rosto de lado pode dar falso "sem rosto".
"""
import sys, os, json, subprocess
import numpy as np, cv2

src, out = sys.argv[1], sys.argv[2]
fps = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
min_dur = float(sys.argv[4]) if len(sys.argv) > 4 else 1.5
W, H = 480, 270
modelo = os.environ.get("YUNET") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(src))), "modelos", "yunet.onnx")
cmd = ["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
det = cv2.FaceDetectorYN.create(modelo, "", (W, H), 0.6, 0.3, 50)
tem = []
while True:
    b = p.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    _, f = det.detect(np.frombuffer(b, np.uint8).reshape(H, W, 3).copy())
    tem.append(1 if f is not None and len(f) else 0)
p.wait()
a = np.array(tem)
if len(a) >= 5:
    pad = np.pad(a, 2, mode="edge")
    a = np.array([int(np.median(pad[i:i + 5])) for i in range(len(a))])
seg, ini = [], None
for i, v in enumerate(a):
    t = i / fps
    if v == 0 and ini is None: ini = t
    if v == 1 and ini is not None:
        if t - ini >= min_dur: seg.append([round(ini, 2), round(t, 2)])
        ini = None
if ini is not None and len(a) / fps - ini >= min_dur: seg.append([round(ini, 2), round(len(a) / fps, 2)])
json.dump({"sem_rosto": seg, "amostras": [[round(i / fps, 2), int(v)] for i, v in enumerate(a)]}, open(out, "w"))
tot = sum(b - a_ for a_, b in seg)
print(f"{len(seg)} trechos sem rosto, {tot:.1f}s de {len(a)/fps:.1f}s")
for s in seg: print(f"  {s[0]:7.2f}-{s[1]:7.2f}")
