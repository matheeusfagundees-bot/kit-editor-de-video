"""Infográficos de traço fino no estilo: fundo preto, linha branca, texto pequeno em caixa alta
e um destaque só, em Ouro (#EBA233). Cada função devolve um SVG 1080 x ALT.

Moldes (campo "tipo" no roteiro):
  nivel     uma linha do meio com a pílula em Ouro; em cima o caminho errado, embaixo o certo (como o "Crença")
  caminhos  duas linhas de passos: a de cima com ✕, a de baixo com ✓
  versus    dois lados com ícone, título e itens, separados por uma linha vertical
  fluxo     passos com ícone ligados por seta tracejada; o último em Ouro; frase embaixo
  conta     uma conta grande (a × b = c) com rótulos pequenos
"""
from html import escape as e

W, ALT = 1080, 400
OURO = '#EBA233'
BR = '#FFFFFF'
F = "font-family:M,Montserrat,Arial,sans-serif;text-transform:uppercase"

# ícones de linha numa caixa de 48 x 48
ICONES = {
    'telefone': '<path d="M15 6h7l3 9-5 3a24 24 0 0 0 10 10l3-5 9 3v7a4 4 0 0 1-4 4C21 37 11 27 11 10a4 4 0 0 1 4-4z"/>',
    'whatsapp': '<path d="M24 6a17 17 0 0 0-14.7 25.5L7 41l9.8-2.3A17 17 0 1 0 24 6z"/><path d="M18 17c0 7 6 13 13 13l2-4-4-2-2 2c-2-1-4-3-5-5l2-2-2-4z"/>',
    'tabela': '<rect x="10" y="6" width="28" height="36" rx="3"/><path d="M16 15h16M16 22h16M16 29h16M16 36h9"/>',
    'etiqueta': '<path d="M26 6h14v14L22 38 8 24z"/><circle cx="33" cy="13" r="2.5"/>',
    'agenda': '<rect x="7" y="10" width="34" height="31" rx="3"/><path d="M7 19h34M15 6v8M33 6v8"/><path d="M14 26h4M22 26h4M30 26h4M14 33h4M22 33h4"/>',
    'pilares': '<path d="M6 12h36M8 8h32M10 40h28M6 44h36"/><path d="M13 16v20M24 16v20M35 16v20"/>',
    'pessoa': '<circle cx="24" cy="15" r="8"/><path d="M8 42c0-9 7-15 16-15s16 6 16 15"/>',
    'moeda': '<circle cx="24" cy="24" r="17"/><path d="M29 17c-2-2-9-3-10 1-1 5 11 3 10 9-1 4-8 4-11 1M24 12v24"/>',
    'relogio': '<circle cx="24" cy="24" r="17"/><path d="M24 14v11l7 5"/>',
    'balanca': '<path d="M24 6v34M14 42h20M8 14h32"/><path d="M8 14 3 26h10zM40 14l-5 12h10z"/>',
    'cerebro': '<path d="M20 8a6 6 0 0 0-6 5 6 6 0 0 0-5 9 6 6 0 0 0 3 10 6 6 0 0 0 8 6V8zM28 8a6 6 0 0 1 6 5 6 6 0 0 1 5 9 6 6 0 0 1-3 10 6 6 0 0 1-8 6V8z"/>',
    'equipamento': '<rect x="8" y="8" width="32" height="22" rx="3"/><path d="M16 30v6h16v-6M12 42h24M14 15h12"/>',
    'casa': '<path d="M6 22 24 7l18 15M11 19v22h26V19"/><path d="M20 41V29h8v12"/>',
    'diploma': '<path d="M4 18 24 9l20 9-20 9z"/><path d="M12 22v10c6 5 18 5 24 0V22M44 18v12"/>',
    'cafe': '<path d="M8 16h26v12a10 10 0 0 1-10 10h-6A10 10 0 0 1 8 28z"/><path d="M34 19h3a5 5 0 0 1 0 10h-3M14 6v5M21 6v5M28 6v5"/>',
    'grafico': '<path d="M6 42h36M10 34l9-9 7 6 14-15"/><path d="M33 16h7v7"/>',
    'alerta': '<path d="M24 6 44 40H4z"/><path d="M24 18v10M24 33v2"/>',
}


def icone(nome, x, y, tam=56, cor=BR):
    s = tam / 48
    return (f'<g transform="translate({x - tam / 2:.1f},{y - tam / 2:.1f}) scale({s:.3f})" fill="none" '
            f'stroke="{cor}" stroke-width="{2.6 / s:.2f}" stroke-linecap="round" stroke-linejoin="round">{ICONES[nome]}</g>')


def texto(txt, x, y, tam=22, cor=BR, peso=700, ancora='middle', esp=1.25):
    linhas = txt.split('\n')
    out = []
    for i, l in enumerate(linhas):
        out.append(f'<text x="{x}" y="{y + i * tam * esp:.1f}" fill="{cor}" font-size="{tam}" font-weight="{peso}" '
                   f'text-anchor="{ancora}" style="{F};letter-spacing:.6px">{e(l)}</text>')
    return ''.join(out)


