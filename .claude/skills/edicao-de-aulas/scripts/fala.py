import sys, json, wave, numpy as np
# uso: fala.py <audio16k.wav> <saida_regioes.json> [transcricao_whisper.json opcional]
wav, saida = sys.argv[1], sys.argv[2]
tj = sys.argv[3] if len(sys.argv) > 3 else None
w=wave.open(wav); sr=w.getframerate(); a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
hop=int(sr*0.02); n=len(a)//hop
rms=np.sqrt(np.mean(a[:n*hop].reshape(n,hop)**2,axis=1)+1e-12); db=20*np.log10(rms)
floor=np.percentile(db,10); p50=np.percentile(db,50); p95=np.percentile(db,95)
thr=floor+ (p95-floor)*0.30
print(f"piso {floor:.1f} dB  mediana {p50:.1f}  p95 {p95:.1f}  limiar {thr:.1f}")
on=db>thr
# regiões de fala, unindo buracos < 0.3s e descartando < 0.12s
reg=[];i=0
while i<n:
    if on[i]:
        j=i
        while j<n and on[j]: j+=1
        reg.append([i*0.02,j*0.02]); i=j
    else: i+=1
m=[]
for r in reg:
    if m and r[0]-m[-1][1]<0.3: m[-1][1]=r[1]
    else: m.append(r)
m=[r for r in m if r[1]-r[0]>=0.12]
words=[w_ for s in json.load(open(tj))["segments"] for w_ in s["words"]] if tj else None
def covered(r):
    if words is None: return True
    return any(not(w_["end"]<r[0]-0.2 or w_["start"]>r[1]+0.2) for w_ in words)
json.dump({"thr":float(thr),"floor":float(floor),"regioes":[[float(x),float(y)] for x,y in m]},open(saida,"w"))
for r in m:
    flag="" if covered(r) else "   <-- SEM TRANSCRIÇÃO"
    print(f"fala {r[0]:7.2f}-{r[1]:7.2f} ({r[1]-r[0]:.2f}s){flag}")
