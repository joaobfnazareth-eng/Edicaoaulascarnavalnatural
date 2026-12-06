import sys, wave, numpy as np
from faster_whisper import WhisperModel
wav=sys.argv[1]; chunks=[tuple(map(float,c.split('-'))) for c in sys.argv[2:]]
w=wave.open(wav); sr=w.getframerate(); a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
m=WhisperModel("large-v3",device="cpu",compute_type="int8",cpu_threads=4)
for s,e in chunks:
    segs,_=m.transcribe(a[int(s*sr):int(e*sr)],language="pt",word_timestamps=True,beam_size=5,condition_on_previous_text=False,vad_filter=False)
    print(f"--- {s}-{e}")
    for g in segs:
        print("  "+" ".join(f"{x.word.strip()}@{x.start+s:.2f}" for x in g.words))
