"""motor.py: motor dos depoimentos v2 (24 q/s).
Linha do tempo guiada pela voz, entrevista em quadro aberto, B-roll com olhar unico, faixas, foto com profundidade,
destaque que substitui a legenda (com opcao de passar por tras da cabeca), virada do preto e branco para a cor e final em circulo."""
import os,re,json,glob,math,subprocess,wave
import numpy as np,cv2
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
W,H,FPS=1080,1920,24;RAW=60000/1001
AQ=os.path.dirname(os.path.abspath(__file__));P=lambda *a:os.path.join(AQ,*a)
cv2.setNumThreads(4)
ARQ=dict(A="entrevista_1",B="entrevista_2")   # letra usada na EDL = começo do nome do arquivo bruto
_a=json.load(open(P("idx.json"),encoding="utf8"));_b=json.load(open(P("idx2.json"),encoding="utf8"))
def fonte_de(k):
    if k=="am": return P("am.mp4")
    return P((_a if k[0]=="a" else _b)[int(k[1:])]["b"])
def ease(p): p=min(max(p,0.),1.);return 1-(1-p)**3
def suave(p): p=min(max(p,0.),1.);return p*p*(3-2*p)
def expo(p): p=min(max(p,0.),1.);return 1. if p>=1 else 1-2**(-10*p)
def esmaece(a,b,x):
    if x<=0: return a
    if x>=1: return b
    return cv2.addWeighted(a,1-x,b,x,0)
# ------------------------------------------------------------------ leitura
def le(path,t0,n,vf,w,h):
    p=subprocess.Popen(["ffmpeg","-v","error","-threads","4","-ss",f"{max(t0,0):.4f}","-i",path,"-an","-vf",vf,"-frames:v",str(n),"-f","rawvideo","-pix_fmt","bgr24","-"],stdout=subprocess.PIPE,bufsize=w*h*3)
    u=None
    try:
        for k in range(n):
            b=p.stdout.read(w*h*3)
            if len(b)==w*h*3: u=np.frombuffer(b,np.uint8).reshape(h,w,3)
            if u is None: raise RuntimeError(f"sem quadro: {path} {t0}")
            yield u
    finally:
        p.stdout.close();p.kill();p.wait()
