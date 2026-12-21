"""filme.py: linha do tempo, composicao e final dos depoimentos v2. uso: filme.py <edl> folha|quadros t1,t2|video [saida]"""
import sys,importlib
from motor import *
from scipy.signal import butter,sosfiltfilt
import unicodedata
from forcado import alinha as _alinha
TMP=P("tmp2");os.makedirs(TMP,exist_ok=True)
BATIDA=dict(A=(60/135.05,.219),B=(60/136.15,.085))
FOTO=44     # quadros do circulo ate a foto de todo mundo (o rosto e o nome ficam ~1,2 s)
MORFA=3     # quadros de cada lado na emenda que se funde
CAUDA=95    # quadros do simbolo ate o fim
_E={}
def env(q):
    if q not in _E:
        w=wave.open(P("..","aud",f"org-{ARQ[q]}.wav"));sr=w.getframerate();x=np.frombuffer(w.readframes(-1),np.int16).reshape(-1,w.getnchannels()).mean(1)/32768
        x=sosfiltfilt(butter(4,[100,7000],"band",fs=sr,output="sos"),x);h=sr//200;n=len(x)//h;e=20*np.log10(np.sqrt((x[:n*h].reshape(n,h)**2).mean(1))+1e-7);e=np.convolve(e,np.ones(3)/3,"same");p=np.percentile(e,8);_E[q]=(e,p+.38*(np.percentile(e,85)-p))
    return _E[q]
def silencios(q,a,z,mi):
    e,L=env(q);s=e[int(a*200):int(z*200)]<L;o=[];i=0
    while i<len(s):
        j=i
        while j<len(s) and s[j]==s[i]: j+=1
        if s[i] and j-i>=mi*200: o.append((a+i/200,a+j/200))
        i=j
    return o
_W={}
def palavras(q):
    if q not in _W: _W[q]=[w for s in json.load(open(P("..","txt",f"org-{ARQ[q]}.json"),encoding="utf8")) for w in s]
    return _W[q]
def parte(x,n):
    """divide x segundos em n pedacos de quadros inteiros (a soma fecha no quadro)"""
    t=round(x*FPS);b,r=divmod(abs(t),n);g=1 if t>=0 else -1;return [g*(b+(1 if i<r else 0))/FPS for i in range(n)]
def dupla(faz):
    """monta duas vezes: a segunda estica os respiros para a marca cair no compasso"""
    f=faz(0.)
    for _ in range(3):
        if abs(getattr(f,"falta",0))<.0215: break
        faz.x=getattr(faz,"x",0.)+f.falta;f=faz(faz.x)
    return f
