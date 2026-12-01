import sys, json, wave, numpy as np
from faster_whisper import WhisperModel
wav, regj, out = sys.argv[1], sys.argv[2], sys.argv[3]
w=wave.open(wav); sr=w.getframerate(); a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
R=json.load(open(regj))["regioes"]
m=WhisperModel("large-v3",device="cpu",compute_type="int8",cpu_threads=4)
res=[]
for s,e in R:
    if e-s<0.3: continue
    seg,_=m.transcribe(a[int(max(0,s-0.3)*sr):int((e+0.3)*sr)],language="pt",beam_size=5,condition_on_previous_text=False,without_timestamps=True)
    t=" ".join(x.text.strip() for x in seg)
    res.append({"inicio":s,"fim":e,"texto":t}); print(f"{s:7.2f}-{e:7.2f} | {t}",flush=True)
json.dump(res,open(out,"w"),ensure_ascii=False,indent=1)
