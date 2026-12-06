import json, sys
d = json.load(open(sys.argv[1]))
ks = [(k["inicio"], k["fim"]) for k in d["trechos_mantidos"]]
def final(t):
    acc = 0
    for a, b in ks:
        if t < a: return acc, "cortado/antes"
        if t <= b: return acc + (t - a), ""
        acc += b - a
    return acc, "depois"
for t in map(float, sys.argv[2:]):
    f, n = final(t); m, s = divmod(f, 60); M, S = divmod(t, 60)
    print(f"bruto {int(M):02d}:{S:05.2f} -> final {int(m):02d}:{s:05.2f} {n}")
