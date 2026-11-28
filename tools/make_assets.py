"""Build the README art from real on-device screenshots.

    uv run --with pillow python tools/make_assets.py

Reads docs/screenshots/*.png (640x480 captures from tools/shoot.ps1) and writes
docs/banner.png, docs/framed/*.png and docs/tour.gif.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
FRAMED = ROOT / "docs" / "framed"
FONTS = Path("C:/Windows/Fonts")

NIGHT = (8, 12, 34)
DUSK = (58, 44, 102)
GLOW = (248, 148, 104)
WHITE = (241, 245, 255)
MUTED = (184, 196, 222)
CONTROL = (30, 40, 74)
SUN = (255, 196, 92)
SKY = (121, 200, 255)
MINT = (95, 237, 171)

# case light levels the app set in each capture (from the harness log)
LEDS = {"08_storm": (0.9, 0.9, 0.9, 0.9)}
TOUR = ("01_clear_day", "04_sunset", "05_night", "06_rain", "07_snow", "08_storm", "09_fog", "02_today", "03_tomorrow")


def font(name, size):
    for candidate in (name, "segoeuib.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(str(FONTS / candidate), size)
        except OSError:
            continue
    return ImageFont.load_default()


def rounded(draw, box, radius, **kw):
    draw.rounded_rectangle(box, radius=radius, **kw)


def glow(size, colour, radius, strength):
    """A soft round light, as an RGBA layer of the given size."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = size[0] / 2, size[1] / 2
    d.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=colour + (int(255 * strength),))
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.6))


def frame(shot_path, screen_w=480, leds=(0, 0, 0, 0), led_colour=(255, 244, 214)):
    """The screenshot inside a badge-like body, on a transparent canvas."""
    shot = Image.open(shot_path).convert("RGB")
    screen_h = round(screen_w * 3 / 4)
    shot = shot.resize((screen_w, screen_h), Image.LANCZOS)

    pad = round(screen_w * 0.075)
    chin = round(screen_w * 0.16)
    body_w, body_h = screen_w + pad * 2, screen_h + pad + chin
    margin = round(screen_w * 0.12)
    canvas = Image.new("RGBA", (body_w + margin * 2, body_h + margin * 2), (0, 0, 0, 0))
    ox, oy = margin, margin

    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (ox + 8, oy + 22, ox + body_w - 8, oy + body_h + 18), radius=pad, fill=(0, 0, 0, 120))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(margin * 0.35)))

    body = Image.new("RGBA", (body_w, body_h))
    top, bottom = (44, 52, 74), (22, 27, 41)
    for y in range(body_h):
        t = y / max(1, body_h - 1)
        body.paste(tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,), (0, y, body_w, y + 1))
    mask = Image.new("L", (body_w, body_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, body_w - 1, body_h - 1), radius=pad, fill=255)
    body.putalpha(mask)
    canvas.alpha_composite(body, (ox, oy))
    d = ImageDraw.Draw(canvas)
    rounded(d, (ox, oy, ox + body_w - 1, oy + body_h - 1), pad, outline=(78, 90, 122), width=2)

    slot_w, slot_h = round(screen_w * 0.2), round(pad * 0.32)
    sx = ox + (body_w - slot_w) // 2
    rounded(d, (sx, oy + pad * 0.3, sx + slot_w, oy + pad * 0.3 + slot_h), slot_h // 2, fill=(10, 12, 20, 255))

    bezel = 4
    rounded(d, (ox + pad - bezel, oy + pad - bezel, ox + pad + screen_w + bezel, oy + pad + screen_h + bezel),
            10, fill=(4, 6, 10, 255))
    smask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(smask).rounded_rectangle((0, 0, screen_w - 1, screen_h - 1), radius=8, fill=255)
    canvas.paste(shot, (ox + pad, oy + pad), smask)

    by = oy + pad + screen_h + round(chin * 0.42)
    bw, bh = round(screen_w * 0.13), round(chin * 0.2)
    for fx in (0.25, 0.5, 0.75):
        bx = ox + pad + round(screen_w * fx)
        rounded(d, (bx - bw // 2, by, bx + bw // 2, by + bh), bh // 2, fill=(58, 68, 94, 255))

    spots = (
        (ox + pad * 0.45, oy + body_h * 0.32), (ox + pad * 0.45, oy + body_h * 0.68),
        (ox + body_w - pad * 0.45, oy + body_h * 0.32), (ox + body_w - pad * 0.45, oy + body_h * 0.68),
    )
    for (x, y), level in zip(spots, leds):
        r = round(pad * 0.16)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(70, 78, 102, 255))
        if level > 0:
            size = round(pad * 2.4)
            light = glow((size, size), led_colour, pad * 0.55, min(1.0, 0.35 + level))
            canvas.alpha_composite(light, (round(x - size / 2), round(y - size / 2)))
            d.ellipse((x - r, y - r, x + r, y + r), fill=led_colour + (255,))
    return canvas


def dusk(w, h):
    """A sky from night at the top to a sunset glow at the horizon, with stars."""
    img = Image.new("RGBA", (w, h))
    for y in range(h):
        t = (y / (h - 1)) ** 1.6
        if t < 0.7:
            k = t / 0.7
            c = tuple(round(a + (b - a) * k) for a, b in zip(NIGHT, DUSK))
        else:
            k = (t - 0.7) / 0.3
            c = tuple(round(a + (b - a) * k) for a, b in zip(DUSK, GLOW))
        img.paste(c + (255,), (0, y, w, y + 1))
    d = ImageDraw.Draw(img)
    for i in range(70):
        x = (i * 173 + 41) % w
        y = (i * 97 + 23) % int(h * 0.55)
        if 60 <= x <= 720 and 100 <= y <= 560:
            continue                    # keep the title area clear
        r = 1.4 if i % 4 else 2.2
        a = 90 + (i * 37) % 140
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 235, a))
    # two hills across the bottom, like the app's
    for base, amp, colour, phase in ((0.86, 0.035, (34, 34, 70), 1.2), (0.93, 0.03, (18, 20, 44), 2.6)):
        points = [(x, h * base + math.sin(x * 0.006 + phase) * h * amp) for x in range(0, w + 20, 20)]
        d.polygon(points + [(w, h), (0, h)], fill=colour + (255,))
    return img


