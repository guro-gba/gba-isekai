"""
Opening cutscene and goddess illustrations, composed from free art (see assets_src/CREDITS.md):

  * Backgrounds: Lemmasoft visual novel backgrounds (CC0): school gate, city street, manga starburst.
  * Characters: Sapiboong's visual novel sprites (CC0): the black haired boy is Kaito before the accident, the white
    haired girl becomes the goddess Lumina (recolored: aqua hair, blue eyes, white and gold gown).
  * The truck: "truck front view minimal vehicle" by monsterbraingames (OpenClipart, public domain), repainted white.

This module only crops, scales, color grades and composites them, plus small light effects (sunset tint, headlight
glare, halo).
"""

import colorsys
import math
import os

from PIL import Image, ImageEnhance

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'assets_src')

W, H = 240, 160


def _load(path, mode='RGBA'):
    return Image.open(os.path.join(SRC, path)).convert(mode)


def _cover(img, w, h, focus_x=0.5, focus_y=0.5):
    """Scales and crops the image so it covers w x h."""
    scale = max(w / img.width, h / img.height)
    img = img.resize((max(w, round(img.width * scale)), max(h, round(img.height * scale))), Image.LANCZOS)
    x = int((img.width - w) * focus_x)
    y = int((img.height - h) * focus_y)
    return img.crop((x, y, x + w, y + h))


