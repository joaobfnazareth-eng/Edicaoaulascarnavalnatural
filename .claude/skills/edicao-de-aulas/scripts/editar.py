"""Monta EDL e renderiza uma aula a partir de um arquivo de configuração JSON.

Config:
  fonte: caminho do bruto
  saida: nome do mp4 final
  falas: lista de [inicio, fim, rotulo_da_pausa_seguinte] (tempos de fala medidos no áudio)
         rotulos: "manter" (não mexe na pausa), "meio" (dentro da frase), "virgula", "frase"
  cabeca, cauda: folga antes da primeira / depois da última fala (s)
  remocoes: lista de {inicio, fim, tipo, justificativa, texto} para anotar a EDL
  partes: (opcional) aula montada de vários brutos, em ordem: [{fonte, falas, rotacao?, ...}, ...];
          cada parte herda cabeca/cauda/rotacao/hdr/sem_comprimir do topo. Junção entre partes = corte seco.
  manter_trechos: (opcional, por parte) [[ini, fim], ...] mantidos inteiros, sem compressão de silêncio
          (processo em silêncio que o aluno precisa ver). Entram na ordem do tempo junto com as falas.
"""
import sys, json, csv, os, subprocess, wave
import numpy as np

FPS = 30
SR = 48000
SPF = SR // FPS            # amostras por quadro
ALVO = {"junta": 0.08, "lista": 0.12, "frase": 0.14}
LIMIAR_PAUSA = 1.0         # pausas até isso ficam como estão
PRE, POS = 0.20, 0.25      # folga mínima antes/depois da fala
XF = 0.020                 # crossfade de áudio em cada junção
PAUSA_INTERNA_MAX = 0.35   # silêncio entre falas dentro de um trecho acima disso é comprimido
PAUSA_INTERNA = 0.18       # ... para este valor
SALTO_MIN = 0.8            # corte que remove pelo menos isso (s) ganha dissolve de vídeo
DISSOLVE = 2               # quadros de dissolve (2 = ~0,07 s, "corte macio"), centrado na junção

def eh_hdr(fonte):
    # default=nw=1:nk=1 evita a vírgula final que o csv acrescenta quando há side data (Dolby Vision)
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=color_transfer,pix_fmt", "-of", "default=nw=1:nk=1", fonte]).decode()
    campos = [x.strip(" ,") for x in out.split()]
    hdr = any(x in ("arib-std-b67", "smpte2084") for x in campos)
    if not hdr and any("10le" in x for x in campos):
        print("AVISO: vídeo 10 bits sem marcação HDR reconhecida — confira a cor (use cfg 'hdr': true se estiver lavado)")
    return hdr

TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")

def q(t):  # alinha ao quadro
    return int(round(t * FPS))

def refinar(falas, wav16, frac=0.45):
    """Recalcula início/fim de cada fala com limiar firme (onde a voz começa/termina de fato)."""
    w = wave.open(wav16); sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    hop = int(sr * 0.01); n = len(a) // hop
    db = 20 * np.log10(np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9)
    floor, p95 = np.percentile(db, 10), np.percentile(db, 95)
    on = db > floor + (p95 - floor) * frac
    out = []
    for f in falas:
        A, B = f[0], f[1]
        ia, ib = max(0, int((A - 0.1) * 100)), min(int((B + 0.1) * 100), n)
        idx = np.where(on[ia:ib])[0]
        g = list(f)
        if len(f) > 4 and f[4] == "silencio":
            out.append(g); continue
        if len(idx):
            g[0] = max(A - 0.1, (ia + idx[0]) / 100)
            if len(f) <= 3:   # fim marcado à mão (corte exato) não é mexido
                g[1] = min(B + 0.1, (ia + idx[-1] + 1) / 100)
        out.append(g)
    return out

def montar_trechos(cfg, wav16=None):
    falas = refinar(cfg["falas"], wav16) if wav16 else cfg["falas"]
    trechos = []
    ini = max(0.0, falas[0][0] - cfg.get("cabeca", 0.25))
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
        pos = alvo * 0.55
        if pos_max is not None:
            pos = pos_max
        pre = max(0.04, alvo - pos)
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

