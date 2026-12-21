"""Monta o Reels de react (1080x1920): vídeo de referência em cima, a faixa vermelha
original do CapCut com o hook na emenda e a pessoa reagindo em silêncio embaixo.

Um vídeo:
  python -E -P montar_react.py --topo ref.mp4 --baixo reacao.MOV --hook "Texto" --saida final.mp4
     [--corte-topo 0:45]   trecho da referência (segundos)
     [--baixo foto.jpg]    foto congelada no lugar da reação (o vídeo dura o da referência)
     [--inicio-baixo 62]   de onde começar a reação (para usar uma gravação longa em vários vídeos)
Só a faixa (PNG transparente, para o CapCut):
  python -E -P montar_react.py --faixa-so "Texto" --saida faixa.png

A faixa é a do CapCut recortada de um Reels dele (faixa-capcut.png, texto apagado) e o texto
é branco com contorno preto em Montserrat ExtraBold, como nos clipes dele.
Enquadramento: a referência mantém o quadro original (vídeo deitado entra inteiro, com fundo
desfocado; vídeo em pé só perde a sobra de baixo) e a reação entra embaixo, com o rosto abaixo da faixa.
Áudio: só o da referência. Fim: 1,5 s depois da referência acabar, ou quando a reação acabar.
Precisa de ffmpeg, Pillow e opencv-python-headless (<5).
"""
import argparse, json, os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
TOPO_H = 1180          # a referência ocupa o alto da tela
BAIXO_H = H - TOPO_H   # a reação fica embaixo
AQUI = os.path.dirname(os.path.abspath(__file__))
BASE_FAIXA = os.path.join(AQUI, 'faixa-capcut.png')
FOTOS = ('.jpg', '.jpeg', '.png', '.webp', '.heic')


def fonte(tam, caminho=None):
    for c in [caminho, os.path.join(AQUI, 'Montserrat.ttf'), 'C:/Windows/Fonts/arialbd.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']:
        if c and os.path.exists(c):
            f = ImageFont.truetype(c, tam)
            try:
                f.set_variation_by_name('ExtraBold')
            except Exception:
                pass
            return f
    return ImageFont.load_default()


def quebrar(txt, f, larg, d):
    linhas, atual = [], ''
    for p in txt.split():
        t = (atual + ' ' + p).strip()
        if d.textlength(t, font=f) <= larg or not atual:
            atual = t
        else:
            linhas.append(atual)
            atual = p
    linhas.append(atual)
    return linhas


def faixa(txt, saida, caminho_fonte=None, alt=None):
    """Faixa original no tamanho padrão (nunca esticada) com o hook em branco: 2 linhas;
    3 linhas só com fonte reduzida."""
    base = Image.open(BASE_FAIXA).convert('RGBA')
    d = ImageDraw.Draw(base)
    for tam, maxl in ((54, 2), (50, 2), (46, 2), (42, 2), (40, 3), (36, 3)):
        f = fonte(tam, caminho_fonte)
        linhas = quebrar(txt, f, 820, d)
        if len(linhas) <= maxl and all(d.textlength(l, font=f) <= 880 for l in linhas):
            break
    alt_linha = int(tam * 1.2)
    y = (base.height - alt_linha * len(linhas)) // 2 - 4
    for l in linhas:
        x = (W - d.textlength(l, font=f)) / 2
        d.text((x, y), l, font=f, fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0, 255))
        y += alt_linha
    base.save(saida)
    return base.height


def info(video):
    p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height:stream_side_data=rotation', '-of', 'json', video],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    s = json.loads(p.stdout)['streams'][0]
    w, h = s['width'], s['height']
    rot = next((abs(int(x.get('rotation', 0))) for x in s.get('side_data_list', []) if 'rotation' in x), 0)
    return (h, w) if rot in (90, 270) else (w, h)


