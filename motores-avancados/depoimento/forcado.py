"""forcado.py: alinha o texto que eu escrevo com a voz (CTC em portugues), so nos trechos escolhidos. Devolve inicio e fim de cada palavra no tempo do bruto."""
import json,os,re,wave,hashlib,unicodedata,numpy as np
AQ=os.path.dirname(os.path.abspath(__file__));CA=os.path.join(AQ,"v4","forc");_c={}
def _som(q,segs):
    import librosa
    from alinha import ARQ
    w=wave.open(os.path.join(AQ,"..","aud",f"org-{ARQ[q]}.wav"));sr=w.getframerate();o=[]
    for a,z in segs: w.setpos(int(a*sr));o.append(np.frombuffer(w.readframes(int(round((z-a)*sr))),np.int16).reshape(-1,w.getnchannels()).mean(1).astype(np.float32)/32768)
    x=np.concatenate(o);return x if sr==16000 else librosa.resample(x,orig_sr=sr,target_sr=16000)
def alinha(q,segs,tx):
    """tx: palavras; '16{dezesseis}' mostra 16 e ouve dezesseis; '~' junta duas palavras numa so"""
    global _c
    ch=hashlib.md5(json.dumps([q,[[round(a,3),round(z,3)] for a,z in segs],tx]).encode()).hexdigest()
    ar=os.path.join(CA,ch+".json")
    if ch not in _c and os.path.exists(ar): _c[ch]=json.load(open(ar,encoding="utf8"))
    if ch not in _c:
        from alinha import logp,V
        pal=[re.sub(r"^.*\{(.*)\}.*$",r"\1",p).lower().replace("~"," ") for p in tx.split()];al=[];dono=[]
        for i,p in enumerate(pal):
            if i: al.append(V["|"]);dono.append(-1)
            for c in p:
                c="|" if c==" " else c
                if c in V: al.append(V[c]);dono.append(i)
        L=logp(_som(q,segs));T,B=len(L),V["<pad>"];S=2*len(al)+1;e=np.full((T,S),B);e=np.array([B if j%2==0 else al[j//2] for j in range(S)]);D=np.full((T,S),-1e9);K=np.zeros((T,S),np.int8);D[0,0]=L[0,B];D[0,1]=L[0,e[1]]
        for t in range(1,T):
            a=D[t-1];b=np.r_[-1e9,a[:-1]];c=np.r_[-1e9,-1e9,a[:-2]];ok=np.zeros(S,bool);ok[3::2]=[al[j]!=al[j-1] for j in range(1,len(al))];c=np.where(ok,c,-1e9);M=np.stack([a,b,c]);K[t]=M.argmax(0);D[t]=M.max(0)+L[t,e]
        j=S-1 if D[-1,S-1]>D[-1,S-2] else S-2;cam=[j]
        for t in range(T-1,0,-1): j-=int(K[t,j]);cam.append(j)
        cam=cam[::-1];o=[]
        def bruto(t):
            for a,z in segs:
                if t<=z-a+1e-6: return a+t
                t-=z-a
            return segs[-1][1]
        for i in range(len(pal)):
            F=[t for t,j in enumerate(cam) if j%2 and dono[j//2]==i];sc=np.mean([L[t,e[cam[t]]] for t in F]) if F else -99;o.append([round(bruto(F[0]*.02),3),round(bruto(min(F[-1]*.02+.05,T*.02)),3),round(float(sc),2)] if F else [0,0,-99])
        _c[ch]=o;json.dump(o,open(ar,"w",encoding="utf8"))
        r=[f"{p}({x[2]})" for p,x in zip(tx.split(),o) if x[2]<-2.2]
        print(f"   alinhado {q} {segs[0][0]:.2f}: {tx[:50]}"+(f"  DUVIDA: {' '.join(r)}" if r else ""),flush=True)
    return _c[ch]
