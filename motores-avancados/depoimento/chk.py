"""chk.py <id>: confere se cada trecho da entrevista na EDL cabe numa janela mezz (fora dela a imagem congela)"""
import sys,importlib,subprocess
from motor import JAN,ARQ,janela,FPS
f=importlib.import_module("edl_"+sys.argv[1]).f
_d={}
def dur(fn):
    if fn not in _d: _d[fn]=float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",fn],capture_output=True,text=True).stdout)
    return _d[fn]
ok=True
for c in f.I:
    a=c["a"];z=a+c["nf"]/FPS*c["vel"]
    if c["tipo"]=="final": z=max(z,c.get("pico",z))
    fn,ini=janela(c["q"],a);fim=ini+dur(fn)
    cob=c["n0"]/FPS
    if z>fim-.02:
        ok=False;print(f"FORA  {c['tipo']:6} {c['q']} {a:7.2f}-{z:7.2f}  janela {ini:7.2f}-{fim:7.2f}  saida {cob:6.2f}")
print("tudo dentro das janelas" if ok else "ha trechos fora (ver se estao cobertos por B-roll)")
