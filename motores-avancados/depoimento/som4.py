"""som4.py <id>: som2.py + efeitos escolhidos a dedo (campo sfx, pecas de efe4/) e cortes para silencio (campo seco).
sfx: [{"n":"batida","t":segundo do PICO,"g":dB somado ao padrao,"var":2,"ini":s,"fim":s}]; ambiente: "t" e o inicio e "dur" o tempo.
seco: [[a,b,dB]]: a musica cai em a (30 ms) para dB relativo ao nivel dela e volta em b (40 ms). Sem sfx, igual ao som2.
Base, a partir de tmp2/<id>.json
Voz em 48 kHz direto do bruto com folga nas pontas (nenhum inicio comido), som de sala continuo, musica do inicio ao fim
(13 dB abaixo da voz na fala, 7 dB nos respiros, cheia no final) e efeitos discretos. Saida: tmp2/<id>.wav (-14 LUFS) e o relatorio de niveis."""
import os,sys,json,subprocess,math
import numpy as np,soundfile as sf
from scipy.signal import butter,sosfiltfilt,sosfilt,resample_poly
AQ=os.path.dirname(os.path.abspath(__file__));P=lambda *a:os.path.join(AQ,*a);SR=48000
ARQ=dict(A="entrevista_1",B="entrevista_2")   # letra usada na EDL = começo do nome do arquivo bruto
ORG=os.environ.get("ORG") or "entrada/brutos"
db=lambda x:10**(x/20)
def bruto(q):
    """audio inteiro do bruto em 48 kHz mono (guardado em cache)"""
    c=P("cache",f"voz-{q}.wav")
    if not os.path.exists(c):
        os.makedirs(P("cache"),exist_ok=True);f=[x for x in os.listdir(ORG) if x.replace(" ","_").startswith(ARQ[q]) and x.lower().endswith((".mp4",".mov"))][0]
        subprocess.run(["ffmpeg","-v","error","-y","-i",os.path.join(ORG,f),"-vn","-ac","1","-ar",str(SR),"-c:a","pcm_f32le",c],check=True)
    return sf.read(c,dtype="float32")[0]
def filtro(x,tipo,f,o=2): return sosfiltfilt(butter(o,f,tipo,fs=SR,output="sos"),x,axis=0)
def media(x,n):
    """media movel centrada de n amostras, por soma acumulada (rapida)"""
    a=n//2;c=np.concatenate([[0.],np.cumsum(np.asarray(x,np.float64))]);i=np.arange(len(x));return (c[np.minimum(i+n-a,len(x))]-c[np.maximum(i-a,0)])/n
def rms_db(x): return 20*np.log10(np.sqrt(np.mean(np.square(x)))+1e-9)
def fala_db(x):
    """nivel da fala: media dos blocos de 50 ms acima de -18 dB do mais alto"""
    h=SR//20;n=len(x)//h
    if n<2: return rms_db(x)
    e=10*np.log10((x[:n*h].reshape(n,h)**2).mean(1)+1e-12);return 10*np.log10(np.mean(10**(e[e>e.max()-18]/10)))
def lufs(p):
    r=subprocess.run(["ffmpeg","-hide_banner","-nostats","-i",p,"-af","ebur128=peak=true","-f","null","-"],capture_output=True,text=True,errors="replace").stderr.split("Summary:")[-1]
    g=lambda k:float(r.split(k)[1].split()[0]);return g("I:"),g("Peak:"),g("LRA:")
def ff(x,cadeia,sr=SR):
    a,b=P("tmp2","_a.wav"),P("tmp2","_b.wav");a+=str(os.getpid())+".wav";b+=str(os.getpid())+".wav";sf.write(a,x,sr,subtype="FLOAT");subprocess.run(["ffmpeg","-v","error","-y","-i",a,"-af",cadeia,"-c:a","pcm_f32le","-ar",str(SR),b],check=True);y=sf.read(b,dtype="float32")[0];os.remove(a);os.remove(b);return y
