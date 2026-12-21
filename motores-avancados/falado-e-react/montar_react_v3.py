"""Montador do react v3.

Layout 1080x1920, o tempo todo igual:
  em cima (760 px): o vídeo viral, recortado acima do balão antigo e aproximado no rosto de quem fala;
  balão (coral, papel rasgado branco, 2 linhas) na emenda;
  embaixo (1160 px): a pessoa.
Partes:
  1. gancho: take dele falando; em cima o viral em P&B, sem áudio;
  2. meio: o viral inteiro, colorido e com áudio; embaixo o rosto dele congelado (fim do gancho) com zoom lento;
  3. final: take do CTA cortado na primeira frase (até ~7 s); em cima o fim do viral em P&B, sem áudio.

Uso: python -E -P montar_react_v3.py lote.json pasta_saida
lote.json: [{"n": 1, "viral": "...mp4", "gancho": "...MOV", "final": "...MOV", "headline": "...", "saida": "01-...mp4"}]
"""
import json, os, random, subprocess, sys, tempfile
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from faster_whisper import WhisperModel

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTE = os.path.join(AQUI, 'Montserrat.ttf')
W, TOPO, BAIXO, BAL_H = 1080, 1120, 800, 210
ENC = ['-r', '30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p',
       '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '160k']
AN = 'loudnorm=I=-14:TP=-1.5'
_modelo = None


def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], check=True)


def dur(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                                capture_output=True, text=True).stdout.strip())


