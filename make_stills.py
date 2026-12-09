#!/usr/bin/env python3
"""Astral Age Sprint — procedural stills for the pilot video.

Generates 8 vertical stills (1080x1920) for a 48s video: 8 shots of 6s,
each sampled by the kit's keyframes commands at the middle of its shot
(3s, 9s, 15s, 21s, 27s, 33s, 39s, 45s). Everything is drawn here from
scratch: no borrowed images, no real people, no logos. The hooded
traveller is an original silhouette character, met in shot 1 and back
in shot 8.

Palette: deep indigo space, violet/magenta nebula, gold light, chrome.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stills")
os.makedirs(OUT, exist_ok=True)

SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/noto/NotoSans-Medium.ttf"

INK = (8, 6, 18)          # traveller silhouette
GOLD = (242, 213, 160)
GOLD_DIM = (201, 164, 102)
PALE = (235, 228, 255)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(stops):
    """Vertical gradient. stops: list of (pos0..1, rgb)."""
    arr = np.zeros((H, W, 3), dtype=np.float32)
    ys = np.linspace(0, 1, H)[:, None, None]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (ys >= p0) & (ys <= p1)
        t = np.clip((ys - p0) / max(p1 - p0, 1e-6), 0, 1)
        for ch in range(3):
            arr[:, :, ch] = np.where(
                m[:, :, 0], c0[ch] + (c1[ch] - c0[ch]) * t[:, :, 0], arr[:, :, ch])
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def nebula(base, seed, hues, amount=0.55, scale=6, blur=55):
    """Soft coloured cloud layer, screen-blended over base."""
    rng = np.random.default_rng(seed)
    small = rng.random((H // scale, W // scale)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), "L").resize((W, H), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(img, dtype=np.float32) / 255.0
    # two-hue blend across the cloud brightness
    c0 = np.array(hues[0], dtype=np.float32)
    c1 = np.array(hues[1], dtype=np.float32)
    col = c0[None, None, :] + (c1 - c0)[None, None, :] * a[:, :, None]
    layer = (col * (a * amount)[:, :, None]).astype(np.uint8)
    return Image.fromarray(
        np.clip(np.asarray(base, dtype=np.float32) + layer, 0, 255).astype(np.uint8), "RGB")


def stars(img, seed, n=420, top=0.72):
    rng = random.Random(seed)
    ov = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(n):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H * top)
        r = rng.choice([0.7, 0.9, 1.1, 1.4, 1.8, 2.4])
        b = rng.uniform(0.35, 1.0)
        col = (int(255 * b), int(245 * b), int(255 * b))
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r >= 1.8 and rng.random() < 0.5:  # sparkle cross on the bright ones
            L = r * 4.5
            d.line([x - L, y, x + L, y], fill=(int(200 * b), int(190 * b), 255), width=1)
            d.line([x, y - L, x, y + L], fill=(int(200 * b), int(190 * b), 255), width=1)
    ov = ov.filter(ImageFilter.GaussianBlur(0.6))
    return Image.fromarray(
        np.clip(np.asarray(img, dtype=np.float32) + np.asarray(ov, dtype=np.float32), 0, 255)
        .astype(np.uint8), "RGB")


def glow(img, cx, cy, radius, color, strength=0.9):
    """Soft radial glow, screen-blended."""
    layer = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=255)
    layer = layer.filter(ImageFilter.GaussianBlur(radius * 0.55))
    a = (np.asarray(layer, dtype=np.float32) / 255.0 * strength)[:, :, None]
    col = np.array(color, dtype=np.float32)[None, None, :]
    base = np.asarray(img, dtype=np.float32)
    out = base + (255 - base) * a * (col / 255.0)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def ridge(img, y_base, amp, seed, color=(10, 7, 22)):
    """A smooth dark hill silhouette across the bottom."""
    rng = random.Random(seed)
    f1, f2 = rng.uniform(0.0016, 0.0028), rng.uniform(0.004, 0.007)
    p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    pts = [(0, H), (0, y_base)]
    for x in range(0, W + 1, 8):
        y = y_base + amp * (0.6 * math.sin(x * f1 + p1) + 0.4 * math.sin(x * f2 + p2))
        pts.append((x, y))
    pts.append((W, H))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon(pts, fill=color + (255,))
    layer = layer.filter(ImageFilter.GaussianBlur(2))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def traveller(img, x, y_base, h, rim=(255, 214, 140), arm="down"):
    """Hooded silhouette standing on y_base, height h. Original character."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # --- cloak: shoulders to a flared, curved hem ---
    sh_w, hem_w = 0.30 * h, 0.52 * h
    top_y = y_base - h
    sh_y = top_y + 0.16 * h
    hem_y = y_base
    pts = [(x - sh_w / 2, sh_y), (x + sh_w / 2, sh_y),
           (x + hem_w / 2, hem_y - 0.02 * h)]
    # curved hem (slight arc, centre dips)
    for i in range(12, -1, -1):
        t = i / 12.0
        hx = x + hem_w / 2 - t * hem_w
        hy = hem_y - 0.02 * h - math.sin(t * math.pi) * 0.03 * h
        pts.append((hx, hy))
    pts.append((x - hem_w / 2, hem_y - 0.02 * h))
    d.polygon(pts, fill=INK + (255,))
    # --- hood: rounded peak over the head ---
    hood_cx, hood_cy, hood_r = x, top_y + 0.09 * h, 0.115 * h
    d.ellipse([hood_cx - hood_r, hood_cy - hood_r, hood_cx + hood_r, hood_cy + hood_r],
              fill=INK + (255,))
    # hood peak
    d.polygon([(hood_cx - hood_r * 0.75, hood_cy - hood_r * 0.55),
               (hood_cx + hood_r * 0.75, hood_cy - hood_r * 0.55),
               (hood_cx + hood_r * 0.10, hood_cy - hood_r * 1.55),
               (hood_cx - hood_r * 0.18, hood_cy - hood_r * 1.45)],
              fill=INK + (255,))
    # face shadow: a darker hollow inside the hood
    d.ellipse([hood_cx - hood_r * 0.52, hood_cy - hood_r * 0.42,
               hood_cx + hood_r * 0.52, hood_cy + hood_r * 0.55],
              fill=(2, 1, 6, 255))
    # faint starlight glint in the shadow (two tiny dots)
    d.ellipse([hood_cx - hood_r * 0.16, hood_cy + hood_r * 0.02,
               hood_cx - hood_r * 0.02, hood_cy + hood_r * 0.16],
              fill=(210, 200, 255, 220))
    d.ellipse([hood_cx + hood_r * 0.10, hood_cy + hood_r * 0.02,
               hood_cx + hood_r * 0.24, hood_cy + hood_r * 0.16],
              fill=(210, 200, 255, 220))
    # --- raised arm (for the sigil / reaching shots) ---
    if arm == "raised":
        # right arm lifted toward the sky, a tapered sleeve + a small hand
        tip_x, tip_y = x + sh_w * 0.78, sh_y - 0.34 * h
        d.polygon([(x + sh_w * 0.28, sh_y + 0.10 * h),
                   (x + sh_w * 0.52, sh_y + 0.06 * h),
                   (tip_x, tip_y),
                   (x + sh_w * 0.62, sh_y - 0.38 * h)],
                  fill=INK + (255,))
        hr = 0.035 * h
        d.ellipse([tip_x - hr, tip_y - hr, tip_x + hr, tip_y + hr],
                  fill=INK + (255,))
    # --- gold rim light on the figure's right edge ---
    rim_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim_layer)
    rd.polygon(pts, fill=rim + (255,))
    rd.ellipse([hood_cx - hood_r, hood_cy - hood_r, hood_cx + hood_r, hood_cy + hood_r],
               fill=rim + (255,))
    rd.polygon([(hood_cx - hood_r * 0.75, hood_cy - hood_r * 0.55),
                (hood_cx + hood_r * 0.75, hood_cy - hood_r * 0.55),
                (hood_cx + hood_r * 0.10, hood_cy - hood_r * 1.55),
                (hood_cx - hood_r * 0.18, hood_cy - hood_r * 1.45)],
               fill=rim + (255,))
    rim_layer = rim_layer.filter(ImageFilter.GaussianBlur(3))
    # shift the gold copy a few px right so only the right edge shows
    shifted = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shifted.paste(rim_layer, (4, 0))
    out = Image.alpha_composite(img.convert("RGBA"), shifted)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def ring(img, cx, cy, rx, ry, width, color, glow_r=0):
    """A glowing ellipse ring (chrome / sigil)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color + (255,), width=width)
    if glow_r:
        g = layer.filter(ImageFilter.GaussianBlur(glow_r))
        img = Image.alpha_composite(img.convert("RGBA"), g)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def sigil(img, cx, cy, r, color=GOLD):
    """A glowing magic circle: rings, spokes, runes."""
    img = ring(img, cx, cy, r, r, 5, color, glow_r=10)
    img = ring(img, cx, cy, int(r * 0.78), int(r * 0.78), 3, color, glow_r=6)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(12):
        a = k * math.pi / 6
        d.line([cx + math.cos(a) * r * 0.78, cy + math.sin(a) * r * 0.78,
                cx + math.cos(a) * r, cy + math.sin(a) * r],
               fill=color + (255,), width=3)
    # small rune ticks around the outer ring
    for k in range(24):
        a = k * math.pi / 12 + 0.13
        d.line([cx + math.cos(a) * r * 1.06, cy + math.sin(a) * r * 1.06,
                cx + math.cos(a) * r * 1.14, cy + math.sin(a) * r * 1.14],
               fill=color + (200,), width=2)
    # inner triangle
    pts = []
    for k in range(3):
        a = -math.pi / 2 + k * 2 * math.pi / 3
        pts.append((cx + math.cos(a) * r * 0.5, cy + math.sin(a) * r * 0.5))
    d.polygon(pts, outline=color + (255,))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    return img


def planet(img, cx, cy, r, color=(216, 178, 220), ring_tilt=0.32):
    """A banded planet with a thin ring."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (235,))
    # bands
    for i, (yy, hh, cc) in enumerate([
            (-0.45, 0.16, (190, 140, 200)), (-0.12, 0.20, (228, 196, 226)),
            (0.22, 0.14, (176, 128, 196)), (0.48, 0.12, (206, 164, 210))]):
        d.ellipse([cx - r, cy + yy * r - hh * r, cx + r, cy + yy * r + hh * r],
                  fill=cc + (120,))
    # shading: dark on the lower-left
    sh = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sh)
    sd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=140)
    sh = sh.filter(ImageFilter.GaussianBlur(60))
    img = Image.alpha_composite(img.convert("RGBA"), layer)
    arr = np.asarray(img, dtype=np.float32)
    a = (np.asarray(sh, dtype=np.float32) / 255.0 * 0.55)[:, :, None]
    arr[:, :, :3] *= (1 - a)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").convert("RGB")
    # ring
    img = ring(img, cx, cy, int(r * 1.75), int(r * 1.75 * ring_tilt), 4,
               (232, 214, 190), glow_r=4)
    return img


