"""Monta EDL e renderiza uma aula a partir de um arquivo de configuração JSON.

Config:
  fonte: caminho do bruto
  saida: nome do mp4 final
  falas: lista de [inicio, fim, rotulo_da_pausa_seguinte] (tempos de fala medidos no áudio)
         rotulos: "manter" (não mexe na pausa), "meio" (dentro da frase), "virgula", "frase"
  cabeca, cauda: folga antes da primeira / depois da última fala (s)
  remocoes: lista de {inicio, fim, tipo, justificativa, texto} para anotar a EDL
"""
import sys, json, csv, os, subprocess, wave
import numpy as np

FPS = 30
SR = 48000
SPF = SR // FPS            # amostras por quadro
ALVO = {"junta": 0.12, "lista": 0.20, "frase": 0.40}
LIMIAR_PAUSA = 1.0         # pausas até isso ficam como estão
PRE, POS = 0.20, 0.25      # folga mínima antes/depois da fala
XF = 0.020                 # crossfade de áudio em cada junção

TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")

def q(t):  # alinha ao quadro
    return int(round(t * FPS))

def montar_trechos(cfg):
    falas = cfg["falas"]
    trechos = []
    ini = falas[0][0] - cfg.get("cabeca", 0.25)
    for i, f in enumerate(falas):
        a, b, rot = f[0], f[1], f[2]
        pos_max = f[3] if len(f) > 3 else None  # corte exato no fim da fala (emenda no meio de tomada)
        if i == len(falas) - 1:
            trechos.append([ini, b + cfg.get("cauda", 0.8)])
            break
        na = falas[i + 1][0]
        gap = na - b
        contiguo = gap >= 0 and rot == "manter"
        if contiguo or (gap <= LIMIAR_PAUSA and gap >= 0 and rot != "corte"):
            continue  # mantém a pausa inteira, trecho segue
        alvo = ALVO[rot]
        if alvo < 0.3:          # mesma frase: emenda colada, folga mínima dos dois lados
            pos = alvo / 2
        else:
            pos = alvo * 0.55
        if pos_max is not None:
            pos = pos_max
        pre = max(0.05, alvo - pos)
        if gap >= 0:
            pos = min(pos, gap / 2 + 0.001)
            pre = min(pre, gap / 2)
        trechos.append([ini, b + pos])
        ini = na - pre
    # alinhar a quadros
    out = []
    for a, b in trechos:
        ka, kb = q(a), q(b)
        if kb > ka:
            out.append((ka, kb))
    return out

def edl(cfg, quadros, dur_fonte):
    keep = [(a / FPS, b / FPS) for a, b in quadros]
    rem = []
    prev = 0.0
    for a, b in keep:
        if a - prev > 0.001:
            rem.append((prev, a))
        prev = b
    if dur_fonte - prev > 0.001:
        rem.append((prev, dur_fonte))
    anot = cfg.get("remocoes", [])
    linhas = []
    for a, b in rem:
        ov = [x for x in anot if x["inicio"] < b and x["fim"] > a]
        if ov:
            tipo = "; ".join(sorted({x["tipo"] for x in ov}))
            just = " | ".join(x["justificativa"] for x in ov)
            texto = " | ".join(x.get("texto", "") for x in ov if x.get("texto"))
        else:
            tipo, just, texto = "pausa", f"pausa de {b-a:.2f}s encurtada (sem fala)", ""
            if a == 0.0: tipo, just = "inicio", "antes da primeira fala"
            if abs(b - dur_fonte) < 0.01: tipo, just = "fim", "depois da última fala"
        linhas.append({"inicio": round(a, 3), "fim": round(b, 3), "duracao": round(b - a, 3),
                       "inicio_tc": tc(a), "fim_tc": tc(b), "tipo": tipo,
                       "justificativa": just, "texto_removido": texto})
    return keep, linhas

def tc(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:06.3f}"