class Filme:
    def __init__(s,id,q,nome,trilha,legenda_y=1338.):
        s.id,s.q,s.nome,s.trilha,s.ly=id,q,nome,trilha,legenda_y;s.pessoa=(re.sub(r"\b(DRA?)\b",r"\1",nome[0].split("|")[1].strip()),nome[1]);s.pessoa=tuple(" ".join(p.capitalize() if len(p)>1 else p.lower() for p in x.split()) for x in s.pessoa);s.I=[];s.n=0;s.C=[];s.D=[];s.W=[];s._pb=[(0,0.)];s.vir=[];s.tn=None;s.alt=0;s.fi=None;s.mus=None;s.efe=[];s.abafa=[];s.sobe=[];s.tr=[];s.pan=[];s.lyem=[];s.sfx=[];s.secos=[];s.FR=round(6*BATIDA[trilha][0]*FPS)      # a frase da marca dura um compasso e meio
    # ---- linha do tempo
    def _junta(s,q,a,plano,funde=False):
        """tomada que continua a anterior sem corte: o zoom segue de onde estava"""
        if not s.I: return 1.
        u=s.I[-1]
        if funde and u["q"]==q and u["plano"]==plano: return u["z0"]+u["emp"]*u["nf"]/FPS
        return u["z0"]+u["emp"]*u["nf"]/FPS if u["q"]==q and u["plano"]==plano and abs(u["a"]+u["nf"]/FPS*u["vel"]-a)<.03 else 1.
    @property
    def segue(s): u=s.I[-1];return u["a"]+u["nf"]/FPS*u["vel"]
    def _add(s,**k): k["z0"]=s._junta(k["q"],k["a"],k["plano"],k.get("funde"));k["n0"]=s.n;s.n+=k["nf"];s.I.append(k);return k
    def fala(s,a,z,tx=None,q=None,plano=None,pmax=.55,fica=.40,dx=0.,empurra=.011,fa=None,gan=None,aj=None,pega=False,fz=None):
        q=q or s.q;pts=[a]
        for s0,s1 in silencios(q,a+.2,z-.2,pmax): pts+=[s0+fica*.55,s1-fica*.45]
        pts.append(z);ini=s.n/FPS
        for i in range(0,len(pts),2):
            pl=plano[i//2%len(plano)] if isinstance(plano,(list,tuple)) else plano
            if pl is None: pl=("aberto","medio")[s.alt%2]
            s.alt+=1;s._add(tipo="fala",grp=round(ini,3),q=q,a=pts[i],nf=max(2,round((pts[i+1]-pts[i])*FPS)),vel=1.,plano=pl,dx=dx,emp=empurra,fa=fa if i==0 else None,fz=fz if i+2>=len(pts) else None,gan=gan)
        ws=[list(w) for w in palavras(q) if a-.12<=w[0]<z-.05 or (pega and w[0]<a-.12 and w[1]>a+.15)]      # pega: primeira palavra que o Whisper esticou para tras
        for k,(i0,i1) in (aj or {}).items(): ws[k][0],ws[k][1]=i0,i1
        if tx:
            t=tx.split();assert len(t)==len(ws),(len(t),len(ws),tx," ".join(w[2].strip() for w in ws))
            for w,y in zip(ws,t): w[2]=y.replace("~","\u00a0")
        s.W+=[dict(q=q,r=w[0],t=max(s.T(w[0],q,ini),ini),f=s.T(w[1],q,ini),x=w[2].strip()) for w in ws if w[2].strip()!="_"];return ini
    def diz(s,segs,tx,q=None,pl="aberto",em=None,dx=0.,empurra=.011,fa=None,fz=None,ajusta=.045,ar=(.0,.0)):
        """fala montada so com os trechos bons (segs), sem 'ééé'. em: emenda de cada juncao, 'f' funde (corte invisivel) ou 'c' corta trocando o plano. As palavras sao alinhadas pela voz"""
        q=q or s.q;e,_=env(q);segs=[tuple(x) for x in segs];em=em or "f"*(len(segs)-1);assert len(em)==len(segs)-1,(em,len(segs))
        def vale(t,r):
            i0,i1=int((t-r)*200),int((t+r)*200)+1;v=np.convolve(e[i0-2:i1+2],np.ones(5)/5,"valid");d=np.abs(np.arange(i0,i1)-t*200)/200;return (i0+int((v+d*60).argmin()))/200
        L=[(vale(a,ajusta) if (i or fa is None) else a,vale(z,ajusta) if (i<len(segs)-1 or fz is None) else z) for i,(a,z) in enumerate(segs)];ini=s.n/FPS;p=pl;S=[]
        for i,(a,z) in enumerate(L):
            if i and em[i-1]=="c": p="medio" if p=="aberto" else "aberto"
            n=max(3,round((z-a)*FPS));a-=(n/FPS-(z-a))/2;S.append((a,a+n/FPS));un=len(L)==1;u=s.I[-1] if s.I else None
            s._add(tipo="fala",grp=round(ini,3),q=q,a=a,nf=n,vel=1.,plano=p,dx=dx,emp=empurra,fa=(fa if i==0 else .014),fz=(fz if i==len(L)-1 else .020),gan=None,funde=bool(i and em[i-1]=="f"))
        s.alt=1 if p=="aberto" else 0
        for w,(a,z,sc) in zip(tx.split(),_alinha(q,S,tx)):
            w=re.sub(r"\{.*\}","",w).replace("~","\u00a0")
            if w!="_": s.W.append(dict(q=q,r=a,t=max(s.T(a,q,ini),ini),f=s.T(z,q,ini),x=w))
        return ini
    def acha(s,tx,n=0):
        """palavras seguidas com esse texto (n: qual ocorrencia)"""
        lim=lambda x:re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKD",x.lower()).encode("ascii","ignore").decode());A=[lim(p) for p in tx.replace("\u00a0"," ").split()];W_=sorted(s.W,key=lambda x:x["t"]);T_=[(k,p) for k,w in enumerate(W_) for p in [lim(y) for y in w["x"].replace("\u00a0"," ").split()]];o=[]
        for i in range(len(T_)-len(A)+1):
            if [p for _,p in T_[i:i+len(A)]]==A: o.append([W_[k] for k in sorted({k for k,_ in T_[i:i+len(A)]})])
        assert len(o)>n,(tx,"nao achei em"," ".join(w["x"] for w in W_));return o[n]
    def em(s,tx,n=0): return s.acha(tx,n)[0]["t"]-.04
    def ate(s,tx,n=0): return s.acha(tx,n)[-1]["f"]
    def dst(s,linhas,segura=.75,fim=None,n=0,**k):
        """destaque achado pelo proprio texto"""
        w=s.acha(" ".join(l[1] for l in linhas),n);assert not any(x.get("d") for x in w),linhas
        q=sum(len(l[1].split(" ")) for l in linhas);assert q==len(w),(q,len(w),linhas)
        for x in w: x["d"]=True
        d=Destaque(linhas,[x["t"]-.05 for x in w],fim if fim else w[-1]["f"]+segura,**k);d.ult=w[-1]["t"];s.D.append(d);return d
    def cala(s,tx,n=0):
        for x in s.acha(tx,n): x["d"]=True
    # ---- v4: transicao, pancada e efeitos
    def som(s,n,t,g=0.,**k): s.sfx.append(dict(n=n,t=round(t,3),g=g,**k))
    def seco(s,a,b,d=-30): s.secos.append([round(a,3),round(b,3),d])
    def sons_final(s):
        """o fim: sopro no circulo, a foto de todo mundo e tirada (camera), a sala aplaude baixo, o grave cai no simbolo"""
        c,f,m=s.circulo_em(),s.foto_em(),s.marca_em();s.som("sopro",c+.26,-3);s.som("camera",f,+1);s.som("batida",f+.02,-3,var=2);s.som("aplauso",f-.05,-3,dur=round(m-f+.5,2),ini=.2);s.som("puxa",m-.02,0);s.som("batida_longa",m+.01,0);s.som("brilho",m+.30,0);s.som("tique",m+23/FPS+.10,0)
    def trans(s,t,tipo,lado=1,forca=1.,som=None,g=0.,var=1):
        """transicao no corte t; som: nome do efeito (None = o de costume, False = sem som)"""
        s.tr.append((round(t*FPS),tipo,lado,forca));pad=dict(foco="foco",chicote="sopro",queima="sopro",negativo="camera2",rajada="batida",clarao="camera")[tipo]
        if som is not False: s.som(som or pad,round(t*FPS)/FPS+(.06 if tipo=="foco" else 0.),g,var=var)
    def golpe(s,t,f=.045,som="batida",g=0.,var=1):
        """frase de impacto: a camera avanca e o grave bate junto"""
        if f: s.pan.append((round(t*FPS),f))
        if som: s.som(som,t,g,var=var)
    def respiro(s,dur,t,vel=.6,q=None,plano="aberto",dx=0.,emp=.011): return s._add(tipo="resp",q=q or s.q,a=t,nf=round(dur*FPS),vel=vel,plano=plano,dx=dx,emp=emp)["n0"]/FPS
    def T(s,x,q=None,desde=0.):
        """tempo do bruto -> tempo do filme (pausa cortada cai na emenda mais proxima)"""
        q=q or s.q;m=(1e9,None)
        for c in s.I:
            if c["tipo"]!="fala" or c["q"]!=q or c["n0"]/FPS<desde-1e-6: continue
            z=c["a"]+c["nf"]/FPS
            if c["a"]-1e-6<=x<=z+1e-6: return c["n0"]/FPS+x-c["a"]
            d=c["a"]-x if x<c["a"] else x-z
            if d<m[0]: m=(d,c["n0"]/FPS if x<c["a"] else (c["n0"]+c["nf"])/FPS)
        return m[1]
    @property
    def fim(s): return s.n/FPS
    def musica(s,trechos): s.mus=trechos
    def some(s,a,z,q=None):
        """palavras que a propria imagem ja mostra (letreiro): saem da legenda"""
        for x in s.W:
            if x["q"]==(q or s.q) and a-.02<=x["r"]<z: x["d"]=True
    def trilha_auto(s,VI,MA,v,m,mais=0):
        """monta a trilha inteira: compasso v cai na virada, compasso m cai na marca; repete compassos onde a emenda e menos audivel"""
        P_,f0=BATIDA[s.trilha];B=4*P_;D=json.load(open(P("trilha.json")))[s.trilha];K=len(D);N=round((MA-VI)/B-getattr(s,"_x",0)/B)+mais
        def custo(i,j): return 1e3 if not(1<=i<K and 1<=j<K) else D[i-1][j-1]+.6*D[i][j]+2.
        def rota(n,ini,fim):
            """n compassos terminando antes do compasso fim; ini=None: comeco livre"""
            E={(p,9):(0.,[]) for p in ([ini] if ini is not None else range(K))}
            for k in range(n):
                X={}
                for (p,u),(c,h) in E.items():
                    if p>=K: continue
                    q=(p+1,min(u+1,9));
                    if q not in X or X[q][0]>c: X[q]=(c,h)
                    if u+1>=4 and n-k-1>=4:
                        for j in range(1,K-1):
                            if abs(j-p-1)<3 or (ini is None and j>=fim) or (ini is not None and j<ini): continue
                            z=c+custo(p+1,j);q=(j,0)
                            if q not in X or X[q][0]>z: X[q]=(z,h+[(k+1,p+1,j)])
                E=X
            L=[(c,h) for (p,u),(c,h) in E.items() if p==fim];return min(L,key=lambda x:x[0])
        def trechos(n,ini,fim,h):
            p=fim-n+sum(b-a for _,b,a in h) if ini is None else ini;o=[];k0=0
            for k,i,j in h: o.append([f0+p*B,f0+i*B]);p=j
            o.append([f0+p*B,f0+fim*B]);return o
        np_=math.ceil((VI-.02)/B);a=None
        if np_<=v and f0+v*B>=VI: pre=[[f0+v*B-VI,f0+v*B]]
        else: c,h=rota(np_,None,v);a=h;pre=trechos(np_,None,v,h);pre[0][0]+=np_*B-VI
        c,h=rota(N,v,m);pos=trechos(N,v,m,h);pos[-1][1]+=s.fim-MA
        if abs(pre[-1][1]-pos[0][0])<1e-6: pre[-1][1]=pos[0][1];pos=pos[1:]
        s.mus=[tuple(x) for x in pre+pos];s.falta=N*B-(MA-VI);print(f"virada {VI:.2f} marca {MA:.2f} compassos {(MA-VI)/B:.3f} (falta {s.falta:+.3f}s) | emendas antes {a} depois {h}");return s
    def marca_em(s): return (s.fi["n0"]+s.fi["ns"]+FOTO+s.FR)/FPS
    def foto_em(s): return (s.fi["n0"]+s.fi["ns"]+FOTO)/FPS
    def circulo_em(s): return (s.fi["n0"]+s.fi["ns"])/FPS
    def bate(s,t,tol=.13):
        """encaixa o corte na batida mais proxima, se estiver perto"""
        if not s.mus: return t
        P_,f=BATIDA[s.trilha];o=0.
        for a,z in s.mus:
            if t<o+z-a or (a,z)==s.mus[-1]:
                m=a+t-o;k=round((m-f)/P_);b=f+k*P_-a+o;return b if abs(b-t)<=tol else t
            o+=z-a
        return t
    def cobre(s,ini,fim,obj,fi=0,fo=0,bate=True):
        a=s.bate(ini) if bate is True or bate=="ini" else ini;b=s.bate(fim) if bate is True or bate=="fim" else fim;s.C.append(dict(a=round(a*FPS),b=round(b*FPS),o=obj,fi=fi,fo=fo,g=None));return b
    def pb(s,*k): s._pb=sorted(k)
    def virada(s,t): s.vir.append(round(t*FPS))
    def nome_em(s,t,dur=3.3): s.tn=(t,dur)
    def destaque(s,a,z,linhas,q=None,segura=.75,fim=None,**k):
        q=q or s.q;w=[x for x in s.W if x["q"]==q and a-.02<=x["r"]<z and not x.get("d")];n=sum(len(l[1].split(" ")) for l in linhas)
        assert n==len(w),(n,len(w)," ".join(x["x"] for x in w),linhas)
        for x in w: x["d"]=True
        d=Destaque(linhas,[x["t"]-.05 for x in w],fim if fim else w[-1]["f"]+segura,**k);d.ult=w[-1]["t"];s.D.append(d);return d
    def letreiro(s,linhas,ts,fim,**k):
        """texto que nao e fala dela (pergunta do entrevistador): tempos dados a mao"""
        d=Destaque(linhas,ts,fim,**k);d.ult=ts[-1];s.D.append(d);return d
    def final(s,t,vel,sorriso,foco,pico,q=None,plano="aberto",cta="Acesse o link na bio",dx=0.):
        """t: inicio do sorriso no bruto; sorriso: segundos de tela antes do circulo; pico: instante em que a imagem para"""
        s.fi=dict(q=q or s.q,a=t,vel=vel,n0=s.n,ns=round(sorriso*FPS),foco=foco,pico=pico,plano=plano,cta=cta,dx=dx,z0=s._junta(q or s.q,t,plano));s.fi["nf"]=s.fi["ns"]+FOTO+s.FR+CAUDA;s.n+=s.fi["nf"]
    # ---- legendas
    def ajusta(s):
        SEGURA=.50
        if getattr(s,"_aj",0): return
        s._aj=1
        for d in s.D:
            p=[w["t"]-.04 for w in s.W if not w.get("d") and w["t"]-.04>d.ini];e_=[e.ini-.1 for e in s.D if e.ini>d.ini and abs(e.y-d.y)<(e.h+d.h)/2+40]
            if p: d.fim=min(d.fim,max(min(p)-.17,d.ult+SEGURA))   # a ultima palavra fica pelo menos SEGURA s; a legenda seguinte espera
            if e_: d.fim=min(d.fim,min(e_))
    def legendas(s,maxc=23):
        s.ajusta()
        L=[];g=[];W_=sorted(s.W,key=lambda x:x["t"])
        def fecha():
            if g: L.append([g[0]["t"],g[-1]["f"]," ".join(x["x"] for x in g),list(g)]);g.clear()
        for x in W_:
            if x.get("d"): fecha();L.append([x["t"],x["f"],None,[]]);continue
            if g and (len(" ".join(y["x"] for y in g))+1+len(x["x"])>maxc or x["t"]-g[-1]["f"]>.7): fecha()
            g.append(x)
            if re.search(r"[,.?!;:]$",x["x"]): fecha()
        fecha();o=[]
        i=0
        while i<len(L)-1:      # nada de palavra curta sozinha na tela
            a,b=L[i],L[i+1]
            if a[2] and b[2] and not re.search(r"[,.?!;:]$",a[2]) and len(b[2])<=4 and len(a[2])+1+len(b[2])<=maxc+5: L[i]=[a[0],b[1],a[2]+" "+b[2],a[3]+b[3]];del L[i+1];continue
            i+=1
        def vis(i):            # quanto a legenda i fica na tela antes da proxima legenda ou destaque
            a=L[i][0];return min([L[j][0] for j in range(i+1,len(L))][:1]+[d.ini for d in s.D if d.ini>=a-.01]+[1e9])-a
        for i in range(1,len(L)):   # palavra sozinha que piscaria (menos de .45 s): junta com a anterior ou puxa a ultima palavra dela
            a,b=L[i-1],L[i]
            if not(a[2] and b[2]) or len(b[3])!=1 or vis(i)>=.45 or a[2][-1] in ".?!" or b[0]-a[1]>.7: continue
            if len(a[2])+1+len(b[2])<=maxc+5: L[i-1]=[a[0],b[1],a[2]+" "+b[2],a[3]+b[3]];L[i]=[b[0],b[1],"",[]]
            elif len(a[3])>=3 and a[2][-1] not in ",;:": m=a[3][-1];r=a[3][:-1];L[i-1]=[a[0],r[-1]["f"]," ".join(x["x"] for x in r),r];L[i]=[m["t"],b[1],m["x"]+" "+b[2],[m]+b[3]]
        L=[l for l in L if l[2] is None or l[2]]
        for i,(a,f,x,_) in enumerate(L):
            if not x: continue
            p=L[i+1][0]-.04 if i+1<len(L) else 1e9;D=[d.ini-.06 for d in s.D if d.ini>=a-.01];z=min([p,f+.45]+D);ant=L[i-1][2] if i else "."
            if ant and ant[-1] in ".?!": x=x[0].upper()+x[1:]
            a0=max([a-.04]+[d.fim+.17 for d in s.D if d.ini<a and d.fim+.17>a-.04])   # espera o destaque sair
            z=min([z]+[c for c in [v/FPS-.02 for v in s.vir]+([s.fi["n0"]/FPS-.02] if s.fi else []) if a<c<z])   # nao atravessa a virada nem o final
            o.append((a0,max(z,a0+.3),x))
        return o
    # ---- quadro
    def m_pb(s,t):
        k=s._pb
        if t<=k[0][0]: return k[0][1]
        for (a,x),(b,y) in zip(k,k[1:]):
            if t<=b: return x+(y-x)*suave((t-a)/max(b-a,1e-6))
        return k[-1][1]
    def geo(s,c,k):
        alt,topo=PLANO[c["plano"]];z=c["z0"]+c["emp"]*k/FPS;dx=c["dx"]
        if isinstance(dx,(list,tuple)):          # a camera acompanha a pessoa: [(tempo do bruto, deslocamento), ...]
            t=min(c["a"]+k/FPS*c["vel"],c.get("pico",1e9));i=0
            while i<len(dx)-2 and t>dx[i+1][0]: i+=1
            (a,x),(b,y)=dx[i],dx[i+1];dx=x+(y-x)*suave((t-a)/(b-a))
        return alt*z,topo-alt*(z-1)*.30,CX[c["q"]]+dx
    def tomada(s,i,nq,quer=None):
        """quadros da fala i; onde a emenda se funde, os dois lados se deformam um no outro por alguns quadros"""
        c=s.I[i];u=s.I[i-1] if c.get("funde") else None;v=s.I[i+1] if i+1<len(s.I) and s.I[i+1].get("funde") else None;h=MORFA;g=entrevista(c["q"],c["a"],nq,c["vel"]);A=list(entrevista(u["q"],u["a"]+u["nf"]/FPS,h)) if u else None;B=None
        for k in range(nq):
            im=next(g)
            if quer is not None and c["n0"]+k not in quer: yield im;continue
            if A and k<h: im=meio(A[k],im,suave((h+k+.5)/(2*h)))
            if v and k>=c["nf"]-h:
                if B is None: B=list(entrevista(v["q"],v["a"]-h/FPS,h))
                j=k-(c["nf"]-h);im=meio(im,B[j],suave((j+.5)/(2*h)))
            yield im
        g.close()
    def render(s,quais=None):
        """gera (n, quadro uint8). quais: conjunto de quadros (modo conferencia)"""
        LEG=s.legendas();J=s.I+([dict(s.fi,tipo="final",emp=.012)] if s.fi else [])
        for ic,c in enumerate(J):
            N=range(c["n0"],c["n0"]+c["nf"])
            if quais is not None and not any(n in quais for n in N): continue
            cob=[x for x in s.C if x["a"]<c["n0"]+c["nf"] and x["b"]>c["n0"]]
            so=all(any(x["o"].cheio and x["a"]+x["fi"]<=n<x["b"]-x["fo"] for x in cob) for n in N);ult=max([n for n in N if quais is None or n in quais])
            g=None if so else s.tomada(ic,min(c["nf"],ult-c["n0"]+1),None if any(d.atras for d in s.D) else quais) if c["tipo"]!="final" else freia(c["q"],c["a"],min(c["ns"]+FOTO+10,ult-c["n0"]+1),c["vel"],c["ns"],c["pico"])
            if any(d.atras for d in s.D): recorte().zera()
            for k,n in enumerate(N):
                if n>ult: break
                t=n/FPS;im=next(g,None) if g else None
                at=[d for d in s.D if d.atras and d.ini-.45<=t<=d.fim+.3] if im is not None else []
                x=next((x for x in s.C if x["a"]<=n<x["b"]),None);fc=None
                if x:
                    if x["g"] is None:
                        if quais is not None and type(x["o"]) in (V,AM,F): x["o"].quer={q-x["a"] for q in quais if x["a"]<=q<x["b"]}
                        x["g"]=x["o"].quadros(x["b"]-x["a"]);x["k"]=x["a"]
                    while x["k"]<=n: fc=next(x["g"]);x["k"]+=1
                    if x["k"]>=x["b"] and hasattr(x["g"],"close"): x["g"].close()
                mt=recorte()(im) if at and not(x and x["o"].cheio and x["fi"]==0) else None
                if quais is not None and n not in quais: continue
                if c["tipo"]=="final":
                    fr=s.fecho(c,k,im)
                    for v,tp,la,fo in s.tr:
                        if -TR[tp][0]<=n-v<TR[tp][1]: fr=transita(fr,n-v,tp,la,fo)
                    yield n,np.clip(fr,0,255).astype(np.uint8);continue
                chao=im is not None and not(x and x["o"].cheio and x["a"]+x["fi"]<=n<x["b"]-x["fo"])
                if chao: alt,topo,cx=s.geo(c,k);fr,mt=abre(im,cx,alt,topo,mt)
                else: fr=None;mt=None
                if x:
                    if x["o"].cheio:
                        o=fc.astype(np.float32);w=min(1,(n-x["a"]+1)/(x["fi"]+1),(x["b"]-n)/(x["fo"]+1));fr=o if fr is None else esmaece(fr,o,suave(w))
                        if w>.5: mt=None
                    else: fr=cola(fr,fc);mt=None
                fr=pb(fr,s.m_pb(t))
                for d in s.D:
                    if d.atras:
                        a=d.alfa(t)
                        if a is not None: veste(fr,a,d.cor,mt,.35)
                for v in s.vir:
                    p=(n-v+3)/17
                    if 0<p<1: fr=vazamento(fr,p)
                for v,tp,la,fo in s.tr:
                    if -TR[tp][0]<=n-v<TR[tp][1]: fr=transita(fr,n-v,tp,la,fo)
                for v,f in s.pan:
                    if 0<=n-v<13: fr=pancada(fr,n-v,f)
                fr=acaba(fr,n);s.texto(fr,t,LEG);yield n,np.clip(fr,0,255).astype(np.uint8)
            if g: g.close()
    def texto(s,fr,t,LEG):
        for d in s.D:
            if not d.atras:
                a=d.alfa(t)
                if a is not None:
                    if d.raios: fr[:]=raios(fr,a,(t-d.ini-.1)/max(d.fim-d.ini,.6))
                    veste(fr,a,d.cor)
        for a,z,x in LEG:
            if a<=t<z: p=min(1,(t-a+1/FPS)/.11);q=min(1,(z-t)/.07);poe(fr,x,47,640,W/2,next((y for b,c,y in s.lyem if b<=a+.03<c),s.ly),p*q,dy=9*(1-ease(p)))
        if s.tn:
            t0,du=s.tn;p=(t-t0)/.55;q=(t0+du-t)/.35
            if p>0 and q>0:
                e,r=expo(p),ease(q);x=92-46*(1-e);y=1150.;al=min(1,p*1.8)*r;h=int(96*e*r)
                if h>2: yy=int(y-38+(96-h)/2);R=fr[yy:yy+h,74:78];R[:]=R*(1-al)+CREME*al
                for tx,pe,ta,yb,dl in((s.nome[0],720,33,y,0.),(s.nome[1],460,31,y+42,.10)):
                    pp=(t-t0-dl)/.5
                    if pp>0: poe(fr,tx,ta,pe,102-60*(1-expo(pp)),yb,min(1,pp*1.6)*r,tr=-.035,sombra=.7,esq=True)
    # ---- final: sorriso, circulo com o nome, todo mundo no evento com a frase da marca, simbolo e chamada
    def frase(s,k):
        """foto de todo mundo em tela cheia, no petroleo da marca, com a assinatura em Garda. k: quadro da cena"""
        if not hasattr(s,"_fo"):
            n=s.FR+8;s._fo=F("b18",(.500,.470,.668),(.500,.470,.722),curva=lambda p:1-(1-p)**1.9).quadros(n);s._fk=-1
            y=np.arange(H,dtype=np.float32)[:,None,None];g=.86*(1-np.clip((y-250)/860,0,1)**1.25)+.62*np.clip((y-1430)/490,0,1)**1.1;s._fg=(np.clip(g,.10,.90),np.array([51,51,4],np.float32))
            b=1/FPS;t=lambda *q:[x*b for x in q];est=lambda ta:dict(g=(ta,"GardaNovaII",.012));fim=(s.FR-13)*b
            s._fd1=Destaque([("g","ONDE A NOVA"),("g","CLÍNICA SE")],t(6,9,11,15,20),fim,y=376,larg=960,est=est(136),ent=.30);s._fd2=Destaque([("g","CONSTRÓI")],t(25),fim+.03,y=612,larg=980,est=est(196))
        while s._fk<k: s._fi=next(s._fo);s._fk+=1
        g,o=s._fg;fr=s._fi.astype(np.float32);fr=fr*(1-g)+o*g*(.55+.45*fr.mean(2,keepdims=True)/120);t=k/FPS
        for d,c in((s._fd1,CREME),(s._fd2,VERDE)):
            a=d.alfa(t)
            if a is not None:
                if d is s._fd2: fr=raios(fr,a,(t-d.ini)/1.25,cor=(195,255,120),forca=.55)
                veste(fr,a,c,None,.35)
        return fr
    def fecho(s,c,k,im):
        ns=c["ns"];ur=k-ns;F1=FOTO+s.FR;u=ur-F1+43;nq=c["n0"]+k      # ur: desde que o circulo comeca a fechar; u: tempo do simbolo (43 = marca)
        if im is not None: s._ul=im
        if ur<FOTO: alt,topo,cx=s.geo(c,k);fr,_=abre(s._ul,cx,alt,topo)
        if ur<0: return acaba(fr,nq)
        A,S,NM=marca();LX,LY,E=540.,612.,.4114;cyS=LY+(232.5-29)*E;rx,ry=179*E,203.5*E
        yy,xx=np.mgrid[0:H,0:W].astype(np.float32) if not hasattr(s,"_xy") else s._xy;s._xy=(yy,xx)
        if not hasattr(s,"_fd"):
            d=((xx-540)/900)**2+((yy-820)/1150)**2;s._fd=np.array([51,51,4],np.float32)*(1.30-.75*np.clip(d,0,1))[...,None]
        o=s._fd.copy();R0,R1=1420.,346.
        if ur<FOTO+8:                  # o circulo fecha no rosto, segura o nome, toma folego e abre para a foto
            fx,fy=c["foco"];p=ease(ur/20) if ur<20 else 1.;p=suave(p)*.35+p*.65;X=fx+(540-fx)*p;Y=fy+(760-fy)*p;R=R0+(R1-R0)*p
            if ur<FOTO:
                R-=22*suave((ur-FOTO+6)/6);g=cv2.warpAffine(acaba(fr,nq),np.float32([[1,0,X-fx],[0,1,Y-fy]]),(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE);v=suave((ur-FOTO+5)/5);g=g*(1+.35*v)
            else: q=expo((ur-FOTO+1)/8);R=R1-22+(1560-R1)*q;Y=Y+(960-Y)*q;g=acaba(s.frase(ur-FOTO),nq,.6)
            d=np.sqrt(((xx-X)/R)**2+((yy-Y)/R)**2);a=np.clip((1-d)*R+.5,0,1)[...,None];o=o*(1-a)+g*a;al=min(1,ur/12)*(1-suave((ur-FOTO+5)/5));gp=16.
            if al>0:
                r=np.abs(d*R-(R+gp));gi=(np.arctan2(xx-X,-(yy-Y))/(2*math.pi))%1.;a=(np.clip(2.6-r,0,1)*np.clip((suave((ur-6)/26)*1.02-gi)*90,0,1)*al)[...,None];o=o*(1-a)+CREME*a
                for tx,pe,ta,yb,dl in((s.pessoa[0],720,56,Y+R1+118,9),(s.pessoa[1],460,37,Y+R1+170,12)):
                    pp=expo((ur-dl)/13)
                    if pp>0: poe(o,tx,ta,pe,540,yb,min(1,pp*1.4)*al,tr=-.035,cor=CREME,sombra=0.,dy=26*(1-pp))
            if ur>=FOTO: p=(1-(ur-FOTO)/7)**2;o=255-(255-np.clip(o,0,255))*(1-np.array([.80,.86,.90],np.float32)*p)
            return o
        if u<26: return acaba(s.frase(ur-FOTO),nq,.6)
        if u<46:                       # a iris fecha a foto e ela vira o miolo do simbolo
            q=suave((u-26)/17);ex=math.exp(math.log(1300)+(math.log(rx)-math.log(1300))*q);ey=math.exp(math.log(1300)+(math.log(ry)-math.log(1300))*q);Y=960+(cyS-960)*suave(q*1.15);e=1-.45*q
            g=s.frase(min(ur-FOTO,s.FR+6));g=cv2.warpAffine(g,np.float32([[e,0,540*(1-e)],[0,e,Y-e*(960+80*q)]]),(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            br=suave((u-34)/8);g=g*(1-br)+CREME*br;d=np.sqrt(((xx-540)/ex)**2+((yy-Y)/ey)**2);a=np.clip((1-d)*min(ex,ey)+.5,0,1)[...,None];o=o*(1-a)+g*a
        if u>=40:                      # simbolo: o miolo ganha a estrela e as elipses saem de tras dele
            w0=suave((u-40)/6);g=expo((u-44)/16);d=np.sqrt(((xx-LX)/(rx*1.02))**2+((yy-cyS)/(ry*1.02))**2)
            if u>=46:
                dentro=np.clip((1-d)*rx+.5,0,1);a=(S*dentro)[...,None];o=o*(1-a)+CREME*a
            elif w0>0:
                dentro=np.clip((1-d)*rx+.5,0,1);f=(dentro*(1-S)*w0)[...,None];o=o*(1-f)+s._fd*f
            if g>0:
                sx=.42+.58*g;ab=cv2.warpAffine(S,np.float32([[sx,0,LX*(1-sx)],[0,1,0]]),(W,H));d2=np.sqrt(((xx-LX)/(rx*1.085))**2+((yy-cyS)/(ry*1.045))**2);a=(ab*np.clip((d2-1)*rx+.5,0,1)*min(1,g*1.5))[...,None];o=o*(1-a)+CREME*a
        if u>=52:                      # nome sobe por linha
            for j,(ya,yb) in enumerate(((LY+.4114*545,LY+.4114*822),(LY+.4114*822,LY+.4114*1100))):
                p=expo((u-52-j*3)/17)
                if p<=0: continue
                ya,yb=int(ya),int(yb);dy=(1-p)*86;N=cv2.warpAffine(NM,np.float32([[1,0,0],[0,1,dy]]),(W,H))[ya:yb];a=(N*min(1,p*1.3))[...,None];o[ya:yb]=o[ya:yb]*(1-a)+CREME*a
        if u>=66 and c["cta"]:
            p=expo((u-66)/15);a=min(1,(u-65)/8);bw,bh=534.,92.;bx,by=540.,1194.+26*(1-p);dx_=np.abs(xx[int(by-70):int(by+70)]-bx)-(bw/2*(.86+.14*p)-bh/2);dy_=np.abs(yy[int(by-70):int(by+70)]-by);d=np.sqrt(np.clip(dx_,0,None)**2+dy_**2);m=(np.clip(bh/2-d+.5,0,1)*a)[...,None]
            R=o[int(by-70):int(by+70)];R[:]=R*(1-m)+VERDE*m;poe(o,c["cta"],41,680,bx,by+14.5,a,tr=-.03,cor=np.array([51,51,4],np.float32),sombra=0.)
        o=acaba(o,nq,.7);f=min(1,(c["nf"]-k)/11);return o*f
    # ---- saida para o som
    def exporta(s):
        u=s.fi["n0"]+s.fi["ns"] if s.fi else s.n
        J=dict(id=s.id,tot=s.n/FPS,trilha=s.trilha,mus=s.mus,falas=[dict(q=c["q"],a=c["a"],nf=c["nf"],t=c["n0"]/FPS,grp=c["grp"],fa=c.get("fa"),fz=c.get("fz"),gan=c.get("gan")) for c in s.I if c["tipo"]=="fala"],resp=[(c["n0"]/FPS,(c["n0"]+c["nf"])/FPS) for c in s.I if c["tipo"]=="resp"],
            viradas=[v/FPS for v in s.vir],destaques=[d.ini for d in s.D],faixas=[x["a"]/FPS+t for x in s.C if isinstance(x["o"],Faixas) for t in x["o"].ts],efe=s.efe,abafa=s.abafa,sobe=s.sobe,
            final=dict(ini=s.fi["n0"]/FPS,circulo=u/FPS,foto=(u+FOTO)/FPS,marca=(u+FOTO+s.FR)/FPS,cta=(u+FOTO+s.FR+23)/FPS) if s.fi else None,legendas=s.legendas())
        if s.sfx: J["sfx"]=sorted(s.sfx,key=lambda x:x["t"])
        if s.secos: J["seco"]=s.secos
        json.dump(J,open(os.path.join(TMP,s.id+".json"),"w",encoding="utf8"),ensure_ascii=False,indent=1);return J
    def resumo(s):
        print(f"== {s.id}: {s.n/FPS:.2f}s, {len(s.I)} trechos, {len(s.C)} coberturas, {len(s.D)} destaques")
        cb=np.zeros(s.n,bool)
        for x in s.C: cb[x["a"]:x["b"]]=1
        print(f"   B-roll em {cb[:s.fi['n0'] if s.fi else None].mean()*100:.0f}% do corpo")
        for u,c in zip(s.I,s.I[1:]):
            n=c["n0"]
            if not cb[n] and not cb[n-1] and u["plano"]==c["plano"] and u["q"]==c["q"] and not c.get("funde"): print(f"   PULO sem cobertura em {n/FPS:.2f}s ({u['q']} {u['a']+u['nf']/FPS:.2f} -> {c['a']:.2f}) plano {c['plano']}")
        for a,z,x in s.legendas(): print(f"   {a:6.2f}-{z:6.2f} {x}")
        for d in s.D: print(f"   DESTAQUE {d.ini:6.2f}-{d.fim:6.2f} {' / '.join(''.join(g[0] for g in l[5]) for l in d.L)}")
        CT=json.load(open(P("cortes.json")))
        for x in s.C:
            D=(x["b"]-x["a"])/FPS;it=[(x["o"],D)] if not isinstance(x["o"],Faixas) else [(o,D-t) for o,t in zip(x["o"].i,x["o"].ts)]
            for o,d in it:
                if not isinstance(o,V) or isinstance(o,Parado): continue
                if o.k not in CT: print(f"   (sem cortes mapeados: {o.k})");continue
                z=o.t+d*o.vel;q=[b for a,b in CT[o.k] if o.t+.02<b<z+.05]
                if q: print(f"   !! {x['a']/FPS:.2f}s {o.k} {o.t:.2f}-{z:.2f} atravessa corte em {q}")
                if z>o.dur: print(f"   !! {o.k} acaba antes: {z:.2f} > {o.dur:.2f}")
        for v,tp,_,_ in sorted(s.tr): print(f"   transicao {v/FPS:6.2f} {tp}")
        for v,f in s.pan: print(f"   golpe {v/FPS:6.2f}")
        for x in sorted(s.C,key=lambda x:x['a']): print(f"   cobre {x['a']/FPS:6.2f}-{x['b']/FPS:6.2f} ({(x['b']-x['a'])/FPS:.2f}) {type(x['o']).__name__} {getattr(x['o'],'k','')} {getattr(x['o'],'t','')}")
@lru_cache(1)
def marca():
    E=.4114;o=[]
    for n in("tudo","simbolo","nome"):
        a=cv2.imread(P("marca",f"v-{n}.png"),-1)[:1130,:,3].astype(np.float32)/255;e=cv2.resize(a,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA);o.append(cv2.warpAffine(e,np.float32([[2*E,0,540-809.5*E],[0,2*E,612-29*E]]),(W,H),flags=cv2.INTER_LINEAR))
    return o
def grava(f,saida,crf="17"):
    p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-vf","scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd,format=yuv420p","-c:v","libx264","-preset","medium","-crf",crf,"-maxrate","18M","-bufsize","36M","-g","48","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",saida],stdin=subprocess.PIPE);import time;t0=time.time()
    for n,fr in f.render():
        p.stdin.write(fr.tobytes())
        if n%120==0: print(f"{f.id} {n}/{f.n} {time.time()-t0:.0f}s",flush=True)
    p.stdin.close();assert p.wait()==0
if __name__=="__main__":
    f=importlib.import_module("edl_"+sys.argv[1]).f;f.exporta();f.resumo();m=sys.argv[2]
    if m=="folha":
        pa=float(sys.argv[3]) if len(sys.argv)>3 else 1.;q={min(f.n-1,round(x*FPS)) for x in np.arange(.5*pa,f.n/FPS,pa)};o=[]
        for n,fr in f.render(q): x=cv2.resize(fr,(270,480),interpolation=cv2.INTER_AREA);cv2.putText(x,f"{n/FPS:.1f}",(6,22),0,.6,(0,0,0),4);cv2.putText(x,f"{n/FPS:.1f}",(6,22),0,.6,(0,255,255),1);o.append(x)
        for p in range(0,len(o),27):
            s=o[p:p+27]
            while len(s)%9: s.append(o[0]*0)
            cv2.imwrite(os.path.join(TMP,f"{f.id}-folha{p//27}.jpg"),np.vstack([np.hstack(s[i:i+9]) for i in range(0,len(s),9)]),[1,88]);print("folha",p//27)
    elif m=="quadros":
        q=sorted({round(float(x)*FPS) for x in sys.argv[3].split(",")});o=[fr for n,fr in f.render(set(q))];k=float(sys.argv[5]) if len(sys.argv)>5 else .5
        cv2.imwrite(sys.argv[4],np.hstack([cv2.resize(x,None,fx=k,fy=k,interpolation=cv2.INTER_AREA) for x in o]),[1,92])
    elif m=="video": grava(f,sys.argv[3] if len(sys.argv)>3 else os.path.join(TMP,f.id+"-mudo.mp4"))
