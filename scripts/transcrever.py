import sys, json, time, wave
import numpy as np
from faster_whisper import WhisperModel
model_name, wav, out = sys.argv[1], sys.argv[2], sys.argv[3]
m = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=4)
t=time.time()
w_=wave.open(wav); audio=np.frombuffer(w_.readframes(w_.getnframes()),dtype=np.int16).astype(np.float32)/32768.0
segs, info = m.transcribe(audio, language="pt", word_timestamps=True, vad_filter=False,
    beam_size=5, condition_on_previous_text=False,
    initial_prompt="Carnaval Natural, bioglitter, ágar-ágar, mica, óxido de ferro, cera de candelila, óleo de rícino, TACC, Coco-Caprylate/Caprate, karité, gloss, sombra multifuncional, iluminador.")
res=[]
def ts(x):
    h=int(x//3600); m_=int(x%3600//60); s=x%60
    return f"{h:02d}:{m_:02d}:{s:06.3f}".replace('.',',')
srt=[]
for i,s in enumerate(segs,1):
    res.append({"start":s.start,"end":s.end,"text":s.text.strip(),
                "words":[{"start":w.start,"end":w.end,"word":w.word,"p":round(w.probability,3)} for w in (s.words or [])]})
    srt.append(f"{i}\n{ts(s.start)} --> {ts(s.end)}\n{s.text.strip()}\n")
    print(f"[{s.start:7.1f}] {s.text.strip()}", flush=True)
json.dump({"duration":info.duration,"segments":res}, open(out+".json","w"), ensure_ascii=False, indent=1)
open(out+".srt","w").write("\n".join(srt))
print("DONE", time.time()-t, file=sys.stderr)
