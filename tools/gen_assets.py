#!/usr/bin/env python3
"""
Isekai Chronicle asset pipeline.

Builds the Butano-ready indexed BMPs in graphics/ plus the world map data header in include/ik_map_data.h.

The overworld (tiles, props, houses, characters, map monsters), the hero's battle sprite and all the backgrounds are
original art drawn by code in pixelart.py. The portraits and the battle monsters come from free CC-BY packs in
assets_src/ and go through an "anime style" pass so they match:

  * Line art: every dark outline pixel is replaced by one shared deep indigo line color.
  * Cel-shade grading: colors get more saturated, shadows are hue-shifted toward cool violet and highlights toward
    warm peach, like anime background paintings.
  * Everything is snapped to the GBA's 15-bit color space.
  * Battle sprites are scaled 2x and then get a fresh 1-pixel line art outline at 1x, which gives the thin, clean
    outline typical of anime sprites.
  * Portraits get hand-picked anime color schemes (peach skin, bright aqua goddess hair...).

Usage:  python3 tools/gen_assets.py          (needs Pillow; the outputs are committed, so building doesn't need it)
"""

import colorsys
import json
import math
import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pixelart  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'assets_src')
GFX = os.path.join(ROOT, 'graphics')
INC = os.path.join(ROOT, 'include')

OUTLINE = (40, 24, 64)
TRANSPARENT_KEY = (255, 0, 255)


# ---------------------------------------------------------------------------------------------------------------------
# Color helpers
# ---------------------------------------------------------------------------------------------------------------------

def to15(c):
    """Snap a color to the GBA 15-bit color space."""
    return tuple(min(255, (v >> 3) << 3 | (v >> 5)) for v in c[:3])


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _shift_hue(h, target, amount):
    d = ((target - h + 0.5) % 1.0) - 0.5
    return (h + d * amount) % 1.0


def grade(c, sat=1.25, strength=1.0):
    """Anime cel-shade grading of one RGB color."""
    r, g, b = [v / 255.0 for v in c[:3]]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if s > 0.04:
        s = min(1.0, s * sat)
        if l < 0.45:
            h = _shift_hue(h, 0.75, 0.18 * strength)   # shadows toward violet
        elif l > 0.7:
            h = _shift_hue(h, 0.08, 0.10 * strength)   # highlights toward warm peach
    else:
        # Greys get a slight cool tint, anime backgrounds rarely use pure grey.
        h, s = 0.66, 0.10 * strength
    l = min(1.0, l * 1.04 + 0.02)
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (int(r * 255 + 0.5), int(g * 255 + 0.5), int(b * 255 + 0.5))


def stylize(img, outline_threshold=58, sat=1.25, color_map=None):
    """Apply the shared anime style pass to an RGBA image."""
    img = img.convert('RGBA')
    px = img.load()
    cache = {}
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
                continue
            key = (r, g, b)
            if key not in cache:
                if color_map and key in color_map:
                    out = color_map[key]
                elif lum(key) < outline_threshold:
                    out = OUTLINE
                else:
                    out = grade(key, sat)
                cache[key] = to15(out)
            px[x, y] = cache[key] + (255,)
    return img


