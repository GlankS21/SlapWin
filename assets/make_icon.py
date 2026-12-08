"""Draws the SlapWin icon (a slapping hand + impact burst) -> icon.png, icon.ico.

Run:  python assets/make_icon.py      (needs Pillow; only for regenerating the icon)
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
S = 1024  # draw big, downsample for smooth edges


def gradient(size, top, bottom):
    g = Image.new("RGB", (1, size))
    for y in range(size):
        t = y / (size - 1)
        g.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return g.resize((size, size))


def burst(cx, cy, r_out, r_in, n, rot=0):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def hand_layer():
    """Open palm, drawn upright, rotated later."""
    w = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(w)
    # palm
    d.rounded_rectangle((330, 470, 700, 860), radius=150, fill=255)
    # fingers (x, top, width)
    for x, top, fw in ((335, 205, 86), (432, 150, 92), (533, 170, 90), (628, 245, 80)):
        d.rounded_rectangle((x, top, x + fw, 620), radius=fw // 2, fill=255)
    # thumb: a rotated capsule on the left
    th = Image.new("L", (S, S), 0)
    ImageDraw.Draw(th).rounded_rectangle((180, 520, 420, 615), radius=48, fill=255)
    th = th.rotate(-35, center=(400, 620))
    w = Image.composite(th, w, th)
    return w


def make():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # rounded-square background, warm gradient
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, S - 24, S - 24), radius=220, fill=255)
    img.paste(gradient(S, (255, 94, 98), (176, 38, 168)), (0, 0), mask)

    d = ImageDraw.Draw(img)
    # impact burst behind the hand
    d.polygon(burst(650, 420, 400, 230, 11, rot=0.2), fill=(255, 213, 79))
    d.polygon(burst(650, 420, 270, 160, 11, rot=0.5), fill=(255, 245, 200))

    # hand: shadow + outline + fill, tilted like it's mid-slap
    hand = hand_layer().rotate(28, center=(S / 2, S / 2), resample=Image.BICUBIC)
    outline = hand.filter(ImageFilter.MaxFilter(41))
    shadow = outline.filter(ImageFilter.GaussianBlur(18))
    img.paste((70, 10, 60, 110), (-14, 26), shadow)
    img.paste((60, 20, 50, 255), (0, 0), outline)
    img.paste((255, 222, 196, 255), (0, 0), hand)

    # motion lines on the left
    for i, (y, ln) in enumerate(((300, 150), (390, 200), (480, 150))):
        d = ImageDraw.Draw(img)
        d.line((90, y + i * 20, 90 + ln, y - 40 + i * 20), fill=(255, 255, 255, 230), width=34)

    # clip everything to the rounded square
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


if __name__ == "__main__":
    icon = make()
    icon.resize((256, 256), Image.LANCZOS).save(HERE / "icon.png")
    icon.save(HERE / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("wrote icon.png, icon.ico")
