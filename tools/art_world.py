"""
Big-scale overworld art: the town of Haruna and its outskirts.

Buildings, props and trees are drawn close to the characters' scale (a 16x20 character is about door height).
Everything is aligned to the 8x8 tile grid and built from periodic textures, so the GBA's 1024-tile limit per
background is respected even with large, detailed buildings.
"""

import math
import random

from PIL import Image

from pixelart import (OUTLINE, Doll, _put, area_mask, flower_cell, grass_cell, light, mix, outline_outside, paint_area,
                      shade, to15, GRASS, GRASS_D, GRASS_L, DIRT, DIRT_D, dirt_texture, WOOD, WOOD_D, STONE, STONE_D,
                      WATER, WATER_D, WATER_L, ruin_wall_cell, gate_image)

COBBLE = (196, 188, 204)
COBBLE_D = (148, 140, 172)
COBBLE_L = (226, 220, 234)
MORTAR = (116, 108, 144)
WALL_STONE = (176, 168, 196)
WALL_STONE_D = (128, 120, 160)
LEAF = (72, 160, 96)
LEAF_D = (48, 116, 88)
LEAF_L = (128, 208, 120)


def _px(img):
    return img.load()


# ---------------------------------------------------------------------------------------------------------------------
# Ground
# ---------------------------------------------------------------------------------------------------------------------

def cobble_cell(img, x0, y0, dark=False):
    """16x16 street cobbles: two rows of staggered stones."""
    px = _px(img)
    base, d, l, m = COBBLE, COBBLE_D, COBBLE_L, MORTAR
    if dark:
        base, d, l, m = shade(COBBLE, 0.82), shade(COBBLE_D, 0.82), shade(COBBLE_L, 0.86), shade(MORTAR, 0.8)
    for y in range(16):
        for x in range(16):
            row = y // 8
            lx = (x + (4 if row else 0)) % 8
            ly = y % 8
            if ly == 7 or lx == 7:
                c = m
            elif ly == 0 or lx == 0:
                c = l
            elif ly == 6 or lx == 6:
                c = d
            else:
                c = base
            _put(px, x0 + x, y0 + y, c)
    if dark:
        # Grime and a crack.
        for (x, y) in ((3, 3), (4, 3), (11, 12)):
            _put(px, x0 + x, y0 + y, shade(COBBLE_D, 0.7))


def plaza_cell(img, x0, y0):
    """Large square paving stones for the plaza."""
    px = _px(img)
    for y in range(16):
        for x in range(16):
            if x == 15 or y == 15:
                c = MORTAR
            elif x == 0 or y == 0:
                c = (236, 228, 228)
            elif x == 14 or y == 14:
                c = (184, 176, 192)
            else:
                c = (216, 208, 212)
            _put(px, x0 + x, y0 + y, c)


def forest_texture(x, y):
    """Dense canopy seen from above: overlapping leaf clumps (32x32 period)."""
    lx, ly = x % 32, y % 32
    best = None
    for (cx, cy) in ((8, 8), (24, 8), (16, 22), (0, 22), (32, 22), (8, 38), (24, -6)):
        d = (lx - cx) ** 2 + (ly - cy) ** 2
        if d <= 100 and (best is None or d < best[0]):
            best = (d, cx, cy)
    if not best:
        return LEAF_D
    d, cx, cy = best
    if (lx - cx + 3) ** 2 + (ly - cy + 3) ** 2 <= 12:
        return LEAF_L
    if d >= 72:
        return LEAF_D
    return LEAF


# ---------------------------------------------------------------------------------------------------------------------
# Buildings
# ---------------------------------------------------------------------------------------------------------------------

BUILDING_STYLES = {
    'cream_red': ((255, 240, 216), (224, 80, 88)),
    'white_blue': ((244, 244, 255), (88, 120, 224)),
    'pink_brown': ((255, 220, 224), (168, 104, 72)),
    'blue_green': ((216, 232, 255), (96, 168, 112)),
    'cream_purple': ((255, 236, 220), (160, 104, 200)),
    'stone_gray': ((208, 204, 220), (120, 112, 152)),
}