def add_outline(img, color=OUTLINE):
    """Adds a 1 pixel outline around the opaque area of an RGBA image (image must have a transparent margin)."""
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(img.height):
        for x in range(img.width):
            if src[x, y][3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < img.width and 0 <= ny < img.height and src[nx, ny][3] and src[nx, ny][:3] != color:
                        dst[x, y] = color + (255,)
                        break
    return out


def scale(img, k):
    return img.resize((img.width * k, img.height * k), Image.NEAREST)


def remove_key(img, key):
    img = img.convert('RGBA')
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            if px[x, y][:3] == key:
                px[x, y] = (0, 0, 0, 0)
    return img


# ---------------------------------------------------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------------------------------------------------

def _write_json(name, data):
    with open(os.path.join(GFX, name + '.json'), 'w') as f:
        json.dump(data, f, indent=4)
        f.write('\n')


def _indexed(img, max_colors, fixed=None):
    """RGBA -> P image with index 0 transparent. Returns (image, palette list)."""
    img = img.convert('RGBA')
    px = img.load()
    counts = {}
    for y in range(img.height):
        for x in range(img.width):
            p = px[x, y]
            if p[3]:
                c = to15(p)
                counts[c] = counts.get(c, 0) + 1
    colors = sorted(counts, key=lambda c: -counts[c])
    if fixed:
        colors = list(fixed) + [c for c in colors if c not in fixed]
    if len(colors) > max_colors:
        # Reduce: merge least used colors into nearest kept color.
        keep = colors[:max_colors]
        remap = {}
        for c in colors[max_colors:]:
            remap[c] = min(keep, key=lambda k: sum((a - b) ** 2 for a, b in zip(c, k)))
        colors = keep
    else:
        remap = {}
    index = {c: i + 1 for i, c in enumerate(colors)}
    out = Image.new('P', img.size, 0)
    opx = out.load()
    for y in range(img.height):
        for x in range(img.width):
            p = px[x, y]
            if p[3]:
                c = to15(p)
                c = remap.get(c, c)
                opx[x, y] = index[c]
    pal = [TRANSPARENT_KEY] + colors
    return out, pal


def _save_p(out, pal, name):
    flat = []
    for c in pal:
        flat.extend(c)
    flat.extend([0] * (768 - len(flat)))
    out.putpalette(flat)
    out.save(os.path.join(GFX, name + '.bmp'))


PALETTE_GROUPS = {}


def save_sprite(name, img, height=None, width=None, fixed=None, group=None):
    if group:
        # Sprites of a group share one palette (written later by flush_palette_groups), so they use a single GBA
        # palette bank. The GBA only has 16 sprite palettes.
        PALETTE_GROUPS.setdefault(group, []).append((name, img.convert('RGBA'), height, width))
        return
    out, pal = _indexed(img, 15, fixed)
    _save_p(out, pal, name)
    _write_sprite_json(name, height, width)


def flush_palette_groups():
    for group, members in PALETTE_GROUPS.items():
        counts = {}
        for _, img, _, _ in members:
            for p in (img.get_flattened_data() if hasattr(img, 'get_flattened_data') else img.getdata()):
                if p[3]:
                    c = to15(p)
                    counts[c] = counts.get(c, 0) + 1
        colors = dict(counts)
        # Merge the closest pair of colors (keeping the most used one) until the palette fits in 15 colors.
        while len(colors) > 15:
            keys = list(colors)
            best = None
            for i in range(len(keys)):
                for j in range(i + 1, len(keys)):
                    a, b = keys[i], keys[j]
                    d = sum((x - y) ** 2 for x, y in zip(a, b))
                    if best is None or d < best[0]:
                        best = (d, a, b)
            _, a, b = best
            keep, drop = (a, b) if colors[a] >= colors[b] else (b, a)
            if drop == to15(OUTLINE):
                keep, drop = drop, keep
            colors[keep] += colors.pop(drop)
        palette = sorted(colors, key=lambda c: -colors[c])
        for name, img, height, width in members:
            px = img.load()
            out = Image.new('P', img.size, 0)
            opx = out.load()
            for y in range(img.height):
                for x in range(img.width):
                    p = px[x, y]
                    if p[3]:
                        c = to15(p)
                        if c not in colors:
                            c = min(palette, key=lambda k: sum((u - v) ** 2 for u, v in zip(c, k)))
                        opx[x, y] = palette.index(c) + 1
            pal = [TRANSPARENT_KEY] + palette
            pal += [(0, 0, 0)] * (16 - len(pal))
            _save_p(out, pal, name)
            _write_sprite_json(name, height, width)
    PALETTE_GROUPS.clear()


def _write_sprite_json(name, height, width):
    data = {'type': 'sprite', 'bpp_mode': 'bpp_4'}
    if height:
        data['height'] = height
    if width:
        data['width'] = width
    _write_json(name, data)


def save_regular_bg(name, img, bg_color=(0, 0, 0)):
    """Regular background, 4bpp with automatic palette banking."""
    rgb = Image.new('RGBA', img.size, bg_color + (255,))
    rgb.alpha_composite(img.convert('RGBA'))
    # Pixels with the background color become index 0 (Butano requires index 0 to be unique).
    key = to15(bg_color)
    px = rgb.load()
    for y in range(rgb.height):
        for x in range(rgb.width):
            if to15(px[x, y]) == key:
                px[x, y] = (0, 0, 0, 0)
    out, pal = _indexed(rgb, 255)
    # Index 0 is transparent for Butano; the backdrop color is set in code, so put the background color there.
    pal[0] = to15(bg_color)
    _save_p(out, pal, name)
    _write_json(name, {'type': 'regular_bg', 'bpp_mode': 'bpp_4_auto'})
    return len(pal)


# ---------------------------------------------------------------------------------------------------------------------
# Source sheets
# ---------------------------------------------------------------------------------------------------------------------

def load_sheet(path):
    return Image.open(os.path.join(SRC, path)).convert('RGBA')


CRITTERS = None


def critter(x, y, w, h):
    return CRITTERS.crop((x, y, x + w, y + h))


# ---------------------------------------------------------------------------------------------------------------------
# Overworld characters, monster symbols and the battle hero (original art, see pixelart.py)
# ---------------------------------------------------------------------------------------------------------------------

def build_characters():
    pixelart.build_characters(save_sprite)
    pixelart.build_symbols(save_sprite)
    pixelart.build_hero_battle(save_sprite)
    pixelart.build_crystal(save_sprite)


# ---------------------------------------------------------------------------------------------------------------------
# Portraits (pebonius "64px portraits", CC-BY 4.0)
# ---------------------------------------------------------------------------------------------------------------------

def build_portraits():
    hero = {
        (147, 147, 136): (255, 224, 200),   # skin
        (116, 102, 88): (232, 168, 152),    # skin shade
        (85, 84, 97): (48, 48, 96),         # hair
        (38, 50, 60): (32, 36, 80),         # jacket
        (12, 8, 22): OUTLINE,
        (112, 80, 58): (176, 96, 88),       # mouth / lips
        (76, 65, 56): (96, 64, 112),        # eye shade
        (240, 250, 255): (248, 248, 255),
    }
    img = Image.open(os.path.join(SRC, 'pebonius_portraits', 'portrait3.png')).convert('RGBA')
    img = stylize(img, color_map=hero)
    img = _hair_shine(img, (48, 48, 96), (104, 112, 184))
    save_sprite('portrait_hero', img)

    goddess = {
        (207, 182, 144): (255, 228, 208),   # skin
        (147, 147, 136): (120, 208, 248),   # hair -> aqua
        (116, 102, 88): (72, 136, 224),     # hair shade
        (12, 8, 22): OUTLINE,
        (240, 250, 255): (255, 255, 255),
        (44, 75, 115): (248, 200, 96),      # robe -> gold
        (76, 65, 56): (64, 72, 160),        # eye shade
        (38, 50, 60): (184, 128, 48),       # robe shade
        (85, 84, 97): (96, 112, 200),
        (107, 123, 137): (200, 216, 240),
        (112, 80, 58): (232, 136, 136),
    }
    img = Image.open(os.path.join(SRC, 'pebonius_portraits', 'portrait11.png')).convert('RGBA')
    img = stylize(img, color_map=goddess)
    img = _hair_shine(img, (120, 208, 248), (224, 248, 255))
    save_sprite('portrait_goddess', img)


def _hair_shine(img, hair, shine):
    """Anime 'angel ring' hair highlight: a short light band across the top of the hair."""
    hair = to15(hair)
    shine = to15(shine)
    px = img.load()
    rows = [y for y in range(img.height) if any(px[x, y][:3] == hair and px[x, y][3] for x in range(img.width))]
    if not rows:
        return img
    band = rows[0] + max(4, (rows[-1] - rows[0]) // 5)
    for y in (band, band + 1):
        for x in range(img.width):
            if px[x, y][3] and px[x, y][:3] == hair and (x + y) % 4 != 0:
                px[x, y] = shine + (255,)
    return img


# ---------------------------------------------------------------------------------------------------------------------
# Monsters (Redshrike "16x16, 16x24, 32x32 rpg enemies", CC-BY 3.0)
# ---------------------------------------------------------------------------------------------------------------------

# name -> (x, y, w, h) of the front facing row (3 frames side by side)
MONSTERS = [
    ('slime_blue', (48, 48, 16, 16)),
    ('slime_red', (48, 16, 16, 16)),
    ('myconid', (0, 0, 16, 16)),
    ('goblin', (144, 0, 16, 32)),
    ('skeleton', (96, 0, 16, 32)),
    ('wisp', (192, 0, 16, 32)),
    ('golem', (0, 64, 32, 32)),
]


def _monster_frames(x, y, w, h):
    return [remove_key(critter(x + i * w, y, w, h), (255, 0, 255)) for i in range(3)]


def build_monsters():
    for name, (x, y, w, h) in MONSTERS:
        frames = _monster_frames(x, y, w, h)
        frames = [stylize(f, outline_threshold=48, sat=1.3) for f in frames]

        # Battle sprite: 2x, re-outlined, 3 frames, 64x64 canvas (golem is 64x64 already).
        bw = 64
        bh = 64
        battle = Image.new('RGBA', (bw, bh * 3), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            big = scale(f, 2)
            canvas = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
            bbox = big.getbbox()
            big = big.crop(bbox)
            ox = (bw - big.width) // 2
            oy = bh - big.height - 1
            canvas.alpha_composite(big, (ox, oy))
            canvas = add_outline(canvas)
            battle.alpha_composite(canvas, (0, i * bh))
        save_sprite('btl_' + name, battle, height=bh)


# ---------------------------------------------------------------------------------------------------------------------
# Small sprites: crystal, cursor, effects, shadow
# ---------------------------------------------------------------------------------------------------------------------

def build_small_sprites():
    # Menu cursor: small hand drawn pointer in the UI colors.
    cur = Image.new('RGBA', (8, 8), (0, 0, 0, 0))
    cp = cur.load()
    shape = ["X.......",
             "XX......",
             "XWX.....",
             "XWWX....",
             "XWWWX...",
             "XWWX....",
             "XWX.....",
             "XX......"]
    for y, row in enumerate(shape):
        for x, ch in enumerate(row):
            if ch == 'X':
                cp[x, y] = OUTLINE + (255,)
            elif ch == 'W':
                cp[x, y] = (255, 240, 160, 255)
    save_sprite('cursor', cur, group='misc')

    # Target arrow (down pointing, 16x16, 2 frames bobbing).
    arrow = Image.new('RGBA', (16, 32), (0, 0, 0, 0))
    ap = arrow.load()
    tri = ["XXXXXXXXX",
           "XWWWWWWWX",
           ".XWWWWWX.",
           "..XWWWX..",
           "...XWX...",
           "....X...."]
    for k in range(2):
        for y, row in enumerate(tri):
            for x, ch in enumerate(row):
                if ch == 'X':
                    ap[x + 3, y + 5 + k * 2 + k * 16] = OUTLINE + (255,)
                elif ch == 'W':
                    ap[x + 3, y + 5 + k * 2 + k * 16] = (255, 128, 160, 255)
    save_sprite('target_arrow', arrow, height=16, group='misc')

    # Shadow ellipse under world characters.
    sh = Image.new('RGBA', (16, 8), (0, 0, 0, 0))
    spx = sh.load()
    for y in range(8):
        for x in range(16):
            if ((x - 7.5) / 6.5) ** 2 + ((y - 3.5) / 2.6) ** 2 <= 1:
                spx[x, y] = (24, 32, 48, 255)
    save_sprite('shadow', sh, group='misc')

    # Hit effects: a slash (physical) and a burst (magic), 4 frames each of 32x32, drawn as anime speed lines.
    slash = Image.new('RGBA', (32, 128), (0, 0, 0, 0))
    sp = slash.load()
    for k in range(4):
        for t in range(32):
            x = t
            y = 31 - t
            if abs(t - 16) < 4 + k * 5:
                for w in range(-1, 2):
                    yy = y + w
                    if 0 <= yy < 32:
                        sp[x, yy + k * 32] = (255, 255, 255, 255) if w == 0 else (255, 160, 200, 255)
    save_sprite('fx_slash', slash, height=32, group='misc')

    burst = Image.new('RGBA', (32, 128), (0, 0, 0, 0))
    bp = burst.load()
    rnd = random.Random(7)
    for k in range(4):
        r = 4 + k * 4
        for a in range(0, 360, 30):
            ang = math.radians(a + rnd.randint(-8, 8))
            for d in range(r - 3, r + 1):
                x = int(16 + math.cos(ang) * d)
                y = int(16 + math.sin(ang) * d)
                if 0 <= x < 32 and 0 <= y < 32:
                    bp[x, y + k * 32] = (255, 220, 120, 255) if d == r else (255, 120, 64, 255)
        for y in range(32):
            for x in range(32):
                if (x - 16) ** 2 + (y - 16) ** 2 <= (6 - k) ** 2 * 2:
                    bp[x, y + k * 32] = (255, 255, 224, 255)
    save_sprite('fx_burst', burst, height=32, group='misc')

    # Heal sparkles: 16x16 x4 frames.
    heal = Image.new('RGBA', (16, 64), (0, 0, 0, 0))
    hp = heal.load()
    for k in range(4):
        for (cx, cy) in ((4, 12 - k * 3), (11, 9 - k * 2), (8, 14 - k * 4)):
            if 0 <= cy < 16:
                for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < 16 and 0 <= y < 16:
                        hp[x, y + k * 16] = (160, 255, 200, 255) if (dx or dy) else (255, 255, 255, 255)
    save_sprite('fx_heal', heal, height=16, group='misc')


# ---------------------------------------------------------------------------------------------------------------------
# UI: window tiles + palette, fonts
# ---------------------------------------------------------------------------------------------------------------------

UI_COLORS = [
    (0, 0, 0),          # 0 transparent
    (24, 24, 64),       # 1 window fill (dark indigo, made translucent in game)
    (248, 248, 255),    # 2 border light
    (136, 160, 232),    # 3 border mid
    (40, 24, 64),       # 4 border dark
    (96, 232, 128),     # 5 HP bar
    (32, 128, 80),      # 6 HP bar shade
    (96, 176, 255),     # 7 MP bar
    (40, 80, 176),      # 8 MP bar shade
    (16, 16, 40),       # 9 bar empty
    (255, 200, 96),     # 10 EXP / gold accent
    (248, 112, 160),    # 11 pink accent
    (48, 40, 96),       # 12 window fill gradient
    (248, 88, 96),      # 13 offense red
    (168, 40, 72),      # 14 offense red shade
    (184, 120, 248),    # 15 magic purple
]

# Tile ids (8x8): see ik_ui.h
UI_TILES = ['empty', 'tl', 't', 'tr', 'l', 'fill', 'r', 'bl', 'b', 'br']


def build_ui():
    tiles = []

    def blank():
        return [[0] * 8 for _ in range(8)]

    tiles.append(blank())
    # Window 9-slice: rounded light border with inner mid line and dark outer line (anime-style menus).
    def win_tile(kind):
        t = blank()
        for y in range(8):
            for x in range(8):
                t[y][x] = 1
        for y in range(8):
            for x in range(8):
                top = kind in ('tl', 't', 'tr')
                bottom = kind in ('bl', 'b', 'br')
                left = kind in ('tl', 'l', 'bl')
                right = kind in ('tr', 'r', 'br')
                d = 99
                if top:
                    d = min(d, y)
                if bottom:
                    d = min(d, 7 - y)
                if left:
                    d = min(d, x)
                if right:
                    d = min(d, 7 - x)
                # Rounded corners.
                if (top or bottom) and (left or right):
                    cx = x if left else 7 - x
                    cy = y if top else 7 - y
                    if cx + cy < 2:
                        t[y][x] = 0
                        continue
                    if cx + cy == 2:
                        d = 0
                if d == 0:
                    t[y][x] = 4
                elif d == 1:
                    t[y][x] = 2
                elif d == 2:
                    t[y][x] = 3
        return t

    for k in UI_TILES[1:]:
        tiles.append(win_tile(k))

    # Bars: HP (fill 0..8) and MP (fill 0..8). 9 tiles each. Bar occupies rows 2..5.
    for color, shade in ((5, 6), (7, 8), (10, 11)):
        for n in range(9):
            t = blank()
            for y in range(8):
                for x in range(8):
                    t[y][x] = 1
            for y in range(2, 6):
                for x in range(8):
                    if x < n:
                        t[y][x] = color if y < 4 else shade
                    else:
                        t[y][x] = 9
            for x in range(8):
                t[1][x] = 4
                t[6][x] = 4
            tiles.append(t)

    # Bar caps (left / right).
    for side in ('l', 'r'):
        t = blank()
        for y in range(8):
            for x in range(8):
                t[y][x] = 1
        edge = 7 if side == 'l' else 0
        for y in range(1, 7):
            t[y][edge] = 4
        tiles.append(t)

    # Action Bar (2 tiles tall). Empty segment: 4 tiles (top left, top right, bottom left, bottom right).
    def seg_tile(top, left):
        t = blank()
        for y in range(8):
            for x in range(8):
                t[y][x] = 9
        if top:
            t[0] = [4] * 8
        else:
            t[7] = [4] * 8
        if left:
            for y in range(8):
                t[y][0] = 3 if 0 < y < 7 or (not top and y == 0) or (top and y == 7) else t[y][0]
        return t

    tiles.append(seg_tile(True, True))
    tiles.append(seg_tile(True, False))
    tiles.append(seg_tile(False, True))
    tiles.append(seg_tile(False, False))

    # Action blocks per category (offense, defense, items, magic): top left, top mid, top right, bottom left,
    # bottom mid, bottom right.
    for main, shade_index in ((13, 14), (7, 8), (5, 6), (15, 11)):
        for top in (True, False):
            for part in ('l', 'm', 'r'):
                t = blank()
                for y in range(8):
                    for x in range(8):
                        row = y if top else y + 8
                        c = main
                        if row >= 11:
                            c = shade_index
                        if row == 1:
                            c = 2
                        if row == 0 or row == 15:
                            c = 4
                        if part == 'l' and x == 0:
                            c = 4
                        elif part == 'l' and x == 1 and 0 < row < 15:
                            c = 2
                        if part == 'r' and x == 7:
                            c = 4
                        elif part == 'r' and x == 6 and 0 < row < 15:
                            c = shade_index
                        t[y][x] = c
                tiles.append(t)

    img = Image.new('P', (8, 8 * len(tiles)), 0)
    p = img.load()
    for i, t in enumerate(tiles):
        for y in range(8):
            for x in range(8):
                p[x, y + i * 8] = t[y][x]
    pal = [TRANSPARENT_KEY] + [to15(c) for c in UI_COLORS[1:]]
    pal += [(0, 0, 0)] * (16 - len(pal))
    _save_p(img, pal, 'ui_tiles')
    _write_json('ui_tiles', {'type': 'regular_bg_tiles', 'bpp_mode': 'bpp_4'})

    pimg = Image.new('P', (16, 8), 0)
    pp = pimg.load()
    for i in range(16):
        for y in range(8):
            pp[i, y] = i
    _save_p(pimg, pal, 'ui_palette')
    _write_json('ui_palette', {'type': 'bg_palette', 'bpp_mode': 'bpp_4'})

    # Fonts: Butano's common variable width fonts (zlib), recolored to white text with an indigo drop shadow.
    for font, h in (('common_variable_8x16_font', 16), ('common_variable_8x8_font', 8)):
        src = Image.open(os.path.join(ROOT, 'butano', 'common', 'graphics', font + '.bmp'))
        fp = src.load()
        out = Image.new('P', src.size, 0)
        op = out.load()
        # Butano's fonts use index 14 for the glyph and 12 for its drop shadow.
        for y in range(src.height):
            for x in range(src.width):
                if fp[x, y] == 14:
                    op[x, y] = 1
                elif fp[x, y] != 0:
                    op[x, y] = 2
        out_name = 'font_' + ('8x16' if h == 16 else '8x8')
        _write_font_header(font, out_name)
        _save_p(out, [TRANSPARENT_KEY, (248, 248, 248), to15(OUTLINE)] + [(0, 0, 0)] * 13, out_name)
        _write_json(out_name, {'type': 'sprite', 'height': h, 'bpp_mode': 'bpp_4'})

    # Alternate text palettes (yellow highlight, grey disabled, pink names, green heal numbers, red damage).
    pals = {
        'font_pal_white': (248, 248, 248),
        'font_pal_yellow': (255, 224, 112),
        'font_pal_grey': (136, 136, 160),
        'font_pal_pink': (255, 152, 200),
        'font_pal_green': (144, 255, 160),
        'font_pal_red': (255, 104, 104),
        'font_pal_blue': (144, 200, 255),
    }
    for name, col in pals.items():
        pimg = Image.new('P', (16, 8), 0)
        pp = pimg.load()
        for i in range(16):
            for y in range(8):
                pp[i, y] = i
        _save_p(pimg, [TRANSPARENT_KEY, to15(col), to15(OUTLINE)] + [(0, 0, 0)] * 13, name)
        _write_json(name, {'type': 'sprite_palette', 'bpp_mode': 'bpp_4'})


def _write_font_header(common_font, out_name):
    """Copies Butano's common font definition (glyph widths) so it uses our recolored font sprite."""
    short = common_font.replace('common_', '')
    with open(os.path.join(ROOT, 'butano', 'common', 'include', 'common_' + short.replace('_font', '_sprite_font') +
                           '.h')) as f:
        text = f.read()
    text = text.replace('bn_sprite_items_' + common_font + '.h', 'bn_sprite_items_' + out_name + '.h')
    text = text.replace('bn::sprite_items::' + common_font, 'bn::sprite_items::' + out_name)
    text = text.replace('namespace common', 'namespace ik')
    text = text.replace('COMMON_VARIABLE_', 'IK_VARIABLE_')
    text = '// Generated by tools/gen_assets.py from Butano common fonts (zlib license) - do not edit.\n' + text
    with open(os.path.join(INC, 'ik_' + out_name + '_sprite_font.h'), 'w') as f:
        f.write(text)


# ---------------------------------------------------------------------------------------------------------------------
# World map
# ---------------------------------------------------------------------------------------------------------------------

MAP_W = 48
MAP_H = 32

# Legend:
#   .  grass            ,  flowers         #  dense forest (solid)   T  tree (solid)   Y  autumn tree (solid)
#   b  bush (solid)     m  mushrooms       s  sprout                 =  dirt road      o  stone path
#   F  fence (solid)    W  ruin wall       G  ruin gate (walkable center)
#   h,H,k,K houses (anchor = top left, drawn by code; letters here only mark the anchor)
#   w  well   x  crates   l  logs   r  barrel   t  training dummy   ~  pond (solid)
#   @  player start   C  crystal   1..5 NPCs   a..g  enemy spawns
WORLD = [
    "################################################",
    "################################################",
    "##TT.....Y..,...T....##.........#########WWWW###",
    "##.h.........H.......#.....T......###....WGGW.##",
    "##........,........T.#..a.....T....#.......g...#",
    "##...............,..........,...T.....T........#",
    "##..o.....r.l...o.....,.......................##",
    "##..o...........o..b.........b......T..f....T.##",
    "##..oooooooooooooooo........T........e.........#",
    "##.......2...o......T..............#.....T.....#",
    "##.k.........o..........b......T..##...........#",
    "##...........o..K......,...........#.....d...T.#",
    "##....w...C..o.............#.....T.....T.......#",
    "##.....1.....o.........c........T.......T......#",
    "##,..........o.....3..........,...#............#",
    "##..xx.......o@oooooo=========.....##......T...#",
    "##..FFFF.....o.......=========......#..#.......#",
    "##..........4o............,......T.............#",
    "##...H.......................b......T.....e...##",
    "##..........5..t.....................#.........#",
    "##..Y.....,.......T.......a...........T........#",
    "##....~~~~~..b..........,......T.........T.....#",
    "##.T..~~~~~....m.........................#.....#",
    "##.....Y~~~.......c...............T..........###",
    "##..,......T..........b.......,......d...T.....#",
    "##...Y.........s...............T..............##",
    "##.......T..............a.............T....T...#",
    "##..T........,.....T..........m......#.........#",
    "##........Y.............b.......T..............#",
    "##...T........T......T.........................#",
    "################################################",
    "################################################",
]

HOUSES = set('hHkK')

SOLID_CHARS = set('#TYbFWwnxrltC~')

NPC_DEFS = {
    '1': ('npc_elder', 0),
    '2': ('npc_girl', 1),
    '3': ('npc_priestess', 2),
    '4': ('npc_merchant', 3),
    '5': ('npc_catgirl', 4),
}

# Enemy symbol spawn letters -> world symbol type (see ik_battle_data.h)
SPAWN_DEFS = {'a': 0, 'c': 1, 'd': 2, 'e': 3, 'f': 4, 'g': 5}


def build_world():
    assert len(WORLD) == MAP_H, len(WORLD)
    for row in WORLD:
        assert len(row) == MAP_W, (len(row), row)
    base, overlay, solid = pixelart.render_world(WORLD, HOUSES, SOLID_CHARS)
    colors = save_regular_bg('world_map', base)
    save_regular_bg('world_overlay', overlay, bg_color=TRANSPARENT_KEY)
    _check_tiles('world_map', base)
    _check_tiles('world_overlay', overlay)

    # Entities.
    npcs = []
    spawns = []
    start = None
    crystal = None
    for y in range(MAP_H):
        for x in range(MAP_W):
            c = WORLD[y][x]
            if c == '@':
                start = (x, y)
            elif c == 'C':
                crystal = (x, y)
            elif c in NPC_DEFS:
                npcs.append((x, y) + NPC_DEFS[c])
                solid[y][x] = True
            elif c in SPAWN_DEFS:
                spawns.append((x, y, SPAWN_DEFS[c]))

    with open(os.path.join(INC, 'ik_map_data.h'), 'w') as f:
        f.write('// Generated by tools/gen_assets.py - do not edit.\n')
        f.write('#ifndef IK_MAP_DATA_H\n#define IK_MAP_DATA_H\n\n#include <cstdint>\n\nnamespace ik::map_data\n{\n')
        f.write('    constexpr int width = %d;\n    constexpr int height = %d;\n\n' % (MAP_W, MAP_H))
        f.write('    constexpr uint8_t solid[] = {\n')
        for y in range(MAP_H):
            f.write('        ' + ','.join('1' if solid[y][x] else '0' for x in range(MAP_W)) + ',\n')
        f.write('    };\n\n')
        f.write('    constexpr int start_x = %d;\n    constexpr int start_y = %d;\n' % start)
        f.write('    constexpr int crystal_x = %d;\n    constexpr int crystal_y = %d;\n\n' % crystal)
        f.write('    struct npc_def { int x; int y; int sprite; int dialog; };\n\n')
        f.write('    constexpr npc_def npcs[] = {\n')
        names = [n for n, _ in NPC_DEFS.values()]
        for (x, y, spr, dlg) in npcs:
            f.write('        { %d, %d, %d, %d },  // %s\n' % (x, y, names.index(spr), dlg, spr))
        f.write('    };\n\n')
        f.write('    struct spawn_def { int x; int y; int symbol; };\n\n')
        f.write('    constexpr spawn_def spawns[] = {\n')
        for s in spawns:
            f.write('        { %d, %d, %d },\n' % s)
        f.write('    };\n}\n\n#endif\n')
    return colors


# ---------------------------------------------------------------------------------------------------------------------
# Title and battle backgrounds
# ---------------------------------------------------------------------------------------------------------------------

def _font_glyphs():
    src = Image.open(os.path.join(ROOT, 'butano', 'common', 'graphics', 'common_variable_16x16_font.bmp'))
    widths = []
    with open(os.path.join(ROOT, 'butano', 'common', 'include', 'common_variable_16x16_sprite_font.h')) as f:
        in_widths = False
        for line in f:
            if 'character_widths[]' in line:
                in_widths = True
                continue
            if in_widths:
                if '};' in line:
                    break
                v = line.split('//')[0].strip().rstrip(',')
                if v:
                    widths.append(eval(v))
    return src, widths


def _draw_logo_text(img, text, x, y, k, top, bottom, outline=OUTLINE, center=True):
    src, widths = _font_glyphs()
    sp = src.load()
    total = sum(widths[ord(ch) - 32] for ch in text) * k
    if center:
        x = x - total // 2
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    lp = layer.load()
    cx = x
    for ch in text:
        gi = ord(ch) - 32
        for gy in range(16 if gi else 0):
            for gx in range(16):
                # The font image starts at '!' (no space glyph).
                if sp[gx, (gi - 1) * 16 + gy] == 14:
                    t = gy / 15.0
                    col = tuple(int(top[j] + (bottom[j] - top[j]) * t) for j in range(3))
                    for dy in range(k):
                        for dx in range(k):
                            px = cx + gx * k + dx
                            py = y + gy * k + dy
                            if 0 <= px < img.width and 0 <= py < img.height:
                                lp[px, py] = to15(col) + (255,)
        cx += widths[gi] * k
    # Thick outline + drop shadow.
    out = layer
    for _ in range(k):
        out = add_outline(out, outline)
    shadow = Image.new('RGBA', img.size, (0, 0, 0, 0))
    shadow.alpha_composite(out, (2, 2))
    sp2 = shadow.load()
    for yy in range(img.height):
        for xx in range(img.width):
            if sp2[xx, yy][3]:
                sp2[xx, yy] = to15((24, 16, 48)) + (255,)
    img.alpha_composite(shadow)
    img.alpha_composite(out)


def build_title():
    w, h = 256, 256
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    img.alpha_composite(pixelart.gradient(w, 160, [(0, (120, 160, 255)), (0.55, (255, 184, 216)),
                                                   (1.0, (255, 230, 200))]))
    pixelart.cloud(img, 40, 46, 14)
    pixelart.cloud(img, 200, 30, 11)
    pixelart.cloud(img, 150, 70, 9)
    px = img.load()
    # Twin moons of the other world.
    for (mx, my, mr, col) in ((196, 72, 12, (255, 250, 230)), (220, 58, 6, (200, 224, 255))):
        for y in range(my - mr, my + mr + 1):
            for x in range(mx - mr, mx + mr + 1):
                if (x - mx) ** 2 + (y - my) ** 2 <= mr * mr:
                    px[x, y] = to15(col) + (255,)
    pixelart.title_scenery(img)
    _draw_logo_text(img, 'ISEKAI', 120, 10, 2, (255, 255, 255), (255, 168, 212))
    _draw_logo_text(img, 'CHRONICLE', 120, 48, 1, (255, 244, 176), (255, 156, 72))
    save_regular_bg('title_bg', img, bg_color=(24, 16, 48))


def build_battle_bgs():
    for kind in ('meadow', 'forest'):
        img = pixelart.battle_background(kind)
        save_regular_bg('battle_' + kind, img, bg_color=(24, 16, 48))
        _check_tiles('battle_' + kind, img)


def _check_tiles(name, img):
    """Butano regular backgrounds can have up to 1024 different 8x8 tiles (flips count as the same tile)."""
    rgb = img.convert('RGBA')
    seen = set()
    for ty in range(0, rgb.height, 8):
        for tx in range(0, rgb.width, 8):
            tile = rgb.crop((tx, ty, tx + 8, ty + 8))
            data = tile.tobytes()
            if data in seen:
                continue
            flips = (tile.transpose(Image.FLIP_LEFT_RIGHT).tobytes(), tile.transpose(Image.FLIP_TOP_BOTTOM).tobytes(),
                     tile.transpose(Image.ROTATE_180).tobytes())
            if any(f in seen for f in flips):
                continue
            seen.add(data)
    assert len(seen) <= 1024, '%s has too many tiles: %d' % (name, len(seen))
    print('  %s: %d unique tiles' % (name, len(seen)))


def main():
    global CRITTERS
    os.makedirs(GFX, exist_ok=True)
    CRITTERS = Image.open(os.path.join(SRC, 'redshrike_critters', 'critters.png')).convert('RGBA')
    build_characters()
    build_portraits()
    build_monsters()
    build_small_sprites()
    build_ui()
    colors = build_world()
    build_title()
    build_battle_bgs()
    flush_palette_groups()
    print('Assets generated (world map colors: %d).' % colors)


if __name__ == '__main__':
    sys.exit(main())
