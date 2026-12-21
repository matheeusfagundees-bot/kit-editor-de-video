"""Monta o Reels falado no formato de fundo preto com infográfico.

Tela 1080x1920, fundo preto:
  - em cima, o título (hook) em branco, negrito, até 3 linhas, e a linha de apoio em Ouro (#EBA233);
  - no meio, a faixa do vídeo (1080x900), recortada do bruto em pé na altura `crop_y`;
  - embaixo, o infográfico de traço fino (moldes em infograficos.py: nivel, caminhos, versus, fluxo, conta);
  - nos últimos segundos, o infográfico sai e entra a chamada (siga ou comente MATERIAL), em Ouro.
A legenda queimada do bruto é aproveitada (o recorte a mantém dentro da faixa).
Fonte: Montserrat.

Uso:
  python -E -P montar_falando.py roteiro.json [A1 A4 ...] [--so-imagens]
roteiro.json: {"video", "trechos": [[ini, fim], ...], "hook", "apoio", "crop_y",
               "diagrama": {"tipo": ..., ...}, "cta", "saida",
               "parte" (opcional, ex. "Parte 1"), "hook_linhas"/"hook_largura" (opcionais),
               "velocidade" (opcional, ex. 1.25), "cta_seg" (opcional, segundos finais da chamada; padrão 10)}
Precisa de ffmpeg, Pillow e do Chrome (CHROME ou o caminho padrão do Windows).
"""
import json, os, subprocess, sys, tempfile, html

AQUI = os.path.dirname(os.path.abspath(__file__))
REACT = os.path.join(AQUI, '..', 'react')
sys.path.insert(0, REACT)
sys.path.insert(0, AQUI)
from montar_react import fonte, quebrar  # noqa: E402
import infograficos  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

W, H = 1080, 1920
BANDA_Y, BANDA_H = 600, 900
DIAG_Y, DIAG_H = 1505, 400
OURO = '#EBA233'
BRANCO = '#FFFFFF'
CTA_SEG = 10.0
CHROME = os.environ.get('CHROME', r'C:\Program Files\Google\Chrome\Application\chrome.exe')
FONTE = os.path.join(REACT, 'Montserrat.ttf').replace(os.sep, '/')


def topo(hook, apoio, saida, linhas_max=3, largura=940, parte=None):
    """PNG 1080x600 transparente: título branco em até 3 linhas e a linha de apoio em Ouro."""
    import re
    junta = lambda t: re.sub(r'R\$ \d[\d.,]*( mil)?|\d+ (horas|dias|minutos|mil|lentes|sessões)', lambda m: m.group(0).replace(' ', '~'), t)
    hook, apoio = junta(hook), junta(apoio)  # valor e unidade não se separam na quebra de linha
    im = Image.new('RGBA', (W, BANDA_Y), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for tam in (68, 64, 60, 56, 52, 48, 44):
        f = fonte(tam)
        linhas = quebrar(hook, f, largura, d)
        if len(linhas) <= linhas_max:
            break
    fa = fonte(38)
    try:
        fa.set_variation_by_name('SemiBold')
    except Exception:
        pass
    la = quebrar(apoio, fa, 920, d)[:2]
    alt_t, alt_a = int(tam * 1.18), 50
    total = alt_t * len(linhas) + 18 + alt_a * len(la)
    y = BANDA_Y - 40 - total
    if parte:  # selo "PARTE N" em Ouro, acima do título
        fp = fonte(30)
        txt = parte.upper()
        lw = d.textlength(txt, font=fp)
        bx0, by1 = (W - lw) / 2 - 22, y - 22
        d.rounded_rectangle((bx0, by1 - 50, bx0 + lw + 44, by1), radius=25, outline=OURO, width=3)
        d.text(((W - lw) / 2, by1 - 43), txt, font=fp, fill=OURO)
    for l in linhas:
        l = l.replace('~', ' ')
        d.text(((W - d.textlength(l, font=f)) / 2, y), l, font=f, fill=BRANCO)
        y += alt_t
    y += 18
    for l in la:
        l = l.replace('~', ' ')
        d.text(((W - d.textlength(l, font=fa)) / 2, y), l, font=fa, fill=OURO)
        y += alt_a
    im.save(saida)


PAGINA = (f"<!doctype html><meta charset='utf-8'><style>@font-face{{font-family:M;src:url('file:///{FONTE}')}}"
          f"*{{margin:0;padding:0}}html,body{{width:{W}px;height:{DIAG_H}px;background:#000;overflow:hidden}}"
          f"body{{display:flex;align-items:center;justify-content:center}}</style>")


def html_diagrama(d):
    return PAGINA + infograficos.desenhar(d)


def html_cta(txt):
    p = html.escape(txt).replace('“', "<b style='color:#fff'>“").replace('”', '”</b>')
    return (PAGINA + f"<div style='font-family:M,Arial;font-size:34px;font-weight:600;text-align:center;"
            f"line-height:1.35;color:{OURO};padding:0 90px'>{p}</div>")


def foto_html(doc, saida):
    tmp = saida + '.html'
    open(tmp, 'w', encoding='utf-8').write(doc)
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
                    f'--window-size={W},{DIAG_H}', f'--screenshot={os.path.abspath(saida)}',
                    'file:///' + os.path.abspath(tmp).replace('\\', '/')],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=60)
    os.remove(tmp)
    im = Image.open(saida).convert('RGB')
    if im.size != (W, DIAG_H):
        im.crop((0, 0, W, DIAG_H)).save(saida)