def comprimir(cfg, quadros, wav16):
    """Encurta silêncios longos entre falas dentro de cada trecho mantido."""
    w = wave.open(wav16); sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    hop = int(sr * 0.01); n = len(a) // hop
    db = 20 * np.log10(np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9)
    floor, p95 = np.percentile(db, 10), np.percentile(db, 95)
    fala = db > floor + (p95 - floor) * 0.50
    proteger = cfg.get("sem_comprimir", [])
    out = []
    for ka, kb in quadros:
        ta, tb = ka / FPS, kb / FPS
        ia, ib = int(ta * 100), min(int(tb * 100), n)
        idx = np.where(fala[ia:ib])[0]
        if len(idx) == 0:
            out.append((ka, kb)); continue
        primeira, ultima = ia + idx[0], ia + idx[-1]
        cur = ka
        i = primeira
        while i < ultima:
            if not fala[i]:
                j = i
                while j < ultima and not fala[j]: j += 1
                s0, s1 = i / 100, j / 100
                if s1 - s0 > PAUSA_INTERNA_MAX and not any(p[0] < s1 and p[1] > s0 for p in proteger):
                    fim = q(s0 + PAUSA_INTERNA * 0.55); ini = q(s1 - PAUSA_INTERNA * 0.45)
                    if fim > cur and ini > fim:
                        out.append((cur, fim)); cur = ini
                i = j
            else:
                i += 1
        out.append((cur, kb))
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
            just = " | ".join(x.get("justificativa", x["tipo"]) for x in ov)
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

def rotacao(cfg):
    """Endireita o quadro: cfg["rotacao"] em graus, positivo = gira no sentido anti-horário.
    Amplia o mínimo necessário para não aparecer canto preto."""
    import math
    g = cfg.get("rotacao", 0)
    if not g:
        return ""
    t = math.radians(abs(g)); z = math.cos(t) + 16 / 9 * math.sin(t)
    return (f",rotate={-g}*PI/180:ow=iw:oh=ih:c=black,scale=trunc(iw*{z:.4f}/2)*2:trunc(ih*{z:.4f}/2)*2:flags=lanczos,"
            f"crop={cfg.get('largura', 1920)}:{cfg.get('altura', 1080)},format=yuv420p")

def video(fonte, quadros, tmp, cfg):
    """Renderiza cada trecho (com quadros extras de folga) e junta com dissolve curto nos saltos."""
    D = cfg.get("dissolve", DISSOLVE); h = D // 2
    n = len(quadros)
    dis = [False] + [((quadros[i][0] - quadros[i - 1][1]) / FPS >= SALTO_MIN) and D > 0 and
                     (quadros[i][1] - quadros[i][0]) > 3 * D and (quadros[i - 1][1] - quadros[i - 1][0]) > 3 * D
                     for i in range(1, n)]
    # passo 1: uma única decodificação, seleção por número de quadro (sincronia exata com o áudio)
    ext, off = [], 0
    for i, (a, b) in enumerate(quadros):
        ea = a - (h if dis[i] else 0)
        eb = b + (h if i + 1 < n and dis[i + 1] else 0)
        ext.append((ea, eb, off)); off += eb - ea
    hdr = cfg.get("hdr", eh_hdr(fonte))
    print(f"cor: {'HDR -> SDR (tone mapping hable/BT.709)' if hdr else 'SDR, sem tone mapping'}")
    sel = "+".join(f"between(n,{ea},{eb-1})" for ea, eb, _ in ext)
    inter = os.path.join(tmp, "intermediario.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", "-i", fonte, "-an",
                    "-vf", f"fps={FPS},select='{sel}',setpts=N/{FPS}/TB,{TONEMAP if hdr else 'format=yuv420p'}{rotacao(cfg)}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-g", "1",
                    "-video_track_timescale", str(FPS), inter], check=True)
    # passo 2: cada trecho lido do intermediário (todo quadro é quadro-chave -> corte exato)
    segs, args, fc = [], [], []
    for i, (ea, eb, o0) in enumerate(ext):
        args += ["-ss", f"{(o0 - 0.25) / FPS:.6f}" if o0 > 0 else "0", "-i", inter]
        fc.append(f"[{i}:v]trim=end_frame={eb - ea},settb=1/{FPS},setpts=N/{FPS}/TB,format=yuv420p[s{i}]")
        segs.append((inter, eb - ea))
    cur, cur_len = "s0", segs[0][1]
    for i in range(1, n):
        out = f"c{i}"
        if dis[i]:
            fc.append(f"[{cur}][s{i}]xfade=transition=fade:duration={D / FPS:.6f}:offset={(cur_len - D) / FPS:.6f},settb=1/{FPS}[{out}]")
            cur_len += segs[i][1] - D
        else:
            fc.append(f"[{cur}][s{i}]concat=n=2:v=1:a=0,settb=1/{FPS}[{out}]")
            cur_len += segs[i][1]
        cur = out
    o = os.path.join(tmp, "video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", *args, "-filter_complex", ";".join(fc),
                    "-map", f"[{cur}]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
                    "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-colorspace", "bt709", "-r", str(FPS), o], check=True)
    print(f"video: {cur_len} quadros, {sum(dis)} dissolves")
    return o

HERDA = ("cabeca", "cauda", "rotacao", "hdr", "dissolve", "largura", "altura", "sem_comprimir", "remocoes")

