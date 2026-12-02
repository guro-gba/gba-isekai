#!/usr/bin/env python3
"""
Isekai Chronicle asset pipeline.

Takes the free (CC0 / CC-BY) source art in assets_src/ and turns it into Butano-ready indexed BMPs in graphics/,
plus the generated world map data header in include/ik_map_data.h.

Every source goes through the same "anime style" pass so art from different artists looks like one game:

  * Line art: every dark outline pixel is replaced by one shared deep indigo line color.
  * Cel-shade grading: colors get more saturated, shadows are hue-shifted toward cool violet and highlights toward
    warm peach, like anime background paintings.
  * Everything is snapped to the GBA's 15-bit color space.
  * Battle sprites are scaled 2x and then get a fresh 1-pixel line art outline at 1x, which gives the thin, clean
    outline typical of anime sprites.
  * Portraits and the hero's sprite get hand-picked anime color schemes (peach skin, bright aqua goddess hair...).

Usage:  python3 tools/gen_assets.py          (needs Pillow; the outputs are committed, so building doesn't need it)
"""

import colorsys
import json
import math
import os
import random
import sys

from PIL import Image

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


TOWN = None
DUNGEON = None
CRITTERS = None


def town_tile(i):
    return TOWN.crop(((i % 12) * 16, (i // 12) * 16, (i % 12) * 16 + 16, (i // 12) * 16 + 16))


def dungeon_tile(i):
    return DUNGEON.crop(((i % 12) * 16, (i // 12) * 16, (i % 12) * 16 + 16, (i // 12) * 16 + 16))


def critter(x, y, w, h):
    return CRITTERS.crop((x, y, x + w, y + h))


# ---------------------------------------------------------------------------------------------------------------------
# Characters (marionline "Anime Style Walkabouts", CC0)
# ---------------------------------------------------------------------------------------------------------------------

# Frame order in the source strips: up, up, right, right, down, down, left, left (20x20 each).
# Output frame order: down0 down1 up0 up1 side0 side1 (side faces right; left is the horizontal flip).
def walkabout(name, color_map=None):
    src = Image.open(os.path.join(SRC, 'marionline_walkabouts', name + '.bmp'))
    src = src.convert('RGBA')
    px = src.load()
    for y in range(src.height):
        for x in range(src.width):
            if px[x, y][:3] == (0, 0, 0):
                px[x, y] = (0, 0, 0, 0)
    frames = [src.crop((i * 20, 0, i * 20 + 20, 20)) for i in range(8)]
    order = [4, 5, 0, 1, 2, 3]
    out = Image.new('RGBA', (32, 32 * len(order)), (0, 0, 0, 0))
    for k, i in enumerate(order):
        f = stylize(frames[i], outline_threshold=40, sat=1.2, color_map=color_map)
        out.alpha_composite(f, (6, k * 32 + 11))
    return out


HERO_COLORS = {
    # Hair: brown -> deep navy, like the hero's portrait.
    (71, 23, 71): (40, 32, 72), (120, 40, 120): (72, 72, 136), (46, 15, 46): OUTLINE,
    # School uniform -> navy gakuran with bright blue highlights.
    (27, 69, 174): (40, 56, 128), (14, 32, 89): (24, 32, 80),
    (237, 194, 162): (255, 216, 192), (225, 180, 148): (240, 184, 160), (246, 210, 182): (255, 232, 216),
}


def build_characters():
    save_sprite('hero_walk', walkabout('uniform', HERO_COLORS), height=32)
    npc_sources = [('npc_elder', 'with_hat'), ('npc_priestess', 'pink_bow'), ('npc_merchant', 'with_glasses'),
                   ('npc_girl', 'yellow_dress'), ('npc_catgirl', 'cat_girl')]
    for out_name, src_name in npc_sources:
        save_sprite(out_name, walkabout(src_name), height=32)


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

        # World symbol: 1x, frames 0,1,2,1 (walk cycle), stacked vertically in a 16x16 / 16x32 / 32x32 sprite.
        sw, sh = (16, 16) if (w, h) == (16, 16) else ((16, 32) if w == 16 else (32, 32))
        world = Image.new('RGBA', (sw, sh * 4), (0, 0, 0, 0))
        for k, i in enumerate((0, 1, 2, 1)):
            world.alpha_composite(frames[i], ((sw - w) // 2, k * sh + (sh - h)))
        save_sprite('sym_' + name, world, height=sh, group='sym_a' if 'slime' in name or name == 'myconid' else 'sym_b')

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
    # Goddess crystal (save point): Kenney dungeon gem tile recolored to a glowing pink/aqua crystal, 4 shine frames.
    gem = dungeon_tile(56)
    crystal_map = {}
    for c in set(gem.get_flattened_data() if hasattr(gem, 'get_flattened_data') else gem.getdata()):
        if c[3] and lum(c) >= 50:
            l = lum(c) / 255.0
            crystal_map[c[:3]] = (int(150 + 100 * l), int(110 + 140 * l), 255)
    base = stylize(gem, color_map=crystal_map)
    frames = Image.new('RGBA', (16, 64), (0, 0, 0, 0))
    for k in range(4):
        f = base.copy()
        fp = f.load()
        # Moving sparkle diagonal.
        for y in range(16):
            for x in range(16):
                if fp[x, y][3] and fp[x, y][:3] != to15(OUTLINE) and (x + y) // 2 == 3 + k * 2:
                    fp[x, y] = (255, 255, 255, 255)
        frames.alpha_composite(f, (0, k * 16))
    save_sprite('crystal', frames, height=16, group='misc')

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
#   w  well   n  sign   x  beehive   l  logs   r  barrel   t  target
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
    "##.......2..o.......T..............#.....T.....#",
    "##.k.........o..........b......T..##...........#",
    "##...........o..K......,...........#.....d...T.#",
    "##....w...C..o.............#.....T.....T.......#",
    "##.....1.....o.........c........T.......T......#",
    "##,...........o....3..........,...#............#",
    "##..xx.......o@.ooooo=========.....##......T...#",
    "##..FFFF.....oo.....o=========......#..#.......#",
    "##..........4.oo....o.....,......T.............#",
    "##...H.........oooooo........b......T.....e...##",
    "##..........5..t.....................#.........#",
    "##..Y.....,.......T.......a...........T........#",
    "##...........b..........,......T.........T.....#",
    "##.T...........m.........................#.....#",
    "##.....Y..........c...............T..........###",
    "##..,......T..........b.......,......d...T.....#",
    "##...Y.........s...............T..............##",
    "##.......T..............a.............T....T...#",
    "##..T........,.....T..........m......#.........#",
    "##........Y.............b.......T..............#",
    "##...T........T......T.........................#",
    "################################################",
    "################################################",
]

HOUSES = {
    # letter: (roof rows, wall rows) 3 tiles wide, 4 tall
    'h': [[52, 53, 54], [64, 65, 66], [72, 73, 75], [84, 86, 84]],
    'H': [[48, 49, 50], [60, 61, 62], [76, 77, 79], [88, 90, 88]],
    'k': [[52, 53, 55], [64, 65, 67], [84, 72, 74], [84, 87, 86]],
    'K': [[48, 50, 51], [60, 62, 63], [88, 76, 78], [88, 91, 90]],
}

SOLID_CHARS = set('#TYbFWwnxrltC')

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
    rnd = random.Random(1234)
    img = Image.new('RGBA', (MAP_W * 16, MAP_H * 16), (0, 0, 0, 0))
    solid = [[False] * MAP_W for _ in range(MAP_H)]

    def put(tile_img, tx, ty):
        img.alpha_composite(tile_img, (tx * 16, ty * 16))

    def ch(x, y):
        if 0 <= x < MAP_W and 0 <= y < MAP_H:
            return WORLD[y][x]
        return '#'

    grass_tiles = [town_tile(0)] * 6 + [town_tile(1)]
    # Ground layer.
    for y in range(MAP_H):
        for x in range(MAP_W):
            c = WORLD[y][x]
            if c == ',':
                put(town_tile(2), x, y)
            else:
                put(rnd.choice(grass_tiles), x, y)

    # Roads (dirt) with autotiling.
    for y in range(MAP_H):
        for x in range(MAP_W):
            if WORLD[y][x] == '=':
                n = ch(x, y - 1) == '='
                s = ch(x, y + 1) == '='
                w = ch(x - 1, y) == '=' or ch(x - 1, y) == 'o'
                e = ch(x + 1, y) == '='
                row = 1 if (n and s) else (0 if not n else 2)
                col = 1 if (w and e) else (0 if not w else 2)
                put(town_tile([12, 24, 36][row] + col), x, y)
            elif WORLD[y][x] in 'o@':
                if WORLD[y][x] == 'o':
                    put(town_tile(43), x, y)

    # Objects.
    for y in range(MAP_H):
        for x in range(MAP_W):
            c = WORLD[y][x]
            if c == '#':
                put(town_tile(rnd.choice([16, 16, 4, 28])), x, y)
            elif c == 'T':
                put(town_tile(16), x, y)
            elif c == 'Y':
                put(town_tile(15), x, y)
            elif c == 'b':
                put(town_tile(5), x, y)
            elif c == 'm':
                put(town_tile(29), x, y)
            elif c == 's':
                put(town_tile(17), x, y)
            elif c == 'F':
                left = ch(x - 1, y) == 'F'
                right = ch(x + 1, y) == 'F'
                put(town_tile(80 if not left else (82 if not right else 81)), x, y)
            elif c == 'W':
                put(town_tile(126), x, y)
            elif c == 'G':
                pass
            elif c == 'w':
                put(town_tile(104), x, y)
            elif c == 'n':
                put(town_tile(83), x, y)
            elif c == 'x':
                put(town_tile(94), x, y)
            elif c == 'l':
                put(town_tile(106), x, y)
            elif c == 'r':
                put(town_tile(107), x, y)
            elif c == 't':
                put(town_tile(95), x, y)
            if c in SOLID_CHARS:
                solid[y][x] = True

    # Ruin gate: two wide arch on the G cells (top row = arch, row above drawn as wall).
    for y in range(MAP_H):
        for x in range(MAP_W):
            if WORLD[y][x] == 'G' and ch(x - 1, y) != 'G':
                put(town_tile(111), x, y - 1)
                put(town_tile(112), x + 1, y - 1)
                put(town_tile(123), x, y)
                put(town_tile(124), x + 1, y)
                solid[y][x] = True
                solid[y][x + 1] = True

    # Houses.
    for y in range(MAP_H):
        for x in range(MAP_W):
            c = WORLD[y][x]
            if c in HOUSES:
                for r, row in enumerate(HOUSES[c]):
                    for k, t in enumerate(row):
                        put(town_tile(t), x + k, y + r)
                        solid[y + r][x + k] = True

    img = stylize(img, outline_threshold=70, sat=1.2)
    colors = save_regular_bg('world_map', img)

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

def _gradient(w, h, stops):
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                k = (t - t0) / max(1e-6, t1 - t0)
                # Ordered dithering between bands for a painted look.
                c = tuple(int(c0[j] + (c1[j] - c0[j]) * k) for j in range(3))
                break
        for x in range(w):
            d = ((x & 1) ^ (y & 1)) * 4
            px[x, y] = to15(tuple(min(255, v + d) for v in c)) + (255,)
    return img


def _cloud(img, cx, cy, r, color=(255, 255, 255), shade=(214, 220, 255)):
    px = img.load()
    blobs = [(cx, cy, r), (cx - r, cy + r // 3, r * 2 // 3), (cx + r, cy + r // 4, r * 3 // 4),
             (cx + r // 2, cy - r // 2, r * 2 // 3)]
    for y in range(img.height):
        for x in range(img.width):
            inside = False
            low = False
            for bx, by, br in blobs:
                if (x - bx) ** 2 + (y - by) ** 2 <= br * br:
                    inside = True
                    if y > by + br // 3:
                        low = True
            if inside:
                px[x, y] = (shade if low else color) + (255,)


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
    img = _gradient(w, 160, [(0, (120, 160, 255)), (0.55, (255, 184, 216)), (1.0, (255, 230, 200))])
    full = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    full.alpha_composite(img)
    img = full
    _cloud(img, 40, 46, 14)
    _cloud(img, 200, 30, 11)
    _cloud(img, 150, 70, 9)
    # Twin moons of the other world.
    px = img.load()
    for (mx, my, mr, col) in ((196, 72, 12, (255, 250, 230)), (220, 58, 6, (200, 224, 255))):
        for y in range(my - mr, my + mr + 1):
            for x in range(mx - mr, mx + mr + 1):
                if (x - mx) ** 2 + (y - my) ** 2 <= mr * mr:
                    px[x, y] = to15(col) + (255,)
    # Castle silhouette from the ruins tiles + forest line.
    layer = Image.new('RGBA', (w, 160), (0, 0, 0, 0))
    for i in range(0, 256, 16):
        layer.alpha_composite(town_tile(rnd_tree(i)), (i, 112))
        layer.alpha_composite(town_tile(16 if (i // 16) % 2 else 4), (i, 124))
    for i in range(0, 256, 16):
        layer.alpha_composite(town_tile(0 if (i // 16) % 3 else 2), (i, 144))
    layer = stylize(layer, outline_threshold=70, sat=1.2)
    img.alpha_composite(layer)
    _draw_logo_text(img, 'ISEKAI', 120, 10, 2, (255, 255, 255), (255, 168, 212))
    _draw_logo_text(img, 'CHRONICLE', 120, 48, 1, (255, 244, 176), (255, 156, 72))
    save_regular_bg('title_bg', img, bg_color=(24, 16, 48))


def rnd_tree(i):
    return [16, 4, 28, 15][(i * 7 // 16) % 4]


def build_battle_bgs():
    for name, sky, ground, trees, extra in (
            ('battle_meadow', [(0, (96, 168, 255)), (0.6, (180, 220, 255)), (1, (240, 248, 255))], [0, 0, 1, 2], [16, 4, 28], None),
            ('battle_forest', [(0, (64, 64, 160)), (0.6, (120, 120, 200)), (1, (200, 176, 220))], [0, 1, 1, 29], [16, 15, 4], 'ruins')):
        w, h = 256, 256
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        img.alpha_composite(_gradient(w, 64, sky), (0, 0))
        if name == 'battle_meadow':
            _cloud(img, 50, 30, 12)
            _cloud(img, 190, 22, 9)
        rnd = random.Random(99)
        layer = Image.new('RGBA', (w, 160), (0, 0, 0, 0))
        # Distant forest line (2 rows), then ground (grass 2x scale for depth).
        for y in range(56, 160, 32):
            for x in range(0, 256, 32):
                # Below the arena (behind the status window) keep the ground plain so it doesn't show through.
                tile = rnd.choice(ground) if y < 96 else 0
                layer.alpha_composite(scale(town_tile(tile), 2), (x, y))
        # Dirt arena patch where enemies stand.
        patch = Image.new('RGBA', (160, 32), (0, 0, 0, 0))
        tiles = [[12, 13, 13, 13, 13, 13, 13, 13, 13, 14], [36, 37, 37, 37, 37, 37, 37, 37, 37, 38]]
        for r, row in enumerate(tiles):
            for c, t in enumerate(row):
                patch.alpha_composite(town_tile(t), (c * 16, r * 16))
        layer.alpha_composite(scale(patch, 1), (40, 66))
        # Distant forest line on top of the ground's upper edge.
        if extra == 'ruins':
            for i, t in enumerate([126, 126, 111, 112, 126, 126]):
                layer.alpha_composite(town_tile(t), (80 + i * 16, 22))
        for i in range(0, 256, 16):
            layer.alpha_composite(town_tile(rnd.choice(trees)), (i, 32))
        for i in range(-8, 256, 16):
            layer.alpha_composite(town_tile(rnd.choice(trees)), (i, 42))
        layer = stylize(layer, outline_threshold=70, sat=1.2)
        img.alpha_composite(layer)
        save_regular_bg(name, img, bg_color=(24, 16, 48))


# ---------------------------------------------------------------------------------------------------------------------

def main():
    global TOWN, DUNGEON, CRITTERS
    os.makedirs(GFX, exist_ok=True)
    TOWN = load_sheet('kenney_tiny_town/Tilemap/tilemap_packed.png')
    DUNGEON = load_sheet('kenney_tiny_dungeon/Tilemap/tilemap_packed.png')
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