def rosto(video, ini=0.0):
    """Centro e tamanho do rosto (frações do quadro), pela mediana de 12 quadros. None se não achar."""
    try:
        import cv2
        det = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    except Exception:
        return None
    if video.lower().endswith(FOTOS):
        import numpy as np
        fr = cv2.imdecode(np.fromfile(video, dtype=np.uint8), cv2.IMREAD_COLOR)
        if fr is None:
            return None
        h, w = fr.shape[:2]
        fs = det.detectMultiScale(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), 1.1, 6, minSize=(w // 12, w // 12))
        if not len(fs):
            return None
        x, y, fw, fh = max(fs, key=lambda f: f[2] * f[3])
        return ((x + fw / 2) / w, (y + fh / 2) / h, fw / w, fh / h)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    achados = []
    for k in range(12):
        q = int((ini + k * 1.5) * fps)
        if n and q >= n:
            break
        cap.set(cv2.CAP_PROP_POS_FRAMES, q)
        ok, fr = cap.read()
        if not ok:
            continue
        h, w = fr.shape[:2]
        fs = det.detectMultiScale(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), 1.1, 6, minSize=(w // 12, w // 12))
        if len(fs):
            x, y, fw, fh = max(fs, key=lambda f: f[2] * f[3])
            achados.append(((x + fw / 2) / w, (y + fh / 2) / h, fw / w, fh / h))
    cap.release()
    if not achados:
        return None
    achados.sort(key=lambda a: a[1])
    return achados[len(achados) // 2]


def legenda(video,ini=0.0,n=16):
    """Faixa da legenda queimada no vídeo (frações da altura: topo, base). None se não houver."""
    import cv2,numpy as np
    cap=cv2.VideoCapture(video);fps=cap.get(cv2.CAP_PROP_FPS) or 30;tot=int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur=tot/fps if tot else 30;perfis=[]
    for k in range(n):
        t=ini+(dur-ini)*(k+0.5)/n;cap.set(cv2.CAP_PROP_POS_FRAMES,int(t*fps));ok,fr=cap.read()
        if not ok: continue
        h,w=fr.shape[:2];fr=cv2.resize(fr,(360,int(h*360/w)))
        hsv=cv2.cvtColor(fr,cv2.COLOR_BGR2HSV)
        claro=((hsv[...,2]>215)&(hsv[...,1]<60)).astype(np.uint8)
        amar=((hsv[...,0]>18)&(hsv[...,0]<38)&(hsv[...,1]>120)&(hsv[...,2]>180)).astype(np.uint8)
        escuro=(hsv[...,2]<70).astype(np.uint8)
        borda=cv2.dilate(escuro,np.ones((3,3),np.uint8))
        txt=((claro|amar)&borda).astype(np.float32)
        perfis.append(txt.mean(1))
    cap.release()
    if not perfis: return None
    P=np.percentile(np.array(perfis),85,0);P=np.convolve(P,np.ones(5)/5,'same');H=len(P)
    thr=max(0.02,P.max()*0.2)
    if P.max()<0.03: return None
    on=P>thr;bands=[];i=0
    while i<H:
        if on[i]:
            j=i
            while j<H and (on[j] or (j+20<H and on[j:j+20].any())): j+=1
            bands.append((i,j,P[i:j].sum()));i=j
        else: i+=1
    b=max(bands,key=lambda x:x[2]);return (b[0]/H,b[1]/H)


def filtro_topo(video, ini):
    """Devolve (filtro, legenda) com a legenda queimada do vídeo em coordenadas da tela de cima
    (topo, base) ou None. Em pé: desce o corte para a legenda ficar perto da emenda, sem cortar a
    cabeça de quem fala. Deitado: entra inteiro, sobre fundo desfocado."""
    w, h = info(video)
    lg = legenda(video, ini)
    if w / h > 0.8:
        fr_h = round(h * W / w); oy = (TOPO_H - fr_h) // 2 - 60
        if lg and lg[0] > 0.4:  # legenda embaixo: desce o quadro até ela ficar sob a faixa
            oy = int(TOPO_H - (lg[0] + lg[1]) / 2 * fr_h)
        f = (f"split[a][b];[a]scale={W}:{TOPO_H}:force_original_aspect_ratio=increase,crop={W}:{TOPO_H},"
             f"boxblur=30:5,eq=brightness=-0.08[fundo];[b]scale={W}:-2[frente];"
             f"[fundo][frente]overlay=0:{oy}")
        return f, ((oy + lg[0] * fr_h, oy + lg[1] * fr_h) if lg else None)
    sh = round(h * W / w)
    if sh <= TOPO_H:
        esc = max(W / w, TOPO_H / h); sw2, sh2 = round(w * esc), round(h * esc); y = (sh2 - TOPO_H) // 2
        return (f"scale={sw2}:{sh2},crop={W}:{TOPO_H}:{(sw2 - W) // 2}:{y}",
                ((lg[0] * sh2 - y, lg[1] * sh2 - y) if lg else None))
    r = rosto(video, ini)
    if lg and lg[0] < 0.4:   # legenda lá em cima: fica visível, o corte segue o rosto
        lg = None
    if lg:
        y = max((lg[0] + lg[1]) / 2 * sh - (TOPO_H - 40), lg[1] * sh - (TOPO_H + 110))  # legenda inteira sob a faixa
        if r:                                    # sem cortar a cabeça de quem fala
            y = min(y, max(0, (r[1] - r[3] * 0.9) * sh - 20))
        y = int(min(max(y, 0), sh - TOPO_H))
        return f"scale={W}:{sh},crop={W}:{TOPO_H}:0:{y}", (lg[0] * sh - y, lg[1] * sh - y)
    y = 0
    if r:  # mantém o topo original; só desce se o queixo for parar atrás da faixa
        queixo = (r[1] + r[3] * 0.7) * sh
        y = max(0, queixo - (TOPO_H - 190))
    y = int(min(y, sh - TOPO_H))
    return f"scale={W}:{sh},crop={W}:{TOPO_H}:0:{y}", None


def posicao_faixa(lg, base=335):
    """(altura, y) da faixa: sempre no tamanho padrão, no meio da emenda. A legenda é levada para
    baixo dela pelo enquadramento (filtro_topo), não pelo tamanho da faixa."""
    return base, TOPO_H - base // 2


def filtro_foto(w, h, m, folga):
    """Foto com cabeça marcada (centro x, topo, queixo). Selfie muito perto encolhe sobre a própria
    foto desfocada, para a cabeça caber inteira; foto de corpo inteiro aproxima até o rosto."""
    cx, top, queixo = m
    cab = (queixo - top) * h
    esc = max(W / w, BAIXO_H / h, 300 / cab)
    if cab * esc > 470:
        esc = 470 / cab
    sw, sh = round(w * esc / 2) * 2, round(h * esc / 2) * 2
    x = cx * sw - W / 2
    x = min(max(x, 0), sw - W) if sw >= W else (sw - W) / 2
    y = top * sh - folga
    if sh >= BAIXO_H:
        y = min(y, sh - BAIXO_H)
    x, y = int(x), int(y)
    if x >= 0 and y >= 0 and x + W <= sw and y + BAIXO_H <= sh:
        return f"scale={sw}:{sh},crop={W}:{BAIXO_H}:{x}:{y}"
    return (f"split[p][q];[p]scale={W}:{BAIXO_H}:force_original_aspect_ratio=increase,crop={W}:{BAIXO_H},"
            f"boxblur=30:5,eq=brightness=-0.08[fb];[q]scale={sw}:{sh}[fg];[fb][fg]overlay={-x}:{-y}")


def filtro_baixo(video, ini, folga=335 // 2 + 30):
    """Reação embaixo com a cabeça inteira abaixo da faixa vermelha. Se o rosto estiver alto demais
    no quadro, o vídeo desce sobre um fundo desfocado em vez de cortar a cabeça."""
    w, h = info(video)
    esc = max(W / w, BAIXO_H / h)
    marc = os.path.join(os.path.dirname(video), 'rostos.json')
    m = json.load(open(marc, encoding='utf8')).get(os.path.basename(video)) if os.path.exists(marc) else None
    if m:   # foto marcada à mão: cabeça entre 300 e 470 px, inteira abaixo da faixa
        return filtro_foto(w, h, m, folga)
    sw, sh = round(w * esc), round(h * esc)
    r = rosto(video, ini)
    cx, cy, fh = (r[0], r[1], r[3]) if r else (0.5, 0.40, 0.25)
    x = int(min(max(cx * sw - W / 2, 0), sw - W))
    topo_cabeca = (cy - fh * 0.85) * sh           # testa e cabelo acima da caixa do rosto
    y = int(min(topo_cabeca - folga, sh - BAIXO_H))
    if y >= 0:
        return f"scale={sw}:{sh},crop={W}:{BAIXO_H}:{x}:{y}"
    return (f"scale={sw}:{sh},crop={W}:{min(sh, BAIXO_H - y) // 2 * 2}:{x}:0,split[p][q];"
            f"[p]scale={W}:{BAIXO_H}:force_original_aspect_ratio=increase,crop={W}:{BAIXO_H},boxblur=30:5,"
            f"eq=brightness=-0.08[fb];[fb][q]overlay=0:{-y}:shortest=1,crop={W}:{BAIXO_H}:0:0")


def montar(topo, baixo, hook, saida, corte=None, inicio_baixo=0.0, caminho_fonte=None):
    tmp = tempfile.mkdtemp()
    png = os.path.join(tmp, 'faixa.png')
    ini, fim = ((corte or '').split(':') + ['', ''])[:2]
    ent_topo = (['-ss', ini] if ini else []) + (['-to', fim] if fim else []) + ['-i', topo]
    if baixo.lower().endswith(FOTOS):  # foto congelada no lugar da reação
        ent_baixo = ['-loop', '1', '-framerate', '30', '-i', baixo]
    else:
        ent_baixo = (['-ss', str(inicio_baixo)] if inicio_baixo else []) + ['-i', baixo]
    ft, lg = filtro_topo(topo, float(ini or 0))
    alt, fy = posicao_faixa(lg)
    faixa(hook, png, caminho_fonte, alt)
    filtro = (
        f"[0:v]{ft},setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=1.5[t];"
        f"[1:v]{filtro_baixo(baixo, inicio_baixo)},setsar=1,fps=30[b];"
        f"[t][b]vstack=inputs=2[v];[v][2:v]overlay=0:{fy}:shortest=1[vo];"
        f"[0:a]apad=pad_dur=1.5[ao]"
    )
    cmd = ['ffmpeg', '-y', '-v', 'error', *ent_topo, *ent_baixo, '-loop', '1', '-i', png,
           '-filter_complex', filtro, '-map', '[vo]', '-map', '[ao]', '-shortest',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
           '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', saida]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--topo'); a.add_argument('--baixo'); a.add_argument('--hook')
    a.add_argument('--saida', required=True); a.add_argument('--corte-topo')
    a.add_argument('--inicio-baixo', type=float, default=0.0)
    a.add_argument('--faixa-so'); a.add_argument('--fonte')
    o = a.parse_args()
    if o.faixa_so:
        faixa(o.faixa_so, o.saida, o.fonte)
    else:
        montar(o.topo, o.baixo, o.hook, o.saida, o.corte_topo, o.inicio_baixo, o.fonte)
    print(o.saida)
