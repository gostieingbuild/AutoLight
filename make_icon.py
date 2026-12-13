# AutoLight logo çizici: neon "A" + ışık halkası + ampul (uygulama, tepsi ve .exe simgesi için)
from PIL import Image, ImageDraw, ImageFilter
import math


def _gradient(S, stops, vertical=False):
    g = Image.new("RGB", (S, S)); d = ImageDraw.Draw(g)
    for i in range(S):
        t = i / (S - 1) * (len(stops) - 1); k = min(int(t), len(stops) - 2); f = t - k
        c = tuple(int(stops[k][j] * (1 - f) + stops[k + 1][j] * f) for j in range(3))
        d.line([(0, i), (S, i)] if vertical else [(i, 0), (i, S)], fill=c)
    return g


def draw(size=256):
    S = 768
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(base).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .22), fill=(9, 11, 28, 255))
    glowbg = Image.new("RGBA", (S, S), (0, 0, 0, 0)); gd = ImageDraw.Draw(glowbg)
    gd.ellipse([S * .1, S * .05, S * .9, S * .85], fill=(60, 70, 220, 70)); glowbg = glowbg.filter(ImageFilter.GaussianBlur(S * .09))
    base = Image.alpha_composite(base, glowbg)
    grad = _gradient(S, [(0, 229, 255), (59, 130, 255), (140, 90, 255), (255, 90, 220)])
    # A harfi
    m = Image.new("L", (S, S), 0); md = ImageDraw.Draw(m); w = int(S * .125)
    apex, l, r = (S * .5, S * .17), (S * .2, S * .8), (S * .8, S * .8)
    for a, b in ((apex, l), (apex, r)):
        md.line([a, b], fill=255, width=w)
        for p in (a, b): md.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=255)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0)); glow.paste(grad, (0, 0), m.filter(ImageFilter.GaussianBlur(S * .035)))
    base = Image.alpha_composite(base, glow)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0)); layer.paste(grad, (0, 0), m); base = Image.alpha_composite(base, layer)
    # ışık halkası (yörünge)
    ring = Image.new("L", (S * 2, S * 2), 0); rd = ImageDraw.Draw(ring)
    rd.ellipse([S * .58, S * .9, S * 1.42, S * 1.22], outline=255, width=int(S * .028))
    ring = ring.rotate(14, resample=Image.BICUBIC, center=(S, S)).crop((S // 2, S // 2, S // 2 + S, S // 2 + S))
    rg = _gradient(S, [(0, 229, 255), (255, 90, 220), (255, 170, 60)])
    rglow = Image.new("RGBA", (S, S), (0, 0, 0, 0)); rglow.paste(rg, (0, 0), ring.filter(ImageFilter.GaussianBlur(S * .02)))
    base = Image.alpha_composite(base, rglow)
    rl = Image.new("RGBA", (S, S), (0, 0, 0, 0)); rl.paste(rg, (0, 0), ring); base = Image.alpha_composite(base, rl)
    # ampul
    d = ImageDraw.Draw(base); cx, cy, rr, lw = S * .5, S * .56, S * .085, int(S * .024)
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(245, 240, 255, 255), width=lw)
    d.rectangle([cx - rr * .55, cy + rr * .95, cx + rr * .55, cy + rr * 1.2], fill=(245, 240, 255, 255))
    d.rectangle([cx - rr * .4, cy + rr * 1.35, cx + rr * .4, cy + rr * 1.5], fill=(245, 240, 255, 255))
    for ang in (-50, 0, 50):
        a = math.radians(ang - 90); p1 = (cx + math.cos(a) * rr * 1.45, cy + math.sin(a) * rr * 1.45); p2 = (cx + math.cos(a) * rr * 1.85, cy + math.sin(a) * rr * 1.85)
        d.line([p1, p2], fill=(245, 240, 255, 255), width=lw)
    return base.resize((size, size), Image.LANCZOS)


def save_ico(path="AutoLight.ico"):
    draw(256).save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


if __name__ == "__main__":
    save_ico()
