#!/usr/bin/env python3
"""
LAGO // Gerador de assets do tema para Zorin OS.

Gera: lanterna (SVG/PNG), wallpapers, fundo do login, tema do GRUB (imagens),
imagens do Plymouth, cursores Xcursor, icones, sons e a lanterna em texto do terminal.

Requer apenas Pillow (pip install pillow). Roda em Windows ou Linux.
Uso: python build/build_assets.py [partes]     ex.: build_assets.py wallpapers plymouth

Os nomes de pasta "arasaka" e "Arasaka" são os que o tema sempre usou no sistema: a Central e o
desinstalador procuram por eles, então ficam iguais mesmo com o visual novo.
"""
import math
import random
import struct
import wave
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "theme"

# ---------------------------------------------------------------- paleta (a mesma da Central)
WATER = [(12, 38, 48), (16, 47, 58), (22, 58, 70), (29, 71, 83), (41, 88, 100)]
PAPER = (251, 241, 223)
SOFT = (192, 211, 206)
MUTED = (150, 177, 177)
AMBER = (255, 180, 84)
AMBER_HI = (255, 220, 159)
INK = (43, 24, 12)
WOOD, WOOD_D = (138, 85, 51), (91, 52, 32)
OK = (126, 220, 168)
# cores das lanternas que boiam no lago (as mesmas dos apps)
GLOWS = [AMBER, (255, 160, 122), (244, 143, 177), (199, 155, 255), (143, 211, 255), (126, 220, 168), (255, 213, 94)]

random.seed(11)

# ---------------------------------------------------------------- fontes (vão no próprio tema)
FONTS = {"title": "Alegreya-MediumItalic.ttf", "serif": "Alegreya-Medium.ttf", "ui": "AlegreyaSans-Medium.ttf",
         "bold": "AlegreyaSans-Bold.ttf"}


def font(kind, size):
    return ImageFont.truetype(str(T / "fonts" / FONTS[kind]), size)


# ---------------------------------------------------------------- utilitarios
def save(img, rel):
    p = T / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    img.save(p, optimize=True)
    return p


def colorize(mask, color, opacity=1.0):
    """mask L -> imagem RGBA na cor dada."""
    im = Image.new("RGBA", mask.size, color + (0,))
    a = mask if opacity >= 1 else mask.point(lambda v: int(v * opacity))
    im.putalpha(a)
    return im


def text_size(txt, fnt, spacing=0):
    w = 0
    for ch in txt:
        w += fnt.getlength(ch) + spacing
    w -= spacing if txt else 0
    asc, desc = fnt.getmetrics()
    return int(math.ceil(w)), asc + desc


def draw_text(img, xy, txt, fnt, fill, spacing=0, anchor="lt"):
    """Texto com espacamento entre letras. anchor: l/m/r + t/m/b."""
    d = ImageDraw.Draw(img)
    w, h = text_size(txt, fnt, spacing)
    x, y = xy
    if anchor[0] == "m":
        x -= w / 2
    elif anchor[0] == "r":
        x -= w
    if anchor[1] == "m":
        y -= h / 2
    elif anchor[1] == "b":
        y -= h
    if not spacing:  # inteiro de uma vez: mantém o ajuste entre pares de letras da fonte
        d.text((x, y), txt, font=fnt, fill=fill)
        return w, h
    for ch in txt:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += fnt.getlength(ch) + spacing
    return w, h


def text_image(txt, fnt, color, spacing=0, pad=4):
    w, h = text_size(txt, fnt, spacing)
    im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    draw_text(im, (pad, pad), txt, fnt, color + (255,) if len(color) == 3 else color, spacing)
    return im


def paste(dst, src, center):
    """Compoe 'src' centralizado em 'center' (aceita sair das bordas)."""
    x = int(round(center[0] - src.width / 2))
    y = int(round(center[1] - src.height / 2))
    tmp = Image.new("RGBA", dst.size, (0, 0, 0, 0))
    tmp.paste(src, (x, y))
    dst.alpha_composite(tmp)


# ---------------------------------------------------------------- lanterna
# Desenhada num quadro de 100 x 122 unidades, igual às lanternas da Central.
LW, LH = 100, 122


