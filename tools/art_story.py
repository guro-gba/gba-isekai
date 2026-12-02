"""
Story illustrations: the opening cutscene (Kaito's last walk home and Truck-kun) and the tall goddess image that
pans up during her dialogue. All drawn by code.
"""

import math
import random

from PIL import Image, ImageDraw

from pixelart import OUTLINE, Doll, _put, cloud, gradient, light, mix, outline_outside, shade, to15

W, H = 240, 160


def _canvas(w=256, h=256):
    return Image.new('RGBA', (w, h), (0, 0, 0, 0))


def _fill_rect(px, x0, y0, x1, y1, c):
    for y in range(max(0, y0), y1):
        for x in range(max(0, x0), x1):
            _put(px, x, y, c)


def _schoolboy(d, x, feet_y, facing=1, phone=True, color_override=None):
    """Kaito in his school uniform (gakuran), side view walking. Drawn into a Doll."""
    uni = color_override or (40, 44, 88)
    skin = (255, 220, 196) if not color_override else color_override
    hair = (36, 32, 72) if not color_override else color_override
    f = facing
    hip = (x, feet_y - 22)
    d.limb(hip, (x - 6 * f, feet_y - 2), 5, shade(uni, 0.85))           # back leg
    d.ellipse((x - 6 * f - 4, feet_y - 4, x - 6 * f + 4, feet_y), (64, 48, 48))
    d.limb(hip, (x + 6 * f, feet_y - 2), 5, uni)                          # front leg
    d.ellipse((x + 6 * f - 4, feet_y - 4, x + 6 * f + 4, feet_y), (64, 48, 48))
    # School bag strap and bag behind.
    d.rect((x - 12 * f if f < 0 else x - 13, feet_y - 34, x - 12 * f + 7 if f < 0 else x - 5, feet_y - 22),
           (120, 72, 56) if not color_override else color_override)
    d.poly([(x - 7, feet_y - 46), (x + 7, feet_y - 46), (x + 8, feet_y - 20), (x - 8, feet_y - 20)], uni)
    d.rect((x - 2, feet_y - 47, x + 2, feet_y - 44), (248, 248, 255) if not color_override else color_override)
    head = (x + 2 * f, feet_y - 56)
    d.ellipse((head[0] - 7, head[1] - 8, head[0] + 7, head[1] + 7), skin)
    d.ellipse((head[0] - 9, head[1] - 11, head[0] + 7, head[1] + 3), hair, light_k=0.0)
    for (ox, oy, tx, ty) in ((-8, -4, -13, -8), (-4, -9, -5, -15), (3, -9, 6, -14), (6, -4, 11, -5)):
        d.poly([(head[0] + ox - 2, head[1] + oy), (head[0] + ox + 2, head[1] + oy + 1),
                (head[0] + tx, head[1] + ty)], hair, light_k=0.0)
    if phone:
        hand = (x + 11 * f, feet_y - 50)
        d.limb((x + 2 * f, feet_y - 44), hand, 4, uni)
        d.rect((hand[0] - 2, hand[1] - 5, hand[0] + 1, hand[1] + 1), (40, 40, 56) if not color_override
               else color_override)
    return head


# ---------------------------------------------------------------------------------------------------------------------
# Cutscene 1: walking home at sunset
# ---------------------------------------------------------------------------------------------------------------------

def scene_walk():
    img = _canvas()
    img.alpha_composite(gradient(W, 112, [(0, (72, 56, 152)), (0.55, (248, 136, 136)), (1, (255, 208, 144))]))
    px = img.load()
    # Setting sun.
    for y in range(80, 112):
        for x in range(150, 214):
            if (x - 182) ** 2 + (y - 112) ** 2 <= 30 ** 2:
                _put(px, x, y, (255, 236, 176) if (x - 182) ** 2 + (y - 112) ** 2 <= 26 ** 2 else (255, 216, 160))
    # Skyline with lit windows.
    rnd = random.Random(4)
    x = 0
    while x < W:
        bw = rnd.choice([24, 32, 40])
        bh = rnd.choice([40, 56, 64, 72, 48])
        top = 112 - bh
        dark = (88, 64, 128) if rnd.random() < 0.5 else (72, 56, 112)
        _fill_rect(px, x, top, x + bw, 112, dark)
        for wy in range(top + 6, 108, 8):
            for wx in range(x + 4, x + bw - 4, 8):
                if rnd.random() < 0.35:
                    _fill_rect(px, wx, wy, wx + 3, wy + 4, (255, 216, 128))
        x += bw
    # Power lines.
    for (y0, sag) in ((18, 10), (26, 12)):
        for x in range(W):
            y = int(y0 + sag * math.sin(x / W * math.pi))
            _put(px, x, y, (48, 32, 80))
    # Street, sidewalk and crosswalk.
    _fill_rect(px, 0, 112, W, 118, (176, 160, 184))
    _fill_rect(px, 0, 118, W, 160, (80, 72, 104))
    for i in range(7):
        x0 = 20 + i * 30
        for y in range(124, 156):
            skew = (y - 124) // 4
            _fill_rect(px, x0 - skew, y, x0 + 16 - skew, y + 1, (232, 228, 240))
    # Traffic light.
    _fill_rect(px, 20, 60, 23, 116, (56, 48, 72))
    _fill_rect(px, 14, 60, 30, 76, (40, 32, 56))
    _fill_rect(px, 18, 63, 26, 69, (255, 72, 72))
    # Kaito walking with his phone.
    d = Doll(W, H)
    head = _schoolboy(d, 120, 150, facing=1)
    img.alpha_composite(d.render())
    px = img.load()
    # Phone glow on his face.
    for (x, y) in ((head[0] + 8, head[1] + 4), (head[0] + 9, head[1] + 3), (head[0] + 10, head[1] + 5)):
        _put(px, x, y, (160, 240, 255))
    return img


