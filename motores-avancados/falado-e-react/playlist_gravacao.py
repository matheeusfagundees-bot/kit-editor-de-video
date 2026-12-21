"""Playlist para a pessoa gravar as reações em sequência.

Lê react/fila.tsv (número, referência, hook) e gera, por bloco, um vídeo 720x1280 com:
  3 s de cartão "BATA PALMA" (só no começo: é o ponto de sincronia), e antes de cada vídeo
  2,5 s de cartão preto com o número e o balão do hook, depois a referência inteira.
Grava ao lado o mapa de tempos (playlist-X.json), que o cortador usa para dividir a gravação dele.

  python -E -P playlist_gravacao.py <pasta react> --blocos 8
"""
import argparse, json, os, subprocess, tempfile
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import montar_react as mr

PW, PH = 720, 1280


def dur(f):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return float(p.stdout.strip())


def cartao(png, titulo, hook, tmp):
    img = Image.new('RGB', (1080, 1920), (8, 8, 8))
    d = ImageDraw.Draw(img)
    f = mr.fonte(150)
    tw = d.textlength(titulo, font=f)
    d.text(((1080 - tw) / 2, 560), titulo, font=f, fill=(255, 255, 255))
    if hook:
        fx = os.path.join(tmp, 'fx.png')
        mr.faixa(hook, fx)
        b = Image.open(fx)
        img.paste(b, (0, 900), b)
    img.resize((PW, PH)).save(png)


def segmento(entrada, saida, segundos=None, imagem=False):
    vf = f"scale={PW}:{PH}:force_original_aspect_ratio=decrease,pad={PW}:{PH}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
    if imagem:
        cmd = ['ffmpeg', '-y', '-v', 'error', '-loop', '1', '-t', str(segundos), '-i', entrada,
               '-f', 'lavfi', '-t', str(segundos), '-i', 'anullsrc=r=48000:cl=stereo']
    else:
        cmd = ['ffmpeg', '-y', '-v', 'error', '-i', entrada]
    cmd += ['-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-shortest', saida]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('pasta'); a.add_argument('--blocos', type=int, default=8)
    o = a.parse_args()
    fila = [l.rstrip('\n').split('\t') for l in open(os.path.join(o.pasta, 'fila.tsv'), encoding='utf8') if l.strip()]
    saida_dir = os.path.join(o.pasta, 'playlists')
    os.makedirs(saida_dir, exist_ok=True)
    for b, i in enumerate(range(0, len(fila), o.blocos)):
        letra = 'ABCDEFGH'[b]
        tmp = tempfile.mkdtemp()
        partes, mapa, t = [], [], 0.0
        png = os.path.join(tmp, 'palma.png'); cartao(png, 'BATA PALMA', None, tmp)
        p = os.path.join(tmp, '000.mp4'); segmento(png, p, 3, True); partes.append(p); t += 3
        for k, (num, ref, hook) in enumerate(fila[i:i + o.blocos], 1):
            png = os.path.join(tmp, f'c{k}.png'); cartao(png, num, hook, tmp)
            p = os.path.join(tmp, f'{k:03d}a.mp4'); segmento(png, p, 2.5, True); partes.append(p); t += 2.5
            p = os.path.join(tmp, f'{k:03d}b.mp4'); segmento(os.path.join(o.pasta, '1-referencias', ref), p)
            d = dur(p); partes.append(p)
            mapa.append({'num': num, 'ref': ref, 'hook': hook, 'inicio': round(t, 2), 'duracao': round(d, 2)})
            t += d
        lst = os.path.join(tmp, 'lista.txt')
        open(lst, 'w', encoding='utf8').write(''.join(f"file '{x}'\n" for x in partes))
        final = os.path.join(saida_dir, f'playlist-{letra}.mp4')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy',
                        '-movflags', '+faststart', final], check=True, stdin=subprocess.DEVNULL)
        json.dump({'palma': 0.0, 'itens': mapa}, open(final[:-4] + '.json', 'w', encoding='utf8'),
                  ensure_ascii=False, indent=1)
        print(final, f'{t / 60:.1f} min', ' '.join(m['num'] for m in mapa))


if __name__ == '__main__':
    main()