def audio(fonte, quadros, tmp):
    wav = os.path.join(tmp, "audio48.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", fonte, "-vn", "-ac", "2", "-ar", str(SR),
                    "-c:a", "pcm_s16le", wav], check=True)
    w = wave.open(wav)
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32).reshape(-1, 2)
    h = int(XF * SR / 2)
    total = sum((b - a) * SPF for a, b in quadros)
    out = np.zeros((total, 2), np.float32)
    ramp = np.linspace(0, 1, 2 * h, dtype=np.float32)[:, None]
    pos = 0
    for i, (a, b) in enumerate(quadros):
        sa, sb = a * SPF, b * SPF
        # estende h amostras para cada lado (crossfade centrado na junção)
        ea = max(0, sa - h) if i > 0 else sa
        eb = min(len(x), sb + h) if i < len(quadros) - 1 else sb
        seg = x[ea:eb].copy()
        if i > 0:
            seg[:2 * h] *= ramp[: len(seg[:2 * h])]
        if i < len(quadros) - 1:
            seg[-2 * h:] *= ramp[::-1][: len(seg[-2 * h:])]
        start = pos - (sa - ea)
        out[start:start + len(seg)] += seg
        pos += sb - sa
    # micro fade de 20 ms no começo e fim
    f = int(0.02 * SR)
    out[:f] *= np.linspace(0, 1, f)[:, None]
    out[-f:] *= np.linspace(1, 0, f)[:, None]
    o = os.path.join(tmp, "editado.wav")
    ww = wave.open(o, "w"); ww.setnchannels(2); ww.setsampwidth(2); ww.setframerate(SR)
    ww.writeframes(np.clip(out, -32768, 32767).astype(np.int16).tobytes()); ww.close()
    return o

def video(fonte, quadros, tmp):
    sel = "+".join(f"between(n,{a},{b-1})" for a, b in quadros)
    o = os.path.join(tmp, "video.mp4")
    vf = f"fps={FPS},select='{sel}',setpts=N/{FPS}/TB,{TONEMAP}"
    subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", "-i", fonte, "-an", "-vf", vf,
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
                    "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-colorspace", "bt709", "-r", str(FPS), o], check=True)
    return o

def main():
    cfg = json.load(open(sys.argv[1]))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    raiz = os.path.expanduser("~/carnaval-natural")
    fonte = os.path.join(raiz, cfg["fonte"])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", fonte]))
    quadros = montar_trechos(cfg)
    keep, linhas = edl(cfg, quadros, dur)
    nome = os.path.splitext(cfg["saida"])[0]
    json.dump({"fonte": cfg["fonte"], "duracao_fonte": round(dur, 3),
               "duracao_final": round(sum(b - a for a, b in keep), 3),
               "trechos_mantidos": [{"inicio": round(a, 3), "fim": round(b, 3),
                                     "inicio_tc": tc(a), "fim_tc": tc(b)} for a, b in keep],
               "remocoes": linhas}, open(os.path.join(raiz, "cortes", nome + ".edl.json"), "w"),
              ensure_ascii=False, indent=1)
    with open(os.path.join(raiz, "cortes", nome + ".edl.csv"), "w", newline="") as fh:
        wcsv = csv.DictWriter(fh, fieldnames=list(linhas[0].keys())); wcsv.writeheader(); wcsv.writerows(linhas)
    print(f"fonte {dur:.1f}s -> final {sum(b-a for a,b in keep):.1f}s em {len(keep)} trechos, {len(linhas)} remoções")
    if "--so-edl" in sys.argv:
        return
    tmp = os.path.join(raiz, "tmp", nome); os.makedirs(tmp, exist_ok=True)
    a = audio(fonte, quadros, tmp)
    v = video(fonte, quadros, tmp)
    final = os.path.join(raiz, "finais", cfg["saida"])
    af = "loudnorm=I=-16:TP=-1.5:LRA=11" if cfg.get("normalizar", True) else "anull"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", af, "-ar", str(SR), "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", final], check=True)
    print("OK", final)

if __name__ == "__main__":
    main()