# ---------------------------------------------------------------------------------------------------------------------
# Cutscene 2: Truck-kun
# ---------------------------------------------------------------------------------------------------------------------

def scene_truck():
    img = _canvas()
    img.alpha_composite(gradient(W, H, [(0, (24, 20, 56)), (0.6, (56, 44, 96)), (1, (96, 80, 120))]))
    px = img.load()
    # Road converging to the horizon.
    for y in range(70, H):
        half = int((y - 70) * 1.6) + 6
        for x in range(120 - half, 120 + half):
            if 0 <= x < W:
                _put(px, x, y, (64, 56, 88))
        if (y // 6) % 2 == 0 and y > 80:
            for x in range(119, 121 + (y - 70) // 20):
                _put(px, x, y, (232, 224, 160))

    d = Doll(W, H)
    white = (240, 240, 248)
    # Cargo box behind the cab (a plain white delivery truck).
    d.rect((60, 6, 220, 70), white)
    # Cab.
    d.rect((80, 40, 200, 140), white)
    d.rect((88, 48, 192, 86), (64, 96, 160), light_k=0.0)        # windshield
    d.rect((80, 118, 200, 140), (152, 152, 176))                  # bumper
    d.rect((116, 96, 164, 116), (176, 176, 200))                  # grille
    d.rect((128, 124, 152, 134), (248, 248, 200))                 # plate
    img.alpha_composite(d.render())
    px = img.load()
    # Blue stripe along the box (generic company livery, no logo).
    _fill_rect(px, 61, 50, 220, 56, (72, 136, 232))
    # Windshield reflection.
    for k in range(30):
        _put(px, 100 + k, 52 + k // 2, (144, 184, 232))
        _put(px, 101 + k, 52 + k // 2, (144, 184, 232))
    # Grille slats.
    for y in range(99, 114, 4):
        _fill_rect(px, 118, y, 162, y + 1, (120, 120, 152))
    # Headlights with a blinding glare.
    for (hx, hy) in ((98, 104), (182, 104)):
        for y in range(hy - 30, hy + 30):
            for x in range(hx - 40, hx + 40):
                if 0 <= x < W and 0 <= y < H:
                    dist = math.hypot(x - hx, y - hy)
                    ang = math.atan2(y - hy, x - hx)
                    ray = abs(math.sin(ang * 6)) > 0.93 and dist < 38
                    if dist <= 9:
                        _put(px, x, y, (255, 255, 255))
                    elif dist <= 13:
                        _put(px, x, y, (255, 248, 200))
                    elif ray:
                        _put(px, x, y, (255, 240, 176))
    # Kaito, frozen in the light: dark silhouette in the foreground.
    d = Doll(W, H)
    _schoolboy(d, 40, 160, facing=1, phone=True, color_override=(24, 16, 40))
    img.alpha_composite(d.render(inner_lines=False))
    px = img.load()
    # Anime surprise mark.
    for y in range(78, 92):
        for x in range(52, 56):
            _put(px, x, y, (255, 255, 255))
    for y in range(95, 99):
        for x in range(52, 56):
            _put(px, x, y, (255, 255, 255))
    return img


# ---------------------------------------------------------------------------------------------------------------------
# Cutscene 3: impact
# ---------------------------------------------------------------------------------------------------------------------

def scene_impact():
    img = _canvas()
    px = img.load()
    _fill_rect(px, 0, 0, W, H, (255, 255, 255))
    rnd = random.Random(9)
    cx, cy = 120, 80
    # Manga style speed lines converging on the center.
    for i in range(70):
        ang = rnd.random() * math.tau
        r0 = 34 + rnd.random() * 30
        width = rnd.choice([1, 1, 2, 3])
        for r in range(int(r0), 170):
            t = (r - r0) / 140
            for k in range(width):
                x = int(cx + math.cos(ang + k * 0.004) * r)
                y = int(cy + math.sin(ang + k * 0.004) * r)
                if 0 <= x < W and 0 <= y < H and rnd.random() < 0.6 + t:
                    _put(px, x, y, (40, 32, 64))
    # Starburst.
    for y in range(cy - 30, cy + 30):
        for x in range(cx - 30, cx + 30):
            ang = math.atan2(y - cy, x - cx)
            r = 18 + 10 * abs(math.sin(ang * 5))
            if math.hypot(x - cx, y - cy) <= r:
                _put(px, x, y, (255, 240, 160) if math.hypot(x - cx, y - cy) > 12 else (255, 255, 255))
    # The phone flying out of his hand.
    d = Doll(W, H)
    d.poly([(150, 40), (166, 34), (172, 50), (156, 56)], (40, 40, 56))
    img.alpha_composite(d.render())
    px = img.load()
    for (x, y) in ((158, 42), (159, 43), (160, 44)):
        _put(px, x, y, (160, 240, 255))
    return img


# ---------------------------------------------------------------------------------------------------------------------
# The goddess Lumina (tall image, 256x512 background with 320 pixels of art)
# ---------------------------------------------------------------------------------------------------------------------

HAIR = (120, 208, 248)
HAIR_D = (72, 136, 224)
SKIN = (255, 228, 210)
DRESS = (252, 250, 255)
DRESS_SHADE = (208, 200, 240)
GOLD = (255, 208, 96)
GEM = (96, 208, 255)


def goddess_image():
    w, h = 256, 320
    img = Image.new('RGBA', (w, 512), (0, 0, 0, 0))
    img.alpha_composite(gradient(w, h, [(0, (176, 200, 255)), (0.5, (232, 232, 255)), (1, (255, 240, 248))]))
    px = img.load()
    # Soft vertical light shafts.
    for (x0, x1) in ((40, 64), (96, 112), (176, 200), (216, 232)):
        for y in range(0, 240):
            for x in range(x0, x1):
                r, g, b, _ = px[x, y]
                _put(px, x, y, mix((r, g, b), (255, 255, 255), 0.25 * (1 - y / 240)))
    # Sparkles (on a grid so they reuse tiles).
    for (x, y) in ((24, 40), (216, 24), (32, 160), (224, 136), (200, 200), (48, 232), (16, 96), (232, 72)):
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            _put(px, x + dx, y + dy, (255, 255, 255) if dx == dy == 0 else (255, 240, 176))

    cx = 128
    d = Doll(w, 512)
    # Long back hair.
    d.poly([(cx - 26, 40), (cx + 26, 40), (cx + 44, 150), (cx + 50, 214), (cx + 30, 206), (cx + 18, 222),
            (cx - 18, 222), (cx - 30, 206), (cx - 50, 214), (cx - 44, 150)], HAIR, light_k=0.0)
    # Skirt and dress.
    d.poly([(cx - 16, 140), (cx + 16, 140), (cx + 58, 300), (cx - 58, 300)], DRESS)
    # Wide flowing sleeves.
    for side in (-1, 1):
        d.poly([(cx + side * 22, 96), (cx + side * 32, 104), (cx + side * 44, 196), (cx + side * 22, 186),
                (cx + side * 16, 128)], DRESS)
    # Bodice.
    d.poly([(cx - 22, 92), (cx + 22, 92), (cx + 16, 142), (cx - 16, 142)], DRESS)
    # Shoulders and neck.
    d.ellipse((cx - 26, 84, cx + 26, 100), SKIN)
    d.rect((cx - 5, 70, cx + 5, 88), SKIN)
    # Face.
    d.poly([(cx - 20, 44), (cx + 20, 44), (cx + 19, 60), (cx + 8, 74), (cx, 77), (cx - 8, 74), (cx - 19, 60)],
           SKIN, light_k=0.15)
    # Bangs and side locks.
    d.poly([(cx - 24, 30), (cx + 24, 30), (cx + 24, 50), (cx + 16, 44), (cx + 10, 52), (cx + 4, 42), (cx - 2, 52),
            (cx - 8, 42), (cx - 14, 50), (cx - 20, 44), (cx - 24, 54)], HAIR)
    d.ellipse((cx - 24, 16, cx + 24, 46), HAIR)
    for side in (-1, 1):
        d.poly([(cx + side * 20, 40), (cx + side * 26, 42), (cx + side * 28, 104), (cx + side * 22, 110),
                (cx + side * 18, 70)], HAIR)
    # Halo.
    d.lines([(cx - 22, 10), (cx - 10, 4), (cx + 10, 4), (cx + 22, 10), (cx + 10, 15), (cx - 10, 15),
             (cx - 22, 10)], 3, GOLD)
    img.alpha_composite(d.render())
    px = img.load()

    # Gold trims: collar, belt, hem; a gem on the collar.
    for x in range(cx - 22, cx + 23):
        for y in (92, 93):
            if px[x, y][3] and px[x, y][:3] != to15(OUTLINE):
                _put(px, x, y, GOLD)
    for x in range(cx - 16, cx + 17):
        for y in (140, 141, 142):
            _put(px, x, y, GOLD if y != 142 else shade(GOLD, 0.8))
    for x in range(cx - 58, cx + 59):
        for y in (296, 297):
            if px[x, y][3] and px[x, y][:3] != to15(OUTLINE):
                _put(px, x, y, GOLD)
    for y in range(94, 101):
        for x in range(cx - 3, cx + 4):
            if abs(x - cx) + abs(y - 97) <= 3:
                _put(px, x, y, GEM if abs(x - cx) + abs(y - 97) < 3 else OUTLINE)
    _put(px, cx - 1, 96, (255, 255, 255))
    # Dress folds.
    for k, x0 in enumerate((cx - 30, cx - 12, cx + 8, cx + 26)):
        for y in range(160, 294):
            x = x0 + (y - 160) * (k - 1.5) // 14
            if px[x, y][3] and px[x, y][:3] not in (to15(OUTLINE), to15(GOLD)):
                _put(px, x, y, DRESS_SHADE)

    # Face details: eyes, brows, mouth, blush.
    for side in (-1, 1):
        ex = cx + side * 9
        ey = 58
        for y in range(ey - 6, ey + 6):
            for x in range(ex - 5, ex + 5):
                inside = ((x - ex + 0.5) / 5) ** 2 + ((y - ey + 0.5) / 6) ** 2 <= 1
                if not inside:
                    continue
                c = (64, 168, 232)
                if y < ey - 2:
                    c = (32, 96, 176)
                if abs(x - ex + 0.5) < 2 and abs(y - ey) < 2:
                    c = (24, 40, 96)
                _put(px, x, y, c)
        # Upper lashes (thick), lower line.
        for x in range(ex - 6, ex + 6):
            _put(px, x, ey - 7, OUTLINE)
            _put(px, x, ey - 6, OUTLINE)
        _put(px, ex + 6 * side, ey - 8, OUTLINE)
        for x in range(ex - 3, ex + 3):
            _put(px, x, ey + 6, shade(SKIN, 0.75))
        # Highlights.
        _put(px, ex - 2, ey - 3, (255, 255, 255))
        _put(px, ex - 1, ey - 3, (255, 255, 255))
        _put(px, ex - 2, ey - 2, (255, 255, 255))
        _put(px, ex + 2, ey + 2, (232, 248, 255))
        # Eyebrows.
        for x in range(ex - 4, ex + 4):
            _put(px, x, ey - 11 + (1 if (x - ex) * side > 1 else 0), shade(HAIR_D, 0.8))
        # Blush.
        for x in range(ex - 3, ex + 3):
            _put(px, x + side * 2, ey + 9, (255, 184, 200))
    _put(px, cx, 66, shade(SKIN, 0.8))
    for x in range(cx - 3, cx + 3):
        _put(px, x, 71, (232, 120, 136) if abs(x - cx + 0.5) < 2 else shade(SKIN, 0.75))

    # Bang strands over the forehead.
    for (x0, x1) in ((cx - 14, cx - 10), (cx - 2, cx), (cx + 10, cx + 13)):
        for y in range(34, 47):
            x = x0 + (x1 - x0) * (y - 34) // 12
            _put(px, x, y, HAIR_D)
    for x in range(cx - 18, cx + 19, 2):
        _put(px, x, 28, (200, 240, 255))

    # Clouds at her feet.
    for (x, y, r) in ((40, 300, 22), (110, 306, 26), (180, 302, 24), (236, 308, 20), (8, 312, 16)):
        cloud(img, x, y, r, color=(255, 255, 255), shadow=(224, 224, 248))
    return img


def build(save_regular_bg, check_tiles):
    for name, fn in (('cut_walk', scene_walk), ('cut_truck', scene_truck), ('cut_impact', scene_impact)):
        img = fn()
        save_regular_bg(name, img, bg_color=(8, 8, 16))
        check_tiles(name, img)
    img = goddess_image()
    save_regular_bg('goddess_tall', img, bg_color=(8, 8, 16))
    check_tiles('goddess_tall', img)