def _grade(img, tint, amount, brightness=1.0, contrast=1.0, saturation=1.0):
    """Multiplies the image by a color tint (amount 0..1) and adjusts brightness / contrast / saturation."""
    rgb = img.convert('RGB')
    rgb = ImageEnhance.Brightness(rgb).enhance(brightness)
    rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    rgb = ImageEnhance.Color(rgb).enhance(saturation)
    r, g, b = rgb.split()
    tr, tg, tb = tint
    mult = Image.merge('RGB', (r.point(lambda v: v * tr // 255), g.point(lambda v: v * tg // 255),
                               b.point(lambda v: v * tb // 255)))
    return Image.blend(rgb, mult, amount).convert('RGBA')


def _vertical_tint(img, top, bottom, amount):
    """Screen blends a vertical gradient (sunset light)."""
    img = img.convert('RGB')
    px = img.load()
    for y in range(img.height):
        t = y / max(1, img.height - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(img.width):
            p = px[x, y]
            screen = tuple(255 - (255 - p[i]) * (255 - c[i]) // 255 for i in range(3))
            px[x, y] = tuple(int(p[i] + (screen[i] - p[i]) * amount) for i in range(3))
    return img.convert('RGBA')


def _place(canvas, sprite, x, y, height):
    """Pastes a sprite scaled to the given height with its top left at (x, y)."""
    scale = height / sprite.height
    s = sprite.resize((max(1, round(sprite.width * scale)), height), Image.LANCZOS)
    canvas.alpha_composite(s, (x, y))
    return s


def _glow(canvas, cx, cy, radius, color, strength=1.0):
    px = canvas.load()
    for y in range(max(0, cy - radius), min(canvas.height, cy + radius)):
        for x in range(max(0, cx - radius), min(canvas.width, cx + radius)):
            d = math.hypot(x - cx, y - cy) / radius
            if d < 1:
                a = (1 - d) ** 2 * strength
                p = px[x, y]
                px[x, y] = tuple(min(255, int(p[i] + (color[i] - p[i]) * a)) for i in range(3)) + (255,)


def _quantize(img, colors=72):
    """Reduces colors (no dithering, for a clean cel look) before the GBA palette packing."""
    rgb = img.convert('RGB')
    q = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return q.convert('RGBA')


def _on_256(img):
    out = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    out.alpha_composite(img, (0, 0))
    return out


# ---------------------------------------------------------------------------------------------------------------------

def scene_walk():
    """Kaito walking home from school at sunset."""
    bg = _cover(_load('lemmasoft_cc0/schoolgate.jpg'), W, H, focus_x=0.35)
    bg = _grade(bg, (255, 150, 110), 0.6, brightness=0.92, saturation=1.15)
    bg = _vertical_tint(bg, (200, 88, 136), (255, 176, 96), 0.45)
    kaito = _load('lemmasoft_cc0/sapiboong_guy1.png')
    kaito = kaito.crop((0, 0, kaito.width, int(kaito.height * 0.62)))
    kaito = _grade(kaito, (255, 190, 160), 0.35)
    # Keep the alpha after grading.
    kaito.putalpha(_load('lemmasoft_cc0/sapiboong_guy1.png').crop(
        (0, 0, kaito.width, kaito.height)).getchannel('A'))
    _place(bg, kaito, 112, 4, 156)
    return _on_256(_quantize(bg))


def scene_truck():
    """The truck's headlights in the dusk, Kaito frozen in the glare."""
    bg = _load('lemmasoft_cc0/carview.jpg')
    # The source has slanted black margins: keep the middle of the street.
    bg = bg.crop((40, 20, bg.width - 40, bg.height - 20))
    bg = _cover(bg, W, H, focus_x=0.55)
    bg = _grade(bg, (96, 96, 176), 0.6, brightness=0.55, saturation=0.8)

    truck = _load('openclipart/truck_front_view_minimal.png')
    # Repaint the dark truck white: lift every color toward white while keeping the shading.
    px = truck.load()
    for y in range(truck.height):
        for x in range(truck.width):
            r, g, b, a = px[x, y]
            if a:
                l = (r + g + b) / 3
                v = int(112 + l * 0.38)
                px[x, y] = (v, v, min(255, v + 14), a)
    t = _place(bg, truck, 92, 6, 150)
    # Headlights (positions relative to the truck art) with a blinding glare.
    for fx in (0.235, 0.765):
        hx, hy = 92 + int(t.width * fx), 6 + int(t.height * 0.645)
        _glow(bg, hx, hy, 60, (255, 244, 200), 1.0)
        _glow(bg, hx, hy, 14, (255, 255, 255), 1.0)
    _glow(bg, 92 + t.width // 2, 6 + int(t.height * 0.645), 110, (255, 240, 210), 0.45)

    kaito = _load('lemmasoft_cc0/sapiboong_guy1_shocked.png')
    kaito = kaito.crop((0, 0, kaito.width, int(kaito.height * 0.55)))
    alpha = kaito.getchannel('A')
    kaito = _grade(kaito, (255, 250, 230), 0.3, brightness=1.15, contrast=1.2)
    kaito.putalpha(alpha)
    _place(bg, kaito.transpose(Image.FLIP_LEFT_RIGHT), -34, 26, 136)
    return _on_256(_quantize(bg))


def scene_impact():
    """Manga style impact: a black starburst on white."""
    fx = _load('lemmasoft_cc0/uni2_starburst.png')
    half = fx.crop((fx.width // 2, 0, fx.width, fx.height))
    canvas = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    burst = _cover(half, W, H)
    canvas.alpha_composite(burst)
    return _on_256(_quantize(canvas, 16))


# ---------------------------------------------------------------------------------------------------------------------

def _recolor_goddess(img):
    """Red eyes -> blue, pink gown -> white with soft lavender shading, red ribbons -> gold. The silver hair stays."""
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if not a:
                continue
            hh, ll, ss = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            reddish = (hh < 0.06 or hh > 0.88) and ss > 0.12
            if not reddish:
                continue
            if 285 <= x <= 415 and 200 <= y <= 252 and ss > 0.3:
                # Eyes (coordinates in the 720x900 source).
                nr, ng, nb = colorsys.hls_to_rgb(0.57, min(0.7, ll * 1.1), 0.9)
            elif ss > 0.55 and ll < 0.55:
                # Ribbons and trims.
                nr, ng, nb = colorsys.hls_to_rgb(0.12, min(0.7, ll + 0.15), 0.85)
            elif ll < 0.85:
                # Gown: white, lavender in the shadows.
                nr, ng, nb = colorsys.hls_to_rgb(0.7, 0.62 + ll * 0.36, 0.3)
            else:
                continue
            px[x, y] = (int(nr * 255), int(ng * 255), int(nb * 255), a)
    return img


def goddess_image():
    """240x288 portrait for the slow pan, on a 256x512 background."""
    w, h = 240, 288
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    # Heavenly sky in 8 pixel bands (so the background reuses tiles and the figure gets the tile budget).
    px = canvas.load()
    for y in range(h):
        band = (y // 8) * 8 / h
        c = tuple(int(a + (b - a) * band) for a, b in zip((168, 196, 255), (255, 240, 248)))
        for x in range(w):
            px[x, y] = c + (255,)

    girl = _recolor_goddess(_load('lemmasoft_cc0/sapiboong_girl2_smile.png'))
    bbox = girl.getbbox()
    girl = girl.crop(bbox)
    scale = (h - 16) / girl.height
    girl = girl.resize((round(girl.width * scale), h - 16), Image.LANCZOS)
    gx = (w - girl.width) // 2
    # Soft holy glow behind her.
    _glow(canvas, w // 2, 120, 110, (255, 255, 255), 0.6)
    canvas.alpha_composite(girl, (gx, 16))

    # Golden halo above her head.
    top = 16 + next(y for y in range(girl.height) if any(girl.getpixel((x, y))[3] for x in range(girl.width)))
    hx = gx + girl.width // 2
    hpx = canvas.load()
    for y in range(top - 14, top + 2):
        for x in range(hx - 26, hx + 27):
            d = ((x - hx) / 24) ** 2 + ((y - (top - 6)) / 6) ** 2
            if 0.62 <= d <= 1.0:
                hpx[x, y] = (255, 216, 96, 255) if d < 0.85 else (216, 160, 48, 255)

    canvas = _quantize(canvas, 80)
    out = Image.new('RGBA', (256, 512), (0, 0, 0, 0))
    out.alpha_composite(canvas, (8, 0))
    # Fill the 8 pixel margins with the sky color of each band.
    opx = out.load()
    for y in range(h):
        c = opx[8, y]
        for x in list(range(0, 8)) + list(range(248, 256)):
            opx[x, y] = c
    return out


def build(save_regular_bg, check_tiles):
    for name, fn in (('cut_walk', scene_walk), ('cut_truck', scene_truck), ('cut_impact', scene_impact)):
        img = fn()
        save_regular_bg(name, img, bg_color=(8, 8, 16))
        check_tiles(name, img)
    img = goddess_image()
    save_regular_bg('goddess_tall', img, bg_color=(8, 8, 16))
    check_tiles('goddess_tall', img)
