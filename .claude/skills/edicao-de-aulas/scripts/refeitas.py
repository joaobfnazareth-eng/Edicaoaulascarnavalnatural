"""Lista as regiões de fala (transcritas uma a uma) e marca prováveis refeitas.

uso: refeitas.py <regioes.json> [janela=8]
Uma região é marcada como "refeita de #k" quando começa igual (ou quase) a uma região anterior
próxima — sinal de que a pessoa recomeçou a frase. A regra editorial é manter a ÚLTIMA versão
completa; a decisão final é sempre sua, lendo o texto (às vezes a 1ª tem um pedaço que a 2ª não tem).
"""
import sys, json, re, unicodedata, difflib

def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", " ", t).split()

R = json.load(open(sys.argv[1])); J = int(sys.argv[2]) if len(sys.argv) > 2 else 8
P = [norm(r["texto"]) for r in R]
REF = {}
for i in range(len(R)):
    if len(P[i]) < 2: continue
    for k in range(i - 1, max(-1, i - J - 1), -1):
        if len(P[k]) < 2: continue
        n = min(len(P[i]), len(P[k]), 6)
        ini = difflib.SequenceMatcher(None, P[i][:n], P[k][:n]).ratio()
        tudo = difflib.SequenceMatcher(None, P[i], P[k]).ratio()
        cab = " ".join(P[i][:4]); meio = " " + " ".join(P[k]) + " "
        parcial = len(P[i]) >= 4 and (" " + cab + " ") in meio   # recomeçou do meio da frase anterior
        if ini >= 0.75 or tudo >= 0.6 or parcial:
            REF[i] = (k, max(ini, tudo)); break
descartar = {k for k, _ in REF.values()}
ant = None
for i, r in enumerate(R):
    gap = f"+{r['inicio'] - ant:5.1f}s" if ant is not None else "      "
    ant = r["fim"]
    tag = ""
    if i in REF: tag += f"  [refeita de #{REF[i][0]}]"
    if i in descartar: tag += "  <- provável descarte"
    if not P[i] or r["texto"].strip().lower() in ("e aí", "e ai", "tchau", "obrigado.", "obrigada."):
        tag += "  (ruído/alucinação?)"
    print(f"#{i:<3} {r['inicio']:7.2f}-{r['fim']:7.2f} {gap} | {r['texto']}{tag}")