def mixc(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(tuple(u ** 3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t ** 3 * d
                         for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def lantern_body():
    """Contorno do papel (barriga redonda, como no ícone da Central)."""
    pts = bezier((34, 18), (10, 28), (6, 50), (8, 62)) + bezier((8, 62), (10, 84), (24, 98), (36, 102))
    pts += bezier((64, 102), (76, 98), (90, 84), (92, 62)) + bezier((92, 62), (94, 50), (90, 28), (66, 18))
    return pts


def radial(size, center, radius, stops):
    """Degradê radial RGB: stops = [(posição 0-1, cor), ...]."""
    w, h = size
    g = Image.radial_gradient("L").resize((max(2, int(radius * 2)),) * 2, Image.BICUBIC)
    m = Image.new("L", size, 255)
    m.paste(g, (int(center[0] - radius), int(center[1] - radius)))
    # radial_gradient chega a 255 no canto; a borda do círculo fica em ~181
    chans = []
    for ch in range(3):
        lut = []
        for v in range(256):
            t = min(1.0, v / 181)
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if t <= p1:
                    lut.append(int(c0[ch] + (c1[ch] - c0[ch]) * (t - p0) / max(1e-6, p1 - p0)))
                    break
            else:
                lut.append(stops[-1][1][ch])
        chans.append(m.point(lut))
    return Image.merge("RGB", chans)


def lantern(height, color=AMBER, lit=1.0, ss=3):
    """Lanterna de papel (RGBA). lit: 0 = apagada, 1 = acesa."""
    k = height * ss / LH
    W, H = int(LW * k), int(LH * k)
    P = lambda pts: [(x * k, y * k) for x, y in pts]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(P(lantern_body()), fill=255)
    hot = [(0, (255, 250, 240)), (.34, mixc(color, (255, 250, 240), .5)), (.74, color), (1, mixc(color, WOOD_D, .42))]
    off = mixc(mixc(color, WATER[1], .72), (0, 0, 0), .15)
    stops = [(p, mixc(mixc(off, WATER[4], .25 * (1 - p)), c, lit)) for p, c in hot]
    paper = radial((W, H), (W * .5, H * .60), 62 * k, stops)
    im.paste(paper, (0, 0), mask)
    # varetas do papel
    ribs = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ribs)
    for x0, x1, y, dip in [(19, 81, 32, 8), (10, 90, 48, 10), (8, 92, 65, 11), (15, 85, 82, 10)]:
        c1, c2 = (x0 + (x1 - x0) / 3, y + dip * .9), (x0 + (x1 - x0) * 2 / 3, y + dip * .9)
        d.line(P(bezier((x0, y), c1, c2, (x1, y))), fill=(122, 69, 32, 96), width=max(1, int(2 * k)), joint="curve")
    ribs.putalpha(ImageChops.multiply(ribs.getchannel("A"), mask))
    im.alpha_composite(ribs)
    # aro e barquinho de madeira
    d = ImageDraw.Draw(im)
    shade = lambda c: mixc(mixc(c, WATER[0], .55), c, lit)
    d.polygon(P([(22, 100), (78, 100), (78, 105), (22, 105)]), fill=shade(WOOD) + (255,))
    d.polygon(P([(24, 105), (76, 105)] + bezier((71, 113), (60, 117), (40, 117), (29, 113))), fill=shade(WOOD_D) + (255,))
    return im.resize((W // ss, H // ss), Image.LANCZOS)


def halo(size, color=AMBER, strength=1.0, power=2.0):
    """Brilho redondo que some na borda (RGBA)."""
    s = min(size, 512)
    g = Image.radial_gradient("L").resize((s, s), Image.BICUBIC)
    g = g.point([int(255 * strength * max(0.0, 1 - v / 181) ** power) if strength <= 1 else
                 min(255, int(255 * strength * max(0.0, 1 - v / 181) ** power)) for v in range(256)])
    return colorize(g.resize((size, size), Image.BICUBIC), color)


def reflection(w, h, color=AMBER, strength=1.0, seed=1):
    """Reflexo na água: risquinhos que vão ficando mais curtos e mais fracos."""
    ss = 3
    im = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(im)
    r = random.Random(seed)
    n = 9
    for i in range(n):
        t = i / (n - 1)
        y = (t ** 1.15 * .9 + .03) * h * ss
        ww = w * ss * (1 - t * .62) * (.86 + r.random() * .14)
        x = (w * ss - ww) / 2 + (r.random() - .5) * w * ss * .07
        th = max(ss, h * ss * .030 * (1 - t * .3))
        d.rounded_rectangle([x, y, x + ww, y + th], radius=th / 2, fill=int(255 * strength * (1 - t) ** 1.3 * .8 + 10 * strength))
    return colorize(im.resize((w, h), Image.LANCZOS), mixc(color, (255, 255, 255), .25))


def put_lantern(im, x, y, height, color=AMBER, seed=1, glow=1.0, lit=1.0):
    """Lanterna boiando: y é a linha da água, onde o barquinho encosta."""
    lh = int(height)
    if glow:
        g = int(lh * 4.2)
        paste(im, halo(g, color, .50 * glow, 2.2), (x, y - lh * .42))
        flat = halo(int(lh * 3.4), color, .42 * glow, 2.0).resize((int(lh * 3.4), int(lh * .8)), Image.BICUBIC)
        paste(im, flat, (x, y + lh * .12))
        paste(im, reflection(int(lh * .74), int(lh * 1.0), color, .85 * glow, seed), (x, y + lh * .56))
    paste(im, lantern(lh, color, lit), (x, y - lh * .5 + lh * .06))


# ---------------------------------------------------------------- lago
def vgrad(w, h, stops):
    """Degradê vertical RGB."""
    col = Image.new("RGB", (1, h))
    px = col.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if t <= p1:
                px[0, y] = mixc(c0, c1, (t - p0) / max(1e-6, p1 - p0))
                break
        else:
            px[0, y] = stops[-1][1]
    return col.resize((w, h))


def dither(im, amount=5):
    """Grãozinho que tira as faixas dos degradês escuros."""
    n = Image.effect_noise(im.size, 40)
    hi = n.point(lambda v: max(0, v - 128))
    lo = n.point(lambda v: max(0, 128 - v))
    k = amount / 60
    rgb = im.convert("RGB")
    rgb = ImageChops.add(rgb, Image.merge("RGB", [hi.point(lambda v: int(v * k))] * 3))
    rgb = ImageChops.subtract(rgb, Image.merge("RGB", [lo.point(lambda v: int(v * k))] * 3))
    return rgb.convert("RGBA")


def hills(im, base, amp, color, seed, step=4):
    W, _ = im.size
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in range(4)]
    fr = [r.uniform(.6, 1.2), r.uniform(1.6, 2.6), r.uniform(3.5, 5), r.uniform(8, 12)]
    am = [1, .5, .22, .07]
    ss = 2
    layer = Image.new("L", (W * ss, int((amp * 2.4 + 8) * ss)), 0)
    top = amp * 2.2
    pts = []
    for x in range(0, W + step, step):
        t = x / W * math.tau
        v = sum(a * math.sin(f * t + p) for a, f, p in zip(am, fr, ph)) / 1.79
        pts.append((x * ss, (top - amp * (1 + v)) * ss))
    ImageDraw.Draw(layer).polygon([(0, layer.height)] + pts + [(W * ss, layer.height)], fill=255)
    layer = layer.resize((W, layer.height // ss), Image.LANCZOS)
    im.alpha_composite(colorize(layer, color), (0, int(base - layer.height)))


SKIES = {  # céu (de cima até o horizonte), morros (longe, perto), água (do horizonte até a margem)
    "night": dict(sky=[(0, (7, 24, 33)), (.55, (22, 56, 72)), (1, (66, 98, 112))], hills=[(34, 66, 80), (20, 48, 60)],
                  water=[(0, (40, 78, 92)), (.35, (22, 56, 68)), (1, WATER[0])], stars=1),
    "dusk": dict(sky=[(0, (28, 44, 74)), (.45, (96, 84, 118)), (.8, (204, 128, 112)), (1, (246, 178, 122))],
                 hills=[(104, 84, 108), (58, 62, 86)],
                 water=[(0, (176, 122, 116)), (.3, (82, 86, 112)), (1, (18, 44, 62))], stars=.35),
    "dawn": dict(sky=[(0, (92, 142, 160)), (.5, (166, 196, 196)), (1, (250, 224, 194))],
                 hills=[(134, 168, 172), (84, 128, 136)],
                 water=[(0, (196, 210, 200)), (.35, (112, 156, 162)), (1, (38, 88, 102))], stars=0),
}


def lake(W, H, sky="night", horizon=.52, moon=None, seed=3, ripples=1.0):
    """Céu, morros e água; moon = (x 0-1, y 0-1, raio em fração da altura, cor)."""
    s = SKIES[sky]
    hy = int(H * horizon)
    im = Image.new("RGBA", (W, H))
    im.paste(vgrad(W, hy, s["sky"]), (0, 0))
    im.paste(vgrad(W, H - hy, s["water"]), (0, hy))
    im = dither(im)
    r = random.Random(seed)
    if s["stars"]:
        ss = 2
        st = Image.new("L", (W * ss, hy * ss), 0)
        d = ImageDraw.Draw(st)
        for _ in range(int(W * hy / 9000 * s["stars"])):
            x, y = r.randrange(W * ss), int(r.random() ** 1.5 * hy * ss * .92)
            q = r.choice([.8, .8, 1.1, 1.1, 1.6, 2.2]) * ss * H / 1440
            d.ellipse([x - q, y - q, x + q, y + q], fill=int(r.randint(70, 230) * (1 - y / (hy * ss)) + 20))
        im.alpha_composite(colorize(st.resize((W, hy), Image.LANCZOS), PAPER, .85))
    if moon:
        mx, my, mr, col = moon[0] * W, moon[1] * H, moon[2] * H, moon[3]
        paste(im, halo(int(mr * 14), col, .42, 2.4), (mx, my))
        q = int(mr * 2 * 4)
        disc = Image.new("L", (q, q), 0)
        ImageDraw.Draw(disc).ellipse([4, 4, q - 5, q - 5], fill=255)
        paste(im, colorize(disc.resize((q // 4, q // 4), Image.LANCZOS), mixc(col, (255, 255, 255), .35)), (mx, my))
    hills(im, hy, H * .062, s["hills"][0], seed + 1)
    hills(im, hy + 2, H * .036, s["hills"][1], seed + 2)
    # bruma no encontro da água com os morros
    mist = halo(1024, s["sky"][-1][1], .35, 1.4).resize((int(W * 1.5), int(H * .16)), Image.BICUBIC)
    paste(im, mist, (W / 2, hy))
    ss = 2
    wv = Image.new("L", (W * ss, (H - hy) * ss), 0)
    d = ImageDraw.Draw(wv)
    for _ in range(int(230 * ripples)):  # ondinhas: perto da margem ficam maiores
        t = r.random() ** .8
        y = t * (H - hy) * ss
        w = (30 + 260 * t) * ss * W / 2560 * r.uniform(.4, 1.2)
        x = r.uniform(-.05, 1) * W * ss
        a = max(1, 2.2 * t * ss * H / 1440)
        d.arc([x, y - w * .035, x + w, y + w * .035], 190, 350, fill=int(r.uniform(12, 44)), width=int(max(1, a)))
    im.alpha_composite(colorize(wv.resize((W, H - hy), Image.LANCZOS), mixc(s["sky"][-1][1], (255, 255, 255), .3)), (0, hy))
    if moon:  # caminho de luz da lua
        ss = 2
        pw = int(mr * 7)
        path = Image.new("L", (pw * ss, (H - hy) * ss), 0)
        d = ImageDraw.Draw(path)
        y = 6
        while y < H - hy:
            t = y / (H - hy)
            w = pw * (.16 + .55 * t) * r.uniform(.35, 1.15)
            x = pw / 2 - w / 2 + r.uniform(-.09, .09) * pw
            th = 1 + 3.4 * t * H / 1440
            d.rounded_rectangle([x * ss, y * ss, (x + w) * ss, (y + th) * ss], radius=th, fill=int(150 * (1 - t) ** 1.5 + 10))
            y += (5 + 22 * t) * H / 1440 * r.uniform(.7, 1.3)
        im.alpha_composite(colorize(path.resize((pw, H - hy), Image.LANCZOS), mixc(moon[3], (255, 255, 255), .3), .75),
                           (max(0, int(mx - pw / 2)), hy))
    return im


def fireflies(im, n, seed, area=(0, .4, 1, 1)):
    W, H = im.size
    r = random.Random(seed)
    for _ in range(n):
        x, y = W * r.uniform(area[0], area[2]), H * r.uniform(area[1], area[3])
        s = H / 1440 * r.uniform(.6, 1.3)
        paste(im, halo(int(56 * s), (255, 226, 130), .55), (x, y))
        paste(im, halo(int(13 * s), (255, 248, 214), 1.0, .8), (x, y))


def fleet(im, items, horizon):
    """Lanternas boiando, das mais longe para as mais perto: (x 0-1, y 0-1, cor)."""
    W, H = im.size
    for i, (x, y, c) in enumerate(sorted(items, key=lambda v: v[1])):
        t = (y - horizon) / (1 - horizon)
        put_lantern(im, W * x, H * y, H * (.022 + .155 * t ** 1.15), GLOWS[c], seed=i + 5)


MOON = (255, 240, 212)


def wallpaper_noite(W=2560, H=1440):
    im = lake(W, H, "night", .50, moon=(.74, .22, .036, MOON), seed=4)
    fleet(im, [(.08, .565, 4), (.21, .60, 0), (.33, .555, 3), (.45, .585, 1), (.585, .56, 5), (.88, .575, 2), (.96, .62, 0),
               (.13, .73, 2), (.40, .70, 6), (.60, .68, 0), (.86, .76, 4), (.28, .90, 0), (.68, .93, 3)], .50)
    fireflies(im, 16, 8)
    return im


def wallpaper_entardecer(W=2560, H=1440):
    im = lake(W, H, "dusk", .54, moon=(.30, .475, .046, (255, 214, 150)), seed=12)
    fleet(im, [(.12, .60, 1), (.44, .59, 0), (.57, .625, 6), (.83, .60, 2), (.68, .74, 0), (.90, .86, 1)], .54)
    fireflies(im, 7, 3)
    return im


def wallpaper_amanhecer(W=2560, H=1440):
    im = lake(W, H, "dawn", .55, moon=(.64, .40, .040, (255, 246, 222)), seed=21)
    fleet(im, [(.18, .62, 1), (.27, .60, 4), (.80, .70, 0)], .55)
    mist = halo(1024, (252, 244, 228), .55, 1.3)
    paste(im, mist.resize((int(W * 1.3), int(H * .20)), Image.BICUBIC), (W * .35, H * .56))
    return im


def wallpaper_lanterna(W=2560, H=1440):
    """Uma lanterna só, de perto."""
    im = lake(W, H, "night", .60, seed=31)
    fleet(im, [(.07, .645, 4), (.19, .66, 3), (.83, .65, 2), (.93, .67, 5)], .60)
    put_lantern(im, W * .5, H * .76, H * .40, AMBER, seed=9, glow=1.1)
    fireflies(im, 14, 17, (.25, .3, .75, .95))
    return im


def wallpaper_login(W=2560, H=1440):
    """Login e tela de bloqueio: calmo no meio, para o relógio e a senha ficarem legíveis."""
    im = lake(W, H, "night", .62, seed=41, ripples=.7)
    fleet(im, [(.07, .72, 0), (.18, .67, 3), (.80, .665, 4), (.92, .75, 1), (.30, .655, 5), (.68, .65, 6)], .62)
    im.alpha_composite(halo(1024, (6, 22, 30), .45, 1.0).resize((W, H), Image.BICUBIC))
    return im


# ---------------------------------------------------------------- GRUB
GRUB_W, GRUB_H = 1920, 1080
# caixa do menu em % (igual ao theme.txt)
MENU = dict(left=0.48, top=0.30, width=0.44, height=0.44)


def rounded(size, radius, fill, outline=None, width=0, ss=4):
    im = Image.new("RGBA", (size[0] * ss, size[1] * ss), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, size[0] * ss - 1, size[1] * ss - 1], radius * ss, fill, outline, width * ss)
    return im.resize(size, Image.LANCZOS)


def nine(im, corner, base, name, parts="c n s e w nw ne sw se"):
    """Corta uma imagem em 9 pedaços, no formato de caixa do GRUB."""
    w, h = im.size
    c = corner
    xs = {"w": (0, c), "m": (c, w - c), "e": (w - c, w)}
    ys = {"n": (0, c), "m": (c, h - c), "s": (h - c, h)}
    for p in parts.split():
        y = ys["n" if "n" in p else "s" if "s" in p else "m"]
        x = xs["w" if "w" in p else "e" if "e" in p else "m"]
        save(im.crop((x[0], y[0], x[1], y[1])), f"{base}{name}_{p}.png")


def grub_assets():
    W, H = GRUB_W, GRUB_H
    for f in (T / "grub/arasaka").glob("*.png"):
        f.unlink()
    im = lake(W, H, "night", .60, seed=51)
    fleet(im, [(.05, .655, 4), (.40, .645, 3)], .60)
    put_lantern(im, 470, 720, 330, AMBER, seed=9)
    fireflies(im, 6, 4, (.03, .3, .42, .95))
    draw_text(im, (470, 170), "Lago", font("title", 104), PAPER, anchor="mt")
    x0, y0 = int(W * MENU["left"]) - 26, int(H * MENU["top"]) - 26
    x1, y1 = int(W * (MENU["left"] + MENU["width"])) + 26, int(H * (MENU["top"] + MENU["height"])) + 26
    im.alpha_composite(rounded((x1 - x0, y1 - y0), 26, WATER[0] + (205,), WATER[4] + (255,), 2), (x0, y0))
    draw_text(im, (x0 + 8, y0 - 76), "Por onde vamos hoje?", font("serif", 40), PAPER)
    save(im.convert("RGB"), "grub/arasaka/background.png")
    base = "grub/arasaka/"
    nine(rounded((40, 40), 10, AMBER + (255,)), 10, base, "select")
    # sem cantos transparentes na caixa do terminal: ela cobre o menu inteiro
    nine(rounded((48, 48), 16, WATER[0] + (255,), WATER[4] + (255,), 2), 16, base, "terminal_box")
    for name, col in [("thumb", AMBER), ("scroll", WATER[3])]:  # barra de rolagem com as pontas redondas
        bar = rounded((6, 12), 3, col + (255,))
        for part, box in {"n": (0, 0, 6, 3), "c": (0, 4, 6, 8), "s": (0, 9, 6, 12)}.items():
            save(bar.crop(box), f"{base}{name}_{part}.png")


GRUB_LANTERN = [
    r"          .-------.",
    r"        .'         '.",
    "       /-------------\\",
    r"      |               |",
    r"      |-------*-------|",
    r"      |               |",
    r"       \-------------/",
    r"        '._________.'",
    r"         \_________/",
    r"     ~  ~~~~~~~~~~~~~  ~",
    r"         ~~~  ~~~~~",
]


def grub_bootlog():
    """theme/grub/arasaka/09_arasaka: uma lanterna na caixa do terminal do GRUB enquanto o sistema carrega."""
    q = lambda t: t.replace("\\", "\\\\").replace('"', '\\"')
    out = []
    c = lambda col: out.append(f"  set color_normal={col}/black")
    e = lambda txt, nl=True: out.append(f'  echo {"" if nl else "-n "}"{q(txt)}"')
    e("")
    e("")
    e("")
    for i, line in enumerate(GRUB_LANTERN):
        c("light-cyan" if i > 8 else "brown" if i == 8 else "yellow")
        e("        " + line)
    e("")
    c("white")
    e("        Acendendo a lanterna...")
    e("")
    c("light-gray")
    e("        Abrindo ", False)
    out.append('  echo "$chosen"')
    body = "\n".join(out)
    script = f"""#! /bin/sh
# LAGO // lanterna na caixa do terminal do GRUB (instalado em /etc/grub.d/09_arasaka pelo tema)
# Gerado por build/build_assets.py (parte "grub"); não edite à mão.
#
# Depois que uma entrada é escolhida, o GRUB mostra a caixa do terminal enquanto carrega o kernel e o
# initramfs, e com o boot silencioso ela ficava vazia. Toda entrada do Linux chama "load_video" logo no
# começo; este script roda depois do 00_header e redefine essa função: ela carrega o vídeo do mesmo jeito
# e, em seguida, desenha a lanterna e o nome do sistema escolhido.
# Desligar: ./install.sh --sem-grub-log (ou apague /etc/grub.d/09_arasaka e rode sudo update-grub).
set -e

cat <<'EOF'
### LAGO: lanterna enquanto o sistema carrega ###
function arasaka_boot_log {{
  set arasaka_saved_color="$color_normal"
  insmod gfxterm_background
  background_color "#0c2630"
{body}
  set color_normal="$arasaka_saved_color"
}}
EOF

# a mesma função do 00_header, mais a lanterna no fim
if [ -n "${{GRUB_VIDEO_BACKEND}}" ]; then
  cat <<EOF
function load_video {{
  insmod ${{GRUB_VIDEO_BACKEND}}
  arasaka_boot_log
}}
EOF
else
  cat <<'EOF'
function load_video {{
  if [ x$feature_all_video_module = xy ]; then
    insmod all_video
  else
    insmod efi_gop
    insmod efi_uga
    insmod ieee1275_fb
    insmod vbe
    insmod vga
    insmod video_bochs
    insmod video_cirrus
  fi
  arasaka_boot_log
}}
EOF
fi
"""
    f = T / "grub/arasaka/09_arasaka"
    f.write_text(script, encoding="utf-8")
    f.chmod(0o755)


# ---------------------------------------------------------------- Plymouth
PLY_STATUS_BOOT = ["Acendendo a lanterna", "Acordando o lago", "Trazendo suas coisas", "Quase na margem"]
PLY_STATUS_DOWN = ["Guardando tudo", "Apagando as lanternas"]


def plymouth_assets():
    base = "plymouth/arasaka/"
    for f in (T / base).glob("*.png"):  # recomeça do zero (sobras de versões antigas não vão para o initramfs)
        f.unlink()
    # tudo desenhado para 1080p; o script escala para a tela
    q = lambda im, n=128: im.quantize(n, method=Image.FASTOCTREE)
    bg = lake(1920, 1080, "night", .60, seed=61)
    save(bg.convert("RGB").quantize(256, dither=Image.FLOYDSTEINBERG), base + "bg.png")
    save(lantern(300, AMBER, 0), base + "lantern_off.png")
    save(lantern(300, AMBER, 1), base + "lantern.png")
    save(halo(1100, AMBER, .55, 2.2), base + "glow.png")
    for i in range(4):  # quatro reflexos diferentes: trocando de um para o outro, a água mexe
        save(q(reflection(230, 230, AMBER, .9, seed=70 + i)), base + f"reflect{i}.png")
    save(lantern(38, AMBER, 0), base + "mini_off.png")
    on = Image.new("RGBA", (104, 104), (0, 0, 0, 0))
    paste(on, halo(104, AMBER, .6), (52, 52))
    paste(on, lantern(38, AMBER, 1), (52, 52))
    save(on, base + "mini_on.png")
    fly = halo(40, (255, 226, 130), .6)
    paste(fly, halo(10, (255, 248, 214), 1.0, .8), (20, 20))
    save(fly, base + "firefly.png")
    save(text_image("Lago", font("title", 76), PAPER, pad=10), base + "title.png")
    f = font("ui", 24)
    for i, st in enumerate(PLY_STATUS_BOOT):
        save(text_image(st, f, SOFT), base + f"status{i}.png")
    for i, st in enumerate(PLY_STATUS_DOWN):
        save(text_image(st, f, SOFT), base + f"down{i}.png")
    save(text_image("Até logo", font("title", 44), PAPER, pad=8), base + "bye.png")
    save(text_image("Senha do disco", font("ui", 24), PAPER), base + "pw_label.png")
    save(rounded((440, 54), 27, WATER[0] + (235,), AMBER + (255,), 2), base + "pw_box.png")
    save(rounded((12, 12), 6, AMBER + (255,)), base + "bullet.png")


def symbolic_svg(color, view=16):
    """Lanterna de uma cor só. O GNOME preenche tudo, então as varetas são frestas entre as faixas de papel."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{view}" height="{view}" viewBox="0 0 16 16">\n'
            f'  <path fill="{color}" d="M5.2 1.2h5.6c1 .5 1.7 1.3 2.2 2.3H3c.5-1 1.2-1.8 2.2-2.3z"/>\n'
            f'  <path fill="{color}" d="M2.6 4.5h10.8c.3 1 .4 2 .3 3H2.3c-.1-1 0-2 .3-3z"/>\n'
            f'  <path fill="{color}" d="M2.5 8.5h11c-.4 1.8-1.4 3.1-2.7 3.9H5.2C3.9 11.6 2.9 10.3 2.5 8.5z"/>\n'
            f'  <path fill="{color}" d="M4 13.3h8l-.8 1.5H4.8z"/>\n</svg>\n')


def extension_assets():
    base = "extension/arasaka-fx@arasaka.local/"
    # ícone simbólico (uma cor, recolorido pelo GNOME) que a extensão põe no botão do menu do Zorin
    (T / base / "lago-symbolic.svg").write_text(symbolic_svg("#333333"), encoding="utf-8")
    fly = halo(96, (255, 226, 130), .6)
    paste(fly, halo(26, (255, 248, 214), 1.0, .8), (48, 48))
    save(fly, base + "firefly.png")
    ring = Image.new("L", (480 * 3, 120 * 3), 0)
    ImageDraw.Draw(ring).ellipse([6, 6, 480 * 3 - 7, 120 * 3 - 7], outline=170, width=7)
    save(colorize(ring.resize((480, 120), Image.LANCZOS), PAPER), base + "ring.png")


# ---------------------------------------------------------------- cursores
def xcursor_write(path, frames_by_size):
    """frames_by_size: {nominal: [(img RGBA, xhot, yhot, delay_ms), ...]}"""
    chunks = []
    for nominal, frames in sorted(frames_by_size.items()):
        for img, xh, yh, delay in frames:
            w, h = img.size
            px = img.load()
            data = bytearray()
            for y in range(h):
                for x in range(w):
                    r, g, b, a = px[x, y]
                    r, g, b = r * a // 255, g * a // 255, b * a // 255  # pre-multiplicado
                    data += struct.pack("<I", (a << 24) | (r << 16) | (g << 8) | b)
            hdr = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, nominal, 1, w, h, xh, yh, delay)
            chunks.append((nominal, hdr + bytes(data)))
    ntoc = len(chunks)
    out = bytearray(struct.pack("<4sIII", b"Xcur", 16, 0x10000, ntoc))
    pos = 16 + ntoc * 12
    for nominal, c in chunks:
        out += struct.pack("<III", 0xFFFD0002, nominal, pos)
        pos += len(c)
    for _, c in chunks:
        out += c
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))


CUR_SS = 8


class Cur:
    """Desenha um cursor num grid de 32 unidades e renderiza em varios tamanhos."""

    def __init__(self):
        self.ops = []

    def poly(self, pts, fill=None, outline=None, width=0):
        self.ops.append(("poly", pts, fill, outline, width))
        return self

    def line(self, pts, fill, width):
        self.ops.append(("line", pts, fill, None, width))
        return self

    def ellipse(self, box, fill=None, outline=None, width=0):
        self.ops.append(("ell", box, fill, outline, width))
        return self

    def arc(self, box, a0, a1, fill, width):
        self.ops.append(("arc", (box, a0, a1), fill, None, width))
        return self

    def render(self, size, rot=0):
        S = size * CUR_SS
        k = S / 32
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for op, g, fill, outline, w in self.ops:
            ww = max(1, int(round(w * k)))
            if op == "poly":
                pts = [(x * k, y * k) for x, y in g]
                if fill:
                    d.polygon(pts, fill=fill)
                if outline:
                    d.line(pts + [pts[0]], fill=outline, width=ww, joint="curve")
            elif op == "line":
                d.line([(x * k, y * k) for x, y in g], fill=fill, width=ww, joint="curve")
            elif op == "ell":
                d.ellipse([v * k for v in g], fill=fill, outline=outline, width=ww)
            elif op == "arc":
                box, a0, a1 = g
                d.arc([v * k for v in box], a0, a1, fill=fill, width=ww)
        if rot:
            im = im.rotate(-rot, resample=Image.BICUBIC, center=(S / 2, S / 2))
        return im.resize((size, size), Image.LANCZOS)


R4 = AMBER + (255,)
K4 = INK + (255,)
P4 = PAPER + (255,)
W4 = PAPER + (255,)


def cursor_shapes():
    s = {}
    arrow = [(3, 2), (3, 25), (9, 19.5), (13, 28), (17, 26.2), (13, 18), (21, 18)]
    s["default"] = (Cur().poly(arrow, fill=P4, outline=K4, width=1.6).line([(5.7, 8), (5.7, 17)], R4, 1.4), 3, 2)
    s["pointer"] = (Cur().poly(arrow, fill=R4, outline=K4, width=1.6).line([(5.7, 8), (5.7, 17)], P4, 1.4), 3, 2)
    ib = [(10, 4), (14, 4), (16, 6), (18, 4), (22, 4)]
    s["text"] = (Cur().line([(10, 4), (14, 4), (16, 6), (18, 4), (22, 4)], K4, 4.2)
                 .line([(10, 28), (14, 28), (16, 26), (18, 28), (22, 28)], K4, 4.2)
                 .line([(16, 6), (16, 26)], K4, 4.2)
                 .line(ib, R4, 1.8).line([(10, 28), (14, 28), (16, 26), (18, 28), (22, 28)], R4, 1.8)
                 .line([(16, 6), (16, 26)], R4, 1.8), 16, 16)
    s["crosshair"] = (Cur().line([(16, 2), (16, 12)], K4, 3.6).line([(16, 20), (16, 30)], K4, 3.6)
                      .line([(2, 16), (12, 16)], K4, 3.6).line([(20, 16), (30, 16)], K4, 3.6)
                      .line([(16, 2), (16, 12)], R4, 1.6).line([(16, 20), (16, 30)], R4, 1.6)
                      .line([(2, 16), (12, 16)], R4, 1.6).line([(20, 16), (30, 16)], R4, 1.6)
                      .ellipse([14.5, 14.5, 17.5, 17.5], fill=W4, outline=K4, width=0.8), 16, 16)
    s["not-allowed"] = (Cur().ellipse([4, 4, 28, 28], outline=K4, width=6).line([(8.5, 23.5), (23.5, 8.5)], K4, 6)
                        .ellipse([5, 5, 27, 27], outline=R4, width=3).line([(9, 23), (23, 9)], R4, 3), 16, 16)

    def dbl(c):  # seta dupla horizontal
        h = [(2, 16), (9, 9), (9, 13.5), (23, 13.5), (23, 9), (30, 16), (23, 23), (23, 18.5), (9, 18.5), (9, 23)]
        return c.poly(h, fill=R4, outline=K4, width=1.4)

    s["ew-resize"] = (dbl(Cur()), 16, 16)
    s["move"] = (Cur().poly([(16, 2), (21, 8), (18, 8), (18, 14), (24, 14), (24, 11), (30, 16), (24, 21), (24, 18),
                             (18, 18), (18, 24), (21, 24), (16, 30), (11, 24), (14, 24), (14, 18), (8, 18), (8, 21),
                             (2, 16), (8, 11), (8, 14), (14, 14), (14, 8), (11, 8)],
                            fill=R4, outline=K4, width=1.3), 16, 16)
    s["help"] = (Cur().poly(arrow, fill=P4, outline=K4, width=1.6)
                 .arc([18, 3, 28, 13], 180, 400, W4, 2.2).line([(25.8, 11.5), (23, 13.5), (23, 16)], W4, 2.2)
                 .ellipse([21.8, 18, 24.2, 20.4], fill=W4), 3, 2)
    s["grab"] = (Cur().poly([(8, 12), (8, 24), (12, 29), (22, 29), (26, 22), (26, 12), (23, 12), (23, 9), (20, 9),
                             (20, 7), (17, 7), (17, 9), (14, 9), (14, 12)], fill=P4, outline=K4, width=1.6)
                 .line([(14, 13), (14, 19)], R4, 1.2).line([(17, 10), (17, 19)], R4, 1.2)
                 .line([(20, 10), (20, 19)], R4, 1.2).line([(23, 13), (23, 19)], R4, 1.2), 16, 16)
    s["grabbing"] = (Cur().poly([(8, 14), (8, 24), (12, 29), (22, 29), (26, 22), (26, 14), (8, 14)],
                                fill=R4, outline=K4, width=1.6)
                     .line([(12, 14), (12, 18)], K4, 1.2).line([(16, 14), (16, 18)], K4, 1.2)
                     .line([(20, 14), (20, 18)], K4, 1.2), 16, 16)
    s["copy"] = (Cur().poly(arrow, fill=P4, outline=K4, width=1.6).ellipse([18, 18, 30, 30], fill=R4)
                 .line([(24, 20.5), (24, 27.5)], K4, 1.8).line([(20.5, 24), (27.5, 24)], K4, 1.8), 3, 2)
    s["alias"] = (Cur().poly(arrow, fill=P4, outline=K4, width=1.6).ellipse([18, 18, 30, 30], fill=R4)
                  .line([(21, 27), (27, 21)], K4, 1.8).line([(23, 21), (27, 21), (27, 25)], K4, 1.8), 3, 2)
    s["context-menu"] = (Cur().poly(arrow, fill=P4, outline=K4, width=1.6)
                         .poly([(18, 18), (30, 18), (30, 30), (18, 30)], fill=P4, outline=K4, width=1.2)
                         .line([(20.5, 22), (27.5, 22)], K4, 1.2).line([(20.5, 26), (27.5, 26)], K4, 1.2), 3, 2)
    s["pencil"] = (Cur().poly([(3, 29), (5, 22), (22, 5), (27, 10), (10, 27)], fill=P4, outline=K4, width=1.5)
                   .line([(19, 8), (24, 13)], R4, 1.4), 3, 29)
    return s


def spinner_frames(size, with_arrow, n=12):
    frames = []
    for i in range(n):
        c = Cur()
        if with_arrow:
            arrow = [(3, 2), (3, 25), (9, 19.5), (13, 28), (17, 26.2), (13, 18), (21, 18)]
            c.poly(arrow, fill=P4, outline=K4, width=1.6)
            box = [17, 17, 30, 30]
            c.ellipse(box, outline=WATER[3] + (255,), width=3)
            c.arc(box, i * 30, i * 30 + 110, R4, 3)
        else:
            box = [4, 4, 28, 28]
            c.ellipse(box, outline=WATER[3] + (255,), width=5)
            c.arc(box, i * 30, i * 30 + 100, R4, 5)
            c.arc([10, 10, 22, 22], -i * 45, -i * 45 + 160, W4, 2)
        frames.append(c.render(size))
    return frames


# nomes Xcursor/CSS -> forma base
CURSOR_LINKS = {
    "default": ["left_ptr", "arrow", "top_left_arrow", "x-cursor", "X_cursor", "draft_large", "draft_small",
                "right_ptr", "center_ptr", "cell", "plus", "vertical-text", "zoom-in", "zoom-out",
                "dnd-none", "dnd-move", "no-drop", "all-scroll"],
    "pointer": ["hand1", "hand2", "pointing_hand", "e29285e634086352946a0e7090d73106",
                "9d800788f1b08800ae810202380a0822"],
    "text": ["xterm", "ibeam"],
    "crosshair": ["cross", "tcross", "cross_reverse", "diamond_cross", "target", "dotbox", "icon"],
    "not-allowed": ["circle", "crossed_circle", "forbidden", "03b6e0fcb3499374a867c041f52298f0", "pirate"],
    "move": ["fleur", "size_all", "4498f0e0c1937ffe01fd06f973665830", "9081237383d90e509aa00f00170e968f"],
    "help": ["question_arrow", "whats_this", "left_ptr_help", "d9ce0ab605698f320427677b458ad60b",
             "5c6cd98b3f3ebcb1f9c7f1c204630408"],
    "grab": ["openhand", "fcf1c3c7cd4491d801f1e1c78f100000", "5aca4d189052212118709018842178c0"],
    "grabbing": ["closedhand", "dnd-none-grabbing", "208530c400c041818281048008011002"],
    "copy": ["dnd-copy", "1081e37283d90000800003c07f3ef6bf", "6407b0e94181790501fd1e167b474872"],
    "alias": ["dnd-link", "link", "3085a0e285430894940527032f8b26df", "640fb0e74195791501fd1ed57b41487f"],
    "context-menu": [],
    "pencil": ["draft"],
    "wait": ["watch", "clock"],
    "progress": ["left_ptr_watch", "half-busy", "08e8e1c95fe2fc01f976f1e063a24ccd",
                 "3ecb610c1bf2410f44200f48c40d3599", "00000000000000020006000e7e9ffc3f"],
}
RESIZE = {  # nome: (rotacao em graus da seta dupla horizontal, aliases)
    "ew-resize": (0, ["sb_h_double_arrow", "h_double_arrow", "col-resize", "e-resize", "w-resize", "left_side",
                      "right_side", "size_hor", "split_h", "14fef782d02440884392942c11205230",
                      "028006030e0e7ebffc7f7070c0600140"]),
    "ns-resize": (90, ["sb_v_double_arrow", "v_double_arrow", "row-resize", "n-resize", "s-resize", "top_side",
                       "bottom_side", "size_ver", "split_v", "2870a09082c103050810ffdffffe0204",
                       "00008160000006810000408080010102"]),
    "nwse-resize": (45, ["bd_double_arrow", "nw-resize", "se-resize", "top_left_corner", "bottom_right_corner",
                         "size_fdiag", "c7088f0f3e6c8088236ef8e1e3e70000"]),
    "nesw-resize": (-45, ["fd_double_arrow", "ne-resize", "sw-resize", "top_right_corner", "bottom_left_corner",
                          "size_bdiag", "fcf1c3c7cd4491d801f1e1c78f100000x"]),
}


def cursor_assets():
    out = T / "cursors/Arasaka-Cursors/cursors"
    sizes = [24, 32, 48, 64]
    shapes = cursor_shapes()
    links = []
    for name, (cur, hx, hy) in shapes.items():
        if name == "ew-resize":
            continue
        fr = {sz: [(cur.render(sz), round(hx * sz / 32), round(hy * sz / 32), 0)] for sz in sizes}
        xcursor_write(out / name, fr)
        links += [(alias, name) for alias in CURSOR_LINKS.get(name, [])]
    dbl_shape = shapes["ew-resize"][0]
    for name, (rot, aliases) in RESIZE.items():
        fr = {sz: [(dbl_shape.render(sz, rot), sz // 2, sz // 2, 0)] for sz in sizes}
        xcursor_write(out / name, fr)
        links += [(a, name) for a in aliases if not a.endswith("x")]
    for name, arrow in [("wait", False), ("progress", True)]:
        fr = {}
        for sz in sizes:
            hx, hy = (round(3 * sz / 32), round(2 * sz / 32)) if arrow else (sz // 2, sz // 2)
            fr[sz] = [(f, hx, hy, 50) for f in spinner_frames(sz, arrow)]
        xcursor_write(out / name, fr)
        links += [(a, name) for a in CURSOR_LINKS[name]]
    (T / "cursors/Arasaka-Cursors/links.txt").write_text("\n".join(f"{a} {b}" for a, b in links) + "\n")
    (T / "cursors/Arasaka-Cursors/index.theme").write_text(
        "[Icon Theme]\nName=Arasaka-Cursors\nComment=Cursores de papel e luz do tema Lago\nInherits=Adwaita\n")
    prev = Image.new("RGBA", (64 * 9 + 20, 150), (16, 47, 58, 255))
    x = 10
    for name in ["default", "pointer", "text", "crosshair", "move", "not-allowed", "help", "grab", "copy"]:
        prev.alpha_composite(shapes[name][0].render(64), (x, 10))
        x += 64
    x = 10
    for f in spinner_frames(64, False)[:3] + spinner_frames(64, True)[:3] + \
            [dbl_shape.render(64, r) for r in (0, 90, 45)]:
        prev.alpha_composite(f, (x, 80))
        x += 64
    save(prev, "../build/preview/cursores.png")


# ---------------------------------------------------------------- icones
def lantern_svg(view=256):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{view}" height="{view}" viewBox="0 0 128 128">\n'
            '  <defs><radialGradient id="p" cx=".5" cy=".62" r=".66"><stop offset="0" stop-color="#fffaf0"/>'
            '<stop offset=".34" stop-color="#ffdc9f"/><stop offset=".74" stop-color="#ffb454"/>'
            '<stop offset="1" stop-color="#ba7a3c"/></radialGradient></defs>\n'
            '  <g transform="translate(14 -3)">\n'
            '    <path d="M34 18C10 28 6 50 8 62C10 84 24 98 36 102H64C76 98 90 84 92 62C94 50 90 28 66 18Z" fill="url(#p)"/>\n'
            '    <path d="M19 32Q50 40 81 32M10 48Q50 58 90 48M8 65Q50 76 92 65M15 82Q50 92 85 82" fill="none" '
            'stroke="#7a4520" stroke-opacity=".38" stroke-width="2.2"/>\n'
            '    <path d="M22 100H78V105H22Z" fill="#8a5533"/><path d="M24 105H76L71 113Q50 118 29 113Z" fill="#5b3420"/>\n'
            '  </g>\n</svg>\n')


TERMINAL_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1d4753"/><stop offset="1" stop-color="#0c2630"/></linearGradient>
  <radialGradient id="g" cx=".72" cy=".3" r=".6"><stop offset="0" stop-color="#ffb454" stop-opacity=".45"/><stop offset="1" stop-color="#ffb454" stop-opacity="0"/></radialGradient></defs>
  <rect x="8" y="14" width="112" height="100" rx="22" fill="url(#a)"/><rect x="8" y="14" width="112" height="100" rx="22" fill="url(#g)"/>
  <path d="M30 50 L48 66 L30 82" fill="none" stroke="#ffb454" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M60 84 H92" stroke="#fbf1df" stroke-width="8" stroke-linecap="round"/>
</svg>
"""


def icon_assets():
    base = T / "icons/Arasaka"
    for sub in ("scalable/apps", "symbolic/apps"):
        (base / sub).mkdir(parents=True, exist_ok=True)
        for f in (base / sub).glob("*.svg"):
            f.unlink()
    # "arasaka" continua existindo: um sistema já instalado pode ter LOGO=arasaka no os-release
    for n in ["start-here", "distributor-logo", "zorin-logo", "zorin-os-logo", "lago", "arasaka"]:
        (base / "scalable/apps" / f"{n}.svg").write_text(lantern_svg(), encoding="utf-8")
    for n in ["start-here-symbolic", "distributor-logo-symbolic", "zorin-logo-symbolic"]:
        (base / "symbolic/apps" / f"{n}.svg").write_text(symbolic_svg("#bebebe"), encoding="utf-8")
    for n in ["utilities-terminal", "org.gnome.Terminal", "org.gnome.Console", "org.gnome.Ptyxis", "terminal"]:
        (base / "scalable/apps" / f"{n}.svg").write_text(TERMINAL_SVG, encoding="utf-8")
    # logos para outros usos
    (T / "logo").mkdir(exist_ok=True)
    for f in (T / "logo").iterdir():
        f.unlink()
    (T / "logo/lago.svg").write_text(lantern_svg(512), encoding="utf-8")
    sq = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    paste(sq, lantern(500), (256, 250))
    save(sq, "logo/lago-512.png")
    # logo da tela de login (GDM): lanterna + nome
    g = Image.new("RGBA", (330, 120), (0, 0, 0, 0))
    paste(g, halo(120, AMBER, .5), (62, 60))
    paste(g, lantern(92), (62, 58))
    draw_text(g, (126, 58), "Lago", font("title", 72), PAPER, anchor="lm")
    save(g, "logo/lago-gdm.png")


# ---------------------------------------------------------------- sons
SR = 44100


def env_adsr(n, a, d, s, r):
    out = []
    A, D, R = int(a * SR), int(d * SR), int(r * SR)
    for i in range(n):
        if i < A:
            v = i / max(1, A)
        elif i < A + D:
            v = 1 - (1 - s) * (i - A) / max(1, D)
        elif i < n - R:
            v = s
        else:
            v = s * (n - i) / max(1, R)
        out.append(v)
    return out


def osc(freq, dur, kind="sine", f_end=None, detune=0.0):
    n = int(dur * SR)
    ph = 0.0
    out = []
    for i in range(n):
        f = freq if f_end is None else freq + (f_end - freq) * i / n
        f *= 1 + detune
        ph += f / SR
        x = ph % 1.0
        if kind == "sine":
            v = math.sin(2 * math.pi * x)
        elif kind == "square":
            v = 1.0 if x < 0.5 else -1.0
        elif kind == "saw":
            v = 2 * x - 1
        else:  # triangle
            v = 4 * abs(x - 0.5) - 1
        out.append(v)
    return out


def noise(dur):
    r = random.Random(int(dur * 1000))
    return [r.uniform(-1, 1) for _ in range(int(dur * SR))]


def mul(a, b):
    return [x * y for x, y in zip(a, b)]


def mix(dst, src, at=0.0, gain=1.0):
    o = int(at * SR)
    need = o + len(src)
    if len(dst) < need:
        dst.extend([0.0] * (need - len(dst)))
    for i, v in enumerate(src):
        dst[o + i] += v * gain
    return dst


def lowpass(sig, k=0.15):
    y = 0.0
    out = []
    for v in sig:
        y += k * (v - y)
        out.append(y)
    return out


def echo(sig, delay=0.12, fb=0.35, n=3):
    out = list(sig)
    for j in range(1, n + 1):
        mix(out, sig, delay * j, fb ** j)
    return out


def note(freq, dur, kind="sine", a=0.005, d=0.05, s=0.6, r=0.08, f_end=None, detune=0.0):
    sig = osc(freq, dur, kind, f_end, detune)
    return mul(sig, env_adsr(len(sig), a, d, s, r))


def write_wav(name, sig, gain=0.8):
    peak = max(1e-6, max(abs(v) for v in sig))
    g = gain / peak
    p = T / "sounds/Arasaka/stereo" / f"{name}.wav"
    p.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = bytearray()
        for i, v in enumerate(sig):
            s = int(max(-1, min(1, v * g)) * 32767)
            frames += struct.pack("<hh", s, s)
        w.writeframes(bytes(frames))


def pluck(freq, dur=1.1, bright=.35):
    """Tecla de kalimba: ataque macio e um brilho que some antes da nota."""
    out = []
    for i in range(int(dur * SR)):
        t = i / SR
        a = min(1, t / .004) * min(1, (dur - t) / .03)
        out.append(a * (math.sin(math.tau * freq * t) * math.exp(-4.2 * t)
                        + bright * math.sin(math.tau * freq * 2.76 * t) * math.exp(-16 * t)
                        + .16 * math.sin(math.tau * freq * 2 * t) * math.exp(-7 * t)))
    return out


def drop(freq=620, dur=.22):
    """Gota d'água: a nota sobe enquanto some."""
    out, ph = [], 0.0
    for i in range(int(dur * SR)):
        t = i / SR
        ph += freq * (1 + 1.1 * (t / dur) ** 1.6) / SR
        out.append(min(1, t / .003) * math.exp(-17 * t) * min(1, (dur - t) / .01) * math.sin(math.tau * ph))
    return out


def tune(notes, gap=.1, dur=1.1, gain=.6):
    s = []
    for i, f in enumerate(notes):
        mix(s, pluck(f, dur), i * gap, gain)
    return s


# notas da escala pentatônica de ré: qualquer mistura delas combina
D4, E4, FS4, A4, B4, D5, E5, FS5, A5, D6 = 293.66, 329.63, 369.99, 440.0, 493.88, 587.33, 659.26, 739.99, 880.0, 1174.66


def sound_assets():
    # entrada: a lanterna acende (um sopro, uma nota grave longa e a melodia subindo)
    s = mul(lowpass(lowpass(noise(1.6), .05), .05), env_adsr(int(1.6 * SR), .6, .3, .6, .7))
    s = [v * .5 for v in s]
    mix(s, note(D4 / 2, 2.4, "sine", a=.5, d=.5, s=.6, r=1.1), 0, .35)
    mix(s, tune([D4, A4, D5, FS5, A5], .16, 1.6), .25)
    write_wav("desktop-login", echo(s, .24, .28), .6)
    write_wav("desktop-logout", echo(tune([A5, FS5, D5, A4, D4], .15, 1.4), .24, .26), .55)
    write_wav("service-login", echo(tune([A4, D5], .09, .7), .16, .22), .4)
    write_wav("service-logout", echo(tune([D5, A4], .09, .7), .16, .22), .4)
    # avisos
    s = echo(tune([A5, D6], .11, .8), .17, .22, 2)
    for n in ["message-new-instant", "message", "message-new-email", "message-sent-instant"]:
        write_wav(n, s, .42)
    write_wav("bell", pluck(D5, .6), .36)
    write_wav("bell-terminal", drop(520, .16), .3)
    write_wav("bell-window-system", pluck(D5, .6), .36)
    write_wav("dialog-warning", tune([E5, E5], .19, .7), .45)
    write_wav("dialog-error", tune([FS4, D4], .17, .9), .5)
    write_wav("dialog-information", pluck(A4, .8), .4)
    write_wav("dialog-question", tune([D5, E5], .12, .7), .4)
    write_wav("complete", echo(tune([D5, FS5, A5], .09, .9), .18, .24), .42)
    # dispositivos
    write_wav("device-added", tune([D5, A5], .08, .6), .38)
    write_wav("device-removed", tune([A5, D5], .08, .6), .38)
    write_wav("power-plug", tune([A4, D5], .09, .7), .38)
    write_wav("power-unplug", tune([D5, A4], .09, .7), .38)
    write_wav("battery-low", echo(tune([B4, FS4, D4], .22, 1.0), .3, .2, 2), .48)
    # volume, captura de tela e lixeira: gotas
    write_wav("audio-volume-change", drop(700, .12), .32)
    s = drop(900, .14)
    mix(s, drop(640, .2), .07, .8)
    write_wav("screen-capture", s, .4)
    write_wav("camera-shutter", s, .4)
    s = []
    r = random.Random(5)
    for i in range(7):
        mix(s, drop(r.uniform(420, 980), .2), i * .055, r.uniform(.4, 1))
    write_wav("trash-empty", s, .4)
    write_wav("window-attention", pluck(FS5, .6), .36)
    (T / "sounds/Arasaka/index.theme").write_text(
        "[Sound Theme]\nName=Lago\nComment=Sons de kalimba e gotas d'água do tema Lago\n"
        "Inherits=freedesktop\nDirectories=stereo\n\n[stereo]\nOutputProfile=stereo\n", encoding="utf-8")


# ---------------------------------------------------------------- terminal
def terminal_logo():
    """Lanterna em meio-blocos: as frestas são as varetas do papel."""
    n = 30
    k = 8
    m = Image.new("L", (LW * k, LH * k), 0)
    d = ImageDraw.Draw(m)
    P = lambda pts: [(x * k, y * k) for x, y in pts]
    d.polygon(P(lantern_body()), fill=255)
    for x0, x1, y, dip in [(4, 96, 36, 7), (4, 96, 56, 8), (4, 96, 76, 8)]:
        d.line(P(bezier((x0, y), (35, y + dip), (65, y + dip), (x1, y))), fill=0, width=int(4.2 * k))
    d.polygon(P([(23, 107), (77, 107), (70, 116), (30, 116)]), fill=255)
    px = m.crop((0, 14 * k, LW * k, 120 * k)).resize((n, 32), Image.LANCZOS).load()
    lines = []
    for y in range(0, 32, 2):
        row = ""
        for x in range(n):
            top, bot = px[x, y] > 120, px[x, y + 1] > 120
            row += "█" if top and bot else "▀" if top else "▄" if bot else " "
        lines.append(row)
    (T / "terminal").mkdir(parents=True, exist_ok=True)
    (T / "terminal/logo.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- main
WALLPAPERS = [("lago-noite", wallpaper_noite), ("lago-entardecer", wallpaper_entardecer),
              ("lago-amanhecer", wallpaper_amanhecer), ("lago-lanterna", wallpaper_lanterna), ("lago-login", wallpaper_login)]


def wallpaper_assets():
    for d in (T / "backgrounds", ROOT / "build/preview"):
        for f in list(d.glob("arasaka-*.png")) + list(d.glob("lago-*.png")):
            f.unlink()
    for name, fn in WALLPAPERS:
        im = fn().convert("RGB")
        save(im, f"backgrounds/{name}.png")
        im.resize((640, 360), Image.LANCZOS).save(ROOT / f"build/preview/{name}.png")


def main():
    """Sem argumentos gera tudo; com nomes (ex.: plymouth grub) gera só essas partes."""
    import sys
    only = set(sys.argv[1:])
    (ROOT / "build/preview").mkdir(parents=True, exist_ok=True)
    steps = [
        ("logo e icones", icon_assets), ("wallpapers", wallpaper_assets), ("grub", grub_assets), ("grub-log", grub_bootlog),
        ("plymouth", plymouth_assets), ("extensao", extension_assets), ("cursores", cursor_assets), ("sons", sound_assets),
        ("terminal", terminal_logo),
    ]
    for name, fn in steps:
        if only and name not in only and name.split()[0] not in only:
            continue
        print(f"[LAGO] gerando {name}...", flush=True)
        fn()
    print("[LAGO] pronto.")


if __name__ == "__main__":
    main()