def fit_font(draw, text, font_path, size, max_width, tracking=0):
    """Shrink the font until the letter-spaced text fits max_width."""
    while size > 24:
        font = ImageFont.truetype(font_path, size)
        w = sum(draw.textlength(ch, font=font) for ch in text) + tracking * (len(text) - 1)
        if w <= max_width:
            return font, tracking
        size -= 4
    return ImageFont.truetype(font_path, size), tracking


def tracked_text(draw, cx, y, text, font, fill, tracking=0, glow_color=None,
                 max_width=980):
    """Centred, letter-spaced text; optional soft glow behind it. The font
    is shrunk until the line fits max_width, so nothing ever clips."""
    if isinstance(font, str):
        font, tracking = fit_font(draw, text, font, 150, max_width, tracking)
    else:
        # font is already a FreeTypeFont: measure, and if too wide, rebuild
        # smaller from its path/size is not possible, so callers pass a
        # (path, size) tuple when they want fitting; here we just measure.
        w = sum(draw.textlength(ch, font=font) for ch in text) + tracking * (len(text) - 1)
        if w > max_width:
            raise ValueError(f"text too wide: {text!r} is {w:.0f}px, max {max_width}")
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = cx - total / 2
    if glow_color:
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        xx = x
        for ch, wch in zip(text, widths):
            gd.text((xx, y), ch, font=font, fill=glow_color + (255,))
            xx += wch + tracking
        gl = gl.filter(ImageFilter.GaussianBlur(14))
        base = draw._image
        comp = Image.alpha_composite(base.convert("RGBA"), gl)
        draw._image.paste(comp.convert("RGB"), (0, 0))
    xx = x
    for ch, wch in zip(text, widths):
        draw.text((xx, y), ch, font=font, fill=fill)
        xx += wch + tracking
    return total