@lru_cache(None)
def sonda(path):
    r=subprocess.run(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=width,height,r_frame_rate:format=duration","-of","json",path],capture_output=True,text=True).stdout;j=json.loads(r);s=j["streams"][0];a,b=s["r_frame_rate"].split("/")
    return s["width"],s["height"],int(a)/int(b),float(j["format"]["duration"])
DEC="scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp"
# ------------------------------------------------------------------ entrevista em quadro aberto
MW,MH=1504,1440
JAN={}
for d_ in("mz","mzL"):
    for f in glob.glob(P(d_,"C99*.mp4")):
        m=re.match(r"(C99\d\d)-([\d.]+)\.mp4$",os.path.basename(f))
        if m: JAN.setdefault(m[1],[]).append((d_=="mzL",float(m[2]),f))
for v in JAN.values(): v.sort()
def janela(arq,t,z=None):
    """a janela que contem o trecho t a z; a limpa ganha; se nenhuma contem tudo, a que vai mais longe"""
    c=ARQ[arq][-5:];z=t+.1 if z is None else z;L=[]
    for li,a,f in JAN[c]:
        if a<=t+.02:
            ini=math.ceil(a*RAW-1e-6)/RAW;fim=ini+sonda(f)[3];L.append((fim>=z-.03,li if fim>=z-.03 else False,min(fim-z,0) if fim<z-.03 else a,f,ini))
    assert L,(arq,t);x=max(L);return x[3],x[4]
def entrevista(arq,t,n,vel=1.):
    f,ini=janela(arq,t,t+(n-1)/FPS*vel);off=max(0,t-ini)
    return le(f,off,n,f"setpts=(PTS-STARTPTS)/{vel},fps={FPS}:start_time=0:round=near,{DEC}",MW,MH)
def freia(arq,t,n,vel,ns,pico):
    """ate o quadro ns corre na velocidade vel; dali em diante vai parando ate o instante pico do bruto (o sorriso segura)"""
    f,ini=janela(arq,t,pico);off=max(0,t-ini);r=max(pico-(t+ns/FPS*vel),.02);g=le(f,off,int((pico-t)*RAW)+4,DEC,MW,MH);A=next(g);ia=0;B=None
    for k in range(n):
        s=k/FPS*vel if k<=ns else ns/FPS*vel+r*(1-math.exp(-(k-ns)/FPS*vel/r));p=s*RAW;j=int(p+1e-6);fr=p-j
        while ia<j: A=B if B is not None else next(g);B=None;ia+=1
        if fr>.12 and B is None: B=next(g)
        yield A if fr<=.12 else B if fr>=.88 else meio(A,B,fr)
    g.close()
@lru_cache(256)
def _k(r):
    lo,hi=1e-3,60.
    for _ in range(60):
        k=(lo+hi)/2
        if k/(1-np.exp(-k))<r: lo=k
        else: hi=k
    return k
def mapa_y(alt,topo,hs):
    s=hs/alt;y=np.arange(H,dtype=np.float64);v=y-topo;y1=topo+alt;src=.15*alt;L=src+max(H-y1,1.);k=_k(round(L/src,4))
    o=v.copy();m=y>y1-src;t=(y[m]-(y1-src))/L;o[m]=alt-src+src*(1-np.exp(-k*t))/(1-np.exp(-k))
    if topo>0:
        sr=.05*alt;Lt=topo+sr;kt=_k(round(Lt/sr,4));m=y<topo+sr;t=(topo+sr-y[m])/Lt;o[m]=sr-sr*(1-np.exp(-kt*t))/(1-np.exp(-kt))
    return np.clip(o*s,0,hs-1.001).astype(np.float32)
@lru_cache(64)
def luz(alt,topo,forca=.93):
    y=np.arange(H,dtype=np.float32);y1=topo+alt;a=y1-.36*alt;g=np.clip((y-a)/(min(y1+120,H)-a),0,1);g=g*g*(3-2*g)*forca
    t=np.clip((300-y)/300,0,1)**1.6*.5
    return ((1-g)*(1-t))[:,None,None].astype(np.float32),g[:,None,None].astype(np.float32)*np.array([15,14,9],np.float32)
@lru_cache(64)
def rampas(alt,topo):
    y=np.arange(H,dtype=np.float32);y1=topo+alt;s=lambda a,b:(lambda p:p*p*(3-2*p))(np.clip((y-a)/max(b-a,1),0,1))
    w1=s(y1-.07*alt,y1+70);w2=s(y1+40,y1+260);c=1-s(topo-.01*alt-20,topo+.04*alt) if topo>10 else y*0
    return w1[:,None,None],w2[:,None,None],c[:,None,None]
def abre(im,cx,alt,topo,matte=None):
    """im: bruto 1440 de altura; cx: centro na imagem; devolve float32 (e o recorte da pessoa com a mesma geometria)"""
    hs,ws=im.shape[:2];s=hs/alt;w=W*s;x=min(max(cx-w/2,0),ws-w-1);my=mapa_y(alt,topo,hs);mx=(x+np.arange(W)*s).astype(np.float32)
    X=np.repeat(mx[None],H,0);Y=np.repeat(my[:,None],W,1)
    fr=cv2.remap(im,X,Y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    A,T=round(alt/4)*4,round(topo/4)*4;w1,w2,c=rampas(A,T);y0=max(0,int(T+A-.07*A)-8)//8*8
    b=fr[y0:];q=cv2.resize(b,(W//4,b.shape[0]//4),interpolation=cv2.INTER_AREA)
    b1=cv2.resize(cv2.GaussianBlur(q,(0,0),1.6),(W,b.shape[0]),interpolation=cv2.INTER_LINEAR);b2=cv2.resize(cv2.GaussianBlur(q,(0,0),5),(W,b.shape[0]),interpolation=cv2.INTER_CUBIC)
    b=b*(1-w1[y0:])+b1*w1[y0:];fr[y0:]=b*(1-w2[y0:])+b2*w2[y0:]
    if T>10:
        z=(int(T+.04*A)+12)//4*4;q=cv2.resize(fr[:z],(W//4,z//4),interpolation=cv2.INTER_AREA);b1=cv2.resize(cv2.GaussianBlur(q,(0,0),2.4),(W,z),interpolation=cv2.INTER_LINEAR);fr[:z]=fr[:z]*(1-c[:z])+b1*c[:z]
    l,g=luz(A,T);fr=fr*l+g
    if matte is None: return fr,None
    k=matte.shape[0]/hs;return fr,cv2.remap(matte,X*k,Y*k,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
PLANO={"aberto":(1230.,230.),"medio":(1440.,128.),"largo":(1120.,330.)}
CX=dict(F=752.,C=752.,R=752.,S=752.,G=752.)
# ------------------------------------------------------------------ recorte da pessoa (texto por tras da cabeca)
class Recorte:
    def __init__(s):
        import onnxruntime as ort
        o=ort.SessionOptions();o.intra_op_num_threads=5;s.s=ort.InferenceSession(P("modelos","rvm_mobilenetv3_fp32.onnx"),o,providers=["CPUExecutionProvider"]);s.zera()
    def zera(s): s.r=[np.zeros((1,1,1,1),np.float32)]*4
    def __call__(s,bgr,lado=960,dr=.4):
        h,w=bgr.shape[:2];k=lado/max(h,w);im=cv2.resize(bgr,(int(w*k)//8*8,int(h*k)//8*8),interpolation=cv2.INTER_AREA)
        x=im[...,::-1].astype(np.float32).transpose(2,0,1)[None]/255;o=s.s.run(None,{"src":x,"r1i":s.r[0],"r2i":s.r[1],"r3i":s.r[2],"r4i":s.r[3],"downsample_ratio":np.array([dr],np.float32)})
        s.r=o[2:];return o[1][0,0]
_rec=None
def recorte():
    global _rec
    if _rec is None: _rec=Recorte()
    return _rec
# ------------------------------------------------------------------ B-roll
@lru_cache(1)
def cortes(): return json.load(open(P("cortes.json")))
_dis=None
def meio(a,b,t):
    """quadro intermediario por fluxo optico (camera lenta)"""
    global _dis
    if _dis is None: _dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    h,w=a.shape[:2];k=.5;ga=cv2.resize(cv2.cvtColor(a,cv2.COLOR_BGR2GRAY),None,fx=k,fy=k,interpolation=cv2.INTER_AREA);gb=cv2.resize(cv2.cvtColor(b,cv2.COLOR_BGR2GRAY),None,fx=k,fy=k,interpolation=cv2.INTER_AREA)
    f=cv2.resize(cv2.GaussianBlur(_dis.calc(ga,gb,None),(0,0),2),(w,h))/k;g=cv2.resize(cv2.GaussianBlur(_dis.calc(gb,ga,None),(0,0),2),(w,h))/k
    X,Y=np.meshgrid(np.arange(w,dtype=np.float32),np.arange(h,dtype=np.float32))
    A=cv2.remap(a,X-f[...,0]*t,Y-f[...,1]*t,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE);B=cv2.remap(b,X-g[...,0]*(1-t),Y-g[...,1]*(1-t),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(A,1-t,B,t,0)
def apaga(im,cx,lim=26):
    """apaga legenda branca miuda dentro da caixa x,y,w,h"""
    x,y,w,h=cx;m=12;R=im[y-m:y+h+m,x-m:x+w+m];g=cv2.cvtColor(R,cv2.COLOR_BGR2GRAY);t=cv2.morphologyEx(g,cv2.MORPH_TOPHAT,np.ones((13,13),np.uint8))
    k=(t>lim).astype(np.uint8);k[:m]=0;k[-m:]=0;k[:,:m]=0;k[:,-m:]=0
    if k.sum()<12: return im
    k=cv2.dilate(k,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)));im=im.copy();im[y-m:y+h+m,x-m:x+w+m]=cv2.inpaint(R,k,5,cv2.INPAINT_TELEA);return im
def mascaras(G,m,lim=24,folga=3):
    """mascara fina da legenda gravada, quadro a quadro: o que fica claro e parado no tempo e letra; o fundo se mexe. G: recortes em cinza"""
    K=np.ones((11,11),np.uint8);E=lambda q:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(q,q));o=[]
    for i in range(len(G)):
        a,b=G[max(0,i-6):i+1],G[i:i+7];L=[z for z in(a,b) if len(z)>=min(5,len(G))] or [G[max(0,i-3):i+4]]
        P=np.max([z.min(0) for z in L],0);Q=np.min([z.max(0) for z in L],0);k=((cv2.morphologyEx(P,cv2.MORPH_TOPHAT,K)>lim)&(P>140)).astype(np.uint8)
        k[:m]=0;k[-m:]=0;k[:,:m]=0;k[:,-m:]=0;k=cv2.dilate(k,E(3));s=((cv2.morphologyEx(Q,cv2.MORPH_BLACKHAT,K)>14)&(cv2.dilate(k,E(7))>0)).astype(np.uint8);o.append(cv2.dilate(np.maximum(k,s),E(folga)))
    return o
PASSOS=(1,2,3,4,6,8,11,15,20,26)
def limpa_video(Q,cx,lim=24,folga=3,alvo=None):
    """tira a legenda gravada de uma sequencia: cada pixel coberto e buscado nos quadros vizinhos (fluxo optico); o que nunca aparece e preenchido"""
    x,y,w,h=cx;m=48;H0,W0=Q[0].shape[:2];x0,y0,x1,y1=max(0,x-m),max(0,y-m),min(W0,x+w+m),min(H0,y+h+m);R=[q[y0:y1,x0:x1] for q in Q];G=np.stack([cv2.cvtColor(r,cv2.COLOR_BGR2GRAY) for r in R])
    M=mascaras(G,m if min(x-x0,y-y0,x1-x-w,y1-y-h)>=m else max(1,min(x-x0,y-y0,x1-x-w,y1-y-h)),lim,folga)
    i0,i1=alvo or (0,len(Q))
    if max(int(k.sum()) for k in M)<40: return Q[i0:i1]
    U=[cv2.dilate(np.max(M[max(0,i-2):i+3],0),np.ones((3,3),np.uint8)).astype(np.float32) for i in range(len(M))]      # troca de legenda: nenhum quadro vizinho entrega resto de letra
    T=[cv2.inpaint(r,k,3,cv2.INPAINT_TELEA) if k.any() else r for r,k in zip(R,M)];g=[cv2.cvtColor(t,cv2.COLOR_BGR2GRAY) for t in T];D=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM);hh,ww=g[0].shape;X,Y=np.meshgrid(np.arange(ww,dtype=np.float32),np.arange(hh,dtype=np.float32));o=[]
    for i in range(i0,i1):
        k=M[i]
        if not k.any(): o.append(Q[i]);continue
        S=np.zeros((hh,ww,3),np.float32);P=np.zeros((hh,ww),np.float32);w0=(cv2.dilate(k,np.ones((5,5),np.uint8))==0).astype(np.float32);wb=cv2.GaussianBlur(w0,(0,0),9)+1e-4
        for d in [z for j in PASSOS for z in(j,-j)]:
            j=i+d
            if not 0<=j<len(Q): continue
            if P[k>0].min()>=.8: break
            f=D.calc(g[i],g[j],None);f=np.dstack([np.where(w0>0,f[...,c],cv2.GaussianBlur(f[...,c]*w0,(0,0),9)/wb) for c in(0,1)]).astype(np.float32)
            mx,my=X+f[...,0],Y+f[...,1];v=(cv2.remap(U[j],mx,my,cv2.INTER_LINEAR,borderValue=1.)<.02)&(mx>1)&(my>1)&(mx<ww-2)&(my<hh-2)
            z=cv2.remap(R[j],mx,my,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            e=cv2.GaussianBlur(np.abs(cv2.cvtColor(np.clip(z,0,255).astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32)-g[i])*w0*v,(0,0),7)/(cv2.GaussianBlur(w0*v,(0,0),7)+1e-3);q=v*np.exp(-(e/11)**2)*(1./abs(d)**.5)*(P<.8);q[q<.06]=0
            S+=z*q[...,None];P+=q
        c=np.clip(P/.35,0,1)[...,None];z=S/np.maximum(P,1e-4)[...,None]*c+T[i]*(1-c);a=cv2.GaussianBlur(cv2.dilate(k,np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.8)[...,None]
        n=Q[i].copy();n[y0:y1,x0:x1]=np.clip(R[i]*(1-a)+z*a,0,255).astype(np.uint8);o.append(n)
    return o
def nitido(im,f=.45,s=1.4): return cv2.addWeighted(im,1+f,cv2.GaussianBlur(im,(0,0),s),-f,0)
EV=dict(b47=(150,826,420,66),b51=(150,826,420,66),a43=(60,586,456,80),a15=(70,752,610,72))      # legenda miuda que veio gravada no video
def soco(o,f,i):
    """entrada de batida: o quadro chega maior e assenta, com borrao de zoom nos primeiros quadros"""
    h,w=o.shape[:2];g=lambda q:1+f*(1-expo(q/7.));e0,e1=g(i+.2),g(i+1.2);n=5 if i<3 else 1;S=np.zeros((h,w,3),np.float32)
    for j in range(n):
        e=e0+(e1-e0)*(j+.5)/n;S+=cv2.warpAffine(o,np.float32([[e,0,w/2*(1-e)],[0,e,h/2*(1-e)]]),(w,h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return np.clip(S/n,0,255).astype(np.uint8)
class V:
    """trecho de video. x,y: centro do recorte (0 a 1). z: zoom (ini,fim). corta: (x0,y0,x1,y1) em fracao, antes de tudo"""
    cheio=True
    def __init__(s,k,t,vel=None,x=.5,y=.5,z=(1.,1.05),eq="",limpa=None,corta=None,flip=False,nit=.45,x2=None,y2=None,soco=0.,lim=24,folga=None):
        s.k,s.t,s.x,s.y,s.z,s.eq,s.limpa,s.corta,s.flip,s.nit,s.soco,s.lim,s.i=k,t,x,y,z,eq,limpa,corta,flip,nit,soco,lim,0;s.x2=x if x2 is None else x2;s.y2=y if y2 is None else y2
        s.p=fonte_de(k);s.p+= "" if s.p.endswith(".mp4") else ".mp4";s.sw,s.sh,s.f,s.dur=sonda(s.p);s.vel=vel if vel else (1. if s.f<25 else .8)
        if k in EV and limpa is None: s.limpa=EV[k]
        s.folga=folga if folga else 15 if k in("b47","b51") else 3
    def quadros(s,n,w=W,h=H):
        i0=s.t*s.f;ult=(s.t+(n-1)/FPS*s.vel)*s.f;a=int(math.floor(i0+1e-6));N=int(math.ceil(ult))-a+2
        ct=s.corta or (0,0,1,1);cx0,cy0,cx1,cy1=[int(round(v)) for v in(ct[0]*s.sw,ct[1]*s.sh,ct[2]*s.sw,ct[3]*s.sh)]
        vf=(s.eq+"," if s.eq else "")+DEC+f",lut3d={os.path.relpath(P('look.cube')).replace(os.sep,'/')}"
        if s.limpa:                     # le o plano com sobra dos dois lados para achar o fundo que a legenda cobre
            e0,e1=max(0,a-26),a+N+26
            for c0,c1 in cortes().get(s.k,[]):
                c0,c1=round(c0*s.f),round(c1*s.f)
                if c0<=a+1<c1: e0,e1=max(e0,min(c0,a)),min(e1,max(c1,a+N))
            L=list(le(s.p,(e0+.02)/s.f if e0 else 0,e1-e0,vf,s.sw,s.sh));g=iter(limpa_video(L,s.limpa,s.lim,s.folga,(a-e0,a-e0+N)))
        else: g=le(s.p,(a+.02)/s.f if a else 0,N,vf,s.sw,s.sh)
        A=next(g);ia=a;B=None
        for i in range(n):
            q=(s.t+i/FPS*s.vel)*s.f;j=int(math.floor(q+1e-6));fr=q-j
            while ia<j: A=B if B is not None else next(g);B=None;ia+=1
            if getattr(s,"quer",None) is not None and i not in s.quer: yield None;continue
            if .08<fr<.92:
                if B is None: B=next(g)
                im=meio(A,B,fr)
            elif fr>=.92:
                if B is None: B=next(g)
                im=B
            else: im=A
            im=im[cy0:cy1,cx0:cx1];s.i=i
            yield s.enquadra(im,i/max(n-1,1),w,h)
        if hasattr(g,"close"): g.close()
    def enquadra(s,im,p,w,h):
        ih,iw=im.shape[:2];z=s.z[0]+(s.z[1]-s.z[0])*p;e=max(w/iw,h/ih)*z;x=s.x+(s.x2-s.x)*p;y=s.y+(s.y2-s.y)*p
        cx=min(max(x*iw,w/e/2),iw-w/e/2);cy=min(max(y*ih,h/e/2),ih-h/e/2)
        M=np.float32([[e,0,w/2-cx*e],[0,e,h/2-cy*e]]);o=cv2.warpAffine(im,M,(w,h),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
        if s.soco and s.i<7: o=soco(o,s.soco,s.i)
        if s.flip: o=o[:,::-1]
        return nitido(o,s.nit) if s.nit and e>1.05 else np.ascontiguousarray(o)
class AM(V):
    """clipe 16:9 do aftermovie em quadro vertical: imagem inteira na altura e cenario continuado"""
    def __init__(s,t,x=.5,alt=1300.,topo=230.,vel=None,z=(1.,1.04),**k): super().__init__("am",t,vel=vel,x=x,z=z,**k);s.alt,s.topo=alt,topo
    def enquadra(s,im,p,w,h):
        if h!=H: return super().enquadra(im,p,w,h)
        z=s.z[0]+(s.z[1]-s.z[0])*p;im=im[:int(im.shape[0]*.865)];alt=s.alt*z;fr,_=abre(nitido(im,.35,1.),s.x*im.shape[1],alt,s.topo-(alt-s.alt)*.35);return np.clip(fr,0,255).astype(np.uint8)
_LUT=None
def look_foto(im):
    global _LUT
    if _LUT is None:
        v=[l.split() for l in open(P("look.cube")).read().split("\n")[1:] if l.strip()];_LUT=np.array(v,np.float32).reshape(33,33,33,3)   # b,g,r
    x=im.astype(np.float32)/255*32;i=np.minimum(x.astype(np.int32),31);f=x-i;o=0
    for db in(0,1):
        for dg in(0,1):
            for dr in(0,1):
                w=(f[...,0] if db else 1-f[...,0])*(f[...,1] if dg else 1-f[...,1])*(f[...,2] if dr else 1-f[...,2]);o=o+_LUT[i[...,0]+db,i[...,1]+dg,i[...,2]+dr]*w[...,None]
    return np.clip(o[...,::-1]*255,0,255).astype(np.uint8)
@lru_cache(8)
def foto(k,lado):
    p=[x for x in glob.glob(glob.escape(fonte_de(k))+".*") if not x.endswith(".mp4")][0];im=cv2.imread(p);e=lado/max(im.shape[:2])
    if e<1: im=cv2.resize(im,None,fx=e,fy=e,interpolation=cv2.INTER_AREA)
    return look_foto(im)
class F:
    """foto: de/para = (cx,cy,largura) em fracao da largura/altura da foto. prof>0 separa a pessoa do fundo (2,5D)"""
    cheio=True
    def __init__(s,k,de,para,prof=0.,curva=suave,lado=3600): s.k,s.de,s.para,s.prof,s.curva,s.lado=k,de,para,prof,curva,lado
    def quadros(s,n,w=W,h=H):
        im=foto(s.k,s.lado);ih,iw=im.shape[:2];fg=None
        if s.prof:
            r=recorte();r.zera()
            for _ in range(5): m=r(im,1100,.5)
            m=cv2.resize(m,(iw,ih),interpolation=cv2.INTER_LINEAR);q=8;b=cv2.resize(im,(iw//q,ih//q),interpolation=cv2.INTER_AREA);mk=(cv2.dilate(cv2.resize(m,(iw//q,ih//q)),np.ones((7,7)))>.08).astype(np.uint8)
            bg=cv2.resize(cv2.GaussianBlur(cv2.inpaint(b,mk,9,cv2.INPAINT_TELEA),(0,0),1.5),(iw,ih),interpolation=cv2.INTER_CUBIC);ms=cv2.GaussianBlur(cv2.dilate(m,np.ones((25,25))),(0,0),12)[...,None]
            bg=(im*(1-ms)+bg*ms).astype(np.uint8);fg=m
        for i in range(n):
            if getattr(s,"quer",None) is not None and i not in s.quer: yield None;continue
            p=s.curva(i/max(n-1,1));cx,cy,lg=[a+(b-a)*p for a,b in zip(s.de,s.para)];e=w/(lg*iw)
            def M(e,k=0.):
                hx=min(max(cx*iw,w/e/2),iw-w/e/2);hy=min(max(cy*ih,h/e/2),ih-h/e/2);return np.float32([[e,0,w/2-hx*e],[0,e,h/2-hy*e]])
            fl=cv2.INTER_AREA if e<.5 else cv2.INTER_LINEAR if e<1 else cv2.INTER_CUBIC
            if fg is None: o=cv2.warpAffine(im,M(e),(w,h),flags=fl,borderMode=cv2.BORDER_REPLICATE)
            else:
                d=1+s.prof*(p-.0);o=cv2.warpAffine(bg,M(e),(w,h),flags=fl,borderMode=cv2.BORDER_REPLICATE).astype(np.float32);E=e*d;A=M(e);A2=A.copy();c=np.float32([w/2,h*.5]);A2[:,:2]*=d;A2[:,2]=(A[:,2]-c)*d+c
                a=cv2.warpAffine(fg,A2,(w,h),flags=cv2.INTER_LINEAR)[...,None];f=cv2.warpAffine(im,A2,(w,h),flags=fl,borderMode=cv2.BORDER_REPLICATE);o=np.clip(o*(1-a)+f*a,0,255).astype(np.uint8)
            yield o
class Parado(V):
    """um quadro so de um video, com movimento de camera"""
    def quadros(s,n,w=W,h=H):
        g=V(s.k,s.t,vel=1.,limpa=s.limpa,lim=s.lim,folga=s.folga,corta=s.corta,nit=0,z=(1.,1.));q=(s.eq+"," if s.eq else "")+DEC+f",lut3d={os.path.relpath(P('look.cube')).replace(os.sep,'/')}";a=int(s.t*s.f)
        if s.limpa: L=list(le(s.p,(max(0,a-20)+.02)/s.f,41,q,s.sw,s.sh));im=limpa_video(L,s.limpa,s.lim,s.folga,(min(a,20),min(a,20)+1))[0]
        else: im=next(le(s.p,(a+.02)/s.f,1,q,s.sw,s.sh))
        if s.corta: im=im[int(s.corta[1]*s.sh):int(s.corta[3]*s.sh),int(s.corta[0]*s.sw):int(s.corta[2]*s.sw)]
        for i in range(n): s.i=i;yield s.enquadra(im,i/max(n-1,1),w,h)
class RaioX:
    """a foto e 'lida' por uma barra de luz: por onde ela passa vira chapa; na volta, a cor retorna"""
    cheio=True
    def __init__(s,obj,ida=(.04,.50),volta=(.58,.98)): s.o,s.ida,s.volta=obj,ida,volta
    def quadros(s,n,w=W,h=H):
        yy=np.arange(h,dtype=np.float32)[:,None,None]
        for i,im in enumerate(s.o.quadros(n,w,h)):
            p=i/max(n-1,1);a=suave((p-s.ida[0])/(s.ida[1]-s.ida[0]));b=suave((p-s.volta[0])/(s.volta[1]-s.volta[0]));yb=-90+(h+180)*(a-b)
            g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY);q=cv2.createCLAHE(3.2,(6,10)).apply(g).astype(np.float32);e=np.abs(cv2.Laplacian(cv2.GaussianBlur(q,(0,0),1.6),cv2.CV_32F,ksize=3));v=np.clip((255-q)*.80+e*1.7-26,0,255)/255;v=(v**1.15)[...,None]
            x=np.array([34,30,6],np.float32)*(1-v)+np.array([236,255,226],np.float32)*v;m=np.clip((yb-yy)/10+.5,0,1);o=im*(1-m)+x*m
            d=np.abs(yy-yb);l=np.exp(-(d/5)**2)*1.+np.exp(-(d/46)**2)*.42+np.exp(-(d/150)**2)*.16;o=255-(255-o)*(1-np.clip(l*np.array([.80,1.,.45],np.float32),0,1));yield np.clip(o,0,255).astype(np.uint8)
class Revela:
    """antes e depois: uma linha de luz atravessa o quadro e deixa o segundo plano (em cor) no lugar do primeiro (em preto e branco)"""
    cheio=True
    def __init__(s,a,b,ini=.30,fim=.72,pb_antes=True): s.a,s.b,s.ini,s.fim,s.pa=a,b,ini,fim,pb_antes
    def quadros(s,n,w=W,h=H):
        xx=np.arange(w,dtype=np.float32)[None,:,None];yy=np.arange(h,dtype=np.float32)[:,None,None]
        for i,(A,B) in enumerate(zip(s.a.quadros(n,w,h),s.b.quadros(n,w,h))):
            p=i/max(n-1,1);q=suave((p-s.ini)/(s.fim-s.ini));A=A.astype(np.float32)
            if s.pa: A=pb(A,1.)
            if q<=0: yield np.clip(A,0,255).astype(np.uint8);continue
            xb=-140+(w+280)*q+(yy-h/2)*.10;m=np.clip((xb-xx)/7+.5,0,1);o=A*(1-m)+B.astype(np.float32)*m
            d=np.abs(xx-xb);l=(np.exp(-(d/4)**2)+np.exp(-(d/40)**2)*.45+np.exp(-(d/140)**2)*.18)*math.sin(math.pi*min(q*1.15,1.))**.5
            o=255-(255-o)*(1-np.clip(l*np.array([.78,1.,.86],np.float32),0,1));yield np.clip(o,0,255).astype(np.uint8)
class Faixas:
    """ate 3 faixas 16:9 empilhadas, cada uma entra de um lado no seu tempo (s, relativo ao inicio da cobertura)"""
    cheio=False
    def __init__(s,itens,ts,vao=10,esc=None): s.i,s.ts,s.vao,s.esc=itens,ts,vao,esc      # esc=(segundo, brilho): escurece para o texto
    def quadros(s,n,base=None):
        N=len(s.i);hh=(H-(N-1)*s.vao)//N;g=[c.quadros(max(1,n-int(t*FPS)),W,hh) for c,t in zip(s.i,s.ts)]
        for k in range(n):
            L=[]
            for j,(q,t) in enumerate(zip(g,s.ts)):
                f=k-int(t*FPS)
                if f<0: continue
                p=expo((f+1)/11);dx=int(round((1-p)*W*(1 if j%2 else -1)));im=next(q);v=abs(dx)*.06
                if s.esc: im=cv2.convertScaleAbs(im,alpha=1-(1-s.esc[1])*suave((k/FPS-s.esc[0])/.6))
                if v>3: im=cv2.blur(im,(int(v)|1,1))
                L.append((j*(hh+s.vao),dx,im))
            yield L
def cola(fr,L):
    for y,dx,im in L:
        h=im.shape[0];a,b=max(0,dx),min(W,W+dx)
        if b<=a: continue
        fr[y:y+h,a:b]=im[:,a-dx:b-dx]
        for yy in(y-10,y+h):
            if 0<yy<H: fr[yy:yy+10,a:b]=8
    return fr
# ------------------------------------------------------------------ texto
@lru_cache(None)
def fonte(tam,peso):
    if isinstance(peso,str): return ImageFont.truetype(P("fontes4",peso+".ttf"),tam)      # fonte da marca (Garda, Neue Power)
    f=ImageFont.truetype(P("..","fontes","Inter.ttf"),tam);f.set_variation_by_axes([14 if tam<60 else 32,peso]);return f
@lru_cache(None)
def mede(s,tam,peso,tr):
    f=fonte(tam,peso);xs=[];x=0.
    for i,c in enumerate(s): xs.append(x);x+=f.getlength(s[i:i+2])-(f.getlength(s[i+1]) if i+1<len(s) else 0)+tr*tam
    return xs,x-tr*tam
PAD=44
@lru_cache(None)
def letra(c,tam,peso,bl):
    f=fonte(tam,peso);w=int(f.getlength(c)+2*PAD+4);h=int(tam*1.35+2*PAD);m=Image.new("L",(w,h));ImageDraw.Draw(m).text((PAD,PAD+tam),c,font=f,fill=255,anchor="ls");a=np.asarray(m,np.float32)/255
    return cv2.GaussianBlur(a,(0,0),bl) if bl else a
def solta(cam,sp,x,y,a):
    """soma alfa com posicao fracionada"""
    h,w=sp.shape;xi,yi=math.floor(x),math.floor(y);fx,fy=x-xi,y-yi
    if fx>.03 or fy>.03: sp=cv2.warpAffine(sp,np.float32([[1,0,fx],[0,1,fy]]),(w,h))
    x0,y0=max(0,-xi),max(0,-yi);x1,y1=min(w,cam.shape[1]-xi),min(h,cam.shape[0]-yi)
    if x1<=x0 or y1<=y0: return
    R=cam[yi+y0:yi+y1,xi+x0:xi+x1];R[:]=R+(1-R)*sp[y0:y1,x0:x1]*a
CREME=np.array([236,245,255],np.float32);BRANCO=np.array([255,255,255],np.float32);VERDE=np.array([185,255,35],np.float32)
@lru_cache(4096)
def linha(s,tam,peso,tr):
    """linha parada, pronta: alfa e sombra"""
    xs,w=mede(s,tam,peso,tr);a=np.zeros((int(tam*1.35+2*PAD),int(w+2*PAD+4)),np.float32)
    for c,x in zip(s,xs): solta(a,letra(c,tam,peso,0),x,0,1.)
    return a,cv2.GaussianBlur(a,(0,0),8)
def claro(R):
    """0 = fundo escuro, 1 = fundo claro demais para texto branco"""
    q=R[::6,::6];L=q[...,0]*.11+q[...,1]*.59+q[...,2]*.30;return float(np.clip((L.mean()*.6+np.percentile(L,85)*.4-84)/92,0,1))
@lru_cache(512)
def poca(w,h,sx,sy,px,py):
    """mancha escura macia do tamanho do texto"""
    from scipy.special import erf
    f=lambda n,p,s:.5*(erf((np.arange(n)-p)/s)-erf((np.arange(n)-(n-p))/s));return np.outer(f(h,py,sy),f(w,px,sx)).astype(np.float32)[...,None]
def poe(fr,s,tam,peso,cx,base,alfa=1.,tr=-.045,cor=BRANCO,sombra=.62,esq=False,dy=0.):
    a,sh=linha(s,tam,peso,tr);h,w=a.shape;x=(cx-PAD) if esq else cx-(w-2*PAD)/2-PAD;xi,yi=int(round(x)),int(round(base-PAD-tam+dy));x0=max(0,-xi);x1=min(w,W-xi)
    if sombra>0:
        k=claro(fr[yi+PAD:yi+PAD+int(tam*1.1),max(0,xi+PAD):min(W,xi+w-PAD)])
        if k>.02:
            mx,my=70,58;bw,bh=w-2*PAD+2*mx,int(tam*1.05)+2*my;X0,Y0=xi+PAD-mx,yi+PAD+int(tam*.12)-my;c0,c1=max(0,-X0),min(bw,W-X0);P_=poca(bw,bh,44.,30.,mx-8,my-6)[:,c0:c1];Z=fr[Y0:Y0+bh,X0+c0:X0+c1];Z*=1-P_[:Z.shape[0]]*(.60*k*alfa);sombra=min(.95,sombra+.3*k)
    R=fr[yi:yi+h,xi+x0:xi+x1];A=a[:,x0:x1,None]*alfa;S=sh[:,x0:x1,None]*alfa*sombra;R[:]=(R*(1-S))*(1-A)+cor*A
class Destaque:
    """linhas: [(tipo 'p'|'g', texto, dx)], ts: tempo (s) de cada palavra; y: centro do bloco; atras: por tras da pessoa"""
    def __init__(s,linhas,ts,fim,y=1210.,atras=False,cor=CREME,g=150,p=54,larg=920,ent=.13,est=None,raios=False):
        s.fim,s.y,s.atras,s.cor,s.raios=fim,y,atras,cor,raios;s.L=[];k=0;hh=0;s.ini=ts[0];ant=None
        for l in linhas:
            tp,tx,dx=(*l,0)[:3];tam,peso,tr=(est or {}).get(tp) or ((p,620,-.035) if tp=="p" else (g,800,-.05))
            while tp!="p" and mede(tx,tam,peso,tr)[1]>larg: tam-=2
            ps=tx.split(" ");xs,w=mede(tx,tam,peso,tr);i=0;gl=[]
            for pa in ps:
                for j,c in enumerate(pa): gl.append((c,xs[i],ts[k]+j*.016));i+=1
                i+=1;k+=1
            ac=.17 if tp!="p" and re.search("[ÁÀÂÃÉÊÍÓÔÕÚ]",tx) else 0.;al=tam*(.73+ac)+(0 if ant is None else .40*p if ant=="p" else tam*ent if tp!="p" else .46*p);s.L.append([tp,tam,peso,dx,w,gl,hh+al]);hh+=al;ant=tp
        assert k==len(ts),(k,len(ts),linhas);s.h=hh
    def alfa(s,t):
        """camada de alfa HxW do texto em t (None fora do tempo)"""
        if t<s.ini-.12 or t>s.fim+.25: return None
        c=np.zeros((H,W),np.float32);q=min(max((s.fim+.22-t)/.22,0),1);q=q*q*(3-2*q);abre_=1+.022*min((t-s.ini)/2.4,1.3)
        for tp,tam,peso,dx,w,gl,yb in s.L:
            y0=s.y-s.h/2+yb
            for ch,x,tg in gl:
                p=(t-tg+.07)/(.42 if tp!="p" else .3)
                if p<=0: continue
                e=expo(p);o=min(1,p*2.4)*q;bl=0 if p>.62 else 2 if p>.45 else 5 if p>.28 else 9 if p>.14 else 14
                if q<.95: bl=max(bl,2 if q>.7 else 5 if q>.4 else 9)
                X=W/2+dx+(x-w/2)*abre_-PAD;Y=y0+(1-e)*tam*(.34 if tp!="p" else .5)-PAD-tam;solta(c,letra(ch,tam,peso,bl),X,Y,o*(1. if tp!="p" else .95))
        return c
def veste(fr,a,cor,matte=None,sombra=.5):
    """pinta a camada de alfa com sombra larga e macia; com matte, some por tras da pessoa"""
    ys=np.where(a.max(1)>.004)[0]
    if not len(ys): return
    y0,y1=max(0,ys[0]-190)//8*8,min(H,(ys[-1]+197)//8*8);A=a[y0:y1];S=cv2.resize(cv2.GaussianBlur(cv2.resize(A,(W//4,(y1-y0)//4),interpolation=cv2.INTER_AREA),(0,0),5),(W,y1-y0))
    if matte is not None: k=1-matte[y0:y1];A=A*k;S=S*k
    R=fr[y0:y1];xs=np.where(A.max(0)>.05)[0]
    if matte is None and len(xs)>8:
        c=claro(R[ys[0]-y0:ys[-1]-y0,xs[0]:xs[-1]])*min(1.,float(A.max())*1.2)
        if c>.02: S2=cv2.resize(cv2.GaussianBlur(cv2.resize(A,(W//8,(y1-y0)//8),interpolation=cv2.INTER_AREA),(0,0),6.5),(W,y1-y0),interpolation=cv2.INTER_CUBIC);R*=(1-(1-np.exp(-np.clip(S2,0,1)*2.2))*.58*c)[...,None];sombra=sombra+.22*c
    R*=(1-S*sombra)[...,None];R*=(1-A)[...,None];R+=A[...,None]*cor
# ------------------------------------------------------------------ acabamento
_g=None
def acaba(fr,n,forca=1.):
    """brilho leve nas luzes, vinheta e grao"""
    global _g
    if _g is None:
        r=np.random.default_rng(7);gs=[]
        for _ in range(10):
            z=cv2.GaussianBlur(r.normal(0,1,(H//2+40,W//2+40)).astype(np.float32),(0,0),.62);z=cv2.resize(z,(W+80,H+80),interpolation=cv2.INTER_LINEAR);gs.append(z/z.std()*3.1)
        yy,xx=np.mgrid[0:H,0:W].astype(np.float32);d=((xx-W/2)/(W*.78))**2+((yy-H*.46)/(H*.72))**2;_g=(gs,(1-.34*np.clip(d-.18,0,1)**1.25)[...,None].astype(np.float32))
    gs,v=_g;q=cv2.resize(fr,(W//8,H//8),interpolation=cv2.INTER_AREA);q=cv2.GaussianBlur(np.clip(q-150,0,None),(0,0),7);fr=fr+cv2.resize(q,(W,H),interpolation=cv2.INTER_LINEAR)*.16
    fr*=v;i=n*7919;z=gs[n%10][(i%71):(i%71)+H,(i//71%73):(i//71%73)+W];L=np.clip(fr.mean(2)/255,0,1);fr+=(z*(.45+1.1*L*(1-L)*2)*forca)[...,None];return fr
def pb(fr,m,frio=1.):
    """m=1: preto e branco com leve petroleo; m=0: cor"""
    if m<=.003: return fr
    g=np.array([.10,.60,.30]);t=np.array([1.05,1.01,.965]);M=(1-m)*np.eye(3)+m*np.outer(t,g);o=cv2.transform(fr,M.astype(np.float32));k=m*.9
    return o*(1-k)+np.clip((o-112)*1.13+104,0,None)*k
@lru_cache(2)
def _vaz():
    yy,xx=np.mgrid[0:H//8,0:W//8].astype(np.float32);return yy/(H/8),xx/(W/8)
def vazamento(fr,p):
    """luz que atravessa o quadro na virada. p de 0 a 1"""
    y,x=_vaz();i=math.sin(math.pi*min(max(p,0),1))**1.1;c=-.35+1.7*p;d=(x-c)+.22*(y-.5);a=np.exp(-(d/.34)**2)*i;b=np.exp(-((d+.22)/.16)**2)*i*.55
    im=a[...,None]*np.array([150,205,255],np.float32)+b[...,None]*np.array([120,235,120],np.float32);im=cv2.resize(im,(W,H),interpolation=cv2.INTER_LINEAR);return 255-(255-np.clip(fr,0,255))*(1-np.clip(im/255,0,1))
# ================================================================== v4: transicoes, pancada e raios de luz (vocabulario das referencias)
def _zoomado(fr,e,dx=0.,dy=0.): return cv2.warpAffine(fr,np.float32([[e,0,W/2*(1-e)+dx],[0,e,H/2*(1-e)+dy]]),(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
def _desfoca(fr,s):
    if s<1: return fr
    k=4 if s>5 else 2;q=cv2.resize(fr,(W//k,H//k),interpolation=cv2.INTER_AREA);return cv2.resize(cv2.GaussianBlur(q,(0,0),s/k),(W,H),interpolation=cv2.INTER_LINEAR)
TR=dict(foco=(2,8),chicote=(3,6),queima=(4,7),negativo=(0,2),rajada=(0,6),clarao=(0,6))       # quadros antes e depois do corte
def transita(fr,j,tipo,lado=1,forca=1.):
    """j: quadro contado a partir do corte (0 = primeiro quadro do plano novo)"""
    if tipo=="foco":                 # sai desfocando, entra estourado e acha o foco
        if j<0: p=(j+3)/3;return _desfoca(fr,16*p*p*forca)*(1+.25*p)
        p=(1-j/8)**2*forca;o=_desfoca(_zoomado(fr,1+.07*p),34*p);return o*(1+.95*p)+38*p
    if tipo=="chicote":              # a camera varre de um plano para o outro
        p=((j+4)/4)**2 if j<0 else (1-(j+.5)/6.5)**2.2;d=(-1 if j<0 else 1)*lado*W*.55*p*forca;L=int(420*p*forca)|1
        o=cv2.warpAffine(fr,np.float32([[1,0,d],[0,1,0]]),(W,H),borderMode=cv2.BORDER_REFLECT_101)
        if L>5: o=cv2.blur(cv2.blur(o,(L,1),borderType=cv2.BORDER_REFLECT_101),(max(3,L//3)|1,1),borderType=cv2.BORDER_REFLECT_101)
        return o*(1+.12*p)
    if tipo=="queima":               # queima para o branco quente e volta
        p=((j+5)/5)**2 if j<0 else (1-j/7)**2;p*=forca;q=_desfoca(np.clip(fr-70,0,None),22);return 255-(255-np.clip(fr*(1+.9*p)+q*1.5*p,0,255))*(1-np.array([.62,.70,.78],np.float32)*p)
    if tipo=="negativo":             # um ou dois quadros em negativo, no petroleo e creme da marca
        g=cv2.cvtColor(np.clip(fr,0,255).astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32);v=np.clip((255-g)/255*1.25-.12,0,1)[...,None]**1.1;return np.array([51,51,4],np.float32)*(1-v)+np.array([236,245,255],np.float32)*v
    if tipo=="rajada":               # zoom radial em preto e branco que assenta
        p=(1-j/6)**1.6*forca;S=np.zeros_like(fr)
        for i in range(7): S+=_zoomado(fr,1+.03*p+.26*p*i/6)
        o=S/7;m=p**.6;g=o@np.array([.11,.59,.30],np.float32);return o*(1-m)+np.clip((g-96)*1.25+104,0,255)[...,None]*m
    if tipo=="clarao":               # flash de camera
        p=(1-j/6)**2*forca;return 255-(255-np.clip(fr*(1+.5*p),0,255))*(1-.85*p)
    raise ValueError(tipo)
def pancada(fr,j,f=.045):
    """a camera leva o golpe da frase: avanca e assenta, com um tremor curto"""
    a=math.exp(-j/3.4);return _zoomado(fr,1+f*a,11*math.sin(j*2.3)*math.exp(-j/2.4)*f/.045,15*math.cos(j*2.0)*math.exp(-j/2.4)*f/.045)
def raios(fr,a,p,cor=(205,235,255),forca=.75):
    """luz que passa por tras do texto e vaza pelas letras. p: 0 a 1, posicao da luz"""
    k=6;h,w=H//k,W//k;q=cv2.resize(a,(w,h),interpolation=cv2.INTER_AREA);ys=np.where(q.max(1)>.05)[0]
    if not len(ys): return fr
    lx=w*(-.15+1.3*p);ly=ys.mean()-h*.10;R=q.copy();s=.55
    for _ in range(6): e=1+s;R=(R+cv2.warpAffine(R,np.float32([[e,0,lx*(1-e)],[0,e,ly*(1-e)]]),(w,h),flags=cv2.INTER_LINEAR))*.5;s*=.5
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32);g=np.exp(-((xx-lx)/(w*.55))**2-((yy-ly)/(h*.30))**2);R=cv2.GaussianBlur(R*g,(0,0),1.1)*math.sin(math.pi*min(max(p,0),1))**.7
    R=cv2.resize(R,(W,H),interpolation=cv2.INTER_CUBIC)[...,None];return 255-(255-np.clip(fr,0,255))*(1-np.clip(R*np.array(cor,np.float32)/255*forca*1.9,0,.92))
