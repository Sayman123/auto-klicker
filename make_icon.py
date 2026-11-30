"""Zeichnet das App-Icon (grünes abgerundetes Quadrat mit Mauszeiger und Klick-Strahlen) als icon.ico und ui/logo.png."""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

S = 1024  # groß zeichnen, dann sauber verkleinern


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make():
    # Hintergrund: diagonaler Verlauf in einer abgerundeten Fläche
    grad = Image.new("RGB", (S, S))
    top, bottom = (110, 245, 190), (16, 150, 98)
    px = grad.load()
    for y in range(S):
        for x in range(0, S, 4):
            c = lerp(top, bottom, min(1, (x * .35 + y) / (S * 1.3)))
            for dx in range(4):
                px[x + dx, y] = c
    mask = Image.new("L", (S, S), 0)
    m = 56  # Rand, damit das Icon nicht randlos wirkt
    ImageDraw.Draw(mask).rounded_rectangle((m, m, S - m, S - m), radius=230, fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)

    # Glanz oben
    gloss = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    for i in range(S // 2):
        gd.line((0, m + i, S, m + i), fill=(255, 255, 255, max(0, 46 - i * 46 // (S // 2))))
    img = Image.alpha_composite(img, Image.composite(gloss, Image.new("RGBA", (S, S)), mask))

    # Feiner heller Rand innen
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(ring).rounded_rectangle((m + 3, m + 3, S - m - 3, S - m - 3), radius=228,
                                           outline=(255, 255, 255, 70), width=6)
    img = Image.alpha_composite(img, ring)

    # Mauszeiger (klassische Pfeilform) mit weichem Schatten
    ox, oy = 405, 330  # Motiv (Zeiger + Strahlen) mittig
    arrow = [(0, 0), (0, 440), (105, 340), (180, 505), (252, 472), (178, 310), (320, 310)]
    pts = [(ox + x, oy + y) for x, y in arrow]
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon([(x + 14, y + 26) for x, y in pts], fill=(0, 50, 30, 120))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(22)))
    cur = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cur)
    cd.polygon(pts, fill=(255, 255, 255, 255))
    cd.line(pts + [pts[0]], fill=(10, 60, 38, 255), width=22, joint="curve")
    img = Image.alpha_composite(img, cur)

    # Klick-Strahlen um die Pfeilspitze
    rays = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for (x1, y1, x2, y2) in ((ox - 62, oy - 62, ox - 132, oy - 132), (ox - 85, oy + 12, ox - 180, oy + 22),
                             (ox + 12, oy - 85, ox + 22, oy - 180)):
        rd.line((x1, y1, x2, y2), fill=(255, 255, 255, 235), width=34)
        for x, y in ((x1, y1), (x2, y2)):
            rd.ellipse((x - 17, y - 17, x + 17, y + 17), fill=(255, 255, 255, 235))
    return Image.alpha_composite(img, rays)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    big = make()
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(out, "icon.ico"), sizes=[(s, s) for s in sizes])
    big.resize((128, 128), Image.LANCZOS).save(os.path.join(out, "ui", "logo.png"))
    big.resize((512, 512), Image.LANCZOS).save(os.path.join(out, "icon_preview.png"))
    print("ok")
