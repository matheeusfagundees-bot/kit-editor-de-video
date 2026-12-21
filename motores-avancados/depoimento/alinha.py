"""alinha.py q a-z [a-z ...]: o que se ouve letra por letra (CTC em portugues), com tempo. Mostra 'ééé', palavra cortada e respiro que o Whisper esconde"""
import sys,json,glob,os,wave,numpy as np,torch
from transformers import Wav2Vec2Config,Wav2Vec2ForCTC
torch.set_num_threads(int(os.environ.get("FIOS","4")))
D=glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--jonatasgrosman--wav2vec2-large-xlsr-53-portuguese/snapshots/*"))[0]
V=json.load(open(D+"/vocab.json",encoding="utf8"));IV={v:k for k,v in V.items()}
ARQ=dict(A="entrevista_1",B="entrevista_2")   # letra usada na EDL = começo do nome do arquivo bruto
_m=None
def modelo():
    global _m
    if _m is None:
        _m=Wav2Vec2ForCTC(Wav2Vec2Config.from_pretrained(D));s=torch.load(D+"/pytorch_model.bin",map_location="cpu",weights_only=True,mmap=True)
        s={k.replace("weight_g","parametrizations.weight.original0").replace("weight_v","parametrizations.weight.original1"):v for k,v in s.items()};f=_m.load_state_dict(s,strict=False);assert not [k for k in f.missing_keys if "masked" not in k],f.missing_keys;_m.eval()
    return _m
def logp(x):
    x=(x-x.mean())/(x.std()+1e-7)
    with torch.inference_mode(): return torch.log_softmax(modelo()(torch.from_numpy(x[None].astype(np.float32))).logits[0],-1).numpy()
def le(q,a,z):
    import librosa
    w=wave.open(f"../aud/org-{ARQ[q]}.wav");sr=w.getframerate();w.setpos(int(max(0,a)*sr));x=np.frombuffer(w.readframes(int((z-a)*sr)),np.int16).reshape(-1,w.getnchannels()).mean(1).astype(np.float32)/32768
    return x if sr==16000 else librosa.resample(x,orig_sr=sr,target_sr=16000)
def letras(q,a,z):
    """[(tempo, letra)] em passos de 20 ms, juntando repeticao colada"""
    P=logp(le(q,a,z));k=P.argmax(1);o=[];u=-1
    for i,c in enumerate(k):
        if c!=u and c!=V["<pad>"]: o.append((a+i*.02,IV[c]))
        u=c
    return o
if __name__=="__main__":
    q=sys.argv[1]
    for r in sys.argv[2:]:
        a,z=[float(v) for v in r.split("-")];o=letras(q,a,z);s="";t0=None;L=[]
        for t,c in o+[(z,"|")]:
            if c=="|":
                if s: L.append(f"{s}[{t0:.2f}-{t1:.2f}]")
                s=""
            else:
                if not s: t0=t
                s+=(f"{c}{t%100:05.2f} " if os.environ.get("LETRA") else c);t1=t
        print(f"== {q} {r}\n"+" ".join(L),flush=True)