def _window(px, x0, y0, lit=False):
    """16x24 window with shutters' frame, cross mullion and a flower box."""
    glass = (255, 232, 160) if lit else (160, 208, 248)
    for y in range(24):
        for x in range(16):
            c = None
            if y < 2 or x < 2 or x > 13 or (16 <= y < 18):
                c = WOOD_D
            elif y < 16:
                c = glass
                if x in (7, 8) or y == 8:
                    c = WOOD
                elif (x - 2) + (y - 2) < 4 or (x - 9) + (y - 9) in (0, 1):
                    c = (240, 252, 255) if not lit else (255, 248, 216)
            elif y < 24:
                if y == 23:
                    c = WOOD_D
                elif y == 18:
                    c = (120, 200, 104)
                else:
                    c = (255, 136, 176) if (x + y) % 3 == 0 else (88, 176, 96)
                    if x < 1 or x > 14:
                        c = WOOD_D
            if c:
                _put(px, x0 + x, y0 + y, c)


def _door(px, x0, y0, color=WOOD, height=32):
    """16 wide wooden door with an arched top."""
    for y in range(height):
        for x in range(16):
            arch = y < 4 and (x - 7.5) ** 2 + (y - 4) ** 2 > 64
            if arch:
                continue
            c = color
            if x in (0, 15) or y == 0 or (y < 4 and (x - 7.5) ** 2 + (y - 4) ** 2 > 49):
                c = WOOD_D
            elif x % 4 == 3:
                c = shade(color, 0.8)
            if (x, y) in ((11, height // 2), (11, height // 2 + 1)):
                c = (255, 216, 96)
            if y in (8, height - 8) and 1 <= x <= 5:
                c = (96, 88, 112)
            _put(px, x0 + x, y0 + y, c)


def _sign(px, x0, y0, icon):
    """16x16 hanging shop sign."""
    for y in range(16):
        for x in range(16):
            c = None
            if y < 3 and x in (3, 12):
                c = (96, 88, 112)
            elif 3 <= y < 15 and 1 <= x <= 14:
                c = (232, 192, 128)
                if y in (3, 14) or x in (1, 14):
                    c = WOOD_D
            if c:
                _put(px, x0 + x, y0 + y, c)
    if icon == 'potion':
        for (x, y) in ((7, 5), (8, 5), (7, 6), (8, 6)):
            _put(px, x0 + x, y0 + y, (176, 128, 96))
        for y in range(7, 13):
            for x in range(5, 11):
                if (x - 7.5) ** 2 + (y - 10) ** 2 <= 9:
                    _put(px, x0 + x, y0 + y, (248, 88, 120) if y > 8 else (255, 176, 200))
    elif icon == 'bed':
        for y in range(8, 12):
            for x in range(3, 13):
                _put(px, x0 + x, y0 + y, (96, 136, 232) if y > 8 else (255, 255, 255))
        for (x, y) in ((3, 6), (3, 7), (12, 12), (3, 12)):
            _put(px, x0 + x, y0 + y, WOOD_D)


def building_image(w, h, style, door_col=None, window_cols=(), roof_rows=3, sign=None, lit=(), chimney=True):
    """A two-storey timber house front, w x h tiles. Roof on top, facade below."""
    wall, roof = BUILDING_STYLES[style]
    W, H = w * 16, h * 16
    roof_h = roof_rows * 16
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = _px(img)

    # Roof: shingle bands, ridge cap, eave beam.
    for y in range(roof_h):
        band = y // 8
        for x in range(W):
            ly = y % 8
            c = roof
            if ly == 0:
                c = light(roof, 0.22)
            elif ly >= 6:
                c = shade(roof, 0.82)
            elif (x + (4 if band % 2 else 0)) % 8 == 0:
                c = shade(roof, 0.86)
            if y < 4:
                c = shade(roof, 0.7) if y in (0, 3) else light(roof, 0.35)
            if y >= roof_h - 4:
                c = WOOD_D if y < roof_h - 1 else shade(WOOD_D, 0.7)
            _put(px, x, y, c)
    if chimney:
        cx = W - 32
        for y in range(0, 16):
            for x in range(cx, cx + 8):
                c = STONE if x not in (cx, cx + 7) else STONE_D
                if y < 2:
                    c = STONE_D
                _put(px, x, y, c)

    # Facade: plaster with timber frame, stone foundation.
    for y in range(roof_h, H):
        fy = y - roof_h
        for x in range(W):
            c = wall
            if x < 4 or x >= W - 4 or x % 32 in (0, 1):
                c = WOOD
            if fy % 48 < 3:
                c = WOOD if fy % 48 else WOOD_D
            if (x * 7 + fy * 13) % 97 == 0:
                c = shade(wall, 0.94)
            if y >= H - 8:
                c = STONE_D if (y == H - 8 or (x + (4 if y >= H - 4 else 0)) % 16 == 0) else STONE
            _put(px, x, y, c)

    floors = (h - roof_rows) * 16 // 48
    for col in window_cols:
        for floor in range(floors):
            wy = roof_h + floor * 48 + 8
            if wy + 24 > H - 8:
                continue
            if col == door_col and floor == floors - 1:
                continue
            _window(px, col * 16, wy, lit=(col, floor) in lit)

    if door_col is not None:
        _door(px, door_col * 16, H - 32)
        if sign:
            _sign(px, door_col * 16 + 16 if door_col * 16 + 32 <= W else door_col * 16 - 16, H - 48, sign)
    return outline_outside_rect(img)


def side_wall_image(w, h, style):
    """Plain side wall of a building (alleys)."""
    wall, roof = BUILDING_STYLES[style]
    W, H = w * 16, h * 16
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = _px(img)
    for y in range(H):
        for x in range(W):
            c = shade(wall, 0.9)
            if y < 16:
                c = shade(roof, 0.8) if y % 8 < 6 else shade(roof, 0.62)
            elif x % 32 in (0, 1) or (y - 16) % 48 < 3:
                c = shade(WOOD, 0.85)
            elif y >= H - 8:
                c = STONE_D if (x + (4 if y >= H - 4 else 0)) % 16 == 0 or y == H - 8 else shade(STONE, 0.9)
            _put(px, x, y, c)
    return outline_outside_rect(img)


def outline_outside_rect(img):
    """Draws the outline on the image's own border (buildings fill their whole rectangle)."""
    px = _px(img)
    w, h = img.size
    for y in range(h):
        for x in range(w):
            if px[x, y][3] and (x in (0, w - 1) or y in (0, h - 1) or not px[x, y - 1][3] or not px[x - 1, y][3]):
                if x in (0, w - 1) or y == h - 1:
                    _put(px, x, y, OUTLINE)
                elif y == 0 or not px[x, y - 1][3]:
                    _put(px, x, y, OUTLINE)
    return img


def church_image(w, h):
    """Church with a bell tower and a round stained glass window."""
    img = building_image(w, h, 'white_blue', door_col=w // 2, window_cols=(1, w - 2), roof_rows=3, chimney=False)
    px = _px(img)
    W = w * 16
    cx = W // 2
    # Tower top over the roof.
    for y in range(0, 48):
        for x in range(cx - 16, cx + 16):
            c = (244, 244, 255)
            if y < 16:
                c = (88, 120, 224) if y % 8 < 6 else shade((88, 120, 224), 0.8)
            elif x in (cx - 16, cx + 15):
                c = OUTLINE
            _put(px, x, y, c)
    # Bell window and golden bell.
    for y in range(20, 36):
        for x in range(cx - 6, cx + 6):
            _put(px, x, y, (40, 32, 72) if (x - cx + 0.5) ** 2 + (y - 26) ** 2 <= 36 or y > 26 else (244, 244, 255))
    for y in range(24, 33):
        for x in range(cx - 4, cx + 4):
            if (x - cx + 0.5) ** 2 + (y - 29) ** 2 <= 16 and y >= 25:
                _put(px, x, y, (255, 208, 80) if x < cx else (216, 160, 48))
    # Cross on top.
    for y in range(2, 14):
        _put(px, cx, y, (255, 216, 96))
        _put(px, cx - 1, y, (255, 216, 96))
    for x in range(cx - 4, cx + 4):
        _put(px, x, 6, (255, 216, 96))
        _put(px, x, 7, (255, 216, 96))
    # Round stained glass above the door.
    wy = 3 * 16 + 14
    colors = [(248, 96, 120), (255, 208, 96), (96, 176, 255), (144, 232, 144)]
    for y in range(wy - 10, wy + 10):
        for x in range(cx - 10, cx + 10):
            d = (x - cx + 0.5) ** 2 + (y - wy + 0.5) ** 2
            if d <= 100:
                if d > 81:
                    c = OUTLINE
                else:
                    ang = math.atan2(y - wy, x - cx)
                    c = colors[int((ang + math.pi) / (math.pi / 2)) % 4]
                    if d < 9:
                        c = (255, 255, 255)
                    elif abs(x - cx) <= 0 or abs(y - wy) <= 0:
                        c = OUTLINE
                _put(px, x, y, c)
    return img


def city_wall_cell(img, x0, y0, face):
    """Big stone blocks. face: the side facing into the walkable area gets a shaded lower edge."""
    px = _px(img)
    for y in range(16):
        for x in range(16):
            row = y // 8
            lx = (x + (8 if row % 2 else 0)) % 16
            c = WALL_STONE
            if y % 8 == 7 or lx == 15:
                c = WALL_STONE_D
            elif y % 8 == 0 or lx == 0:
                c = light(WALL_STONE, 0.3)
            _put(px, x0 + x, y0 + y, c)
    if face:
        for x in range(16):
            _put(px, x0 + x, y0 + 15, OUTLINE)
            _put(px, x0 + x, y0 + 14, shade(WALL_STONE_D, 0.8))


def merlon_row(img, x0, y0, w):
    px = _px(img)
    for x in range(w * 16):
        for y in range(6):
            if (x // 8) % 2 == 0:
                _put(px, x0 + x, y0 + y, light(WALL_STONE, 0.3) if y == 0 else WALL_STONE)


# ---------------------------------------------------------------------------------------------------------------------
# Props
# ---------------------------------------------------------------------------------------------------------------------

def fountain_image():
    """48x48 plaza fountain."""
    d = Doll(48, 48)
    d.ellipse((1, 14, 46, 46), (200, 196, 220))
    d.ellipse((6, 18, 41, 41), WATER, light_k=0.0, shadow=False)
    d.rect((20, 6, 27, 30), (200, 196, 220))
    d.ellipse((15, 2, 32, 12), (200, 196, 220))
    img = d.render()
    px = _px(img)
    # Water spouts and ripples.
    for y in range(4, 26):
        for x in (12, 13, 34, 35):
            if px[x, y][3] and y > 10:
                _put(px, x, y, WATER_L)
    for (x, y, l) in ((10, 28, 6), (30, 34, 7), (16, 38, 5)):
        for k in range(l):
            _put(px, x + k, y, WATER_L)
    _put(px, 23, 3, (255, 255, 255))
    return img


def stall_image():
    """48x32 market stall with a striped awning."""
    img = Image.new('RGBA', (48, 32), (0, 0, 0, 0))
    px = _px(img)
    for y in range(32):
        for x in range(48):
            c = None
            if y < 12:
                c = (248, 88, 104) if (x // 8) % 2 == 0 else (255, 248, 240)
                if y >= 10:
                    c = shade(c, 0.8)
                if y == 11 and x % 8 in (3, 4):
                    c = None
            elif y < 16:
                if x in (2, 3, 44, 45):
                    c = WOOD_D
            else:
                c = WOOD
                if y == 16 or y == 31:
                    c = WOOD_D
                elif y < 22:
                    # Goods: fruit and potions.
                    k = x // 6
                    if 1 <= x % 6 <= 4:
                        c = [(248, 88, 88), (255, 200, 72), (120, 208, 96), (248, 136, 200)][k % 4]
            if c:
                _put(px, x, y, c)
    return outline_outside(img)


def lamp_image():
    """16x32 street lamp (top 16 px go to the overlay)."""
    img = Image.new('RGBA', (16, 32), (0, 0, 0, 0))
    px = _px(img)
    for y in range(32):
        for x in range(16):
            c = None
            if 8 <= y and x in (7, 8):
                c = (72, 64, 96)
            if y >= 29 and 5 <= x <= 10:
                c = (72, 64, 96)
            if 1 <= y <= 8 and 4 <= x <= 11:
                c = (255, 232, 144) if 2 <= y <= 7 and 5 <= x <= 10 else (72, 64, 96)
            if y == 0 and 6 <= x <= 9:
                c = (72, 64, 96)
            if c:
                _put(px, x, y, c)
    return outline_outside(img)


def barrel_image():
    d = Doll(16, 16)
    d.ellipse((2, 1, 13, 15), WOOD)
    d.rect((2, 4, 13, 5), (152, 144, 168), shadow=False)
    d.rect((2, 11, 13, 12), (152, 144, 168), shadow=False)
    return d.render()


def crate_image():
    d = Doll(16, 16)
    d.rect((1, 2, 14, 15), (208, 152, 96))
    d.rect((1, 2, 14, 3), WOOD)
    d.limb((2, 4), (13, 14), 2, WOOD, shadow=False)
    d.limb((13, 4), (2, 14), 2, WOOD, shadow=False)
    return d.render()


def sacks_image():
    d = Doll(16, 16)
    d.ellipse((1, 5, 9, 15), (200, 176, 136))
    d.ellipse((6, 3, 14, 15), (184, 160, 120))
    return d.render()


def straw_image():
    """32x16 straw bed where the orphan sleeps."""
    img = Image.new('RGBA', (32, 16), (0, 0, 0, 0))
    px = _px(img)
    rnd = random.Random(3)
    for y in range(3, 15):
        for x in range(1, 31):
            if ((x - 15.5) / 15) ** 2 + ((y - 9) / 6.5) ** 2 <= 1:
                c = (240, 208, 112)
                r = rnd.random()
                if r < 0.25:
                    c = (208, 168, 80)
                elif r < 0.35:
                    c = (255, 236, 160)
                _put(px, x, y, c)
    # A ragged blanket.
    for y in range(6, 12):
        for x in range(4, 14):
            _put(px, x, y, (136, 120, 168) if (x + y) % 5 else (112, 96, 144))
    return outline_outside(img)


def bench_image():
    """32x16 wooden bench."""
    img = Image.new('RGBA', (32, 16), (0, 0, 0, 0))
    px = _px(img)
    for y in range(16):
        for x in range(32):
            c = None
            if 2 <= y <= 5 and 1 <= x <= 30:
                c = WOOD if y != 5 else WOOD_D
            elif 7 <= y <= 9 and 0 <= x <= 31:
                c = light(WOOD, 0.2) if y == 7 else WOOD
            elif y >= 10 and x in (3, 4, 27, 28):
                c = WOOD_D
            if c:
                _put(px, x, y, c)
    return outline_outside(img)


def planter_image():
    d = Doll(16, 16)
    d.rect((2, 8, 13, 15), (200, 120, 88))
    img = d.render()
    px = _px(img)
    for (x, y, c) in ((4, 6, (255, 128, 176)), (8, 4, (255, 224, 96)), (11, 6, (255, 128, 176)),
                      (6, 5, (96, 184, 96)), (10, 5, (96, 184, 96))):
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            _put(px, x + dx, y + dy, c)
    return img


def rock_image():
    d = Doll(16, 16)
    d.ellipse((1, 5, 14, 15), (176, 172, 196))
    d.ellipse((4, 2, 11, 10), (176, 172, 196))
    return d.render(inner_lines=False)


def bush_image():
    d = Doll(16, 16)
    d.ellipse((0, 4, 15, 15), (96, 192, 104))
    d.ellipse((3, 1, 12, 10), (96, 192, 104))
    img = d.render(inner_lines=False)
    px = _px(img)
    for (x, y) in ((5, 6), (10, 9), (7, 11)):
        _put(px, x, y, (255, 160, 200))
    return img


def big_tree_image(kind):
    """32x48 tree: trunk on the bottom row of tiles, canopy above (goes to the overlay)."""
    canopy = {'green': (96, 184, 96), 'autumn': (248, 160, 72), 'dark': (64, 148, 104)}[kind]
    d = Doll(32, 48)
    d.rect((13, 30, 18, 45), WOOD)
    d.ellipse((1, 14, 30, 36), canopy, light_k=0.0)
    d.ellipse((4, 3, 27, 26), canopy)
    d.ellipse((0, 8, 14, 26), canopy, light_k=0.0)
    d.ellipse((17, 8, 31, 26), canopy, light_k=0.0)
    img = d.render(inner_lines=False)
    px = _px(img)
    for (x, y) in ((9, 7), (10, 7), (8, 8), (19, 12), (20, 12), (6, 18), (24, 20), (14, 4)):
        if px[x, y][3] and px[x, y][:3] != to15(OUTLINE):
            _put(px, x, y, light(canopy, 0.5))
    # Roots / shadow.
    for x in range(10, 22):
        if not px[x, 46][3]:
            _put(px, x, 46, shade(GRASS, 0.75))
    return img


# ---------------------------------------------------------------------------------------------------------------------
# Map rendering
# ---------------------------------------------------------------------------------------------------------------------

class MapCanvas:
    def __init__(self, layout):
        self.layout = layout
        self.h = len(layout)
        self.w = len(layout[0])
        self.base = Image.new('RGBA', (self.w * 16, self.h * 16), (0, 0, 0, 0))
        self.overlay = Image.new('RGBA', (self.w * 16, self.h * 16), (0, 0, 0, 0))
        self.solid = [[False] * self.w for _ in range(self.h)]

    def ch(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.layout[y][x]
        return '#'

    def block(self, x, y, w, h):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    self.solid[yy][xx] = True

    def put(self, img, x, y, overlay_rows=0):
        """Puts an image with its bottom left at cell (x, y + rows - 1); the top overlay_rows tiles go above
        characters."""
        rows = img.height // 16
        top = y * 16
        if overlay_rows:
            self.overlay.alpha_composite(img.crop((0, 0, img.width, overlay_rows * 16)), (x * 16, top))
            self.base.alpha_composite(img.crop((0, overlay_rows * 16, img.width, img.height)),
                                      (x * 16, top + overlay_rows * 16))
        else:
            self.base.alpha_composite(img, (x * 16, top))
        return rows


def render_town(ground, layout, buildings, solid_chars):
    """Town map. ground: ground cells, layout: objects, buildings: list of dicts (x, y, w, h, kind, ...)."""
    m = MapCanvas(layout)
    rnd = random.Random(7)
    for y in range(m.h):
        for x in range(m.w):
            c = ground[y][x]
            if c in '=@':
                cobble_cell(m.base, x * 16, y * 16)
            elif c == '_':
                cobble_cell(m.base, x * 16, y * 16, dark=True)
            elif c == 'P':
                plaza_cell(m.base, x * 16, y * 16)
            elif c == ',':
                flower_cell(m.base, x * 16, y * 16, rnd.randint(0, 2))
            else:
                grass_cell(m.base, x * 16, y * 16, rnd.choice([0, 0, 1, 2, 3]))

    # City walls.
    for y in range(m.h):
        for x in range(m.w):
            if ground[y][x] == 'W':
                below = ground[y + 1][x] if y + 1 < m.h else 'W'
                city_wall_cell(m.base, x * 16, y * 16, face=below != 'W')
                m.solid[y][x] = True

    props = {'b': (barrel_image(), 0), 'x': (crate_image(), 0), 'k': (sacks_image(), 0), 'p': (planter_image(), 0),
             'r': (rock_image(), 0)}
    for y in range(m.h):
        for x in range(m.w):
            c = layout[y][x]
            if c in props:
                img, _ = props[c]
                m.put(img, x, y)
                m.solid[y][x] = True
            elif c == 'L':
                m.overlay.alpha_composite(lamp_image().crop((0, 0, 16, 16)), (x * 16, (y - 1) * 16))
                m.base.alpha_composite(lamp_image().crop((0, 16, 16, 32)), (x * 16, y * 16))
                m.solid[y][x] = True
            elif c == 'T' or c == 'Y':
                t = big_tree_image('green' if c == 'T' else 'autumn')
                m.overlay.alpha_composite(t.crop((0, 0, 32, 32)), (x * 16, (y - 2) * 16))
                m.base.alpha_composite(t.crop((0, 32, 32, 48)), (x * 16, y * 16))
                m.block(x, y, 2, 1)
            elif c == 'S':
                m.put(straw_image(), x, y)
            elif c == 'B':
                m.put(bench_image(), x, y)
                m.block(x, y, 2, 1)
            elif c == 'F':
                m.put(fountain_image(), x, y)
                m.block(x, y, 3, 3)
            elif c == 'M':
                m.put(stall_image(), x, y)
                m.block(x, y, 3, 2)
            if c in solid_chars:
                m.solid[y][x] = True

    for b in buildings:
        kind = b['kind']
        if kind == 'house':
            img = building_image(b['w'], b['h'], b['style'], b.get('door'), b.get('windows', ()), sign=b.get('sign'),
                                 lit=b.get('lit', ()))
        elif kind == 'church':
            img = church_image(b['w'], b['h'])
        else:
            img = side_wall_image(b['w'], b['h'], b['style'])
        m.base.alpha_composite(img, (b['x'] * 16, b['y'] * 16))
        m.block(b['x'], b['y'], b['w'], b['h'])

    # Gate pillars with torches for the east gate (marked 'g').
    for y in range(m.h):
        for x in range(m.w):
            if layout[y][x] == 'g':
                px = _px(m.base)
                for yy in range(16):
                    for xx in range(16):
                        c = WALL_STONE_D if xx in (0, 15) else light(WALL_STONE, 0.15)
                        _put(px, x * 16 + xx, y * 16 + yy, c)
                for (xx, yy) in ((7, 3), (8, 3), (7, 4), (8, 4), (7, 2)):
                    _put(px, x * 16 + xx, y * 16 + yy, (255, 176, 64) if yy > 2 else (255, 240, 160))
                m.solid[y][x] = True
    return m


def render_outskirts(layout, solid_chars):
    m = MapCanvas(layout)
    rnd = random.Random(11)
    for y in range(m.h):
        for x in range(m.w):
            c = layout[y][x]
            if c == ',':
                flower_cell(m.base, x * 16, y * 16, rnd.randint(0, 2))
            else:
                grass_cell(m.base, x * 16, y * 16, rnd.choice([0, 0, 0, 1, 2, 3]))

    W, H = m.w * 16, m.h * 16
    road = {(x, y) for y in range(m.h) for x in range(m.w) if layout[y][x] == '='}
    paint_area(m.base, area_mask(road, W, H), DIRT, DIRT_D, DIRT, dirt_texture, outer_shadow=GRASS_D)
    water = {(x, y) for y in range(m.h) for x in range(m.w) if layout[y][x] == '~'}
    if water:
        paint_area(m.base, area_mask(water, W, H, radius=6), WATER, OUTLINE, WATER_D, None, outer_shadow=GRASS_L)
    forest = {(x, y) for y in range(m.h) for x in range(m.w) if layout[y][x] == '#'}
    paint_area(m.base, area_mask(forest, W, H, radius=7), LEAF, OUTLINE, LEAF, forest_texture,
               outer_shadow=shade(GRASS, 0.7))

    for y in range(m.h):
        for x in range(m.w):
            c = layout[y][x]
            if c == 'W':
                city_wall_cell(m.base, x * 16, y * 16, face=m.ch(x, y + 1) != 'W')
            elif c == 'g':
                px = _px(m.base)
                for yy in range(16):
                    for xx in range(16):
                        _put(px, x * 16 + xx, y * 16 + yy, WALL_STONE_D if xx in (0, 15) else light(WALL_STONE, 0.15))
            elif c == 'w':
                ruin_wall_cell(m.base, x * 16, y * 16, m.ch(x, y - 1) != 'w')
            elif c == 'b':
                m.put(bush_image(), x, y)
            elif c == 'r':
                m.put(rock_image(), x, y)
            elif c in 'TY':
                t = big_tree_image('green' if c == 'T' else 'autumn')
                m.overlay.alpha_composite(t.crop((0, 0, 32, 32)), (x * 16, (y - 2) * 16))
                m.base.alpha_composite(t.crop((0, 32, 32, 48)), (x * 16, y * 16))
                m.block(x, y, 2, 1)
            if c in solid_chars:
                m.solid[y][x] = True

    for y in range(m.h):
        for x in range(m.w):
            if layout[y][x] == 'G' and m.ch(x - 1, y) != 'G':
                m.base.alpha_composite(gate_image(), (x * 16, y * 16 - 16))
                m.solid[y][x] = m.solid[y][x + 1] = True
    return m
