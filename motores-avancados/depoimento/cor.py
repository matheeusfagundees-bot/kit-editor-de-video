import numpy as np, sys, glob
def slog3(cv):
    c=cv*1023; return np.where(c>=171.2102946929,10**((c-420)/261.5)*.19-.01,(c-95)*.01125/(171.2102946929-95))
M=np.array([[1.6269474,-.5401385,-.0868089],[-.1785155,1.4179409,-.2394254],[-.0444361,-.1959199,1.2403560]])
def grade(rgb,ev=1.0,sat=1.12,con=1.0,teal=1.0,temp=0.0,ciano=0.0,verm=0.0):
    x=np.clip(slog3(rgb)@M.T,0,None)*2**ev
    x=x*np.array([1+temp,1,1-temp])
    a,b,c,d,e=2.51,.03,2.43,.59,.14          # curva filmica
    y=np.clip((x*.6*(a*x*.6+b))/(x*.6*(c*x*.6+d)+e),0,1)**(1/2.2)
    y=np.clip(y+con*.10*np.sin((y-.5)*2*np.pi)/np.pi*1.0,0,1)
    L=(y@np.array([.2126,.7152,.0722]))[...,None]
    y=L+(y-L)*sat
    sh=np.clip(1-L*2.2,0,1)                  # sombras azul-petroleo como nos tres
    y=y+teal*sh*np.array([-.022,.002,.018])
    az=np.clip(y[...,2]-y[...,0],0,1)*np.clip(1.6-L[...,0]*3,0,1)      # azul-marinho da estante vira petroleo
    y[...,1]+=.32*np.clip(y[...,2]-y[...,1],0,1)*(az>0)*np.clip(1.6-L[...,0]*3,0,1); y[...,2]-=.10*az
    if ciano:                                                         # reflexo dos oculos
        m=(np.clip((np.minimum(y[...,1],y[...,2])-y[...,0]-.06)/.12,0,1)*np.clip((L[...,0]-.18)/.1,0,1)*ciano)[...,None]
        y=y*(1-m)+(L*.62*np.array([.95,1,1.05]))*m
    if verm:                                                          # segura vermelho estourado
        m=(np.clip((y[...,0]-np.maximum(y[...,1],y[...,2])-.42)/.2,0,1)*verm)[...,None]
        y=y*(1-m)+(L+(y-L)*.72)*m
    return np.clip(y,0,1)
def cube(path,**k):
    n=33; g=np.linspace(0,1,n); b,gg,r=np.meshgrid(g,g,g,indexing="ij")
    o=grade(np.stack([r,gg,b],-1).reshape(-1,3),**k)
    open(path,"w").write(f"LUT_3D_SIZE {n}\n"+"\n".join("%.6f %.6f %.6f"%tuple(v) for v in o))
if __name__=="__main__":
    import cv2
    R=[]
    for f in sorted(glob.glob("org/D*.png")):
        im=cv2.imread(f,-1)[...,::-1]/65535.
        R.append([cv2.resize((grade(im[:, 330:1290],ev=e)[...,::-1]*255).astype("uint8"),(480,540)) for e in (.6,1.2,1.8)])
    ref=[cv2.resize(cv2.imread(f"pad/{n}-3s.png")[300:1515],(480,540)) for n in("ref1","ref2","ref3")]
    cv2.imwrite("org/cor.jpg",np.vstack([np.hstack(ref)]+[np.hstack(r) for r in R[:1]+R[2:3]+R[4:]+R[1:2]]))
