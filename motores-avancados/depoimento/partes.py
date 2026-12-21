"""partes.py id modo K [passo]: renderiza em K processos ao mesmo tempo. modo folha: tira de conferencia; modo video: tmp2/id-mudo.mp4 (partes com os mesmos ajustes, emendadas sem recodificar)"""
import sys,os,subprocess,importlib,time
AQ=os.path.dirname(os.path.abspath(__file__))
def filho(id,modo,i,K,passo):
    import numpy as np,cv2
    from filme import FPS,W,H,TMP
    cv2.setNumThreads(3);f=importlib.import_module("edl_"+id).f;cortes=[0]+[min((c["n0"] for c in f.I+([f.fi] if f.fi else [])),key=lambda n:abs(n-f.n*j/K)) for j in range(1,K)]+[f.n];a,b=cortes[i],cortes[i+1]
    if modo=="folha":
        q={n for n in {min(f.n-1,round(x*FPS)) for x in np.arange(.5*passo,f.n/FPS,passo)} if a<=n<b};o=[(n,cv2.resize(fr,(270,480),interpolation=cv2.INTER_AREA)) for n,fr in f.render(q)];np.savez(os.path.join(TMP,f"_{id}-f{i}.npz"),n=np.array([x[0] for x in o]),im=np.array([x[1] for x in o]));return
    p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-vf","scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd,format=yuv420p","-c:v","libx264","-preset","medium","-crf","17","-maxrate","18M","-bufsize","36M","-g","48","-threads","4","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",os.path.join(TMP,f"_{id}-v{i}.mp4")],stdin=subprocess.PIPE);k=0
    for n,fr in f.render(set(range(a,b))): p.stdin.write(fr.tobytes());k+=1
    p.stdin.close();assert p.wait()==0 and k==b-a,(k,a,b)
if __name__=="__main__":
    id,modo=sys.argv[1:3]
    if modo.startswith("_"): filho(id,modo[1:],int(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5]));sys.exit()
    K=int(sys.argv[3]);passo=float(sys.argv[4]) if len(sys.argv)>4 else .4;t0=time.time();TMP=os.path.join(AQ,"tmp2")
    P=[subprocess.Popen([sys.executable,os.path.join(AQ,"partes.py"),id,"_"+modo,str(i),str(K),str(passo)],cwd=AQ,stdout=subprocess.DEVNULL if i else None) for i in range(K)];r=[p.wait() for p in P];assert not any(r),r
    if modo=="folha":
        import numpy as np,cv2
        o=[]
        for i in range(K):
            z=np.load(os.path.join(TMP,f"_{id}-f{i}.npz"))
            for n,im in zip(z["n"],z["im"]): x=im.copy();cv2.putText(x,f"{n/24:.1f}",(6,22),0,.6,(0,0,0),4);cv2.putText(x,f"{n/24:.1f}",(6,22),0,.6,(0,255,255),1);o.append(x)
            z.close();os.remove(os.path.join(TMP,f"_{id}-f{i}.npz"))
        for p in range(0,len(o),27):
            s=o[p:p+27]
            while len(s)%9: s.append(o[0]*0)
            cv2.imwrite(os.path.join(TMP,f"{id}-folha{p//27}.jpg"),np.vstack([np.hstack(s[i:i+9]) for i in range(0,len(s),9)]),[1,88])
    else:
        l=os.path.join(TMP,f"_{id}-l.txt");open(l,"w").write("".join(f"file '_{id}-v{i}.mp4'\n" for i in range(K)));subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",l,"-c","copy",os.path.join(TMP,id+"-mudo.mp4")],check=True)
        for i in range(K): os.remove(os.path.join(TMP,f"_{id}-v{i}.mp4"))
        os.remove(l)
    print(id,modo,f"{time.time()-t0:.0f}s")
