"""remenda.py id n1 n2: refaz so os quadros n1..n2 do tmp2/id-mudo.mp4 (mesmos ajustes do partes.py) e emenda sem recodificar o resto"""
import sys,os,subprocess,importlib,shutil
import cv2
from filme import FPS,W,H,TMP
cv2.setNumThreads(3)
id,n1,n2=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);f=importlib.import_module("edl_"+id).f;M=os.path.join(TMP,id+"-mudo.mp4");T=lambda s:os.path.join(TMP,f"_{id}-r{s}.mp4")
K=[round(float(x.split(",")[0])*FPS) for x in subprocess.run(["ffprobe","-v","error","-select_streams","v","-skip_frame","nokey","-show_entries","frame=pts_time","-of","csv=p=0",M],capture_output=True,text=True).stdout.split()]
N=int(subprocess.run(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=nb_frames","-of","csv=p=0",M],capture_output=True,text=True).stdout.strip().strip(","));assert N==f.n,(N,f.n)
a=max(k for k in K if k<=n1);b=min([k for k in K if k>=n2]+[N]);print("refaz",a,b,flush=True)
p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-vf","scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd,format=yuv420p","-c:v","libx264","-preset","medium","-crf","17","-maxrate","18M","-bufsize","36M","-g","48","-threads","4","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",T("n")],stdin=subprocess.PIPE);k=0
for n,fr in f.render(set(range(a,b))): p.stdin.write(fr.tobytes());k+=1
p.stdin.close();assert p.wait()==0 and k==b-a,(k,a,b)
q=[x for x in (a,b) if 0<x<N]
subprocess.run(["ffmpeg","-v","error","-y","-i",M,"-c","copy","-f","segment","-segment_frames",",".join(map(str,q)),"-reset_timestamps","1",os.path.join(TMP,f"_{id}-r%d.mp4")],check=True)
P=([T(0)] if a>0 else [])+[T("n")]+([T(len(q))] if b<N else [])
l=os.path.join(TMP,f"_{id}-rl.txt");open(l,"w").write("".join(f"file '{os.path.basename(x)}'\n" for x in P))
subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",l,"-c","copy",T("novo")],check=True)
n=int(subprocess.run(["ffprobe","-v","error","-count_frames","-select_streams","v","-show_entries","stream=nb_read_frames","-of","csv=p=0",T("novo")],capture_output=True,text=True).stdout.strip().strip(","));assert n==N,(n,N)
shutil.move(T("novo"),M)
for s in ("n",0,1,2):
    if os.path.exists(T(s)): os.remove(T(s))
os.remove(l);print("remendado",a,b,N)