def partes_da_cfg(cfg):
    """Uma aula pode juntar vários brutos: cfg["partes"] = [{fonte, falas, ...}, ...] em ordem.
    Cada parte herda cabeca/cauda/rotacao/hdr... do topo, salvo se definir o seu (ex.: close de
    processo com "rotacao": 0). Sem "partes", a própria cfg é a única parte."""
    if "partes" not in cfg:
        return [cfg]
    out = []
    for p in cfg["partes"]:
        q_ = {k: cfg[k] for k in HERDA if k in cfg}
        q_.update(p)
        out.append(q_)
    return out

def preparar_parte(p, raiz):
    fonte = os.path.join(raiz, p["fonte"])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", fonte]))
    wav16 = os.path.join(raiz, "audio", os.path.splitext(os.path.basename(p["fonte"]))[0] + ".wav")
    if p.get("manter_trechos"):
        p = dict(p)
        extra = [[a, b, "frase", 0.0, "silencio"] for a, b in p["manter_trechos"]]
        p["falas"] = sorted(list(p.get("falas", [])) + extra, key=lambda f: f[0])
        p["sem_comprimir"] = list(p.get("sem_comprimir", [])) + [list(x) for x in p["manter_trechos"]]
    quadros = montar_trechos(p, wav16)
    quadros = comprimir(p, quadros, wav16)
    keep, linhas = edl(p, quadros, dur)
    return fonte, dur, quadros, keep, linhas

def main():
    cfg = json.load(open(sys.argv[1]))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    # raiz do projeto: cfg["raiz"] ou a pasta acima de configs/
    raiz = cfg.get("raiz") or os.path.dirname(base)
    nome = os.path.splitext(cfg["saida"])[0]
    partes = partes_da_cfg(cfg)
    prep = [preparar_parte(p, raiz) for p in partes]
    linhas_tot, mantidos, t_final = [], [], 0.0
    for p, (fonte, dur, quadros, keep, linhas) in zip(partes, prep):
        for l in linhas:
            l2 = {"fonte": p["fonte"]}; l2.update(l); linhas_tot.append(l2)
        for a, b in keep:
            mantidos.append({"fonte": p["fonte"], "inicio": round(a, 3), "fim": round(b, 3),
                             "inicio_tc": tc(a), "fim_tc": tc(b), "no_final": tc(t_final)})
            t_final += b - a
        print(f"{p['fonte']}: {dur:.1f}s -> {sum(b-a for a,b in keep):.1f}s em {len(keep)} trechos")
    dur_fontes = sum(x[1] for x in prep)
    json.dump({"fontes": [p["fonte"] for p in partes], "duracao_fonte": round(dur_fontes, 3),
               "duracao_final": round(t_final, 3), "trechos_mantidos": mantidos,
               "remocoes": linhas_tot}, open(os.path.join(raiz, "cortes", nome + ".edl.json"), "w"),
              ensure_ascii=False, indent=1)
    with open(os.path.join(raiz, "cortes", nome + ".edl.csv"), "w", newline="") as fh:
        wcsv = csv.DictWriter(fh, fieldnames=list(linhas_tot[0].keys())); wcsv.writeheader(); wcsv.writerows(linhas_tot)
    print(f"total: fontes {dur_fontes:.1f}s -> final {t_final:.1f}s ({len(mantidos)} trechos, {len(linhas_tot)} remoções)")
    if "--so-edl" in sys.argv:
        return
    tmp = os.path.join(raiz, "tmp", nome); os.makedirs(tmp, exist_ok=True)
    auds, vids = [], []
    for k, (p, (fonte, dur, quadros, keep, linhas)) in enumerate(zip(partes, prep)):
        tk = os.path.join(tmp, f"parte{k:02d}") if len(partes) > 1 else tmp
        os.makedirs(tk, exist_ok=True)
        auds.append(audio(fonte, quadros, tk))
        vids.append(video(fonte, quadros, tk, p))
    if len(partes) > 1:
        lst = os.path.join(tmp, "partes.txt")
        open(lst, "w").write("".join(f"file '{v}'\n" for v in vids))
        v = os.path.join(tmp, "video_total.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", v], check=True)
        xs = []
        for a_ in auds:
            w = wave.open(a_); xs.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))
        a = os.path.join(tmp, "editado_total.wav")
        ww = wave.open(a, "w"); ww.setnchannels(2); ww.setsampwidth(2); ww.setframerate(SR)
        ww.writeframes(np.concatenate(xs).tobytes()); ww.close()
    else:
        a, v = auds[0], vids[0]
    final = os.path.join(raiz, "finais", cfg["saida"])
    af = "loudnorm=I=-16:TP=-1.5:LRA=11" if cfg.get("normalizar", True) else "anull"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", af, "-ar", str(SR), "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", final], check=True)
    print("OK", final)

if __name__ == "__main__":
    main()
