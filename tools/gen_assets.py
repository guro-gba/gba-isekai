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
import art_world  # noqa: E402
import art_cutscenes  # noqa: E402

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


def _color_distance(a, b):
    # Weighted RGB distance (green matters most to the eye).
    return 2 * (a[0] - b[0]) ** 2 + 4 * (a[1] - b[1]) ** 2 + 3 * (a[2] - b[2]) ** 2


def save_regular_bg(name, img, bg_color=(0, 0, 0), max_banks=12):
    """Regular background, 4bpp. Tiles are packed into at most max_banks 16-color palette banks: each 8x8 tile uses
    one bank of 15 colors (+ transparent). Tiles whose colors don't fit get their extra colors remapped to the
    nearest color of their bank. Saved for Butano's "bpp_4_manual" mode."""
    rgba = img.convert('RGBA')
    src = rgba.load()
    key = to15(bg_color)
    w, h = rgba.size
    assert w % 8 == 0 and h % 8 == 0

    def color_at(x, y):
        p = src[x, y]
        if p[3] < 128:
            return None
        c = to15(p)
        return None if c == key else c

    # Color usage per tile.
    tiles = []
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            counts = {}
            for y in range(ty, ty + 8):
                for x in range(tx, tx + 8):
                    c = color_at(x, y)
                    if c is not None:
                        counts[c] = counts.get(c, 0) + 1
            tiles.append((tx, ty, counts))

    banks = []          # Lists of colors (max 15 each).
    assignment = {}     # (tx, ty) -> (bank index, remap dict)
    order = sorted(range(len(tiles)), key=lambda i: -len(tiles[i][2]))
    for i in order:
        tx, ty, counts = tiles[i]
        colors = set(counts)
        if not colors:
            assignment[(tx, ty)] = (0, {})
            continue
        best = None
        for b, bank in enumerate(banks):
            missing = colors - set(bank)
            if len(bank) + len(missing) <= 15:
                score = len(missing)
                if best is None or score < best[0]:
                    best = (score, b)
        if best is None and len(banks) < max_banks:
            # New bank with (at most) the 15 most used colors of this tile; the rest get remapped.
            top = sorted(colors, key=lambda c: -counts[c])[:15]
            banks.append(list(top))
            remap = {c: min(top, key=lambda k: _color_distance(c, k)) for c in colors if c not in top}
            assignment[(tx, ty)] = (len(banks) - 1, remap)
            continue
        if best is not None:
            bank = banks[best[1]]
            for c in sorted(colors, key=lambda c: -counts[c]):
                if c not in bank:
                    bank.append(c)
            assignment[(tx, ty)] = (best[1], {})
            continue
        # No bank can take all the colors: pick the bank with the smallest remapping error, adding the most used
        # colors while there's room.
        best = None
        for b, bank in enumerate(banks):
            trial = list(bank)
            for c in sorted(colors, key=lambda c: -counts[c]):
                if c not in trial and len(trial) < 15:
                    trial.append(c)
            error = sum(counts[c] * min(_color_distance(c, k) for k in trial) for c in colors if c not in trial)
            if best is None or error < best[0]:
                best = (error, b, trial)
        _, b, trial = best
        banks[b] = trial
        remap = {c: min(trial, key=lambda k: _color_distance(c, k)) for c in colors if c not in trial}
        assignment[(tx, ty)] = (b, remap)

    if not banks:
        banks.append([])
    out = Image.new('P', (w, h), 0)
    opx = out.load()
    for (tx, ty, counts) in tiles:
        b, remap = assignment[(tx, ty)]
        bank = banks[b]
        for y in range(ty, ty + 8):
            for x in range(tx, tx + 8):
                c = color_at(x, y)
                if c is None:
                    continue
                c = remap.get(c, c)
                if c not in bank:
                    # A color added to the bank later by another tile can't be missing; remap defensively.
                    c = min(bank, key=lambda k: _color_distance(c, k))
                opx[x, y] = b * 16 + 1 + bank.index(c)

    pal = []
    for b in range(len(banks)):
        bank = banks[b] + [(0, 0, 0)] * (15 - len(banks[b]))
        pal.append(to15(bg_color) if b == 0 else (0, 0, 0))
        pal.extend(bank)
    flat = []
    for c in pal:
        flat.extend(c)
    flat.extend([0] * (768 - len(flat)))
    out.putpalette(flat)
    out.save(os.path.join(GFX, name + '.bmp'))
    _write_json(name, {'type': 'regular_bg', 'bpp_mode': 'bpp_4_manual', 'colors_count': len(banks) * 16})
    return len(banks)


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
    # Kaito in his new body: the street orphan (brown hair, sun-tanned, ragged tunic).
    hero = {
        (147, 147, 136): (244, 208, 180),   # skin
        (116, 102, 88): (216, 156, 136),    # skin shade
        (85, 84, 97): (120, 84, 60),        # hair
        (38, 50, 60): (150, 124, 92),       # tunic
        (12, 8, 22): OUTLINE,
        (112, 80, 58): (176, 96, 88),       # mouth / lips
        (76, 65, 56): (96, 64, 112),        # eye shade
        (240, 250, 255): (248, 248, 255),
    }
    img = Image.open(os.path.join(SRC, 'pebonius_portraits', 'portrait3.png')).convert('RGBA')
    img = stylize(img, color_map=hero)
    img = _hair_shine(img, (120, 84, 60), (184, 140, 100))
    # A smudge of dirt on the cheek.
    px = img.load()
    for (x, y) in ((44, 38), (45, 38), (45, 39)):
        if px[x, y][3]:
            px[x, y] = to15((200, 150, 128)) + (255,)
    save_sprite('portrait_hero', img)

    goddess = {
        (207, 182, 144): (255, 228, 208),   # skin
        (147, 147, 136): (236, 236, 248),   # hair -> silver (like her full body illustration)
        (116, 102, 88): (184, 184, 216),    # hair shade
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
    img = _hair_shine(img, (236, 236, 248), (255, 255, 255))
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

# Maps are built programmatically (big buildings are easier to place as rectangles than as ASCII art).
# Each map is a list of strings with one character per 16x16 cell, plus building rectangles for the town.
#
# Town legend:  W city wall   g gate pillar   = cobbles   _ dark alley cobbles   P plaza paving   . grass
#               , flowers     b barrel  x crate  k sacks  p planter  L lamp post  T/Y tree (2 wide)  S straw bed
#               B bench (2 wide)  F fountain (3x3)  M market stall (3x2)  @ start  C crystal  1-5 NPCs  > < warps
# Outskirts:    # forest  T/Y trees  b bush  r rock  ~ pond  = road  w ruin wall  G ruin gate  a,c,d,e,f,h spawns

MAP_W = 48
MAP_H = 32

NPC_SPRITES = ['npc_elder', 'npc_girl', 'npc_priestess', 'npc_merchant', 'npc_catgirl']
NPC_DEFS = {'1': (0, 0), '2': (1, 1), '3': (2, 2), '4': (3, 3), '5': (4, 4)}   # letter: (sprite, dialog)
SPAWN_DEFS = {'a': 0, 'c': 1, 'd': 2, 'e': 3, 'f': 4, 'h': 5}
TOWN_SOLID = set('Wgbxkp')
OUTSKIRTS_SOLID = set('W#gbrw~')


def _grid(fill):
    return [[fill] * MAP_W for _ in range(MAP_H)]


def _rect(g, x, y, w, h, c):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            g[yy][xx] = c


def town_layout():
    """Returns (ground rows, object rows)."""
    g = _grid('=')
    o = _grid(' ')
    _rect(g, 0, 0, MAP_W, 3, 'W')
    _rect(g, 0, 29, MAP_W, 3, 'W')
    _rect(g, 0, 0, 2, MAP_H, 'W')
    _rect(g, 46, 0, 2, MAP_H, 'W')
    # East gate to the outskirts.
    _rect(g, 46, 15, 2, 3, '=')
    o[14][46] = o[18][46] = 'g'
    for y in range(15, 18):
        o[y][47] = '>'
    # Plaza.
    _rect(g, 18, 11, 12, 9, 'P')
    o[13][22] = 'F'
    for (x, y) in ((18, 11), (29, 11), (18, 19), (29, 19)):
        o[y][x] = 'p'
    o[12][20] = 'L'
    o[12][27] = 'L'
    o[18][20] = 'B'
    o[11][25] = 'B'
    o[17][26] = 'C'
    # Alley between the south-west buildings.
    _rect(g, 9, 19, 3, 10, '_')
    o[27][9] = 'S'
    o[27][10] = '@'
    for (x, y, c) in ((11, 20, 'x'), (11, 21, 'x'), (9, 23, 'b'), (11, 25, 'k'), (9, 25, 'x'), (11, 28, 'b')):
        o[y][x] = c
    # Market corner south of the plaza.
    _rect(g, 18, 20, 12, 7, 'P')
    o[21][19] = 'M'
    o[25][22] = 'T'
    o[25][26] = 'Y'
    o[22][28] = 'L'
    # Flower beds and street decorations.
    for x in (2, 3, 4):
        g[12][x] = ','
    for (x, y, c) in ((17, 12, 'b'), (40, 13, 'x'), (44, 13, 'b'), (30, 13, 'L'), (12, 13, 'L'), (40, 27, 'k'),
                      (2, 27, 'x'), (2, 28, 'b')):
        o[y][x] = c
    # NPCs and their spots.
    o[12][8] = '1'
    o[15][19] = '2'
    o[12][37] = '3'
    o[23][20] = '4'
    o[16][43] = '5'
    return [''.join(r) for r in g], [''.join(r) for r in o]


TOWN_BUILDINGS = [
    # North row (fronts face the main street).
    dict(x=3, y=3, w=7, h=9, kind='house', style='cream_red', door=3, windows=(1, 3, 5), lit=((5, 0),)),
    dict(x=11, y=3, w=6, h=9, kind='house', style='white_blue', door=2, windows=(1, 4), sign='bed'),
    dict(x=31, y=3, w=9, h=9, kind='church'),
    dict(x=41, y=3, w=5, h=9, kind='house', style='blue_green', door=2, windows=(1, 3)),
    # South row, with a lane between them and the wall.
    dict(x=3, y=19, w=6, h=8, kind='house', style='pink_brown', door=2, windows=(1, 4), roof=2),
    dict(x=12, y=19, w=6, h=8, kind='house', style='stone_gray', door=3, windows=(1, 4), roof=2),
    dict(x=31, y=19, w=7, h=8, kind='house', style='cream_purple', door=3, windows=(1, 5), sign='potion', roof=2),
    dict(x=39, y=19, w=7, h=8, kind='house', style='cream_red', door=2, windows=(1, 4, 5), roof=2),
]


def outskirts_layout():
    g = _grid('.')
    rnd = random.Random(21)
    _rect(g, 0, 0, MAP_W, 2, '#')
    _rect(g, 0, 30, MAP_W, 2, '#')
    _rect(g, 46, 0, 2, MAP_H, '#')
    _rect(g, 0, 0, 2, MAP_H, 'W')
    _rect(g, 0, 15, 2, 3, '=')
    g[14][1] = g[18][1] = 'g'
    for y in range(15, 18):
        g[y][0] = '<'
    # Road east through the meadow into Whisperwood.
    _rect(g, 2, 15, 30, 2, '=')
    _rect(g, 30, 9, 2, 8, '=')
    _rect(g, 30, 9, 8, 2, '=')
    # Pond.
    _rect(g, 8, 22, 5, 3, '~')
    _rect(g, 9, 25, 3, 1, '~')
    # Dense forest patches in Whisperwood and along the edges.
    for (x, y, w, h) in ((34, 2, 4, 5), (44, 2, 2, 10), (32, 20, 5, 4), (40, 26, 6, 4), (2, 2, 5, 3),
                         (14, 27, 6, 3), (24, 2, 4, 2)):
        _rect(g, x, y, w, h, '#')
    # Ruins in the north-east with the golem in front of the gate.
    _rect(g, 38, 2, 6, 2, 'w')
    g[3][40] = g[3][41] = 'G'
    g[4][40] = 'h'
    g[6][36] = 'C'
    # Spawns.
    for (x, y, c) in ((10, 10, 'a'), (19, 21, 'a'), (22, 7, 'c'), (13, 20, 'a'), (25, 24, 'd'), (14, 6, 'd'),
                      (35, 13, 'e'), (41, 18, 'e'), (39, 8, 'f'), (37, 25, 'f')):
        g[y][x] = c
    # Flowers.
    for _ in range(40):
        x, y = rnd.randint(2, 28), rnd.randint(3, 28)
        if g[y][x] == '.':
            g[y][x] = ','

    # Trees: 2 cells wide, need the two rows above free for the canopy.
    def free(x, y):
        for yy in range(y - 2, y + 1):
            for xx in range(x - 1, x + 3):
                if not (0 <= xx < MAP_W and 0 <= yy < MAP_H) or g[yy][xx] not in '.,':
                    return False
        return True

    meadow_spots = [(5, 7), (12, 4), (18, 10), (8, 13), (22, 12), (4, 24), (15, 20), (21, 27), (26, 19), (27, 6),
                    (16, 25)]
    forest_spots = [(33, 15), (38, 15), (42, 14), (34, 19), (39, 22), (43, 21), (37, 28), (32, 26), (40, 10),
                    (35, 9)]
    for i, (x, y) in enumerate(meadow_spots + forest_spots):
        if free(x, y):
            g[y][x] = 'Y' if i % 4 == 3 and x < 30 else 'T'
            g[y][x + 1] = 't'
    for _ in range(18):
        x, y = rnd.randint(3, 44), rnd.randint(3, 28)
        if g[y][x] == '.' and all(g[y + dy][x + dx] in '.,' for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            g[y][x] = 'b' if rnd.random() < 0.6 else 'r'
    return [''.join(r) for r in g]


def _entities(layout):
    npcs, spawns, warps = [], [], []
    start = crystal = None
    for y, row in enumerate(layout):
        for x, c in enumerate(row):
            if c == '@':
                start = (x, y)
            elif c == 'C':
                crystal = (x, y)
            elif c in NPC_DEFS:
                npcs.append((x, y) + NPC_DEFS[c])
            elif c in SPAWN_DEFS:
                spawns.append((x, y, SPAWN_DEFS[c]))
    return npcs, spawns, start, crystal


def build_world():
    town_ground, town = town_layout()
    outskirts = outskirts_layout()
    maps = []

    m = art_world.render_town(town_ground, town, TOWN_BUILDINGS, TOWN_SOLID)
    save_regular_bg('town_map', m.base)
    save_regular_bg('town_overlay', m.overlay, bg_color=TRANSPARENT_KEY, max_banks=3)
    _check_tiles('town_map', m.base)
    _check_tiles('town_overlay', m.overlay)
    maps.append(('town', town, m.solid, [(47, 15, 1, 3, 1, 3, 16)]))

    m = art_world.render_outskirts(outskirts, OUTSKIRTS_SOLID)
    save_regular_bg('outskirts_map', m.base)
    save_regular_bg('outskirts_overlay', m.overlay, bg_color=TRANSPARENT_KEY, max_banks=3)
    _check_tiles('outskirts_map', m.base)
    _check_tiles('outskirts_overlay', m.overlay)
    maps.append(('outskirts', outskirts, m.solid, [(0, 15, 1, 3, 0, 45, 16)]))

    with open(os.path.join(INC, 'ik_map_data.h'), 'w') as f:
        f.write('// Generated by tools/gen_assets.py - do not edit.\n')
        f.write('#ifndef IK_MAP_DATA_H\n#define IK_MAP_DATA_H\n\n#include <cstdint>\n\nnamespace ik::map_data\n{\n')
        f.write('    struct npc_def { int x; int y; int sprite; int dialog; };\n')
        f.write('    struct spawn_def { int x; int y; int symbol; };\n')
        f.write('    // Stepping on the rectangle moves the hero to (target_x, target_y) in the target map (tiles).\n')
        f.write('    struct warp_def { int x; int y; int w; int h; int target_map; int target_x; int target_y; };\n\n')
        f.write('    constexpr int width = %d;\n    constexpr int height = %d;\n\n' % (MAP_W, MAP_H))
        spawn_base = 0
        defs = []
        start = None
        for (name, layout, solid, warps) in maps:
            npcs, spawns, map_start, crystal = _entities(layout)
            if map_start:
                start = (len(defs),) + map_start
            f.write('    constexpr uint8_t %s_solid[] = {\n' % name)
            for y in range(MAP_H):
                f.write('        ' + ','.join('1' if solid[y][x] else '0' for x in range(MAP_W)) + ',\n')
            f.write('    };\n\n')
            f.write('    constexpr npc_def %s_npcs[] = {\n' % name)
            for (x, y, spr, dlg) in npcs:
                f.write('        { %d, %d, %d, %d },  // %s\n' % (x, y, spr, dlg, NPC_SPRITES[spr]))
            if not npcs:
                f.write('        { -1, -1, 0, 0 },\n')
            f.write('    };\n\n')
            f.write('    constexpr spawn_def %s_spawns[] = {\n' % name)
            for sp in spawns:
                f.write('        { %d, %d, %d },\n' % sp)
            if not spawns:
                f.write('        { -1, -1, 0 },\n')
            f.write('    };\n\n')
            f.write('    constexpr warp_def %s_warps[] = {\n' % name)
            for w in warps:
                f.write('        { %d, %d, %d, %d, %d, %d, %d },\n' % w)
            f.write('    };\n\n')
            defs.append((name, len(npcs), len(spawns), spawn_base, len(warps), crystal or (-1, -1)))
            spawn_base += len(spawns)
        f.write('    struct map_def\n    {\n        const uint8_t* solid;\n        const npc_def* npcs;\n'
                '        int npcs_count;\n        const spawn_def* spawns;\n        int spawns_count;\n'
                '        int spawn_base;     // Index of the first spawn in game_state::enemy_alive.\n'
                '        const warp_def* warps;\n        int warps_count;\n        int crystal_x;\n'
                '        int crystal_y;\n    };\n\n')
        f.write('    constexpr map_def maps[] = {\n')
        for (name, n_npcs, n_spawns, base, n_warps, crystal) in defs:
            f.write('        { %s_solid, %s_npcs, %d, %s_spawns, %d, %d, %s_warps, %d, %d, %d },\n' %
                    (name, name, n_npcs, name, n_spawns, base, name, n_warps, crystal[0], crystal[1]))
        f.write('    };\n\n')
        f.write('    constexpr int maps_count = %d;\n' % len(defs))
        f.write('    constexpr int town = 0;\n    constexpr int outskirts = 1;\n')
        f.write('    constexpr int total_spawns = %d;\n' % spawn_base)
        f.write('    constexpr int start_map = %d;\n    constexpr int start_x = %d;\n    constexpr int start_y = %d;\n'
                % start)
        f.write('}\n\n#endif\n')
    return 0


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
    art_cutscenes.build(save_regular_bg, _check_tiles)
    flush_palette_groups()
    print('Assets generated.')


if __name__ == '__main__':
    sys.exit(main())