def selo(ok, x, y, r=22):
    cor = BR
    marca = (f'<path d="M{x - 9} {y} l6 7 l13 -14" fill="none" stroke="{cor}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
             if ok else
             f'<path d="M{x - 8} {y - 8} l16 16 M{x + 8} {y - 8} l-16 16" stroke="{cor}" stroke-width="3.2" stroke-linecap="round"/>')
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{cor}" stroke-width="2.6"/>' + marca


def caixa(txt, x, y, larg, alt=None, cor=BR, tam=19):
    n = txt.count('\n') + 1
    alt = alt or (22 + n * tam * 1.25)
    return (f'<rect x="{x - larg / 2:.1f}" y="{y - alt / 2:.1f}" width="{larg}" height="{alt:.1f}" rx="9" fill="none" '
            f'stroke="{cor}" stroke-width="2.4"/>' + texto(txt, x, y - (n - 1) * tam * 0.62 + tam * 0.36, tam, cor, 700))


def seta(x1, y1, x2, y2, cor=BR, tracejada=False):
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2 - 11 * math.cos(a - 0.5), y2 - 11 * math.sin(a - 0.5))
    p2 = (x2 - 11 * math.cos(a + 0.5), y2 - 11 * math.sin(a + 0.5))
    d = ' stroke-dasharray="6 6"' if tracejada else ''
    return (f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{cor}" stroke-width="2.4"{d} fill="none"/>'
            f'<path d="M{p1[0]:.1f} {p1[1]:.1f} L{x2} {y2} L{p2[0]:.1f} {p2[1]:.1f}" stroke="{cor}" stroke-width="2.4" fill="none" stroke-linecap="round"/>')


def chave(x, y1, y2, txt):
    return (f'<path d="M{x} {y1} h10 V{y2} h-10" fill="none" stroke="{BR}" stroke-width="2.2" opacity=".85"/>'
            + texto(txt, x + 26, (y1 + y2) / 2 - (txt.count('\n')) * 11 + 6, 17, BR, 600, 'start'))


def svg(corpo):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{ALT}" viewBox="0 0 {W} {ALT}">{corpo}</svg>'


def nivel(d):
    """d: icone_topo, icone_base, linha (rótulo à esquerda), pilula, errado [caixa, ação, nota], certo [caixa, ação, nota]."""
    cx, ym = 540, 200
    c = []
    if d.get('icone_topo'):
        c.append(icone(d['icone_topo'], cx, 34, 52))
        c.append(f'<path d="M{cx} 64 V96" stroke="{BR}" stroke-width="2.2" stroke-dasharray="5 5"/>')
    larg_p = 40 + len(d['pilula']) * 19
    c.append(f'<path d="M80 {ym} H{cx - larg_p / 2 - 10}" stroke="{OURO}" stroke-width="2.4" stroke-dasharray="7 6"/>')
    c.append(f'<path d="M{cx + larg_p / 2} {ym} H1010" stroke="{OURO}" stroke-width="2.4"/>')
    c.append(texto(d['linha'], 80, ym - 14, 16, OURO, 700, 'start'))
    c.append(f'<rect x="{cx - larg_p / 2}" y="{ym - 27}" width="{larg_p}" height="54" rx="27" fill="none" stroke="{OURO}" stroke-width="3"/>')
    c.append(texto(d['pilula'], cx, ym + 10, 28, OURO, 800))
    for ok, yy, dados in ((False, 118, d['errado']), (True, 282, d['certo'])):
        cx_box, acao, nota = dados
        c.append(selo(ok, 120, yy))
        c.append(caixa(cx_box, 270, yy, 220, tam=16))
        c.append(seta(388, yy, 430, yy))
        c.append(texto(acao, 446, yy + 7, 20, BR, 800, 'start'))
        c.append(chave(740, yy - 38, yy + 38, nota))
    c.append(seta(cx, ym - 34, cx, 140, tracejada=False) if False else '')
    c.append(f'<path d="M{cx} {ym - 30} V140" stroke="{BR}" stroke-width="2.2" stroke-dasharray="5 5"/>')
    c.append(f'<path d="M{cx} {ym + 30} V258" stroke="{BR}" stroke-width="2.2" stroke-dasharray="5 5"/>')
    if d.get('icone_base'):
        c.append(icone(d['icone_base'], cx, 350, 64))
    return svg(''.join(c))


def caminhos(d):
    """d: errado [passos], certo [passos], frase opcional."""
    c = []
    for ok, yy, passos in ((False, 95, d['errado']), (True, 245, d['certo'])):
        n = len(passos)
        c.append(selo(ok, 80, yy))
        x0, x1 = 160, 1030
        larg = (x1 - x0 - (n - 1) * 46) / n
        for i, p in enumerate(passos):
            x = x0 + larg / 2 + i * (larg + 46)
            cor = OURO if ok and i == n - 1 else BR
            c.append(caixa(p, x, yy, larg, 78, cor, 17))
            if i < n - 1:
                c.append(seta(x + larg / 2 + 6, yy, x + larg / 2 + 40, yy))
    c.append(f'<path d="M80 170 H1030" stroke="{BR}" stroke-width="1.4" opacity=".35"/>')
    if d.get('frase'):
        c.append(texto(d['frase'], 540, 360, 19, BR, 700))
    return svg(''.join(c))


