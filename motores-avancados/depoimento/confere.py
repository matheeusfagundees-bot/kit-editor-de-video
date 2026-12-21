"""confere.py id ...: transcreve a mixagem final e compara com as legendas (palavra comida ou sobrando nas emendas)"""
import sys,json,re,difflib,unicodedata
import subprocess
import numpy as np
from faster_whisper import WhisperModel
m=WhisperModel("medium",device="cpu",compute_type="int8",cpu_threads=4)
n=lambda s:re.sub(r"[^a-z0-9 ]","",unicodedata.normalize("NFKD",s.lower()).encode("ascii","ignore").decode())
for id in sys.argv[1:]:
    J=json.load(open(f"tmp2/{id}.json",encoding="utf8"));x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f"tmp2/{id}.wav","-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
    s,_=m.transcribe(x,language="pt",word_timestamps=True,beam_size=5,vad_filter=False,initial_prompt="Depoimento de cliente.")
    W=[(p.start,p.end,p.word.strip()) for g in s for p in (g.words or [])]
    L=[w for a,z,t in J["legendas"] for w in t.split()];D=[w for d in J.get("destaques_txt",[]) for w in d.split()]
    ouvido=" ".join(n(w[2]) for w in W).split();escrito=" ".join(n(w) for w in L).split()
    print(f"== {id}: ouvido {len(ouvido)} palavras, legenda {len(escrito)} (destaques fora da legenda)")
    for op,a1,a2,b1,b2 in difflib.SequenceMatcher(None,ouvido,escrito,autojunk=False).get_opcodes():
        if op!="equal": print(f"   {op:8s} ouvido[{' '.join(ouvido[a1:a2])}] legenda[{' '.join(escrito[b1:b2])}]  ~{W[min(a1,len(W)-1)][0]:.1f}s")
    json.dump(W,open(f"tmp2/{id}-ouvido.json","w",encoding="utf8"),ensure_ascii=False)
