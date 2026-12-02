"""
Original pixel art for Isekai Chronicle, drawn by code.

Everything here is made from scratch (no external images): the overworld characters and monsters (hand pixeled as
ASCII templates), the map tiles and props (procedural), the hero's battle sprite (a small "paper doll" renderer with
cel shading and line art) and the title / battle backgrounds.
"""

import math
import random

from PIL import Image, ImageDraw

OUTLINE = (40, 24, 64)


def to15(c):
    return tuple(min(255, (v >> 3) << 3 | (v >> 5)) for v in c[:3])


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


def shade(c, k=0.72, hue=(48, 32, 96)):
    """Anime style shadow: darker and pulled toward violet."""
    return mix(tuple(int(v * k) for v in c), hue, 0.18)


def light(c, k=0.35):
    return mix(c, (255, 248, 232), k)


def from_ascii(rows, palette):
    h = len(rows)
    w = max(len(r) for r in rows)
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in palette and palette[ch] is not None:
                px[x, y] = to15(palette[ch]) + (255,)
    return img


def outline_outside(img, color=OUTLINE):
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(img.height):
        for x in range(img.width):
            if src[x, y][3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < img.width and 0 <= ny < img.height and src[nx, ny][3]:
                        dst[x, y] = to15(color) + (255,)
                        break
    return out


# =====================================================================================================================
# Overworld characters (16x20 chibis, hand pixeled)
# =====================================================================================================================
#
#   O outline   H hair   j hair highlight   h hair shade   S skin   s skin shade   E eye   e eye shine   M mouth
#   C clothes   c clothes shade   A accent   W white   P legs   p legs shade   B shoes   G blush

CHIBI_DOWN = [
    "....OOOOOOOO....",
    "...OHHHHHHHHO...",
    "..OHHjjHHHHHHO..",
    ".OHHjHHHHHHHHhO.",
    ".OHHHHHHHHHHHhO.",
    ".OHHHHHHHHHHHhO.",
    ".OHHSHHHSHHSHhO.",
    ".OhSSSSSSSSSShO.",
    ".OhSEESSSSEESHO.",
    ".OhSEeSSSSEeShO.",
    "..OSGSSMMSSGSO..",
    "...OsSSSSSSsO...",
    "....OOCAACOO....",
    "...OCCCWWCCCO...",
    "..OSOCCAACCOSO..",
    "..OsOCCCCCcOsO..",
    "...OOPPPPPPOO...",
    "....OPPOOPPO....",
    "....OBBOOBBO....",
    "....OOOO.OOO....",
]

CHIBI_UP = [
    "....OOOOOOOO....",
    "...OHHHHHHHHO...",
    "..OHHHjjHHHHHO..",
    ".OHHHjHHHHHHHhO.",
    ".OHHHHHHHHHHHhO.",
    ".OHHHHHHHHHHHhO.",
    ".OHHHHHHHHHHHhO.",
    ".OhHHHHHHHHHHhO.",
    ".OhHHHHHHHHHhhO.",
    ".OhhHHHHHHHhhhO.",
    "..OhhhHHHHhhhO..",
    "...OOhhhhhhOO...",
    "....OOCCCCOO....",
    "...OCCCCCCCCO...",
    "..OSOCCCCCCOSO..",
    "..OsOCCCCCcOsO..",
    "...OOPPPPPPOO...",
    "....OPPOOPPO....",
    "....OBBOOBBO....",
    "....OOOO.OOO....",
]

CHIBI_SIDE = [
    ".....OOOOOO.....",
    "...OOHHHHHHO....",
    "..OHHHjjHHHHO...",
    ".OHHHjHHHHHHHO..",
    ".OHHHHHHHHHHHHO.",
    ".OhHHHHHHHHSHHO.",
    ".OhHHHHHHSSSSHO.",
    ".OhHHHHHSSSSSSO.",
    ".OhhHHHSSSSEESO.",
    ".OhhHHSSSSSEeSO.",
    "..OhhSSSSSGSSO..",
    "...OOssSSSSOO...",
    ".....OCCAO......",
    "....OCCCWCO.....",
    "....OCCCSSO.....",
    "....OCCCssO.....",
    "....OPPPPPO.....",
    "....OPPOPPO.....",
    "....OBBOBBBO....",
    "....OOOOOOOO....",
]

# Leg rows (16..19) for the walking frames.
LEGS_FRONT = {
    'stand': ["...OOPPPPPPOO...", "....OPPOOPPO....", "....OBBOOBBO....", "....OOOO.OOO...."],
    'step_a': ["...OOPPPPPPOO...", "....OPPOOPPO....", "....OBBOOPPO....", "....OOOOOBBO...."],
    'step_b': ["...OOPPPPPPOO...", "....OPPOOPPO....", "....OPPOOBBO....", "....OBBOOOOO...."],
}

LEGS_SIDE = {
    'stand': ["....OPPPPPO.....", "....OPPOPPO.....", "....OBBOBBBO....", "....OOOOOOOO...."],
    'step_a': ["....OPPPPPO.....", "...OPPOOOPPO....", "..OBBO...OBBBO..", "..OOOO...OOOOO.."],
    'step_b': ["....OPPPPPO.....", "....OPPPPPO.....", "....OBBBBBO.....", "....OOOOOOO....."],
}

# Arm swing for walking frames (rows 14..15), front/back views.
ARMS_FRONT = {
    'stand': None,
    'step_a': ["..OSOCCAACCO....", "..OsOCCCCCcOSO.."],
    'step_b': ["....OCCAACCOSO..", "..OSOCCCCCcOsO.."],
}


def _apply_rows(template, start, rows):
    out = list(template)
    for i, r in enumerate(rows):
        out[start + i] = r
    return out


def _overlay(img, rows, palette, ox=0, oy=0):
    ov = from_ascii(rows, palette)
    img.alpha_composite(ov, (ox, oy))
    return img


class Look:
    def __init__(self, hair, skin, clothes, accent, legs, shoes, eye=(48, 40, 96), white=(248, 248, 255),
                 blush=None, hair_light=None):
        self.hair = hair
        self.skin = skin
        self.clothes = clothes
        self.accent = accent
        self.legs = legs
        self.shoes = shoes
        self.eye = eye
        self.white = white
        self.blush = blush
        self.hair_light = hair_light

    def palette(self):
        return {
            'O': OUTLINE, 'H': self.hair, 'j': self.hair_light or light(self.hair, 0.45), 'h': shade(self.hair),
            'S': self.skin, 's': shade(self.skin, 0.86), 'E': self.eye, 'e': (255, 255, 255),
            'M': shade(self.skin, 0.6), 'C': self.clothes, 'c': shade(self.clothes), 'A': self.accent,
            'W': self.white, 'P': self.legs, 'p': shade(self.legs), 'B': self.shoes,
            'G': self.blush or mix(self.skin, (255, 128, 144), 0.35),
        }


def chibi_frame(look, direction, step, extras=None):
    """Returns a 16x20 RGBA frame. direction: down / up / side (facing right)."""
    if direction == 'down':
        rows = _apply_rows(CHIBI_DOWN, 16, LEGS_FRONT[step])
        if ARMS_FRONT[step]:
            rows = _apply_rows(rows, 14, ARMS_FRONT[step])
    elif direction == 'up':
        rows = _apply_rows(CHIBI_UP, 16, LEGS_FRONT[step])
        if ARMS_FRONT[step]:
            rows = _apply_rows(rows, 14, [r.replace('A', 'C') for r in ARMS_FRONT[step]])
    else:
        rows = _apply_rows(CHIBI_SIDE, 16, LEGS_SIDE[step])
    img = from_ascii(rows, look.palette())
    for extra in extras or []:
        extra(img, direction, look)
    # Step frames bob up one pixel for a bouncy anime walk.
    if step != 'stand':
        bob = Image.new('RGBA', img.size, (0, 0, 0, 0))
        bob.alpha_composite(img.crop((0, 1, 16, 20)), (0, 0))
        bob.alpha_composite(img.crop((0, 19, 16, 20)), (0, 19))
        img = bob
    return img


def chibi_sheet(look, extras=None, lying=False):
    """32x32 frames: down (stand, step_a, step_b), up (...), side (...). Feet on row 30.
    With lying=True a 10th frame shows the character lying on their back (head to the left)."""
    frames = 10 if lying else 9
    sheet = Image.new('RGBA', (32, 32 * frames), (0, 0, 0, 0))
    k = 0
    for direction in ('down', 'up', 'side'):
        for step in ('stand', 'step_a', 'step_b'):
            frame = chibi_frame(look, direction, step, extras)
            sheet.alpha_composite(frame, (8, k * 32 + 11))
            k += 1
    if lying:
        frame = chibi_frame(look, 'down', 'stand', extras).rotate(90, expand=True)
        sheet.alpha_composite(frame, (6, k * 32 + 14))
    return sheet


# --- Accessories ----------------------------------------------------------------------------------------------------

def extra_scarf(img, direction, look):
    """Hero's red scarf (the isekai protagonist's one fantasy item)."""
    red = {'R': (224, 56, 72), 'r': (160, 32, 72), 'O': OUTLINE}
    if direction == 'down':
        _overlay(img, ["....ORRRRO......", "....OrRRrO......"], red, 2, 11)
    elif direction == 'up':
        _overlay(img, ["ORRRRRRO", ".ORRrRO.", "..ORrO..", "...Or..."], red, 4, 11)
    else:
        _overlay(img, ["ORRRO", "OrRRO", "Orr.."], red, 3, 11)


def extra_patches(img, direction, look):
    """Patches and a messy cowlick for the orphan."""
    pal = {'O': OUTLINE, 'P': (144, 112, 160), 'Q': (112, 144, 112), 'H': look.hair}
    if direction == 'down':
        _overlay(img, ["PP", "PP"], pal, 9, 14)
        _overlay(img, ["Q"], pal, 6, 16)
    elif direction == 'up':
        _overlay(img, ["QQ", "QQ"], pal, 5, 13)
    else:
        _overlay(img, ["PP"], pal, 6, 14)
    _overlay(img, [".O.", "OHO"], pal, 6, -1 + 1) if direction != 'side' else None


def extra_beard(img, direction, look):
    if direction == 'down':
        _overlay(img, ["OWWWWWWO", "OWWWWWWO", ".OWWWWO.", "..OWWO.."], {'O': OUTLINE, 'W': look.hair}, 4, 10)
    elif direction == 'side':
        _overlay(img, ["OWWWO", "OWWO.", ".OO.."], {'O': OUTLINE, 'W': look.hair}, 9, 10)


def extra_cat_ears(img, direction, look):
    pal = {'O': OUTLINE, 'H': look.hair, 'k': (255, 176, 200)}
    if direction == 'side':
        _overlay(img, ["..O...", ".OHO..", "OHkHO."], pal, 4, -1 + 1)
    else:
        _overlay(img, ["O.......O", "HO.....OH", "kHO...OHk"], pal, 1, 0)
        _overlay(img, ["O.......O", "HO.....OH", "kHO...OHk"], pal, 6, 0)


def extra_bow(img, direction, look):
    pal = {'O': OUTLINE, 'K': (255, 112, 168), 'k': (200, 64, 128)}
    if direction == 'side':
        _overlay(img, ["OKO", "OkO"], pal, 2, 2)
    else:
        _overlay(img, ["OKKOKKO", "OkKOKkO", ".OO.OO."], pal, 8 if direction == 'down' else 5, 0)


def extra_hat(img, direction, look):
    pal = {'O': OUTLINE, 'T': (96, 72, 160), 't': (64, 48, 112), 'Y': (255, 208, 96)}
    rows = ["....OOOO....",
            "...OTTTTO...",
            "..OTTTTTTO..",
            "..OYYYYYYO..",
            "OOTTTTTTTTOO",
            "OttttttttttO",
            ".OOOOOOOOOO."]
    _overlay(img, rows, pal, 2, -3 + 3)


def extra_goblin_ears(img, direction, look):
    pal = {'O': OUTLINE, 'S': look.skin, 's': shade(look.skin)}
    if direction == 'side':
        _overlay(img, ["OO..", "OSSO", ".OsO"], pal, 3, 6)
    else:
        _overlay(img, ["OO", "OSO", "OsO"], pal, 0, 6)
        _overlay(img, [".OO", "OSO", "OsO"], pal, 13, 6)


def extra_skull_face(img, direction, look):
    if direction == 'down':
        _overlay(img, ["OOO..OOO", "OOO..OOO", "...OO...", "OWOWOWOW"],
                 {'O': (24, 16, 40), 'W': (240, 240, 232)}, 4, 7)


# --- Character looks ---------------------------------------------------------------------------------------------------

SKIN = (255, 220, 196)

LOOKS = {
    # Kaito after his reincarnation: a scruffy street orphan in a patched tunic.
    'hero_walk': (Look((136, 92, 64), (244, 204, 176), (184, 164, 128), (120, 92, 64), (112, 96, 88), (88, 72, 64),
                       eye=(72, 120, 200), hair_light=(184, 136, 96)), [extra_patches]),
    'npc_elder': (Look((232, 232, 240), (240, 200, 176), (136, 88, 160), (255, 208, 96), (96, 64, 120),
                       (96, 64, 48)), [extra_beard]),
    'npc_priestess': (Look((255, 168, 200), SKIN, (248, 248, 255), (96, 160, 255), (232, 232, 248),
                           (96, 160, 255), eye=(64, 136, 232)), [extra_bow]),
    'npc_merchant': (Look((152, 96, 56), (248, 208, 176), (64, 160, 96), (232, 200, 136), (96, 72, 56),
                          (80, 56, 40), eye=(72, 112, 64)), [extra_hat]),
    'npc_girl': (Look((255, 152, 72), SKIN, (255, 208, 80), (255, 255, 255), (255, 184, 64), (200, 80, 64),
                      eye=(64, 136, 88)), []),
    'npc_catgirl': (Look((184, 152, 248), SKIN, (64, 64, 96), (255, 120, 168), (48, 48, 72), (48, 40, 64),
                         eye=(200, 120, 32)), [extra_cat_ears]),
}


def build_characters(save_sprite):
    for name, (look, extras) in LOOKS.items():
        save_sprite(name, chibi_sheet(look, extras, lying=name == 'hero_walk'), height=32)


# =====================================================================================================================
# Overworld monster symbols
# =====================================================================================================================

SLIME = [
    "................",
    "................",
    "................",
    "................",
    "......OOOO......",
    "....OOjjCCOO....",
    "...OCjjCCCCCO...",
    "..OCjCCCCCCCCO..",
    "..OCCCCCCCCCCO..",
    ".OCCCEECCEECCcO.",
    ".OCCCEeCCEeCCcO.",
    ".OCCGCCCCCCGCcO.",
    ".OcCCCCMMCCCccO.",
    "..OcccccccccccO.",
    "...OOOOOOOOOOO..",
    "................",
]

MUSHROOM = [
    "................",
    ".....OOOOOO.....",
    "...OOCCWWCCOO...",
    "..OCCCWWCCCCCO..",
    ".OCWWCCCCCWWCcO.",
    ".OCWWCCCCCWWCcO.",
    ".OCCCCCWWCCCccO.",
    "..OOccccccccOO..",
    "....OSSSSSSO....",
    "....OSESSESO....",
    "....OSESSESO....",
    "....OSSMMSsO....",
    "...OOsSSSSsOO...",
    "..OSSO.OO.OSSO..",
    "..OOO......OOO..",
    "................",
]


def _squash(img):
    """Squash frame: one pixel shorter and one wider each side."""
    bbox = img.getbbox()
    content = img.crop(bbox)
    w, h = content.size
    squashed = content.resize((w + 2, h - 1), Image.NEAREST)
    out = Image.new('RGBA', img.size, (0, 0, 0, 0))
    out.alpha_composite(squashed, (bbox[0] - 1, bbox[3] - (h - 1)))
    return out


def _hop(img, dy):
    out = Image.new('RGBA', img.size, (0, 0, 0, 0))
    out.alpha_composite(img, (0, -dy))
    return out


def slime_frames(main):
    pal = {'O': OUTLINE, 'C': main, 'c': shade(main), 'j': (255, 255, 255), 'E': (24, 24, 48),
           'e': (255, 255, 255), 'M': shade(main, 0.5), 'G': mix(main, (255, 160, 200), 0.5)}
    base = from_ascii(SLIME, pal)
    return [base, _squash(base), base, _hop(base, 2)]


def mushroom_frames():
    pal = {'O': OUTLINE, 'C': (232, 64, 80), 'c': shade((232, 64, 80)), 'W': (255, 248, 240),
           'S': (255, 232, 200), 's': (224, 184, 160), 'E': (40, 24, 64), 'M': (200, 96, 96)}
    base = from_ascii(MUSHROOM, pal)
    return [base, _squash(base), base, _hop(base, 1)]


def chibi_monster_frames(look, extras):
    frames = []
    for step in ('stand', 'step_a', 'stand', 'step_b'):
        f = chibi_frame(look, 'down', step, extras)
        canvas = Image.new('RGBA', (16, 32), (0, 0, 0, 0))
        canvas.alpha_composite(f, (0, 11))
        frames.append(canvas)
    return frames


def golem_frames():
    """32x32 stone golem with glowing eyes, drawn with the doll renderer."""
    frames = []
    for k in range(4):
        d = Doll(32, 32)
        bob = 1 if k in (1, 3) else 0
        stone = (152, 152, 176)
        d.ellipse((3, 14 + bob, 11, 26 + bob), stone)          # left arm
        d.ellipse((21, 14 + bob, 29, 26 + bob), stone)         # right arm
        d.rect((10, 24, 14, 31), shade(stone, 0.85))            # legs
        d.rect((18, 24, 22, 31), shade(stone, 0.85))
        d.ellipse((7, 10 + bob, 25, 27 + bob), stone)          # body
        d.ellipse((11, 3 + bob, 21, 13 + bob), stone)          # head
        d.rect((13, 7 + bob, 19, 9 + bob), (32, 24, 48))        # visor
        img = d.render()
        px = img.load()
        glow = (96, 255, 160) if k % 2 == 0 else (160, 255, 208)
        px[14, 8 + bob] = to15(glow) + (255,)
        px[17, 8 + bob] = to15(glow) + (255,)
        # Moss.
        for (x, y) in ((9, 14), (10, 13), (22, 17), (12, 4), (13, 4)):
            if px[x, y + bob][3]:
                px[x, y + bob] = to15((112, 184, 96)) + (255,)
        frames.append(img)
    return frames


GOBLIN = (Look((48, 96, 40), (128, 200, 88), (136, 96, 56), (200, 168, 96), (96, 72, 48), (72, 48, 40),
               eye=(224, 48, 48)), [extra_goblin_ears])
SKELETON = (Look((232, 232, 220), (232, 232, 220), (200, 200, 196), (160, 160, 168), (216, 216, 208),
                 (160, 160, 168), eye=(24, 16, 40)), [extra_skull_face])


def build_symbols(save_sprite):
    def stack(frames, w, h):
        sheet = Image.new('RGBA', (w, h * len(frames)), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            sheet.alpha_composite(f, (0, i * h))
        return sheet

    save_sprite('sym_slime_blue', stack(slime_frames((72, 152, 248)), 16, 16), height=16, group='sym_a')
    save_sprite('sym_slime_red', stack(slime_frames((248, 96, 80)), 16, 16), height=16, group='sym_a')
    save_sprite('sym_myconid', stack(mushroom_frames(), 16, 16), height=16, group='sym_a')
    save_sprite('sym_goblin', stack(chibi_monster_frames(*GOBLIN), 16, 32), height=32, group='sym_b')
    save_sprite('sym_skeleton', stack(chibi_monster_frames(*SKELETON), 16, 32), height=32, group='sym_b')
    save_sprite('sym_golem', stack(golem_frames(), 32, 32), height=32, group='sym_c')


# =====================================================================================================================
# Doll renderer: flat shapes -> cel shading -> line art
# =====================================================================================================================

class Doll:
    """Draw parts back to front with simple shapes; render() adds cel shading and outlines."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.parts = []

    def _part(self, base, draw, light_k=0.3, shadow=True):
        mask = Image.new('L', (self.w, self.h), 0)
        draw(ImageDraw.Draw(mask))
        self.parts.append((mask, base, light_k, shadow))

    def ellipse(self, box, color, **kw):
        self._part(color, lambda d: d.ellipse(box, fill=255), **kw)

    def rect(self, box, color, **kw):
        self._part(color, lambda d: d.rectangle(box, fill=255), **kw)

    def poly(self, points, color, **kw):
        self._part(color, lambda d: d.polygon(points, fill=255), **kw)

    def limb(self, a, b, width, color, **kw):
        def draw(d):
            d.line([a, b], fill=255, width=width)
            r = width / 2.0
            for (x, y) in (a, b):
                d.ellipse((x - r + 0.5, y - r + 0.5, x + r - 0.5, y + r - 0.5), fill=255)
        self._part(color, draw, **kw)

    def lines(self, points, width, color, **kw):
        def draw(d):
            d.line(points, fill=255, width=width, joint='curve')
        self._part(color, draw, **kw)

    def render(self, inner_lines=True):
        w, h = self.w, self.h
        out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        opx = out.load()
        label = [[-1] * w for _ in range(h)]
        for index, (mask, base, light_k, shadow) in enumerate(self.parts):
            m = mask.load()

            def inside(x, y):
                return 0 <= x < w and 0 <= y < h and m[x, y] > 0

            bbox = mask.getbbox()
            if not bbox:
                continue
            for y in range(bbox[1], bbox[3]):
                for x in range(bbox[0], bbox[2]):
                    if not m[x, y]:
                        continue
                    c = base
                    if shadow and (not inside(x + 2, y) or not inside(x, y + 2) or not inside(x + 1, y + 1)):
                        c = shade(base)
                    elif light_k and (not inside(x - 1, y) or not inside(x, y - 1)):
                        c = light(base, light_k)
                    opx[x, y] = to15(c) + (255,)
                    label[y][x] = index
        if inner_lines:
            edges = []
            for y in range(h):
                for x in range(w):
                    i = label[y][x]
                    if i < 0:
                        continue
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < w and 0 <= ny < h:
                            j = label[ny][nx]
                            if 0 <= j < i and self.parts[j][1] != self.parts[i][1]:
                                edges.append((x, y))
                                break
            for (x, y) in edges:
                opx[x, y] = to15(OUTLINE) + (255,)
        return outline_outside(out)


# =====================================================================================================================
# Hero battle sprite (Golden Sun style: seen from behind, facing the enemies at the upper right)
# =====================================================================================================================

# Orphan Kaito: brown hair, patched beige tunic and a tattered brown shawl.
HAIR = (136, 92, 64)
HAIR_L = (184, 136, 96)
JACKET = (184, 164, 128)
PANTS = (112, 96, 88)
SHOES = (88, 72, 64)
SCARF = (150, 110, 84)

HERO_POSES = ['idle0', 'idle1', 'run0', 'run1', 'windup', 'punch', 'kick', 'block', 'hurt', 'victory', 'item',
              'dodge']


def _fist(d, p):
    d.ellipse((p[0] - 3, p[1] - 3, p[0] + 2, p[1] + 2), SKIN)


def hero_pose(pose):
    """64x64 frame of unarmed Kaito seen from behind, feet around y=60, facing the enemies at the upper right."""
    d = Doll(64, 64)
    lean = {'run0': 4, 'run1': 4, 'windup': -2, 'punch': 6, 'kick': -3, 'hurt': -4, 'dodge': -6}.get(pose, 0)
    breathe = 1 if pose == 'idle1' else 0
    cx = 30 + (-8 if pose == 'dodge' else 0)
    hip_y = 42
    shoulder = (cx + lean, 27 + breathe)
    head_c = (cx + lean + 1, 17 + breathe)
    far_shoulder = (shoulder[0] - 8, shoulder[1] + 2)
    near_shoulder = (shoulder[0] + 8, shoulder[1] + 2)

    # Legs.
    if pose in ('run0', 'punch'):
        legs = [((cx - 3, hip_y), (cx - 9, 58)), ((cx + 4, hip_y), (cx + 12, 54))]
    elif pose == 'run1':
        legs = [((cx - 3, hip_y), (cx + 2, 59)), ((cx + 4, hip_y), (cx - 4, 55))]
    elif pose == 'kick':
        legs = [((cx - 3, hip_y), (cx - 6, 59)), ((cx + 4, hip_y), (cx + 22, 34))]
    elif pose in ('hurt', 'dodge'):
        legs = [((cx - 3, hip_y), (cx - 10, 59)), ((cx + 4, hip_y), (cx + 7, 59))]
    elif pose == 'block':
        legs = [((cx - 4, hip_y), (cx - 9, 59)), ((cx + 4, hip_y), (cx + 9, 59))]
    else:
        legs = [((cx - 4, hip_y), (cx - 7, 59)), ((cx + 4, hip_y), (cx + 8, 59))]

    for (a, b) in legs:
        d.limb(a, b, 6, PANTS)
    for (a, b) in legs:
        d.ellipse((b[0] - 4, b[1] - 2, b[0] + 3, b[1] + 3), SHOES)

    # Far (left) arm: drawn before the body when it reaches forward / away from the camera.
    far_hand = {
        'idle0': (cx + lean + 2, 25), 'idle1': (cx + lean + 2, 26), 'windup': (cx + lean + 2, 24),
        'punch': (cx + lean - 2, 30), 'kick': (cx + lean - 12, 26), 'block': (cx + lean + 4, 16),
        'run0': (cx + lean - 6, 38), 'run1': (cx + lean + 2, 30), 'hurt': (cx + lean - 13, 30),
        'victory': (cx + lean - 10, 38), 'item': (cx + lean - 10, 38), 'dodge': (cx + lean - 14, 30),
    }[pose]
    far_in_front = pose in ('idle0', 'idle1', 'windup', 'block', 'run1')
    if far_in_front:
        d.limb(far_shoulder, far_hand, 5, JACKET)
        _fist(d, far_hand)

    # Punching arm reaches far forward (away from the camera), so it is drawn behind the torso.
    if pose == 'punch':
        hand = (cx + lean + 16, 12)
        d.limb(near_shoulder, hand, 5, JACKET)
        _fist(d, hand)

    # Torso and scarf.
    d.poly([(shoulder[0] - 10, shoulder[1]), (shoulder[0] + 10, shoulder[1]),
            (cx + 9 + lean // 2, hip_y + 4), (cx - 9 + lean // 2, hip_y + 4)], JACKET)
    flow = 2 if pose in ('idle1', 'run1', 'punch', 'dodge') else 0
    d.poly([(shoulder[0] - 6, shoulder[1] - 2), (shoulder[0] + 6, shoulder[1] - 2),
            (shoulder[0] + 4, shoulder[1] + 3), (shoulder[0] - 6, shoulder[1] + 3)], SCARF)
    d.poly([(shoulder[0] - 4, shoulder[1] + 1), (shoulder[0] - 1, shoulder[1] + 2),
            (shoulder[0] - 10 - flow, shoulder[1] + 16), (shoulder[0] - 15 - flow, shoulder[1] + 14)], SCARF)

    if not far_in_front:
        d.limb(far_shoulder, far_hand, 5, JACKET)
        _fist(d, far_hand)

    # Head.
    d.ellipse((head_c[0] - 2, head_c[1] - 3, head_c[0] + 9, head_c[1] + 8), SKIN)
    d.ellipse((head_c[0] - 10, head_c[1] - 10, head_c[0] + 8, head_c[1] + 8), HAIR, light_k=0.0)
    for (ox, oy, tx, ty) in ((-9, -2, -14, -6), (-6, -8, -9, -15), (1, -10, 2, -16), (6, -6, 11, -10),
                             (-8, 4, -12, 8)):
        d.poly([(head_c[0] + ox - 2, head_c[1] + oy), (head_c[0] + ox + 3, head_c[1] + oy + 1),
                (head_c[0] + tx, head_c[1] + ty)], HAIR, light_k=0.0)

    # Near (right) arm, closest to the camera.
    near_hand = {
        'idle0': (cx + lean + 14, 28), 'idle1': (cx + lean + 14, 29), 'windup': (cx + lean + 14, 40),
        'kick': (cx + lean + 16, 26), 'block': (cx + lean + 12, 18), 'run0': (cx + lean + 14, 30),
        'run1': (cx + lean + 14, 38), 'hurt': (cx + lean + 16, 22), 'victory': (cx + lean + 12, 4),
        'item': (cx + lean + 6, 14), 'dodge': (cx + lean + 12, 36),
    }.get(pose)
    if near_hand:
        d.limb(near_shoulder, near_hand, 5, JACKET)
        _fist(d, near_hand)
    if pose == 'item':
        # A small potion bottle in hand.
        d.rect((near_hand[0] - 1, near_hand[1] - 9, near_hand[0] + 2, near_hand[1] - 3), (255, 112, 144))
        d.rect((near_hand[0], near_hand[1] - 11, near_hand[0] + 1, near_hand[1] - 10), (176, 128, 96))

    img = d.render()
    if pose == 'block':
        # Guard sparkle on the crossed forearms.
        px = img.load()
        for (x, y) in ((cx + lean + 8, 14), (cx + lean + 10, 12)):
            px[x, y] = to15((255, 255, 255)) + (255,)
    return img


def build_hero_battle(save_sprite):
    sheet = Image.new('RGBA', (64, 64 * len(HERO_POSES)), (0, 0, 0, 0))
    for i, pose in enumerate(HERO_POSES):
        sheet.alpha_composite(hero_pose(pose), (0, i * 64))
    save_sprite('hero_battle', sheet, height=64)


# =====================================================================================================================
# Save crystal
# =====================================================================================================================

def build_crystal(save_sprite):
    frames = Image.new('RGBA', (16, 16 * 4), (0, 0, 0, 0))
    pink = (255, 136, 200)
    aqua = (120, 224, 255)
    rows = [
        ".......O........",
        "......OjO.......",
        ".....OjAAO......",
        "....OjAAaAO.....",
        "...OjAAAaaAO....",
        "..OjjAAAaaPPO...",
        "..OjAAAaaPPPO...",
        "..OAAAAaaPPpO...",
        "...OAAAaPPpO....",
        "....OAAaPpO.....",
        ".....OAaPO......",
        "......OpO.......",
        ".......O........",
    ]
    for k in range(4):
        pal = {'O': OUTLINE, 'j': (255, 255, 255), 'A': aqua, 'a': shade(aqua, 0.85), 'P': pink,
               'p': shade(pink, 0.8)}
        img = from_ascii(rows, pal)
        px = img.load()
        # Glint travelling down the left facet.
        gy = 2 + k * 2
        for dx in range(2):
            x, y = 4 + dx + (gy - 2) // 3, gy
            if px[x, y][3] and px[x, y][:3] != to15(OUTLINE):
                px[x, y] = (255, 255, 255, 255)
        frames.alpha_composite(img, (1, k * 16 + 2))
    save_sprite('crystal', frames, height=16, group='misc')


# =====================================================================================================================
# World map: tiles, props and houses (rendered for the whole map, aligned to the 16x16 grid)
# =====================================================================================================================

GRASS = (120, 204, 104)
GRASS_D = (80, 160, 96)
GRASS_L = (176, 232, 128)
DIRT = (236, 196, 136)
DIRT_D = (196, 140, 104)
DIRT_L = (252, 224, 176)
WATER = (88, 168, 248)
WATER_D = (56, 112, 216)
WATER_L = (192, 236, 255)
STONE = (196, 192, 216)
STONE_D = (136, 128, 168)
WOOD = (176, 112, 72)
WOOD_D = (120, 72, 56)


def _put(px, x, y, c):
    px[x, y] = to15(c) + (255,)


def grass_cell(img, x0, y0, variant):
    px = img.load()
    for y in range(16):
        for x in range(16):
            _put(px, x0 + x, y0 + y, GRASS)
    blades = [[(3, 4), (11, 10)], [(7, 2), (2, 11), (12, 6)], [(5, 8)], [(10, 3), (4, 13)]][variant % 4]
    for (bx, by) in blades:
        _put(px, x0 + bx, y0 + by, GRASS_D)
        _put(px, x0 + bx + 2, y0 + by, GRASS_D)
        _put(px, x0 + bx + 1, y0 + by - 1, GRASS_D)
        _put(px, x0 + bx + 1, y0 + by - 2, GRASS_L)


def flower_cell(img, x0, y0, variant):
    grass_cell(img, x0, y0, 2)
    px = img.load()
    colors = [(255, 255, 255), (255, 160, 200), (255, 224, 96)]
    for i, (fx, fy) in enumerate(((4, 5), (11, 11), (12, 3))):
        c = colors[(i + variant) % 3]
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            _put(px, x0 + fx + dx, y0 + fy + dy, c)
        _put(px, x0 + fx, y0 + fy, (255, 200, 64) if c != (255, 224, 96) else (255, 128, 64))


def area_mask(cells_set, w, h, radius=5):
    """Pixel mask for a set of cells with rounded convex corners."""
    def cell(cx, cy):
        return (cx, cy) in cells_set

    mask = set()
    for (cx, cy) in cells_set:
        for y in range(16):
            for x in range(16):
                gx, gy = cx * 16 + x, cy * 16 + y
                # Rounded convex corners.
                corner = None
                if x < radius and y < radius and not cell(cx - 1, cy) and not cell(cx, cy - 1):
                    corner = (radius, radius)
                elif x >= 16 - radius and y < radius and not cell(cx + 1, cy) and not cell(cx, cy - 1):
                    corner = (15 - radius, radius)
                elif x < radius and y >= 16 - radius and not cell(cx - 1, cy) and not cell(cx, cy + 1):
                    corner = (radius, 15 - radius)
                elif x >= 16 - radius and y >= 16 - radius and not cell(cx + 1, cy) and not cell(cx, cy + 1):
                    corner = (15 - radius, 15 - radius)
                if corner and (x - corner[0]) ** 2 + (y - corner[1]) ** 2 > radius * radius:
                    continue
                mask.add((gx, gy))
    return mask


def paint_area(img, mask, base, rim, inner_rim, texture=None, outer_shadow=None):
    px = img.load()
    for (x, y) in mask:
        c = base
        n = [(x + dx, y + dy) in mask for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        if not all(n):
            c = rim
        elif not all((x + dx, y + dy) in mask for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))):
            c = inner_rim
        elif texture:
            c = texture(x, y) or base
        _put(px, x, y, c)
    if outer_shadow:
        for (x, y) in mask:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (x + dx, y + dy)
                if p not in mask and 0 <= p[0] < img.width and 0 <= p[1] < img.height:
                    _put(px, p[0], p[1], outer_shadow)


def dirt_texture(x, y):
    lx, ly = x % 16, y % 16
    if (lx, ly) in ((3, 4), (11, 9), (7, 13)):
        return DIRT_D
    if (lx, ly) in ((4, 4), (12, 9), (8, 13)):
        return DIRT_L
    return None


def water_texture(x, y):
    lx, ly = x % 32, y % 16
    if ly in (4,) and 4 <= lx <= 9 or ly == 11 and 18 <= lx <= 24:
        return WATER_L
    return None


def cobble_cell(img, x0, y0):
    px = img.load()
    for y in range(16):
        for x in range(16):
            _put(px, x0 + x, y0 + y, (176, 168, 184))
    stones = [(0, 0, 7, 6), (9, 0, 15, 7), (1, 8, 8, 15), (10, 9, 15, 15)]
    for (ax, ay, bx, by) in stones:
        for y in range(ay, by + 1):
            for x in range(ax, bx + 1):
                corner = (x in (ax, bx)) and (y in (ay, by))
                if corner:
                    continue
                c = STONE
                if x == bx or y == by:
                    c = STONE_D
                elif x == ax or y == ay:
                    c = light(STONE, 0.5)
                _put(px, x0 + x, y0 + y, c)


def tree_image(kind):
    """16x24 tree: trunk in the bottom cell, canopy reaching 8px into the cell above."""
    d = Doll(16, 24)
    canopy = {'green': (88, 184, 96), 'autumn': (248, 160, 72), 'dark': (64, 148, 104)}[kind]
    d.rect((6, 16, 9, 22), WOOD)
    d.ellipse((0, 4, 15, 18), canopy, light_k=0.0)
    d.ellipse((2, 1, 13, 12), canopy)
    img = d.render(inner_lines=False)
    px = img.load()
    # Leaf highlights.
    for (x, y) in ((5, 4), (6, 4), (4, 5), (9, 8), (10, 8), (3, 11)):
        if px[x, y][3] and px[x, y][:3] != to15(OUTLINE):
            _put(px, x, y, light(canopy, 0.55))
    return img


def bush_image():
    d = Doll(16, 16)
    d.ellipse((1, 5, 14, 15), (96, 192, 104))
    d.ellipse((4, 3, 11, 10), (96, 192, 104))
    img = d.render(inner_lines=False)
    px = img.load()
    for (x, y) in ((5, 7), (10, 9)):
        _put(px, x, y, (255, 160, 200))
    return img


def small_mushrooms_image():
    pal = {'O': OUTLINE, 'R': (232, 72, 88), 'W': (255, 248, 240), 'S': (240, 224, 200)}
    return from_ascii([
        "................",
        "................",
        "................",
        "................",
        "...OOOO.........",
        "..ORWRRO........",
        ".ORRRRWRO.......",
        ".OOOOOOOO..OOO..",
        "...OSSO...ORWRO.",
        "...OSSO..ORRRRRO",
        "...OSSO..OOOOOOO",
        "...OOOO....OSO..",
        "...........OSO..",
        "...........OOO..",
        "................",
        "................"], pal)


def sprout_image():
    pal = {'O': OUTLINE, 'G': (120, 216, 104), 'g': (72, 160, 88)}
    return from_ascii([
        "................",
        "................",
        "................",
        "................",
        "................",
        "......OO..OO....",
        ".....OGGOOGGO...",
        ".....OgGGGGgO...",
        "......OOgGOO....",
        "........OgO.....",
        "........OgO.....",
        "........OOO.....",
        "................",
        "................",
        "................",
        "................"], pal)


def fence_image(left, right):
    img = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
    d = Doll(16, 16)
    x0 = 0 if left else 2
    x1 = 15 if right else 13
    d.rect((x0, 6, x1, 7), WOOD)
    d.rect((x0, 10, x1, 11), WOOD)
    if not left:
        d.rect((2, 3, 4, 14), WOOD)
    if not right:
        d.rect((11, 3, 13, 14), WOOD)
    if left and right:
        d.rect((7, 3, 9, 14), WOOD)
    img.alpha_composite(d.render(inner_lines=False))
    return img


def well_image():
    d = Doll(16, 16)
    d.ellipse((1, 4, 14, 15), STONE)
    d.ellipse((4, 6, 11, 12), WATER_D, light_k=0.0)
    d.rect((2, 0, 3, 8), WOOD)
    d.rect((12, 0, 13, 8), WOOD)
    d.rect((1, 0, 14, 1), (200, 80, 72))
    return d.render(inner_lines=False)


def barrel_image():
    d = Doll(16, 16)
    d.ellipse((3, 2, 12, 15), WOOD)
    d.rect((3, 5, 12, 6), (152, 144, 168))
    d.rect((3, 11, 12, 12), (152, 144, 168))
    return d.render()


def logs_image():
    d = Doll(16, 16)
    for (x, y) in ((1, 8), (8, 8), (4, 2)):
        d.ellipse((x, y, x + 7, y + 7), WOOD)
        d.ellipse((x + 2, y + 2, x + 5, y + 5), (232, 184, 128), shadow=False)
    return d.render()


def crate_image():
    d = Doll(16, 16)
    d.rect((2, 3, 13, 14), (208, 152, 96))
    d.rect((2, 3, 13, 4), WOOD)
    d.limb((3, 5), (12, 13), 2, WOOD, shadow=False)
    return d.render()


def dummy_image():
    d = Doll(16, 16)
    d.rect((7, 6, 8, 15), WOOD)
    d.rect((2, 7, 13, 8), WOOD)
    d.ellipse((4, 0, 11, 7), (240, 208, 120))
    d.ellipse((5, 8, 10, 13), (240, 208, 120))
    img = d.render()
    px = img.load()
    _put(px, 6, 3, (200, 64, 64))
    _put(px, 9, 3, (200, 64, 64))
    return img


def ruin_wall_cell(img, x0, y0, top):
    px = img.load()
    for y in range(16):
        for x in range(16):
            row = y // 4
            off = 4 if row % 2 else 0
            edge_y = y % 4 == 3
            edge_x = (x + off) % 8 == 7
            c = STONE_D if (edge_y or edge_x) else STONE
            if (x + off) % 8 == 0 and not edge_y:
                c = light(STONE, 0.4)
            if top and y < 2:
                c = light(STONE, 0.5) if y == 0 else STONE
            _put(px, x0 + x, y0 + y, c)
    # Moss.
    for (x, y) in ((3, 14), (4, 13), (4, 14), (12, 2), (13, 3)):
        _put(px, x0 + x, y0 + y, (112, 184, 96))


def gate_image():
    """32x32 ruined arch: top cell row is the arch, bottom row the dark doorway."""
    img = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    for cy in range(2):
        for cx in range(2):
            ruin_wall_cell(img, cx * 16, cy * 16, cy == 0)
    px = img.load()
    for y in range(32):
        for x in range(32):
            dx = x - 15.5
            inside = y >= 12 and abs(dx) <= 9 or (y >= 4 and dx * dx + (y - 12) ** 2 <= 81)
            if inside:
                _put(px, x, y, (24, 16, 48) if y > 6 else (48, 32, 80))
            elif y >= 3 and dx * dx + (y - 12) ** 2 <= 121 and y < 30:
                _put(px, x, y, OUTLINE if dx * dx + (y - 12) ** 2 <= 100 else light(STONE, 0.4))
    return img


HOUSE_STYLES = {
    'h': ((232, 88, 96), (255, 240, 216), 'center'),
    'H': ((96, 128, 232), (240, 240, 255), 'left'),
    'k': ((112, 184, 112), (248, 224, 184), 'right'),
    'K': ((176, 112, 216), (255, 236, 232), 'center'),
}


def house_image(style):
    roof, wall, door_pos = HOUSE_STYLES[style]
    w, h = 48, 64
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    px = img.load()
    roof_h = 30
    # Walls.
    for y in range(roof_h, h - 1):
        for x in range(1, w - 1):
            c = wall
            if x in (1, 2, w - 3, w - 2) or y in (roof_h, roof_h + 1):
                c = WOOD
            elif y >= h - 4:
                c = STONE_D if (x // 4 + y) % 2 else STONE
            _put(px, x, y, c)
    # Roof: shingle rows, ridge on top, dark eave at the bottom.
    for y in range(0, roof_h):
        inset = max(0, 3 - y)
        for x in range(inset, w - inset):
            row = y // 5
            c = roof
            if y % 5 == 4:
                c = shade(roof)
            elif (x + (3 if row % 2 else 0)) % 6 == 0:
                c = shade(roof, 0.85)
            elif y % 5 == 0:
                c = light(roof, 0.25)
            if y < 3:
                c = light(roof, 0.4)
            if y >= roof_h - 2:
                c = shade(roof, 0.6)
            _put(px, x, y, c)
    # Chimney.
    for y in range(0, 10):
        for x in range(36, 42):
            _put(px, x, y, STONE_D if x in (36, 41) else STONE)
    # Door.
    door_x = {'center': 19, 'left': 6, 'right': 32}[door_pos]
    for y in range(h - 18, h - 3):
        for x in range(door_x, door_x + 10):
            c = WOOD if x not in (door_x, door_x + 9) and y != h - 18 else WOOD_D
            if x == door_x + 7 and y == h - 10:
                c = (255, 216, 96)
            _put(px, x, y, c)
    # Windows (skip the one where the door is).
    for wx in (6, 19, 32):
        if abs(wx - door_x) < 10:
            continue
        for y in range(roof_h + 6, roof_h + 16):
            for x in range(wx, wx + 10):
                edge = x in (wx, wx + 9) or y in (roof_h + 6, roof_h + 15)
                cross = x == wx + 4 or y == roof_h + 10
                c = WOOD_D if edge else (WOOD if cross else (168, 216, 255))
                if not edge and not cross and (x - wx) + (y - roof_h - 6) < 5:
                    c = (232, 248, 255)
                _put(px, x, y, c)
        # Flower box.
        for x in range(wx, wx + 10):
            _put(px, x, roof_h + 16, WOOD_D)
            _put(px, x, roof_h + 17, (255, 144, 192) if x % 2 else (120, 204, 104))
    return outline_outside(img)


def render_world(world, houses_letters, solid_chars):
    """Returns (base image, overlay image, solid grid)."""
    mh = len(world)
    mw = len(world[0])
    W, H = mw * 16, mh * 16
    base = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    overlay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    solid = [[False] * mw for _ in range(mh)]
    rnd = random.Random(42)

    def ch(x, y):
        if 0 <= x < mw and 0 <= y < mh:
            return world[y][x]
        return '#'

    # Ground.
    for y in range(mh):
        for x in range(mw):
            if world[y][x] == ',':
                flower_cell(base, x * 16, y * 16, rnd.randint(0, 2))
            else:
                grass_cell(base, x * 16, y * 16, rnd.choice([0, 0, 0, 1, 2, 3]))

    # Roads and water.
    road = {(x, y) for y in range(mh) for x in range(mw) if world[y][x] == '='}
    paint_area(base, area_mask(road, W, H), DIRT, DIRT_D, DIRT, dirt_texture, outer_shadow=GRASS_D)
    water = {(x, y) for y in range(mh) for x in range(mw) if world[y][x] == '~'}
    if water:
        paint_area(base, area_mask(water, W, H, radius=6), WATER, OUTLINE, WATER_D, water_texture,
                   outer_shadow=GRASS_L)

    for y in range(mh):
        for x in range(mw):
            if world[y][x] in 'o@':
                cobble_cell(base, x * 16, y * 16)

    trees = {'#': tree_image('dark'), 'T': tree_image('green'), 'Y': tree_image('autumn')}
    props = {'b': bush_image(), 'm': small_mushrooms_image(), 's': sprout_image(), 'w': well_image(),
             'r': barrel_image(), 'l': logs_image(), 'x': crate_image(), 't': dummy_image()}

    for y in range(mh):
        for x in range(mw):
            c = world[y][x]
            if c in trees:
                t = trees[c]
                base.alpha_composite(t.crop((0, 8, 16, 24)), (x * 16, y * 16))
                if y > 0:
                    overlay.alpha_composite(t.crop((0, 0, 16, 8)), (x * 16, y * 16 - 8))
            elif c in props:
                base.alpha_composite(props[c], (x * 16, y * 16))
            elif c == 'F':
                base.alpha_composite(fence_image(ch(x - 1, y) == 'F', ch(x + 1, y) == 'F'), (x * 16, y * 16))
            elif c == 'W':
                ruin_wall_cell(base, x * 16, y * 16, ch(x, y - 1) != 'W')
            if c in solid_chars or c == '~':
                solid[y][x] = True

    for y in range(mh):
        for x in range(mw):
            if world[y][x] == 'G' and ch(x - 1, y) != 'G':
                base.alpha_composite(gate_image(), (x * 16, y * 16 - 16))
                solid[y][x] = solid[y][x + 1] = True
            if world[y][x] in houses_letters:
                base.alpha_composite(house_image(world[y][x]), (x * 16, y * 16))
                for r in range(4):
                    for k in range(3):
                        solid[y + r][x + k] = True
    return base, overlay, solid


# =====================================================================================================================
# Backgrounds
# =====================================================================================================================

def gradient(w, h, stops):
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = stops[-1][1]
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                c = mix(c0, c1, (t - t0) / max(1e-6, t1 - t0))
                break
        for x in range(w):
            d = ((x & 1) ^ (y & 1)) * 4
            px[x, y] = to15(tuple(min(255, v + d) for v in c)) + (255,)
    return img


def cloud(img, cx, cy, r, color=(255, 255, 255), shadow=(216, 220, 255)):
    px = img.load()
    blobs = [(cx, cy, r), (cx - r, cy + r // 3, r * 2 // 3), (cx + r, cy + r // 4, r * 3 // 4),
             (cx + r // 2, cy - r // 2, r * 2 // 3)]
    for y in range(max(0, cy - 2 * r), min(img.height, cy + 2 * r)):
        for x in range(max(0, cx - 3 * r), min(img.width, cx + 3 * r)):
            inside = False
            low = False
            for bx, by, br in blobs:
                if (x - bx) ** 2 + (y - by) ** 2 <= br * br:
                    inside = True
                    if y > by + br // 3:
                        low = True
            if inside:
                _put(px, x, y, shadow if low else color)


def ridge(img, y_base, amp, color, seed, period=1.0, top_color=None):
    """Mountain / forest silhouette band."""
    px = img.load()
    rnd = random.Random(seed)
    phases = [rnd.random() * 6.28 for _ in range(3)]
    w = img.width
    for x in range(w):
        t = x / w * 6.2832
        hgt = (math.sin(t * 2 * period + phases[0]) * 0.5 + math.sin(t * 5 * period + phases[1]) * 0.3 +
               math.sin(t * 11 * period + phases[2]) * 0.2)
        top = int(y_base - amp * (0.5 + 0.5 * hgt))
        for y in range(max(0, top), img.height):
            c = color
            if top_color and y <= top + 1:
                c = top_color
            _put(px, x, y, c)


def bumpy_treeline(img, y_base, size, color, seed):
    px = img.load()
    rnd = random.Random(seed)
    x = -size
    while x < img.width + size:
        r = size + rnd.randint(-2, 2)
        cy = y_base - rnd.randint(0, size // 2)
        for yy in range(cy - r, img.height):
            for xx in range(x - r, x + r + 1):
                if 0 <= xx < img.width and 0 <= yy < img.height:
                    if yy >= cy or (xx - x) ** 2 + (yy - cy) ** 2 <= r * r:
                        hl = (xx - x) ** 2 + (yy - cy + r // 2) ** 2 <= (r // 2) ** 2 and yy < cy
                        _put(px, xx, yy, light(color, 0.18) if hl else color)
        x += size + rnd.randint(0, size // 2)


def battle_background(kind):
    """512x256 Golden Sun style battlefield: sky, distant scenery and an elliptical arena."""
    w, h = 512, 256
    if kind == 'meadow':
        sky = [(0, (104, 168, 255)), (0.55, (184, 216, 255)), (1.0, (248, 236, 248))]
        mountain, mountain_top = (168, 168, 224), (232, 232, 255)
        trees = (72, 152, 104)
        ground, ground_alt = (128, 204, 104), (116, 192, 100)
        arena, arena_rim = (236, 204, 144), (200, 156, 112)
    else:
        sky = [(0, (56, 48, 128)), (0.6, (136, 104, 192)), (1.0, (232, 168, 200))]
        mountain, mountain_top = (96, 80, 152), (136, 120, 192)
        trees = (40, 96, 88)
        ground, ground_alt = (80, 152, 96), (72, 140, 92)
        arena, arena_rim = (176, 168, 200), (120, 112, 160)
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    img.alpha_composite(gradient(w, 96, sky), (0, 0))
    if kind == 'meadow':
        cloud(img, 90, 22, 10)
        cloud(img, 300, 14, 8)
        cloud(img, 430, 30, 11)
    else:
        px = img.load()
        rnd = random.Random(5)
        for _ in range(40):
            x, y = rnd.randint(0, w - 1), rnd.randint(0, 50)
            _put(px, x, y, (255, 255, 224))
        # Moon.
        for y in range(6, 30):
            for x in range(380, 404):
                if (x - 392) ** 2 + (y - 18) ** 2 <= 121 and (x - 397) ** 2 + (y - 15) ** 2 > 81:
                    _put(px, x, y, (255, 244, 200))
    ridge(img, 62, 30, mountain, 3 if kind == 'meadow' else 8, top_color=mountain_top)
    bumpy_treeline(img, 78, 9, trees, 11)
    if kind == 'forest':
        # Ruined pillars among the trees.
        px = img.load()
        for px0 in (120, 150, 352, 384):
            for y in range(46, 90):
                for x in range(px0, px0 + 12):
                    c = STONE_D if x in (px0, px0 + 11) or y % 10 == 0 else (152, 144, 184)
                    _put(px, x, y, c)
            for x in range(px0 - 2, px0 + 14):
                for y in range(42, 46):
                    _put(px, x, y, (152, 144, 184))
    # Ground with perspective bands (thicker toward the viewer).
    px = img.load()
    y = 86
    band = 3
    alt = False
    while y < h:
        for yy in range(y, min(h, y + band)):
            for x in range(w):
                _put(px, x, yy, ground_alt if alt else ground)
        y += band
        band += 2
        alt = not alt
    # Grass tufts in rows (perspective spacing).
    for row, (gy, step) in enumerate(((96, 48), (112, 40), (136, 32), (170, 24))):
        for gx in range(row * 7, w, step):
            for dx, dy in ((0, 0), (2, 0), (1, -1), (1, -2)):
                if 0 <= gx + dx < w:
                    _put(px, gx + dx, gy + dy, shade(ground, 0.75))
    # Arena: ellipse centered under the action, with a rim and a soft shadow.
    acx, acy, arx, ary = 260, 120, 170, 38
    for yy in range(acy - ary - 3, acy + ary + 4):
        for xx in range(acx - arx - 4, acx + arx + 5):
            if not (0 <= xx < w and 0 <= yy < h):
                continue
            d = ((xx - acx) / arx) ** 2 + ((yy - acy) / ary) ** 2
            if d <= 1.0:
                c = arena
                if d > 0.86:
                    c = arena_rim
                elif yy < acy - ary * 0.55 and d > 0.6:
                    c = light(arena, 0.2)
                elif kind == 'forest' and d < 0.8:
                    # Concentric rings of an old stone summoning circle.
                    ring = int(math.sqrt(d) * 10)
                    if ring % 3 == 0 and abs(math.sqrt(d) * 10 - ring) < 0.25:
                        c = (200, 176, 255)
                    elif ring % 2 == 0:
                        c = shade(arena, 0.92)
                _put(px, xx, yy, c)
            elif d <= 1.12 and yy > acy:
                _put(px, xx, yy, shade(ground, 0.8))
    # Pebbles on the arena.
    for (x, y) in ((180, 104), (330, 132), (230, 146), (370, 108), (150, 130)):
        for dx in range(3):
            _put(px, x + dx, y, light(arena_rim, 0.2))
            _put(px, x + dx, y + 1, arena_rim)
    return img


def title_scenery(img):
    """Draws trees and grass along the bottom of the title screen."""
    green = tree_image('green')
    autumn = tree_image('autumn')
    big_green = green.resize((32, 48), Image.NEAREST)
    big_autumn = autumn.resize((32, 48), Image.NEAREST)
    for i, x in enumerate(range(-8, 256, 24)):
        t = big_autumn if i % 3 == 1 else big_green
        img.alpha_composite(t, (x, 100 + (i % 2) * 6))
    for x in range(0, 256, 16):
        grass_cell(img, x, 144, x // 16)
        flower_cell(img, x, 144, x // 16) if (x // 16) % 3 == 0 else None