def balao(txt, saida):
    random.seed(7)

    def borda(y0, amp, passo):
        pts, x = [], 0
        while x <= W:
            pts.append((x, y0 + random.uniform(-amp, amp))); x += random.randint(passo - 5, passo + 5)
        pts.append((W, y0)); return pts
    im = Image.new('RGBA', (W, BAL_H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.polygon(borda(12, 7, 13) + list(reversed(borda(BAL_H - 12, 7, 13))), fill=(255, 255, 255, 255))
    d.polygon(borda(24, 5, 10) + list(reversed(borda(BAL_H - 24, 5, 10))), fill=(236, 64, 74, 255))
    for tam in range(54, 36, -2):
        f = ImageFont.truetype(FONTE, tam)
        try:
            f.set_variation_by_name('ExtraBold')
        except Exception:
            pass
        L, at = [], ''
        for p in txt.split():
            t = (at + ' ' + p).strip()
            if d.textlength(t, font=f) <= W - 120 or not at:
                at = t
            else:
                L.append(at); at = p
        L.append(at)
        if len(L) <= 2:
            break
    lh = int(tam * 1.15); y = (BAL_H - lh * len(L)) // 2 - 3
    sh = Image.new('RGBA', (W, BAL_H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    for i, l in enumerate(L):
        ds.text(((W - d.textlength(l, font=f)) / 2 + 3, y + i * lh + 4), l, font=f, fill=(60, 0, 0, 200))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(3))); d = ImageDraw.Draw(im)
    for i, l in enumerate(L):
        d.text(((W - d.textlength(l, font=f)) / 2, y + i * lh), l, font=f, fill='white')
    im.save(saida)
    return len(L)


def quadros(video, n, tmp):
    D = dur(video); out = []
    for i in range(n):
        p = os.path.join(tmp, f'q{i}.png')
        ff('-ss', f'{D * (i + 1) / (n + 1):.2f}', '-i', video, '-frames:v', '1', p)
        out.append(cv2.imread(p))
    return out


SAFE_TOPO = 110    # faixa de cima que a interface do Reels cobre (perfil, áudio)
ESCALA_ELE = 0.70  # ele um pouco menor, com fundo desfocado nas laterais (rosto longe da legenda de baixo)
PAUSA = 0.12       # silêncio que sobra entre duas falas
SILENCIO = 'silencedetect=n=-32dB:d=0.25'


def regiao_viral(video, tmp):
    """Área útil do viral acima do balão antigo, inteira, sem aproximar: 'crop=w:h:0:0'."""
    fr = quadros(video, 8, tmp)
    h, w = fr[0].shape[:2]
    reds = []
    for f in fr:
        b, g, r = f[:, :, 0].astype(int), f[:, :, 1].astype(int), f[:, :, 2].astype(int)
        reds.append(((r > 150) & (g < 70) & (b < 80)).mean(axis=1))
    red = np.median(reds, axis=0)
    linhas = np.where(red > 0.45)[0]
    linhas = linhas[(linhas > h * 0.25) & (linhas < h * 0.8)]
    lim = (int(linhas.min()) if len(linhas) else int(h * 0.48)) - 4
    return f'crop={w}:{lim // 2 * 2}:0:0'


def topo_filtro(src, rc, bw, out):
    """Viral inteiro centralizado abaixo da faixa segura, sobre ele mesmo desfocado."""
    fg_h = TOPO - SAFE_TOPO - BAL_H // 2 - 6
    cor = ',hue=s=0' if bw else ''
    return (f'[{src}]{rc}{cor},fps=30,split[tA][tB];'
            f'[tA]scale={W}:{TOPO}:force_original_aspect_ratio=increase,crop={W}:{TOPO},boxblur=25:2,eq=brightness=-0.12[tBg];'
            f'[tB]scale={W}:{fg_h}:force_original_aspect_ratio=decrease[tFg];'
            f'[tBg][tFg]overlay=(W-w)/2:{SAFE_TOPO}+({fg_h}-h)/2,tpad=stop_mode=clone:stop_duration=30[{out}]')


def baixo_filtro(src, out):
    """Ele (take vertical 1080x1920) um pouco menor, com fundo desfocado do próprio take."""
    fw = int(W * ESCALA_ELE) // 2 * 2
    y = int(650 * ESCALA_ELE) - 130  # topo da cabeça ~130 px abaixo do topo do quadro dele (abaixo do balão)
    return (f'[{src}]split[bA][bB];'
            f'[bA]scale={W}:{BAIXO}:force_original_aspect_ratio=increase,crop={W}:{BAIXO},boxblur=25:2,eq=brightness=-0.12[bBg];'
            f'[bB]scale={fw}:-2,crop={fw}:{BAIXO}:0:{y}[bFg];[bBg][bFg]overlay=(W-w)/2:0[{out}]')


def silencios(arquivo):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', arquivo, '-af', SILENCIO, '-f', 'null', '-'],
                       capture_output=True, text=True, errors='ignore').stderr.splitlines()
    ini = [float(x.split('silence_start: ')[1].split()[0]) for x in r if 'silence_start' in x]
    fim = [float(x.split('silence_end: ')[1].split()[0]) for x in r if 'silence_end' in x]
    return list(zip(ini, fim + [1e9] * (len(ini) - len(fim))))


def falas_trechos(arquivo, a, b):
    """Trechos com fala entre a e b, cada um com folga curta; o silêncio entre eles sai."""
    cur, out = a, []
    for s0, s1 in silencios(arquivo):
        if s1 <= a or s0 >= b:
            continue
        if s0 > cur:
            out.append((cur, s0))
        cur = max(cur, s1)
    if cur < b:
        out.append((cur, b))
    out = [(max(a, x - PAUSA / 2), min(b, y + PAUSA / 2)) for x, y in out if y - x > 0.12]
    return out or [(a, b)]


def falas(audio_de):
    global _modelo
    if _modelo is None:
        _modelo = WhisperModel('small', device='cpu', compute_type='int8')
    segs, _ = _modelo.transcribe(audio_de, language='pt', word_timestamps=True)
    return [w for s in segs for w in s.words]


def limpar(take, tmp, nome, primeira_frase=False, vel=1.0):
    """Take sem silêncio no começo, no meio e no fim, e acelerado. Devolve (arquivo 1080x1920, duração)."""
    wav = os.path.join(tmp, nome + '.wav'); ff('-i', take, '-ac', '1', '-ar', '16000', wav)
    D = dur(take); a, b = 0.0, D
    if primeira_frase:
        ws = falas(wav)
        if ws:
            for w in ws:  # primeira frase completa depois de 3,5 s
                if w.end - ws[0].start >= 3.5 and w.word.strip()[-1:] in '.?!':
                    b = min(D, w.end + 0.15); break
            b = min(b, ws[0].start + 8.5)
    tr = falas_trechos(wav, a, b)
    sel = '+'.join(f'between(t,{x:.3f},{y:.3f})' for x, y in tr)
    out = os.path.join(tmp, nome + '.mp4')
    ff('-i', take, '-filter_complex',
       f"[0:v]fps=30,scale={W}:-2,crop={W}:1920,select='{sel}',setpts=N/FRAME_RATE/TB,setpts=PTS/{vel}[v];"
       f"[0:a]aselect='{sel}',asetpts=N/SR/TB,atempo={vel},{AN}[a]", '-map', '[v]', '-map', '[a]', *ENC, out)
    return out, dur(out)


def inicio_fala(video):
    """Pula o silêncio do começo do viral (até 3 s)."""
    for s0, s1 in silencios(video):
        if s0 <= 0.05 and s1 < 3:
            return max(0, s1 - 0.05)
        break
    return 0.0


def montar(item, pasta):
    with tempfile.TemporaryDirectory() as tmp:
        V = item['viral']; bal = os.path.join(tmp, 'b.png')
        linhas = balao(item['headline'], bal)
        rc = item.get('recorte') or regiao_viral(V, tmp)
        g, gl = limpar(item['gancho'], tmp, 'g', vel=float(item.get('vel_gancho', 1.1)))
        f, fl = limpar(item['final'], tmp, 'f', primeira_frase=True, vel=float(item.get('vel_final', 1.05)))
        vi = inicio_fala(V)
        vf = float(item.get('viral_fim') or dur(V))
        vl = vf - vi
        yb = TOPO - BAL_H // 2
        rosto = os.path.join(tmp, 'rosto.png')
        ff('-sseof', '-0.15', '-i', g, '-filter_complex', baixo_filtro('0:v', 'r'), '-map', '[r]', '-frames:v', '1', rosto)
        s1, s2, s3 = (os.path.join(tmp, f's{i}.mp4') for i in (1, 2, 3))
        ff('-i', g, '-ss', f'{vi:.2f}', '-t', f'{gl:.2f}', '-i', V, '-i', bal, '-filter_complex',
           topo_filtro('1:v', rc, True, 't') + ';' + baixo_filtro('0:v', 'b') +
           f';[t][b]vstack=shortest=1[v];[v][2:v]overlay=0:{yb}[o]',
           '-map', '[o]', '-map', '0:a', '-t', f'{gl:.2f}', *ENC, s1)
        N = int(vl * 30)
        ff('-ss', f'{vi:.2f}', '-t', f'{vl:.2f}', '-i', V, '-loop', '1', '-i', rosto, '-i', bal, '-filter_complex',
           topo_filtro('0:v', rc, False, 't') +
           f";[1:v]scale={2 * W}:-2,zoompan=z='1+0.06*on/{N}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={N}:s={W}x{BAIXO}:fps=30[b];"
           f'[t][b]vstack=shortest=1[v];[v][2:v]overlay=0:{yb}[o];[0:a]{AN}[a]',
           '-map', '[o]', '-map', '[a]', '-t', f'{vl:.2f}', *ENC, s2)
        ff('-i', f, '-ss', f'{max(0, vf - fl - 0.2):.2f}', '-i', V, '-i', bal, '-filter_complex',
           topo_filtro('1:v', rc, True, 't') + ';' + baixo_filtro('0:v', 'b') +
           f';[t][b]vstack=shortest=1[v];[v][2:v]overlay=0:{yb}[o];[0:a]afade=t=out:st={max(0, fl - 0.3):.2f}:d=0.3[a]',
           '-map', '[o]', '-map', '[a]', '-t', f'{fl:.2f}', *ENC, s3)
        lst = os.path.join(tmp, 'l.txt')
        open(lst, 'w').write(''.join(f"file '{p}'\n".replace('\\', '/') for p in (s1, s2, s3)))
        out = os.path.join(pasta, item['saida'])
        ff('-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out)
        return {'n': item['n'], 'saida': item['saida'], 'duracao': round(dur(out), 1), 'gancho_s': round(gl, 1),
                'final_s': round(fl, 1), 'viral_ini': round(vi, 2), 'linhas_balao': linhas}


if __name__ == '__main__':
    lote = json.load(open(sys.argv[1], encoding='utf-8')); pasta = sys.argv[2]
    os.makedirs(pasta, exist_ok=True)
    so = set(int(x) for x in sys.argv[3].split(',')) if len(sys.argv) > 3 else None
    for it in lote:
        if so and it['n'] not in so:
            continue
        try:
            print(json.dumps(montar(it, pasta), ensure_ascii=False), flush=True)
        except Exception as e:
            print(json.dumps({'n': it['n'], 'erro': str(e)[:300]}, ensure_ascii=False), flush=True)