def spaced(draw, xy, text, fnt, fill, spacing):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + spacing


def banner():
    w, h = 1280, 640
    img = dusk(w, h)
    img.alpha_composite(glow((900, 900), SUN, 240, 0.22), (w - 860, -40))

    d = ImageDraw.Draw(img)
    spaced(d, (80, 120), "GITHUB UNIVERSE 2026 BADGE", font("seguisb.ttf", 21), SKY, 4)
    d.text((74, 152), "Sky Window", font=font("seguibl.ttf", 100), fill=WHITE)
    body = font("seguisb.ttf", 30)
    d.text((80, 292), "The sky outside, live on your desk.", font=body, fill=MUTED)
    d.text((80, 333), "Located by IP, painted from real weather.", font=body, fill=MUTED)

    chip_font = font("seguisb.ttf", 22)
    x, y = 80, 416
    for label, dot in (("Live weather", SKY), ("Sun & moon", SUN), ("12-hour forecast", MINT)):
        tw = d.textlength(label, font=chip_font)
        rounded(d, (x, y, x + tw + 56, y + 46), 14, fill=CONTROL + (235,))
        d.ellipse((x + 18, y + 17, x + 30, y + 29), fill=dot)
        d.text((x + 40, y + 8), label, font=chip_font, fill=WHITE)
        x += tw + 68
    d.text((80, 512), "github.com/kasuken/badger-sky-window", font=font("seguisb.ttf", 21), fill=(170, 160, 200))

    device = frame(SHOTS / "04_sunset.png", 420, LEDS.get("04_sunset", (0, 0, 0, 0)))
    img.alpha_composite(device, (w - device.width + 14, (h - device.height) // 2 + 6))
    out = ROOT / "docs" / "banner.png"
    img.convert("RGB").save(out, optimize=True)
    print("wrote", out)


def framed_set():
    FRAMED.mkdir(parents=True, exist_ok=True)
    for path in sorted(SHOTS.glob("*.png")):
        if path.stem.startswith("12_"):
            continue
        frame(path, 480, LEDS.get(path.stem, (0, 0, 0, 0))).save(FRAMED / path.name, optimize=True)
        print("framed", path.name)


def tour():
    frames = []
    for name in TOUR:
        f = frame(SHOTS / (name + ".png"), 480, LEDS.get(name, (0, 0, 0, 0)))
        bg = Image.new("RGBA", f.size, NIGHT + (255,))
        bg.alpha_composite(f)
        frames.append(bg.convert("RGB").quantize(colors=160, method=Image.MEDIANCUT, dither=Image.NONE))
    out = ROOT / "docs" / "tour.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=2200, loop=0, optimize=True)
    print("wrote", out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    framed_set()
    banner()
    tour()