def caption(draw, cx, y, text, size=62, font_path=SERIF, fill=PALE,
            tracking=10, glow_color=(200, 160, 255)):
    """A subtitle line, auto-fitted to the frame width."""
    font, _ = fit_font(draw, text, font_path, size, 980, tracking)
    return tracked_text(draw, cx, y, text, font, fill, tracking=tracking,
                        glow_color=glow_color)


def grain(img, seed, amount=7):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(img, dtype=np.float32) + n
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def vignette(img, strength=0.42):
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    d = np.sqrt(dx ** 2 + dy ** 2)
    v = 1 - strength * np.clip(d - 0.55, 0, 1) ** 1.6
    arr = np.asarray(img, dtype=np.float32) * v[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def base_sky(seed, horizon=(74, 26, 94)):
    img = vgrad([(0.0, (7, 4, 24)), (0.45, (18, 8, 46)), (0.72, horizon),
                 (1.0, (12, 6, 30))])
    img = nebula(img, seed, [(255, 80, 170), (150, 90, 255)], amount=0.85, blur=55)
    img = nebula(img, seed + 7, [(80, 220, 200), (150, 90, 255)], amount=0.35, blur=70)
    img = nebula(img, seed + 13, [(255, 120, 90), (255, 80, 170)], amount=0.4, blur=80)
    img = stars(img, seed + 3, n=460)
    return img


def shot1():
    """Opening: traveller on a ridge under a ringed planet. Title card."""
    img = base_sky(11, horizon=(88, 32, 110))
    img = glow(img, 540, 560, 420, (255, 170, 220), 0.55)
    img = planet(img, 540, 470, 210, color=(232, 186, 150))
    img = glow(img, 540, 470, 260, (255, 200, 230), 0.35)
    img = ridge(img, 1560, 60, 21)
    img = traveller(img, 540, 1560, 620)
    img = glow(img, 540, 1560, 320, (255, 214, 140), 0.28)
    d = ImageDraw.Draw(img)
    f_title, _ = fit_font(d, "ASTRAL AGE", SERIF_B, 150, 980, tracking=26)
    tracked_text(d, 540, 240, "ASTRAL AGE", f_title, GOLD, tracking=26,
                 glow_color=(255, 190, 120))
    caption(d, 540, 450, "A PILOT IN STAR MAGIC", size=44, font_path=SANS,
            fill=PALE, tracking=2, glow_color=None)
    img = grain(img, 31)
    return vignette(img)


def shot2():
    """Chrome gate: concentric rings, traveller walking through light."""
    img = base_sky(23, horizon=(40, 20, 80))
    img = glow(img, 540, 900, 520, (140, 200, 255), 0.5)
    for i, (rx, ry, w) in enumerate([(430, 430, 7), (330, 330, 5), (235, 235, 4)]):
        col = (232, 236, 245) if i == 0 else (200, 210, 235)
        img = ring(img, 540, 900, rx, ry, w, col, glow_r=8)
    img = ring(img, 540, 900, 150, 150, 3, GOLD, glow_r=10)
    img = ridge(img, 1620, 55, 33)
    img = traveller(img, 540, 1620, 560)
    d = ImageDraw.Draw(img)
    caption(d, 540, 1720, "THE GATE REMEMBERS YOU")
    img = grain(img, 41)
    return vignette(img)


def shot3():
    """Sigil: glowing magic circle, traveller's arm raised."""
    img = base_sky(37, horizon=(60, 18, 84))
    img = glow(img, 540, 1180, 460, (255, 190, 120), 0.5)
    img = sigil(img, 540, 1180, 300)
    img = ridge(img, 1560, 50, 47)
    img = traveller(img, 540, 1560, 600, arm="raised")
    img = glow(img, 700, 1120, 200, (255, 220, 150), 0.6)
    d = ImageDraw.Draw(img)
    caption(d, 540, 300, "THE SIGIL WAKES", fill=GOLD,
            glow_color=(255, 190, 120))
    img = grain(img, 51)
    return vignette(img)


def shot4():
    """Nebula vista: the traveller small beneath a vast sky."""
    img = base_sky(53, horizon=(96, 34, 118))
    img = glow(img, 380, 620, 500, (255, 120, 200), 0.55)
    img = glow(img, 760, 420, 380, (120, 140, 255), 0.5)
    img = planet(img, 830, 330, 110, color=(200, 170, 220))
    img = ridge(img, 1620, 70, 63)
    img = traveller(img, 400, 1620, 420)
    d = ImageDraw.Draw(img)
    caption(d, 540, 1120, "THE STARS REMEMBER")
    img = grain(img, 61)
    return vignette(img)


def shot5():
    """The reaching: traveller's hand toward a bursting star orb."""
    img = base_sky(67, horizon=(70, 22, 96))
    img = glow(img, 540, 760, 420, (255, 220, 150), 0.45)
    img = glow(img, 540, 760, 200, (255, 240, 200), 0.7)
    # the orb
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([540 - 70, 760 - 70, 540 + 70, 760 + 70], fill=(255, 244, 214, 255))
    d.ellipse([540 - 34, 760 - 34, 540 + 34, 760 + 34], fill=(255, 255, 246, 255))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    # rays
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(16):
        a = k * math.pi / 8
        d.line([540 + math.cos(a) * 90, 760 + math.sin(a) * 90,
                540 + math.cos(a) * (170 + (k % 3) * 30),
                760 + math.sin(a) * (170 + (k % 3) * 30)],
               fill=(255, 226, 160, 200), width=3)
    layer = layer.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    img = ridge(img, 1620, 55, 77)
    img = traveller(img, 540, 1620, 580, arm="raised")
    d = ImageDraw.Draw(img)
    caption(d, 540, 300, "ONE LIGHT, ONE DOOR", fill=GOLD,
            glow_color=(255, 200, 130))
    img = grain(img, 71)
    return vignette(img)


def shot6():
    """Chrome portal: traveller stepping through concentric rings."""
    img = base_sky(83, horizon=(36, 18, 74))
    img = glow(img, 540, 880, 540, (150, 220, 255), 0.55)
    for rx, w in [(470, 8), (380, 6), (290, 5), (200, 4)]:
        img = ring(img, 540, 880, rx, rx, w, (228, 234, 246), glow_r=9)
    img = ring(img, 540, 880, 120, 120, 4, GOLD, glow_r=12)
    img = glow(img, 540, 880, 260, (255, 230, 170), 0.5)
    img = ridge(img, 1620, 55, 93)
    img = traveller(img, 540, 1620, 540)
    d = ImageDraw.Draw(img)
    caption(d, 540, 300, "STEP THROUGH")
    img = grain(img, 81)
    return vignette(img)


def shot7():
    """Constellation: stars joining into a sigil of light."""
    img = base_sky(97, horizon=(84, 30, 104))
    # constellation: a seven-point star of bright nodes joined by lines
    cx, cy, r = 540, 820, 330
    pts = []
    for k in range(7):
        a = -math.pi / 2 + k * 2 * math.pi / 7
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r * 1.15))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(7):
        d.line([pts[i], pts[(i + 2) % 7]], fill=(255, 226, 160, 220), width=4)
    d.polygon(pts, outline=(255, 226, 160, 200))
    for (px, py) in pts:
        d.ellipse([px - 14, py - 14, px + 14, py + 14], fill=(255, 244, 214, 255))
        d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(255, 255, 248, 255))
    layer = layer.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    img = glow(img, cx, cy, 420, (255, 210, 140), 0.45)
    img = ridge(img, 1620, 60, 107)
    img = traveller(img, 540, 1620, 500)
    d = ImageDraw.Draw(img)
    caption(d, 540, 240, "EVERY LIGHT A DOOR", fill=GOLD,
            glow_color=(255, 200, 130))
    img = grain(img, 91)
    return vignette(img)


