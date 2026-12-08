"""Queima legenda pequena SÓ nos trechos sem rosto (processo/mãos).

uso: legenda_processos.py <final_sem_legenda.mp4> <legenda.srt> <sem_rosto.json> <saida.mp4> [fonte=11] [limite_mb=380]
limite_mb: teto de tamanho do arquivo (o envio pelo chat aceita até 400 MiB) — vira -maxrate no x264.
Mantém a cue se >= 50% dela cai num trecho sem rosto (cortada às bordas do trecho, mínimo 0,8 s).
Estilo: branco, contorno preto fino, sombra leve, margem inferior pequena. PlayResY 288 → fonte 11 ≈ 41 px em 1080p.
Grava também <saida>.ass para conferência.
"""
import sys, re, json, subprocess
src, srt, sj, out = sys.argv[1:5]
fs = int(sys.argv[5]) if len(sys.argv) > 5 else 11
lim = float(sys.argv[6]) if len(sys.argv) > 6 else 380
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]))
vmax = max(1.5, lim * 8 / dur - 0.25)   # Mbit/s para o vídeo (desconta ~0,2 do áudio)
seg = json.load(open(sj))["sem_rosto"]

def ts(s):
    h, m, r = s.split(":"); sec, ms = r.split(","); return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
def ass_t(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60; return f"{h}:{m:02d}:{s:05.2f}"
cues = []
for bl in re.split(r"\n\s*\n", open(srt, encoding="utf-8").read().strip()):
    ln = bl.strip().splitlines()
    if len(ln) < 3: continue
    a, b = [ts(x.strip()) for x in ln[1].split("-->")]
    cues.append((a, b, "\\N".join(ln[2:])))
ev = []
for a, b, t in cues:
    for s0, s1 in seg:
        ov = min(b, s1) - max(a, s0)
        if ov >= 0.5 * (b - a) or ov >= 1.5:
            a2, b2 = max(a, s0 - 0.3), min(b, s1 + 0.3)
            if b2 - a2 >= 0.8: ev.append((a2, b2, t))
            break
cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 512
PlayResY: 288
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{fs},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,0.8,0.4,2,20,20,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ass = out.rsplit(".", 1)[0] + ".ass"
with open(ass, "w", encoding="utf-8") as f:
    f.write(cab)
    for a, b, t in ev: f.write(f"Dialogue: 0,{ass_t(a)},{ass_t(b)},Default,,0,0,0,,{t}\n")
print(f"{len(ev)} legendas em trechos sem rosto -> {ass}")
if not ev:
    ev = []
vf = []
esc = ass.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src] + (["-vf", f"ass='{esc}'"] if ev else []) +
               ["-c:v", "libx264", "-crf", "18", "-maxrate", f"{vmax:.2f}M", "-bufsize", f"{2*vmax:.2f}M",
                "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out], check=True)
print("OK", out)