def versus(d):
    """d: esq/dir {icone, titulo, itens, destaque(bool)}, frase opcional."""
    c = [f'<path d="M540 30 V330" stroke="{BR}" stroke-width="2" opacity=".6"/>']
    for lado, cx in ((d['esq'], 285), (d['dir'], 795)):
        cor = OURO if lado.get('destaque') else BR
        c.append(icone(lado['icone'], cx, 50, 58, cor))
        c.append(texto(lado['titulo'], cx, 122, 26, cor, 800))
        c.append(f'<path d="M{cx - 120} 140 H{cx + 120}" stroke="{cor}" stroke-width="2.4"/>')
        for i, it in enumerate(lado['itens']):
            c.append(texto(it, cx, 180 + i * 34, 19, BR, 600))
    if d.get('frase'):
        c.append(texto(d['frase'], 540, 378, 19, BR, 700))
    return svg(''.join(c))


def fluxo(d):
    """d: passos [[icone, rótulo], ...], frase opcional."""
    ps = d['passos']
    n = len(ps)
    c = []
    passo = 900 / n
    for i, (ic, rot) in enumerate(ps):
        x = 90 + passo / 2 + i * passo
        cor = OURO if i == n - 1 else BR
        c.append(f'<circle cx="{x:.1f}" cy="110" r="56" fill="none" stroke="{cor}" stroke-width="2.6"/>')
        c.append(icone(ic, x, 110, 54, cor))
        c.append(texto(rot, x, 205, 18, cor, 700))
        if i < n - 1:
            c.append(seta(x + 66, 110, x + passo - 66, 110, tracejada=True))
    if d.get('frase'):
        fr = d['frase']
        c.append(texto(fr, 540, 330, 20, BR, 700))
        lg = min(860, 15 * max(len(l) for l in fr.split('\n')))
        c.append(f'<path d="M{540 - lg / 2} {350 + fr.count(chr(10)) * 25} H{540 + lg / 2}" stroke="{OURO}" stroke-width="2.4"/>')
    return svg(''.join(c))


def conta(d):
    """d: termos [[valor, rótulo], ...] (o último é o resultado), operadores ["×", "="], frase."""
    ts, ops = d['termos'], d['operadores']
    n = len(ts)
    c = []
    xs = [140 + i * (700 / (n - 1)) for i in range(n)]
    for i, (v, rot) in enumerate(ts):
        cor = OURO if i == n - 1 else BR
        c.append(texto(v, xs[i], 150, 44 if i < n - 1 else 44, cor, 800))
        c.append(texto(rot, xs[i], 200, 17, BR, 600))
        if i < n - 1:
            c.append(texto(ops[i], (xs[i] + xs[i + 1]) / 2 + (-28 if i == n - 2 else -10), 146, 40, BR, 400))
    c.append(f'<rect x="{xs[-1] - 160}" y="80" width="320" height="140" rx="14" fill="none" stroke="{OURO}" stroke-width="2.6"/>')
    if d.get('frase'):
        c.append(texto(d['frase'], 540, 320, 20, BR, 700))
    return svg(''.join(c))


def regua(d):
    """d: pontos [[nota, rótulo], ...] numa régua de 0 a 10; a maior nota em Ouro; frase."""
    x0, x1, y = 90, 990, 150
    c = [f'<path d="M{x0} {y} H{x1}" stroke="{BR}" stroke-width="2.4"/>']
    for k in range(11):
        x = x0 + (x1 - x0) * k / 10
        c.append(f'<path d="M{x} {y - 8} V{y + 8}" stroke="{BR}" stroke-width="2"/>')
        c.append(texto(str(k), x, y + 36, 16, BR, 600))
    top = max(n for n, _ in d['pontos'])
    for i, (n, rot) in enumerate(d['pontos']):
        x = x0 + (x1 - x0) * n / 10
        cor = OURO if n == top else BR
        cima = i % 2 == 0
        yy = y - 64 if cima else y + 92
        c.append(f'<circle cx="{x}" cy="{y}" r="13" fill="{cor}"/>')
        c.append(f'<path d="M{x} {y - 15 if cima else y + 50} V{yy + (10 if cima else -22)}" stroke="{cor}" stroke-width="2" stroke-dasharray="4 4"/>')
        c.append(texto(rot, x, yy - (14 * rot.count(chr(10))) if cima else yy, 17, cor, 700))
    if d.get('frase'):
        c.append(texto(d['frase'], 540, 360, 20, BR, 700))
    return svg(''.join(c))


MOLDES = {'regua': regua, 'nivel': nivel, 'caminhos': caminhos, 'versus': versus, 'fluxo': fluxo, 'conta': conta}


def desenhar(d):
    return MOLDES[d['tipo']](d)