def shot8():
    """Closing: the traveller back on the ridge, holding the light."""
    img = base_sky(113, horizon=(88, 32, 110))
    img = glow(img, 540, 560, 420, (255, 170, 220), 0.55)
    img = planet(img, 540, 470, 210, color=(232, 186, 150))
    img = glow(img, 540, 470, 260, (255, 200, 230), 0.35)
    img = ridge(img, 1560, 60, 21)
    img = traveller(img, 540, 1560, 620)
    # the orb, held up at the traveller's raised hand
    img = glow(img, 690, 1180, 220, (255, 226, 160), 0.8)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([690 - 46, 1180 - 46, 690 + 46, 1180 + 46], fill=(255, 244, 214, 255))
    d.ellipse([690 - 20, 1180 - 20, 690 + 20, 1180 + 20], fill=(255, 255, 248, 255))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    d = ImageDraw.Draw(img)
    f_title, _ = fit_font(d, "ASTRAL AGE", SERIF_B, 132, 980, tracking=24)
    tracked_text(d, 540, 240, "ASTRAL AGE", f_title, GOLD, tracking=24,
                 glow_color=(255, 190, 120))
    caption(d, 540, 430, "EPISODE ONE · THE FIRST LIGHT", size=42,
            font_path=SANS, fill=PALE, tracking=2, glow_color=None)
    img = grain(img, 101)
    return vignette(img)


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]

if __name__ == "__main__":
    for i, fn in enumerate(SHOTS):
        img = fn()
        path = os.path.join(OUT, f"still-{i}.png")
        img.save(path)
        print("wrote", path, img.size)
