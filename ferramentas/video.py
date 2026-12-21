"""Ferramenta de edição do kit. Quem usa é a IA: a pessoa pede em português e ela roda estes comandos.

  python ferramentas/video.py checar
  python ferramentas/video.py novo "nome do vídeo"
  python ferramentas/video.py decupar projetos/<pasta> [--modelo small|medium|large-v3-turbo] [--pausa 0.45]
  python ferramentas/video.py montar  projetos/<pasta> [--rascunho]
  python ferramentas/video.py conferir projetos/<pasta>/<video>.mp4 [--ouvir]

decupar: transcreve o bruto e escreve em _bastidores/: palavras.json, falas.txt (o que foi dito, com tempo) e plano.json
montar:  lê _bastidores/plano.json e grava <nome>-vN.mp4 (nunca sobrescreve uma versão)
Todos os campos do plano.json estão explicados em guia/plano-de-corte.md
"""
import argparse, json, re, shutil, subprocess, sys, tempfile, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

for s in (sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
FONTES = Path(__file__).resolve().parent / "fontes"
VIDEOS = {".mp4", ".mov", ".m4v", ".mkv", ".mts", ".avi", ".webm"}
FOTOS = {".jpg", ".jpeg", ".png", ".webp"}
FPS = 30
X264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709"]


def sair(msg):
    print("ERRO: " + msg)
    sys.exit(1)


def rodar(cmd):
    r = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        sair(" ".join(map(str, cmd))[:600] + "\n" + r.stderr[-1500:])
    return r


def sonda(arq):
    if not Path(arq).exists():
        sair(f"arquivo não encontrado: {arq}")
    j = json.loads(rodar(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", arq]).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
    # o iPhone novo grava uma segunda faixa (apple_apac) que o ffmpeg não abre: usa a primeira que ele abre
    som = [s["index"] for s in j["streams"] if s["codec_type"] == "audio"
           and s.get("codec_name", "unknown") not in ("unknown", "none", "apple_apac")]
    return {"dur": float(j["format"].get("duration", 0)), "cor": v.get("color_transfer", ""),
            "audio": som[0] if som else None, "video": bool(v)}


def ler(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def gravar(p, dado):
    """Um trecho por linha, para ficar fácil de ler e de editar."""
    t = json.dumps(dado, ensure_ascii=False, indent=2)
    t = re.sub(r"\{\s*([^{}]*?)\s*\}", lambda m: "{" + re.sub(r"\s*\n\s*", " ", m[1]) + "}", t)
    Path(p).write_text(t + "\n", encoding="utf-8")


def pasta(p):
    p = Path(p)
    if not p.is_dir():
        sair(f"pasta não encontrada: {p}")
    (p / "_bastidores" / "entrada").mkdir(parents=True, exist_ok=True)
    return p.resolve()


# ---------------------------------------------------------------- checar e novo
def checar(_):
    ok = True
    for prog in ("ffmpeg", "ffprobe"):
        achou = shutil.which(prog)
        ok &= bool(achou)
        print(("ok     " if achou else "FALTA  ") + prog)
    for mod, nome in (("faster_whisper", "faster-whisper (transcrição)"), ("PIL", "Pillow (letras na tela)")):
        try:
            __import__(mod)
            print("ok     " + nome)
        except ImportError:
            ok = False
            print("FALTA  " + nome)
    for f in ("Inter.ttf", "Montserrat.ttf"):
        tem = (FONTES / f).exists()
        ok &= tem
        print(("ok     " if tem else "FALTA  ") + "fonte " + f)
    print("\nTudo pronto." if ok else "\nFalta instalar: rode instalar.ps1 (Windows) ou instalar.sh (Mac).")
    sys.exit(0 if ok else 1)


def novo(a):
    nome = unicodedata.normalize("NFKD", a.nome).encode("ascii", "ignore").decode().lower()
    nome = re.sub(r"[^a-z0-9]+", "-", nome).strip("-") or "video"
    p = RAIZ / "projetos" / f"{date.today():%Y-%m-%d}-{nome}"
    if p.exists():
        sair(f"já existe: {p}")
    shutil.copytree(RAIZ / "modelos" / "projeto", p)
    for d in ("brutos", "b-roll", "referencias"):
        (p / "_bastidores" / "entrada" / d).mkdir(parents=True, exist_ok=True)
    print(f"criada: {p}\nColoque a gravação em: {p / '_bastidores' / 'entrada' / 'brutos'}")


# ---------------------------------------------------------------- transcrever e decupar
def transcrever(arq, modelo, dica=""):
    from faster_whisper import WhisperModel
    print(f"transcrevendo {Path(arq).name} (modelo {modelo}; na primeira vez ele é baixado)...", flush=True)
    m = WhisperModel(modelo, device="cpu", compute_type="int8")
    with tempfile.TemporaryDirectory(prefix="fala-") as td:
        wav = Path(td) / "a.wav"
        rodar(["ffmpeg", "-v", "error", "-y", "-i", arq, "-map", f"0:{sonda(arq)['audio']}", "-ac", 1, "-ar", 16000, wav])
        segs, _ = m.transcribe(str(wav), language="pt", word_timestamps=True, vad_filter=True,
                               initial_prompt=dica or None)
        return [{"ini": round(w.start, 3), "fim": round(w.end, 3), "p": w.word.strip()}
                for s in segs for w in (s.words or []) if w.word.strip()]


def decupar(a):
    p = pasta(a.projeto)
    b = p / "_bastidores"
    brutos = sorted(f for f in (b / "entrada" / "brutos").rglob("*") if f.suffix.lower() in VIDEOS)
    if not brutos:
        sair(f"nenhum vídeo em {b / 'entrada' / 'brutos'}")
    plano = b / "plano.json"
    if plano.exists() and not a.refazer:
        sair("já existe um plano.json nesta pasta. Use --refazer para trocar (o atual vira plano.anterior.json).")
    voc = b / "vocabulario.txt"      # nomes próprios e termos da área: ajuda a transcrição a acertar
    dica = voc.read_text(encoding="utf-8").strip() if voc.exists() else ""
    todas, trechos, linhas = {}, [], []
    for f in brutos:
        rel = f.relative_to(b).as_posix()
        inf = sonda(f)
        if inf["audio"] is None:
            print(f"aviso: {f.name} não tem som, fica só como imagem")
            continue
        pal = transcrever(f, a.modelo, dica)
        todas[rel] = pal
        linhas.append(f"\n### {rel} ({inf['dur']:.1f} s)")
        bloco = []
        for i, w in enumerate(pal):
            bloco.append(w)
            prox = pal[i + 1] if i + 1 < len(pal) else None
            if prox and prox["ini"] - w["fim"] < a.pausa:
                continue
            ini = max(0, bloco[0]["ini"] - .10, trechos[-1]["fim"] if trechos and trechos[-1]["arquivo"] == rel else 0)
            fim = min(inf["dur"], w["fim"] + .16, prox["ini"] - .02 if prox else 1e9)
            txt = " ".join(x["p"] for x in bloco)
            trechos.append({"arquivo": rel, "ini": round(ini, 2), "fim": round(fim, 2), "fala": txt})
            linhas.append(f"[{len(trechos):03}] {ini:7.2f} a {fim:7.2f}  {txt}")
            bloco = []
    if not trechos:
        sair("não encontrei fala nos vídeos")
    if plano.exists():
        shutil.copy(plano, b / "plano.anterior.json")
    gravar(b / "palavras.json", todas)
    (b / "falas.txt").write_text("\n".join(linhas).strip() + "\n", encoding="utf-8")
    gravar(plano, {"formato": "9:16", "titulo": "", "legenda": True, "destaques": [], "correcoes": {},
                   "musica": "", "trechos": trechos, "b_roll": [], "efeitos": []})
    print(f"{len(trechos)} falas, {sum(t['fim'] - t['ini'] for t in trechos):.0f} s sem as pausas\n"
          f"leia: {b / 'falas.txt'}\nedite: {plano}")


# ---------------------------------------------------------------- letras na tela
def fonte(nome, tam, peso):
    from PIL import ImageFont
    f = ImageFont.truetype(str(FONTES / nome), tam)
    try:
        f.set_variation_by_name(peso)
    except (OSError, ValueError):
        pass
    return f


def quebrar(d, txt, f, larg):
    L, at = [], ""
    for w in txt.split():
        t = (at + " " + w).strip()
        if at and d.textlength(t, font=f) > larg:
            L.append(at)
            at = w
        else:
            at = t
    return L + [at]


def escrever(im, txt, tam, larg, y, cor="#FFFFFF", nome="Inter.ttf", peso="Bold", max_linhas=2):
    """Texto centralizado com sombra macia; diminui a letra até caber. Devolve onde terminou."""
    from PIL import Image, ImageDraw, ImageFilter
    d = ImageDraw.Draw(im)
    while True:
        f = fonte(nome, tam, peso)
        L = quebrar(d, txt, f, larg)
        if (len(L) <= max_linhas and max(d.textlength(x, font=f) for x in L) <= larg) or tam <= 24:
            break
        tam -= 2
    passo = int(tam * 1.16)
    sombra = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sombra)
    pos = [((im.width - d.textlength(x, font=f)) / 2, y + i * passo, x) for i, x in enumerate(L)]
    for x, yy, t in pos:
        ds.text((x, yy + 3), t, font=f, fill=(0, 0, 0, 235), stroke_width=3, stroke_fill=(0, 0, 0, 150))
    im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(5)))
    d = ImageDraw.Draw(im)
    for x, yy, t in pos:
        d.text((x, yy), t, font=f, fill=cor)
    return y + len(L) * passo


def chave(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def legendas(plano, palavras, tempos):
    """[(início, fim, texto, destaque)] no tempo do vídeo pronto, de 1 a 4 palavras por vez."""
    corr = {chave(k): v for k, v in plano.get("correcoes", {}).items()}
    dest = {chave(x) for x in plano.get("destaques", [])}
    out = []
    for t, (t0, dur) in zip(plano["trechos"], tempos):
        ws = [w for w in palavras.get(t["arquivo"], []) if t["ini"] <= (w["ini"] + w["fim"]) / 2 < t["fim"]]
        vel = t.get("velocidade", 1)
        g = []

        def solta():
            if g:
                out.append([g[0][0], g[-1][1], " ".join(x[2] for x in g), g[0][3]])
                g.clear()
        for w in ws:
            txt = corr.get(chave(w["p"]), w["p"])
            if not txt:
                continue
            a = max(t0, t0 + (w["ini"] - t["ini"]) / vel)
            z = min(t0 + dur, t0 + (w["fim"] - t["ini"]) / vel)
            eh = chave(txt) in dest
            if g and (eh or g[0][3] or len(g) >= 4 or len(" ".join(x[2] for x in g) + " " + txt) > 24
                      or a - g[-1][1] > .5):
                solta()
            g.append((a, z, txt, eh))
            if re.search(r"[.!?…]$", txt):
                solta()
        solta()
    for i, x in enumerate(out):      # cada legenda fica até a próxima, se estiver perto
        prox = out[i + 1][0] if i + 1 < len(out) else tempos[-1][0] + tempos[-1][1]
        x[1] = prox if prox - x[1] < .6 else x[1] + .25
    return [x for x in out if x[1] - x[0] > .03]


def faixa_legendas(L, total, W, estilo, tmp):
    """Uma sequência de PNGs transparentes: funciona em qualquer ffmpeg, sem depender de libass."""
    from PIL import Image
    alt = 260
    vazio = tmp / "leg-vazio.png"
    Image.new("RGBA", (W, alt), (0, 0, 0, 0)).save(vazio)
    itens, t, usado = [], 0.0, 0
    for i, (a, z, txt, eh) in enumerate(L):
        qa, qz = round(a * FPS), round(z * FPS)
        if qa > usado:
            itens.append((vazio, qa - usado))
        qa = max(qa, usado)
        if qz <= qa:
            continue
        im = Image.new("RGBA", (W, alt), (0, 0, 0, 0))
        base = estilo.get("tamanho", 58)
        if eh:
            escrever(im, txt.upper().strip(".,!?…"), int(base * 1.5), W - 160, 60,
                     estilo.get("cor_destaque", "#FFD23F"), peso="Black")
        else:
            escrever(im, txt.rstrip(".,"), base, W - 200, 70, estilo.get("cor", "#FFFFFF"))
        p = tmp / f"leg-{i:04}.png"
        im.save(p)
        itens.append((p, qz - qa))
        usado = qz
    itens.append((vazio, max(1, round(total * FPS) - usado)))
    lista = tmp / "legendas.txt"
    lista.write_text("ffconcat version 1.0\n" + "".join(f"file '{p.name}'\nduration {n / FPS:.6f}\n" for p, n in itens)
                     + f"file '{vazio.name}'\n", encoding="utf-8")
    return lista


# ---------------------------------------------------------------- montar
_filtros = None


def tem_filtro(n):
    global _filtros
    if _filtros is None:
        _filtros = rodar(["ffmpeg", "-hide_banner", "-filters"]).stdout
    return f" {n} " in _filtros


def ajuste_cor(inf):
    """iPhone grava em HDR; sem converter, a imagem sai lavada."""
    if inf["cor"] in ("arib-std-b67", "smpte2084"):
        if tem_filtro("zscale") and tem_filtro("tonemap"):
            return (",zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                    "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        print("aviso: vídeo em HDR e este ffmpeg não converte; a cor pode sair lavada")
    return ""


def encaixe(W, H, zoom=1.0, x=.5, y=.5):
    cw, ch = round(W * zoom / 2) * 2, round(H * zoom / 2) * 2
    return (f"scale={cw}:{ch}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H}:(iw-ow)*{x}:(ih-oh)*{y},setsar=1")


def lufs(arq):
    r = rodar(["ffmpeg", "-hide_banner", "-nostats", "-i", arq, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    fim = r.stderr.split("Summary:")[-1]
    g = lambda k: float(m[1]) if (m := re.search(k + r"\s+(-?[\d.]+)", fim)) else -99.0
    return g(r"I:"), g(r"Peak:")


def achar(b, nome):
    for base in (b, b / "entrada", RAIZ, RAIZ / "biblioteca"):
        if (base / nome).is_file():
            return base / nome
    sair(f"não encontrei '{nome}' (procurei em _bastidores, entrada, na raiz do kit e em biblioteca)")


def validar(pl, b):
    if not pl.get("trechos"):
        sair("o plano não tem trechos")
    for i, t in enumerate(pl["trechos"], 1):
        f = achar(b, t["arquivo"])
        inf = sonda(f)
        if not (0 <= t["ini"] < t["fim"] <= inf["dur"] + .1):
            sair(f"trecho {i} fora do vídeo: {t['ini']} a {t['fim']} (o arquivo tem {inf['dur']:.1f} s)")
        if not .5 <= t.get("velocidade", 1) <= 2:
            sair(f"trecho {i}: velocidade tem de ficar entre 0.5 e 2")


def montar(a):
    p = pasta(a.projeto)
    b = p / "_bastidores"
    if not (b / "plano.json").exists():
        sair("não há plano.json: rode decupar antes")
    pl = ler(b / "plano.json")
    validar(pl, b)
    tam = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
    if pl.get("formato", "9:16") not in tam:
        sair(f"formato desconhecido: {pl['formato']} (use {', '.join(tam)})")
    W, H = tam[pl.get("formato", "9:16")]
    est = pl.get("estilo", {})
    rap = ["-preset", "veryfast", "-crf", "24"] if a.rascunho else ["-preset", "medium", "-crf", "18"]
    meio = ["-preset", "veryfast", "-crf", "24" if a.rascunho else "14"]
    with tempfile.TemporaryDirectory(prefix="edicao-") as td:
        tmp = Path(td)
        tempos, t0 = [], 0.0
        for t in pl["trechos"]:       # duração em quadros inteiros: imagem e som não se afastam
            n = max(1, round((t["fim"] - t["ini"]) / t.get("velocidade", 1) * FPS))
            tempos.append((t0, n / FPS))
            t0 = round(t0 + n / FPS, 6)
        total = t0

        def corta(k):
            t, (_, d) = pl["trechos"][k], tempos[k]
            f = achar(b, t["arquivo"])
            inf = sonda(f)
            vel = t.get("velocidade", 1)
            zoom = t.get("zoom", 1.0 if k % 2 == 0 else est.get("zoom_alternado", 1.08))
            vf = (encaixe(W, H, zoom, t.get("x", .5), t.get("y", .4)) + ajuste_cor(inf)
                  + f",setpts=(PTS-STARTPTS)/{vel},fps={FPS},tpad=stop_mode=clone:stop_duration=1")
            rodar(["ffmpeg", "-v", "error", "-y", "-ss", t["ini"], "-i", f, "-map", "0:v:0", "-vf", vf,
                   "-frames:v", round(d * FPS), "-an", *X264, *meio, tmp / f"v{k:04}.mp4"])
            som = tmp / f"a{k:04}.wav"
            fades = f"afade=t=in:d=0.015,afade=t=out:st={max(0, d - .03):.4f}:d=0.03"
            if inf["audio"] is not None:
                rodar(["ffmpeg", "-v", "error", "-y", "-ss", t["ini"], "-t", t["fim"] - t["ini"], "-i", f, "-map", f"0:{inf['audio']}",
                       "-af", f"atempo={vel},aresample=48000,apad,atrim=0:{d:.6f},{fades}", "-ac", 2, "-ar", 48000, som])
            else:
                rodar(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{d:.6f}", som])
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(corta, range(len(tempos))))
        for q, e in (("v", "mp4"), ("a", "wav")):
            (tmp / f"{q}.txt").write_text("".join(f"file '{q}{k:04}.{e}'\n" for k in range(len(tempos))))
            rodar(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", tmp / f"{q}.txt", "-c", "copy",
                   tmp / f"{q}.{e}"])

        # ---- imagem: base, b-roll, título, legenda
        ent, fc, ult = ["-i", tmp / "v.mp4"], [], "0:v"
        n = 1
        for i, c in enumerate(pl.get("b_roll", [])):
            f = achar(b, c["arquivo"])
            d = min(c["dur"], total - c["em"])
            if d <= 0 or c["em"] < 0:
                sair(f"b_roll {i + 1} está fora do vídeo (ele tem {total:.1f} s)")
            q = max(1, round(d * FPS))
            s = tmp / f"b{i:03}.mp4"
            if f.suffix.lower() in FOTOS:     # foto entra com aproximação lenta
                vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                      f"zoompan=z='1+0.08*on/{q}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={q}:s={W}x{H}:fps={FPS},setsar=1")
                rodar(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", vf, "-frames:v", q, *X264, *meio, s])
            else:
                inf = sonda(f)
                if c.get("ini", 0) + d > inf["dur"] + .05:
                    print(f"aviso: b_roll {i + 1} acaba antes do tempo pedido e congela no último quadro")
                vf = (encaixe(W, H, 1, c.get("x", .5), c.get("y", .5)) + ajuste_cor(inf)
                      + f",fps={FPS},tpad=stop_mode=clone:stop_duration={d:.2f}")
                rodar(["ffmpeg", "-v", "error", "-y", "-ss", c.get("ini", 0), "-i", f, "-map", "0:v:0", "-vf", vf,
                       "-frames:v", q, "-an", *X264, *meio, s])
            ent += ["-i", s]
            fc.append(f"[{n}:v]setpts=PTS-STARTPTS+{c['em']}/TB[b{i}]")
            fc.append(f"[{ult}][b{i}]overlay=eof_action=pass:enable='between(t,{c['em']},{c['em'] + d - .5 / FPS:.4f})'[m{i}]")
            ult = f"m{i}"
            n += 1
        if pl.get("titulo"):
            from PIL import Image
            im = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
            escrever(im, pl["titulo"], est.get("tamanho_titulo", 66), W - 160, 20, nome="Montserrat.ttf", peso="ExtraBold",
                     max_linhas=3)
            im.save(tmp / "titulo.png")
            ent += ["-i", tmp / "titulo.png"]
            fim = pl.get("titulo_ate", 4)
            fc.append(f"[{ult}][{n}:v]overlay=0:{int(H * est.get('altura_titulo', .13))}:enable='lt(t,{fim})'[tt]")
            ult = "tt"
            n += 1
        if pl.get("legenda", True) and (b / "palavras.json").exists():
            L = legendas(pl, ler(b / "palavras.json"), tempos)
            if L:
                ent += ["-f", "concat", "-safe", 0, "-i", faixa_legendas(L, total, W, est, tmp)]
                fc.append(f"[{n}:v]fps={FPS},format=rgba[lg]")
                fc.append(f"[{ult}][lg]overlay=0:{int(H * est.get('altura_legenda', .66))}:eof_action=pass[ll]")
                ult = "ll"
                n += 1
        fc.append(f"[{ult}]format=yuv420p[vo]")
        rodar(["ffmpeg", "-v", "error", "-y", *ent, "-filter_complex", ";".join(fc), "-map", "[vo]",
               "-frames:v", round(total * FPS), *X264, *rap, tmp / "imagem.mp4"])

        # ---- som: voz tratada, música abaixo dela, efeitos, volume final de rede social
        voz = tmp / "voz.wav"
        rodar(["ffmpeg", "-v", "error", "-y", "-i", tmp / "a.wav", "-af",
               "highpass=f=80,equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=4000:t=q:w=1:g=1.5,"
               "acompressor=threshold=-28dB:ratio=2.2:attack=12:release=160", "-c:a", "pcm_f32le", voz])
        nv = lufs(voz)[0]
        ent, fc, mix, n = ["-i", voz], [], [], 1
        if pl.get("musica"):
            m = achar(b, pl["musica"])
            nm = lufs(m)[0]
            ganho = nv - pl.get("musica_abaixo_db", 16) - nm
            ent += ["-stream_loop", -1, "-ss", pl.get("musica_ini", 0), "-i", m]
            fc += ["[0:a]asplit[vz][ch]",
                   f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.4f},asetpts=PTS-STARTPTS,"
                   f"volume={ganho:.2f}dB,afade=t=in:d=0.4,afade=t=out:st={max(0, total - 1.5):.3f}:d=1.5[mu]",
                   "[mu][ch]sidechaincompress=threshold=0.05:ratio=2:attack=60:release=500[mm]"]
            mix = ["[vz]", "[mm]"]
            n = 2
        else:
            mix = ["[0:a]"]
        for i, e in enumerate(pl.get("efeitos", [])):
            ent += ["-i", achar(b, e["arquivo"])]
            fc.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,volume={e.get('volume_db', -12)}dB,"
                      f"adelay={int(max(0, e['em']) * 1000)}:all=1[e{i}]")
            mix.append(f"[e{i}]")
            n += 1
        fc.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=first,apad,atrim=0:{total:.6f}[ao]")
        rodar(["ffmpeg", "-v", "error", "-y", *ent, "-filter_complex", ";".join(fc), "-map", "[ao]",
               "-c:a", "pcm_f32le", "-ar", 48000, tmp / "mix.wav"])
        g = 0.0
        for _ in range(2):
            rodar(["ffmpeg", "-v", "error", "-y", "-i", tmp / "mix.wav", "-af",
                   f"volume={g:.2f}dB,aresample=192000,alimiter=limit=0.8:level=disabled:attack=4:release=80,aresample=48000",
                   "-c:a", "pcm_f32le", tmp / "som.wav"])
            nivel = lufs(tmp / "som.wav")[0]
            if nivel < -60 or abs(nivel + 14) < .3:
                break
            g += -14 - nivel
        else:
            rodar(["ffmpeg", "-v", "error", "-y", "-i", tmp / "mix.wav", "-af",
                   f"volume={g:.2f}dB,aresample=192000,alimiter=limit=0.8:level=disabled:attack=4:release=80,aresample=48000",
                   "-c:a", "pcm_f32le", tmp / "som.wav"])
        nome = re.sub(r"^\d{4}-\d\d-\d\d-", "", p.name) + ("-rascunho" if a.rascunho else "")
        ver = 1 + max([int(m[1]) for f in [*p.glob("*.mp4"), *(b / "versoes").glob("*.mp4")]
                       if (m := re.fullmatch(re.escape(nome) + r"-v(\d+)", f.stem))], default=0)
        saida = p / f"{nome}-v{ver}.mp4"
        rodar(["ffmpeg", "-v", "error", "-y", "-i", tmp / "imagem.mp4", "-i", tmp / "som.wav", "-map", "0:v", "-map", "1:a",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", saida])
    (b / "versoes").mkdir(exist_ok=True)
    shutil.copy(b / "plano.json", b / "versoes" / f"{saida.stem}.plano.json")
    print(f"pronto: {saida} ({total:.1f} s)")


# ---------------------------------------------------------------- conferir
def conferir(a):
    v = Path(a.video).resolve()
    inf = sonda(v)
    b = v.parent / "_bastidores"
    b = b if b.is_dir() else v.parent
    folha = b / f"{v.stem}-folha.jpg"
    n = 24
    rodar(["ffmpeg", "-v", "error", "-y", "-i", v, "-vf",
           f"fps={n / inf['dur']:.6f},scale=240:-2,tile=8x3:padding=4", "-frames:v", 1, "-q:v", 3, folha])
    i, pico = lufs(v)
    r = rodar(["ffmpeg", "-hide_banner", "-nostats", "-i", v, "-vf",
               "scale=270:-2,freezedetect=n=0.0006:d=0.5,blackdetect=d=0.15:pix_th=0.06", "-an", "-f", "null", "-"]).stderr
    print(f"duração {inf['dur']:.1f} s | volume {i:.1f} LUFS (alvo -14) | pico {pico:.1f} dB (abaixo de -1)")
    al = re.findall(r"(freeze_start: [\d.]+|freeze_duration: [\d.]+|black_start:[\d.]+)", r)
    print("imagem parada ou tela preta: " + (", ".join(al) if al else "nenhuma"))
    print(f"folha de quadros: {folha}")
    if a.ouvir:
        pal = transcrever(v, a.modelo)
        print("o que se ouve no vídeo pronto:\n" + " ".join(w["p"] for w in pal))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="c", required=True)
    sp.add_parser("checar").set_defaults(f=checar)
    x = sp.add_parser("novo"); x.add_argument("nome"); x.set_defaults(f=novo)
    x = sp.add_parser("decupar"); x.add_argument("projeto"); x.add_argument("--modelo", default="medium")
    x.add_argument("--pausa", type=float, default=.45); x.add_argument("--refazer", action="store_true"); x.set_defaults(f=decupar)
    x = sp.add_parser("montar"); x.add_argument("projeto"); x.add_argument("--rascunho", action="store_true"); x.set_defaults(f=montar)
    x = sp.add_parser("conferir"); x.add_argument("video"); x.add_argument("--ouvir", action="store_true")
    x.add_argument("--modelo", default="small"); x.set_defaults(f=conferir)
    a = ap.parse_args()
    a.f(a)