def suave(p): p=np.clip(p,0,1);return p*p*(3-2*p)
def peca(s,IX):
    """abre a peca, aplica ini/fim/dur e devolve (audio, ficha, amostra em que ela comeca no filme)"""
    n=s["n"]+(str(s["var"]) if s.get("var",1)>1 else "")
    if n not in IX: raise SystemExit(f"efeito desconhecido: {n} (tem: {', '.join(IX)})")
    I=IX[n];x=sf.read(P("efe4",n+".wav"),dtype="float32",always_2d=True)[0];ini=s.get("ini",0.);a=int(ini*SR);x=x[a:int(s["fim"]*SR) if s.get("fim") else None].copy()
    if s.get("dur"):                                    # ambiente: t e o inicio; repete se faltar
        k=int(s["dur"]*SR)
        if k>len(x) and I["tipo"]=="ambiente" and n!="aplauso": x=np.concatenate([x]*(k//len(x)+1))
        x=x[:k];f=min(int(.25*SR),len(x)//3);x[:f]*=np.linspace(0,1,f)[:,None]**1.5;x[-f:]*=np.linspace(1,0,f)[:,None]**1.5;return x,I,int(round(s["t"]*SR))
    if ini: f=min(int(.02*SR),len(x)//4);x[:f]*=np.linspace(0,1,f)[:,None]
    if s.get("fim"): f=min(int(.03*SR),len(x)//4);x[-f:]*=np.linspace(1,0,f)[:,None]
    return x,I,int(round((s["t"]-I["pico_s"]+ini)*SR))
def aparece(x,p,v,m,nv):
    """quanto o efeito passa da soma voz + musica na faixa em que ele mais aparece no celular (180 Hz a 12 kHz), em blocos de 43 ms; abaixo de 0 quase nao se ouve"""
    n=2048;x=np.pad(x.mean(1),(0,n));f=(v+m.mean(1))[p:p+len(x)];f=np.pad(f,(0,len(x)-len(f)));q=np.fft.rfftfreq(n,1/SR);w=np.hanning(n);b=-99.;piso=10**((nv-32)/10)*(w**2).sum()*n/2   # 32 dB abaixo da fala ja nao conta
    for i in range(0,len(x)-n+1,n//2):
        X=np.abs(np.fft.rfft(x[i:i+n]*w))**2;Y=np.abs(np.fft.rfft(f[i:i+n]*w))**2
        for a,z in((180,350),(350,700),(700,1400),(1400,2800),(2800,5600),(5600,12000)): k=(q>=a)&(q<z);b=max(b,10*np.log10((X[k].sum()+1e-12)/(Y[k].sum()+piso)))
    return b
def mede(s,I,x,vb,fala,p,nv):
    """linha do relatorio: nivel, nivel no celular (acima de 180 Hz) e quanto a voz sobra na faixa da palavra, onde ha fala"""
    pd=np.pad(x,((2400,2400),(0,0)));h=1920;k=len(x)//h;r=lambda y:10*np.log10(media((y**2).mean(1),2400).max()+1e-12)-nv;t=f"   {s['n']+(str(s['var']) if s.get('var',1)>1 else ''):14}{s['t']:8.2f} {r(pd):+7.1f} {r(filtro(pd,'high',180)):+7.1f} @@  "
    if k<1: return t+"curto demais"
    eb=filtro(pd,"bandpass",[300,4000])[2400:-2400];f=(eb[:k*h]**2).mean(1).reshape(k,h).mean(1);g=(vb[:k*h]**2).reshape(k,h).mean(1);c=fala[:k*h].reshape(k,h).mean(1)>.5;c&=(f>f.max()*.03)&(g>10**((nv-14)/10))
    if not c.any(): return t+"sem fala junto"
    q=10*np.log10(g[c].mean()/(f[c].mean()+1e-15));pior=10*np.log10((g[c]/(f[c]+1e-15)).min());return t+f"{q:+5.1f} dB (pior quadro {pior:+.1f})"+(f"  AVISO: cobre palavra, tire {8-q:.0f} dB ou mude o ponto" if q<8 else "")
def monta(id):
    J=json.load(open(P("tmp2",id+".json"),encoding="utf8"));N=int(round(J["tot"]*SR));pad=SR;voz=np.zeros(N+2*pad,np.float32);sala=np.zeros(N+2*pad,np.float32);falando=np.zeros(N+2*pad,np.float32)
    B={q:bruto(q) for q in {f["q"] for f in J["falas"]}}
    # ---- nivel igual entre as falas (limite de 3,5 dB), medido por trecho continuo
    gr=sorted({f["grp"] for f in J["falas"]});ng={g:fala_db(np.concatenate([filtro(B[f["q"]][int(f["a"]*SR):int((f["a"]+f["nf"]/24)*SR)],"high",90) for f in J["falas"] if f["grp"]==g])) for g in gr};niv=[ng[f["grp"]] for f in J["falas"]];dur=np.array([f["nf"] if f.get("gan") is None else 0 for f in J["falas"]]);ref=float(np.average(niv,weights=dur))
    # ---- som de sala: trecho mais quieto do bruto, sempre ligado por baixo
    q0=J["falas"][0]["q"];x=B[q0];h=SR//4;n=len(x)//h;e=10*np.log10((x[:n*h].reshape(n,h)**2).mean(1)+1e-12);ord_=np.argsort(e)[:24];L=[x[i*h:(i+1)*h] for i in sorted(ord_)];f=int(.06*SR);w=np.sin(np.linspace(0,np.pi/2,f))**2;amb=L[0].copy()
    while len(amb)<len(voz)+SR:
        for s in L:
            amb=np.concatenate([amb[:-f],amb[-f:]*(1-w)+s[:f]*w,s[f:]])
            if len(amb)>=len(voz)+SR: break
    amb=amb[:len(voz)]
    # ---- cortes: folga de ate 40 ms antes e 110 ms depois, com rampas curtas; emendas do mesmo trecho se cruzam
    F=J["falas"]
    for i,c in enumerate(F):
        x=B[c["q"]];a=c["a"];z=a+c["nf"]/24;t=c["t"];ant=F[i-1] if i else None;pro=F[i+1] if i+1<len(F) else None
        cola_a=ant and abs(ant["t"]+ant["nf"]/24-t)<.02;cola_z=pro and abs(t+c["nf"]/24-pro["t"])<.02
        pa=.030 if cola_a else .060;pz=.045 if cola_z else .130;fa=.024 if cola_a else .035;fz=.060 if cola_z else .115
        if c.get("fa"): pa,fa=0.,c["fa"]
        if c.get("fz"): pz,fz=0.,c["fz"]          # fim seco: a palavra seguinte do bruto vem colada
        i0,i1=int((a-pa)*SR),int((z+pz)*SR);s=x[i0:i1].astype(np.float32).copy();g=db(c["gan"] if c.get("gan") is not None else np.clip(ref-niv[i],-3.5,3.5));n0=int(fa*SR);n1=int(fz*SR);s[:n0]*=np.sin(np.linspace(0,np.pi/2,n0))**2;s[-n1:]*=np.cos(np.linspace(0,np.pi/2,n1))**2
        p=pad+int(round(t*SR))-int(round(a*SR))+i0;voz[p:p+len(s)]+=s*g;falando[pad+int(t*SR):pad+int((t+c["nf"]/24)*SR)]=1
    voz=voz[pad:pad+N];amb=amb[pad:pad+N]*db(-3);falando=falando[pad:pad+N]
    v=ff(voz+amb*.8,"highpass=f=75,equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=4200:t=q:w=1.1:g=1.8,equalizer=f=9500:t=q:w=1.2:g=1,acompressor=threshold=-30dB:ratio=2.4:attack=12:release=170:makeup=1")[:N]
    v=np.pad(v,(0,N-len(v)));tmp=P("tmp2",f"_{id}-v.wav");sf.write(tmp,v,SR,subtype="FLOAT");i,_,_=lufs(tmp);v*=db(-16.2-i);nv=fala_db(v[falando>0])
    # ---- musica: trechos por compasso, emenda de 40 ms, nivelada em janelas de 3 s
    M,msr=sf.read(P("..","trilha",J["trilha"]+".wav"),dtype="float32",always_2d=True);M=resample_poly(M,SR//math.gcd(SR,msr),msr//math.gcd(SR,msr),axis=0).astype(np.float32)
    h=int(1.5*SR);pw=media(np.pad((M**2).mean(1),(h,h),mode="edge"),h*2)[h:-h];nm=10*np.log10(pw+1e-9);alvo=np.percentile(nm,80);sobe=np.clip((alvo-nm)*.72,-4,13);g=M*db(sobe)[:,None]
    m=np.zeros((N+SR,2),np.float32);t=0.;f=int(.04*SR)
    for j,(a,z) in enumerate(J["mus"]):
        i0=int(a*SR)-(f if j else 0);i1=int(z*SR);s=g[max(i0,0):i1].copy();p=int(t*SR)-(f if j else 0)
        if j: w=np.sin(np.linspace(0,np.pi/2,f))[:,None];m[p:p+f]*=np.cos(np.linspace(0,np.pi/2,f))[:,None];s[:f]*=w
        else: s[:int(.25*SR)]*=np.linspace(0,1,int(.25*SR))[:,None]**.7
        s=s[:len(m)-p];m[p:p+len(s)]+=s;t+=z-a
    m=m[:N];fi=J["final"];T=np.arange(N)/SR
    # curva de volume: em relacao ao nivel da fala
    d=int(.02*SR);fl=falando[::d];ta=np.arange(len(fl))*.02
    k=np.ones(7);fala=np.convolve(fl,np.ones(3),"same")>0;q=np.where(fala,J.get("sob",-11.),J.get("resp_db",-6.5)).astype(np.float64)
    for (a,b) in J["resp"]: pass
    c0=fi["ini"] if fi else 1e9
    q=np.where(ta>=c0-.05,-5.,q);q=np.where(ta>=(fi["circulo"] if fi else 1e9),-1.5,q);q=np.where(ta>=(fi["marca"] if fi else 1e9)-.02,1.5,q)
    for vv in J["viradas"]: q=np.where((ta>vv-.9)&(ta<vv+.1),np.maximum(q,-5.5),q)
    for a,b,d_ in J.get("sobe",[]): q=np.where((ta>=a)&(ta<b),np.maximum(q,d_),q)
    r=q.copy()                     # sobe devagar (350 ms), desce rapido (160 ms) e antecipa 80 ms
    for i in range(1,len(r)): a=.02/(.35 if q[i]>r[i-1] else .16);r[i]=r[i-1]+(q[i]-r[i-1])*min(1,a*1.6)
    r=np.interp(T,ta-.08,r);base=10*np.log10(np.mean(g**2)+1e-9);nb=20*np.log10(np.sqrt(np.mean(M**2))+1e-9)
    ref_m=10*np.log10(np.mean(m[int(.5*SR):int((fi["ini"] if fi else J["tot"])*SR)]**2)+1e-9);m*=db(nv-ref_m+r)[:,None]
    for a,b in J.get("abafa",[]):  # tensao: a musica continua, mas abafada, e abre de novo no fim do trecho
        w=np.interp(T,[a-.30,a+.15,b-.03,b+.02],[0,1,1,0]).astype(np.float32)[:,None];m=(m*(1-w)+filtro(m,"low",420).astype(np.float32)*db(1.5)*w).astype(np.float32)
    for a,b,d_ in J.get("seco",[]):  # corte para silencio, em cima do nivel que a musica teria
        m*=db(np.interp(T,[a,a+.030,max(a+.031,b-.040),max(a+.032,b)],[0,d_,d_,0]))[:,None].astype(np.float32)
    # espaco para a voz: corte leve na regiao da fala enquanto alguem fala
    b=filtro(m,"bandpass",[900,4200],1);fs=np.interp(T,ta,np.convolve(np.pad(fala.astype(float),(8,8),mode="edge"),np.ones(17)/17,"valid"));m=m-b*(fs*(1-db(-4.5)))[:,None]
    # ---- efeitos (niveis em relacao a fala)
    E=np.zeros((N+8*SR,2),np.float32)
    def ef(arq,t,ganho,pico=None,ini=0.,fim=None,fin=0.,lp=None,fout=0.):
        x,sr=sf.read(arq,dtype="float32",always_2d=True);x=np.repeat(x,2,1) if x.shape[1]==1 else x[:,:2]
        if sr!=SR: x=resample_poly(x,SR//math.gcd(SR,sr),sr//math.gcd(SR,sr),axis=0).astype(np.float32)
        x=x[int(ini*SR):int(fim*SR) if fim else None].copy()
        if lp: x=filtro(x,"low",lp).astype(np.float32)
        if fin: n=int(fin*SR);x[:n]*=np.linspace(0,1,n)[:,None]**2
        if fout: n=int(fout*SR);x[-n:]*=np.linspace(1,0,n)[:,None]**2
        x*=db(nv+ganho)/(np.sqrt(media((x**2).mean(1),2400).max())+1e-9);pico=(np.abs(x).max(1).argmax()/SR) if pico is None else pico-ini
        p=int((t-pico)*SR);s=x[max(0,-p):];p=max(0,p);s=s[:len(E)-p];E[p:p+len(s)]+=s
    e=lambda n:P("efe",f"mixkit-{n}.wav");R=P("..","trilha","flash.wav");K=P("..","trilha","clique.wav")
    novo="sfx" in J;REL=[]
    if novo:
        fsv=np.interp(T,ta,np.convolve(np.pad(fala.astype(float),(3,3),mode="edge"),np.hanning(9)[1:-1]/np.hanning(9)[1:-1].sum(),"valid")).astype(np.float32);IX=json.load(open(P("efe4","indice.json"),encoding="utf8"))
        vb=filtro(v,"bandpass",[300,4000])
        for s in J["sfx"]:
            x,I,p=peca(s,IX);x=x*db(nv+I["ganho"]+s.get("g",0))/(np.sqrt(media((x**2).mean(1),2400).max())+1e-9)
            p0=max(0,-p);x=x[p0:];p=max(0,p);x=x[:N-p]
            if not len(x): print(f"   AVISO: {s['n']} em {s['t']} cai fora do filme");continue
            w=fsv[p:p+len(x)][:,None];x=x*db(-I["abaixa"]*w)                       # abaixa sozinho enquanto alguem fala
            if len(x)>200: x=x-filtro(x,"bandpass",[1000,4000],1)*w*(1-db(-7))     # e deixa 1 a 4 kHz para a voz
            x=x.astype(np.float32);E[p:p+len(x)]+=x;REL.append((mede(s,I,x,vb[p:p+len(x)],falando[p:p+len(x)],p,nv),s["n"],x,p,v,m))
    for vv in ([] if novo else J["viradas"]): ef(e("riser-reverso-784"),vv,-15,pico=10.05,ini=7.9,fin=1.6,lp=7000);ef(R,vv,-9);ef(e("impacto-grande-788"),vv+.02,-7,pico=2.17,lp=2600)
    for t in ([] if novo else J["destaques"]): ef(K,t+.05,-20)
    for t in ([] if novo else J["faixas"]): ef(e("air-woosh-1489"),t+.12,-24,lp=5200)
    for x in J.get("efe",[]): ef(e(x[0]),x[1],x[2],**(x[3] if len(x)>3 else {}))
    if fi and not novo:
        ef(e("air-woosh-1489"),fi["circulo"]+.22,-17,lp=4200);ef(e("riser-reverso-784"),fi["marca"],-10,pico=10.05,ini=7.2,fin=2.2,lp=9000)
        ef(e("impacto-grande-788"),fi["marca"]+.02,-1,pico=2.17);ef(e("brilho-magico-2350"),fi["marca"]+.30,-17);ef(K,fi["cta"]+.12,-15)
    E=E[:N];mix=v[:,None]+m+E;f=int(.35*SR);mix[-f:]*=np.linspace(1,0,f)[:,None]**1.3
    tmp2=P("tmp2",f"_{id}-x.wav");sf.write(tmp2,mix,SR,subtype="FLOAT");i,_,_=lufs(tmp2);gan=-14.-i
    y=ff(mix,f"volume={gan+.25:.2f}dB,aresample=192000,alimiter=limit=0.80:attack=4:release=90:level=false,aresample={SR}")[:N];out=P("tmp2",id+".wav");sf.write(out,y,SR,subtype="PCM_24");i,pk,lra=lufs(out)
    # ---- relatorio
    z=lambda x,a,b:10*np.log10(np.mean(x[int(a*SR):int(b*SR)]**2)+1e-12);print(f"== {id}: {N/SR:.2f}s  {i:.1f} LUFS  pico {pk:.1f} dB  LRA {lra:.1f}  ganho {gan:+.1f} dB")
    S=falando>0;mv=10*np.log10(np.mean(m[S]**2)+1e-12);mr=~S&(T<(fi['ini'] if fi else 1e9));print(f"   voz (fala) {nv:.1f} dB | musica sob a fala {mv-nv:+.1f} dB | nos respiros {10*np.log10(np.mean(m[mr]**2)+1e-12)-nv if mr.any() else 0:+.1f} dB"+(f" | no final {z(m,fi['marca'],min(fi['marca']+2,N/SR))-nv:+.1f} dB" if fi else ""))
    print("   ganhos por fala:"," ".join(f"{np.clip(ref-ng[g],-3.5,3.5):+.1f}" for g in gr))
    print("   musica a cada 5 s (dB em relacao a voz):"," ".join(f"{z(m,a,min(a+5,N/SR))-nv:+.0f}" for a in np.arange(0,N/SR-1,5)))
    if novo:
        L=lambda c:np.maximum(0,20*np.log10(np.abs(c*db(gan+.25)).max(1)[:N//480*480].reshape(-1,480).max(1)+1e-9)+1.94);lim=L(mix);o=np.flatnonzero((lim>3)&(lim-L(mix-E)>1.5));print(f"   limitador: segura ate {max(0,lim.max()):.1f} dB"+(f" (os efeitos passam de 3 dB perto de {', '.join(sorted({f'{k/100:.1f}' for k in o})[:8])} s: baixe ali)" if len(o) else ""))
        print("   efeito            pico    nivel  >180Hz  aparece  voz/efeito 300-4000 Hz");print("\n".join(r[0].replace("@@",f"{aparece(*r[2:],nv):+7.1f}") for r in REL))
    for a,b,d_ in J.get("seco",[]): print(f"   seco {a:.2f} a {b:.2f}: musica {z(m,a+.03,b-.04)-nv:+.0f} dB em relacao a voz (antes {z(m,max(0,a-.6),max(a,.05))-nv:+.0f}, depois {z(m,b,min(b+.6,N/SR))-nv:+.0f})")
    for p in(tmp,tmp2): os.remove(p)
    np.savez_compressed(P("tmp2",f"_{id}-partes.npz"),v=v[::6],m=m[::6].mean(1),e=E[::6].mean(1));return out
if __name__=="__main__":
    for i in sys.argv[1:]: monta(i)
