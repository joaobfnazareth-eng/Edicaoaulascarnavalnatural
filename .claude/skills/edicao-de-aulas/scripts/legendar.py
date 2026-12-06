"""Gera legendas (.srt e .vtt) a partir do texto revisado + tempos por palavra do Whisper.

uso: legendar.py <transcricao_whisper.json> <texto_revisado.txt> <audio16k.wav> <saida_sem_extensao>
"""
import sys, json, re, wave, unicodedata, difflib
import numpy as np

MAX_LINHA = 42      # caracteres por linha
MAX_CUE = 80        # 2 linhas
MAX_DUR = 7.0
MIN_DUR = 1.0
FOLGA_FIM = 0.25    # legenda fica um pouco depois da última palavra (leitura)
GAP = 0.07          # intervalo mínimo entre legendas

def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", t)

wj, txt, wav, saida = sys.argv[1:5]
W = [(norm(w["word"]), w["start"], w["end"]) for s in json.load(open(wj))["segments"] for w in s["words"]]
W = [w for w in W if w[0]]
T = open(txt).read().split()
Tn = [norm(t) for t in T]

# alinhamento texto revisado <-> palavras do whisper
sm = difflib.SequenceMatcher(None, Tn, [w[0] for w in W], autojunk=False)
tempo = [None] * len(T)
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        for k in range(i2 - i1):
            tempo[i1 + k] = (W[j1 + k][1], W[j1 + k][2])
    elif tag == "replace" and j2 > j1:
        # distribui o intervalo das palavras do whisper entre as palavras revisadas
        a, b = W[j1][1], W[j2 - 1][2]
        n = i2 - i1
        for k in range(n):
            tempo[i1 + k] = (a + (b - a) * k / n, a + (b - a) * (k + 1) / n)
# interpola o que sobrou (palavras inseridas na revisão)
for i in range(len(T)):
    if tempo[i] is None:
        p = next((tempo[j][1] for j in range(i - 1, -1, -1) if tempo[j]), 0.0)
        q = next((tempo[j][0] for j in range(i + 1, len(T)) if tempo[j]), p + 0.3)
        tempo[i] = (p, max(p + 0.05, q))

# energia para ajustar começo/fim à voz real
w = wave.open(wav); sr = w.getframerate()
x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
hop = int(sr * 0.01); n = len(x) // hop
db = 20 * np.log10(np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9)
fl, p95 = np.percentile(db, 10), np.percentile(db, 95)
on = db > fl + (p95 - fl) * 0.45

def onset(t):
    i0, i1 = max(0, int((t - 0.15) * 100)), min(n, int((t + 0.6) * 100))
    idx = np.where(on[i0:i1])[0]
    return (i0 + idx[0]) / 100 if len(idx) else t

def offset(t):
    i0, i1 = max(0, int((t - 0.1) * 100)), min(n, int((t + 0.5) * 100))
    idx = np.where(on[i0:i1])[0]
    return (i0 + idx[-1] + 1) / 100 if len(idx) else t

def quebra(s):
    if len(s) <= MAX_LINHA: return s
    pal = s.split(); melhor = None
    for k in range(1, len(pal)):
        a, b = " ".join(pal[:k]), " ".join(pal[k:])
        if len(a) <= MAX_LINHA and len(b) <= MAX_LINHA:
            score = abs(len(a) - len(b)) - (12 if pal[k - 1].endswith((",", ".", ":")) else 0)
            if norm(pal[k - 1]) in FUNCAO: score += 25          # não termina linha em "o", "de", "nosso"…
            if norm(pal[k]) in ABRE: score -= 6                  # prefere começar linha em "que", "para", "e"…
            if melhor is None or score < melhor[0]: melhor = (score, a, b)
    return f"{melhor[1]}\n{melhor[2]}" if melhor else s


# quebra em legendas: frase a frase; frases longas divididas no melhor ponto (programação dinâmica)
def cabe(s_):
    return len(s_) <= MAX_LINHA or quebra(s_).count("\n") == 1

ABRE = set("que para pra e mas mesmo porque quando de do da dos das com sem ate".split())
FUNCAO = set("o a os as um uma de do da dos das no na nos nas em e que para pra por com se ao a e eu te ja nosso nossa meu minha seu sua seus".split())
frases, cur = [], []
for i, t in enumerate(T):
    cur.append(i)
    if t.endswith((".", "?", "!")): frases.append(cur); cur = []
if cur: frases.append(cur)

def custo_bloco(ids):
    s_ = " ".join(T[j] for j in ids)
    dur = tempo[ids[-1]][1] - tempo[ids[0]][0]
    if len(s_) > MAX_CUE or (dur > MAX_DUR and len(ids) > 1): return None
    if not cabe(s_): return None
    c = 0.0
    ult = T[ids[-1]]
    if ult.endswith((".", "?", "!")): c -= 0
    elif ult.endswith((",", ";", ":")): c -= 30
    elif norm(ult) in FUNCAO: c += 200
    else:
        c += 60   # quebra sem pontuação
        prox = norm(T[ids[-1] + 1]) if ids[-1] + 1 < len(T) else ""
        if prox in ABRE: c -= 45   # quebra antes de "que", "para", "e"… (fronteira natural)
    if len(ids) <= 2 and not ult.endswith((".", "?", "!")): c += 120
    if dur < 1.2: c += 80
    c += 40  # custo por legenda (prefere menos legendas)
    c += (MAX_CUE - len(s_)) * 0.3
    return c

cues = []
for f in frases:
    m = len(f); best = [0.0] + [None] * m; prev = [0] * (m + 1)
    for e in range(1, m + 1):
        for b in range(max(0, e - 30), e):
            if best[b] is None: continue
            cb = custo_bloco(f[b:e])
            if cb is None: continue
            if best[e] is None or best[b] + cb < best[e]:
                best[e] = best[b] + cb; prev[e] = b
    if best[m] is None:   # fallback: palavra a palavra até caber
        cues.append(f); continue
    k = m; parts = []
    while k > 0: parts.append(f[prev[k]:k]); k = prev[k]
    cues += parts[::-1]

tim = []
for c in cues:
    a = onset(tempo[c[0]][0]); b = offset(tempo[c[-1]][1]) + FOLGA_FIM
    tim.append([a, b, quebra(" ".join(T[j] for j in c))])
for i in range(len(tim)):
    nxt = tim[i + 1][0] if i + 1 < len(tim) else 1e9
    if tim[i][1] - tim[i][0] < MIN_DUR: tim[i][1] = tim[i][0] + MIN_DUR
    tim[i][1] = min(tim[i][1], nxt - GAP)

def tc(t, sep):
    h, r = divmod(max(0, t), 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}{sep}{int(round((s % 1) * 1000)) % 1000:03d}"
with open(saida + ".srt", "w") as f:
    for i, (a, b, s) in enumerate(tim, 1):
        f.write(f"{i}\n{tc(a, ',')} --> {tc(b, ',')}\n{s}\n\n")
with open(saida + ".vtt", "w") as f:
    f.write("WEBVTT\n\n")
    for a, b, s in tim:
        f.write(f"{tc(a, '.')} --> {tc(b, '.')}\n{s}\n\n")
ruins = sum(1 for o in sm.get_opcodes() if o[0] != "equal")
print(f"{len(tim)} legendas; {len(T)} palavras; trechos do texto diferentes da transcrição: {ruins}")