def montar(rot, so_imagens=False):
    base = os.path.dirname(os.path.abspath(rot['_arquivo']))
    saida = os.path.join(base, rot['saida'])
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    tmpd = tempfile.mkdtemp(prefix='falando-')
    p_topo, p_diag, p_cta = (os.path.join(tmpd, n) for n in ('topo.png', 'diag.png', 'cta.png'))
    topo(rot['hook'], rot['apoio'], p_topo, rot.get('hook_linhas', 3), rot.get('hook_largura', 940), rot.get('parte'))
    foto_html(html_diagrama(rot['diagrama']), p_diag)
    foto_html(html_cta(rot['cta']), p_cta)
    if so_imagens:  # prévia estática da tela, sem vídeo
        prev = Image.new('RGB', (W, H), 'black')
        quadro = os.path.join(tmpd, 'q.png')
        a = rot['trechos'][0][0] + 1
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-i', os.path.join(base, rot['video']),
                        '-frames:v', '1', '-vf', f"scale={W}:-2,crop={W}:{BANDA_H}:0:{rot['crop_y']}", quadro],
                       stdin=subprocess.DEVNULL, check=True)
        prev.paste(Image.open(quadro), (0, BANDA_Y))
        prev.paste(Image.open(p_diag), (0, DIAG_Y))
        prev.paste(Image.open(p_topo), (0, 0), Image.open(p_topo))
        prev.save(os.path.splitext(saida)[0] + '-previa.jpg', quality=88)
        return
    tr = rot['trechos']  # [ini, fim] do vídeo principal ou [ini, fim, "outro.mp4"] (compilado)
    vids = [rot['video']] + sorted({t[2] for t in tr if len(t) > 2} - {rot['video']})
    vel = float(rot.get('velocidade', 1.0))  # 1.25 = 25% mais rápido, sem mudar o tom da voz
    cta_seg = float(rot.get('cta_seg', CTA_SEG))
    dur = sum(t[1] - t[0] for t in tr) / vel
    nv = len(vids)
    f = []
    for i, t in enumerate(tr):
        a, b = t[0], t[1]
        k = vids.index(t[2]) if len(t) > 2 else 0
        f.append(f"[{k}:v]trim={a}:{b},setpts=PTS-STARTPTS,scale={W}:-2,setsar=1,fps=30[v{i}]")
        f.append(f"[{k}:a]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample=48000,afade=t=in:d=0.04,afade=t=out:st={b - a - 0.06:.3f}:d=0.06[a{i}]")
    f.append(''.join(f'[v{i}][a{i}]' for i in range(len(tr))) + f'concat=n={len(tr)}:v=1:a=1[vc0][ac0]')
    f.append(f"[vc0]setpts=PTS/{vel}[vc]")
    f.append(f"[ac0]atempo={vel}[ac]")
    f.append(f"[vc]scale={W}:-2,crop={W}:{BANDA_H}:0:{rot['crop_y']},pad={W}:{H}:0:{BANDA_Y}:black,setsar=1[b0]")
    f.append(f"[b0][{nv}:v]overlay=0:0[b1]")
    f.append(f"[b1][{nv + 1}:v]overlay=0:{DIAG_Y}:enable='lt(t,{dur - cta_seg:.2f})'[b2]")
    f.append(f"[b2][{nv + 2}:v]overlay=0:{DIAG_Y}:enable='gte(t,{dur - cta_seg:.2f})',fps=30,format=yuv420p[vo]")
    f.append("[ac]loudnorm=I=-14:TP=-1.5:LRA=11[ao]")
    entradas = []
    for v in vids:
        entradas += ['-i', os.path.join(base, v)]
    cmd = ['ffmpeg', '-v', 'error', '-y'] + entradas + [
           '-loop', '1', '-i', p_topo, '-loop', '1', '-i', p_diag, '-loop', '1', '-i', p_cta,
           '-filter_complex', ';'.join(f), '-map', '[vo]', '-map', '[ao]', '-t', f'{dur:.2f}',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
           '-movflags', '+faststart', saida]
    subprocess.run(cmd, stdin=subprocess.DEVNULL, check=True)
    print(f'ok {saida} ({dur:.0f} s)')


if __name__ == '__main__':
    arq = sys.argv[1]
    rots = json.load(open(arq, encoding='utf-8'))
    so = [a for a in sys.argv[2:] if not a.startswith('--')]  # números ou trechos do nome da saída
    for r in (rots if isinstance(rots, list) else [rots]):
        if so and not any(s in os.path.basename(r['saida']) for s in so):
            continue
        r['_arquivo'] = arq
        montar(r, so_imagens='--so-imagens' in sys.argv)
