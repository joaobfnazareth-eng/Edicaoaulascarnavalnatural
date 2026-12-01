import json, glob, os, re, unicodedata, difflib
B=os.path.expanduser("~/carnaval-natural")
def norm(s):
    s=unicodedata.normalize("NFD",s.lower()); s="".join(c for c in s if unicodedata.category(c)!="Mn")
    return re.sub(r"[^a-z0-9 ]"," ",s).split()
anc=json.load(open(f"{B}/ancoras.json"))
files={}
for j in sorted(glob.glob(f"{B}/transcricoes/*.json")):
    d=json.load(open(j)); W=[]
    for s in d["segments"]:
        for w in s["words"]:
            for t in norm(w["word"]): W.append((t,w["start"],w["end"]))
    files[os.path.basename(j)[:8]]=W
def find(phrase):
    p=norm(phrase); n=len(p); hits=[]
    for f,W in files.items():
        toks=[w[0] for w in W]
        for i in range(0,max(1,len(toks)-n+1)):
            r=difflib.SequenceMatcher(None,p,toks[i:i+n]).ratio()
            if r>=0.7: hits.append((round(r,2),f,round(W[i][1],1),round(W[min(i+n,len(W))-1][2],1)))
    # dedupe nearby
    hits.sort(key=lambda h:(h[1],h[2])); out=[]
    for h in hits:
        if out and out[-1][1]==h[1] and h[2]-out[-1][2]<5:
            if h[0]>out[-1][0]: out[-1]=h
        else: out.append(h)
    return out
for a in anc:
    print(f"\n## {a['id']} {a['nome']}")
    for k in ("inicio","fim"):
        for ph in a[k]:
            print(f"  [{k}] '{ph[:50]}':", find(ph))
