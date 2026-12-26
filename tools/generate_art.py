#!/usr/bin/env python3
"""
Hybrid pixel-art asset pipeline for AIRFRYER: The Point & Click Adventure.
- Downscales & quantizes AI-generated 16:9 room backgrounds to crisp 480x188 playfields
  placed inside 480x270 room canvases (with dark SCUMM panel backdrop at y=188..269).
- Generates exact geometry-aligned lighting variants (sunset, night, afternoon, 03:14 red sauna, soot morning).
- Generates 8-bit indexed AGS masks (walkable, walk-behind, hotspots, regions).
- Draws crisp pixel-art sprites for Adria (normal & singed eyebrow), Eliott (normal, trapped,
  bandaged, cyborg Final B), Airfryer FSM states, props, FX, melting AIRFRYER title (12 frames),
  16 inventory icons, and UI elements.
- Writes art/manifest.json consumed by tools/AgsProjectSync.exe.
"""

import json
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "art")
RAW = os.path.join(ART, "raw")
BG_DIR = os.path.join(ART, "backgrounds")
MASK_DIR = os.path.join(ART, "masks")
SPR_DIR = os.path.join(ART, "sprites")
ITEM_DIR = os.path.join(ART, "items")
UI_DIR = os.path.join(ART, "ui")

W, H = 480, 270
PLAY_H = 188  # Top 188px = room play area; bottom 82px = action line + SCUMM panel


def ensure_dirs():
    for d in [BG_DIR, MASK_DIR, SPR_DIR, ITEM_DIR, UI_DIR]:
        os.makedirs(d, exist_ok=True)


def pixelize_bg(raw_name, out_name, colors=96):
    src = Image.open(os.path.join(RAW, raw_name)).convert("RGB")
    # Crop/fit to exact 480:188 aspect ratio without squashing
    target_ratio = W / PLAY_H
    src_ratio = src.width / src.height
    if src_ratio < target_ratio:
        new_h = int(src.width / target_ratio)
        # Keep slightly lower crop so floor stays generous
        top = int((src.height - new_h) * 0.62)
        src = src.crop((0, top, src.width, top + new_h))
    else:
        new_w = int(src.height * target_ratio)
        left = (src.width - new_w) // 2
        src = src.crop((left, 0, left + new_w, src.height))

    small = src.resize((W, PLAY_H), Image.Resampling.LANCZOS)
    q = small.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")
    canvas = Image.new("RGBA", (W, H), (16, 12, 18, 255))
    canvas.paste(q, (0, 0))
    # Subtle bevel border under playfield
    d = ImageDraw.Draw(canvas)
    d.line([(0, PLAY_H), (W - 1, PLAY_H)], fill=(65, 50, 60, 255))
    out_path = os.path.join(BG_DIR, out_name)
    canvas.save(out_path, "PNG")
    return q  # return 480x188 RGB for variant grading


def grade_variant(rgb_play, out_name, tint_rgb=(1.0, 1.0, 1.0), add_rgb=(0, 0, 0),
                  brightness=1.0, contrast=1.0, glow_rect=None, glow_color=(255, 40, 20), soot=False,
                  colors=96):
    arr = np.asarray(rgb_play, dtype=np.float32)
    arr = (arr - 128.0) * contrast + 128.0
    arr *= brightness
    arr[..., 0] = arr[..., 0] * tint_rgb[0] + add_rgb[0]
    arr[..., 1] = arr[..., 1] * tint_rgb[1] + add_rgb[1]
    arr[..., 2] = arr[..., 2] * tint_rgb[2] + add_rgb[2]

    if glow_rect is not None:
        gx, gy, gr, strength = glow_rect
        yy, xx = np.mgrid[0:PLAY_H, 0:W]
        dist = np.sqrt((xx - gx) ** 2 + (yy - gy) ** 2)
        falloff = np.exp(-(dist ** 2) / (2.0 * gr ** 2)) * strength
        for c in range(3):
            arr[..., c] += glow_color[c] * falloff

    if soot:
        rng = np.random.default_rng(7)
        yy, xx = np.mgrid[0:PLAY_H, 0:W]
        # Heavy scorch near wood table (left-center)
        burn = np.exp(-(((xx - 175) / 85.0) ** 2 + ((yy - 82) / 55.0) ** 2)) * 0.72
        speck = (rng.random((PLAY_H, W)) * 0.14)
        mask = np.clip(burn + speck * 0.5, 0, 0.85)
        for c in range(3):
            arr[..., c] = arr[..., c] * (1.0 - mask) + (18 + c * 2) * mask

    arr = np.clip(arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                                               dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")
    canvas = Image.new("RGBA", (W, H), (16, 12, 18, 255))
    canvas.paste(img, (0, 0))
    ImageDraw.Draw(canvas).line([(0, PLAY_H), (W - 1, PLAY_H)], fill=(65, 50, 60, 255))
    canvas.save(os.path.join(BG_DIR, out_name), "PNG")


def generate_backgrounds():
    print("Processing 6 room backgrounds + lighting variants...")
    kitchen_base = pixelize_bg("bg_kitchen.png", "kitchen_sunset.png", colors=96)
    grade_variant(kitchen_base, "kitchen_night.png", tint_rgb=(0.55, 0.58, 0.82), brightness=0.58, contrast=1.1,
                  glow_rect=(170, 68, 70, 0.35), glow_color=(255, 45, 25))
    grade_variant(kitchen_base, "kitchen_afternoon.png", tint_rgb=(1.02, 1.05, 1.08), brightness=1.10, contrast=1.04)
    grade_variant(kitchen_base, "kitchen_overdrive.png", tint_rgb=(1.15, 0.48, 0.36), add_rgb=(25, 0, 0),
                  brightness=0.88, contrast=1.22, glow_rect=(170, 68, 120, 0.65), glow_color=(255, 35, 15))
    grade_variant(kitchen_base, "kitchen_soot_morning.png", tint_rgb=(0.95, 0.96, 1.0), brightness=0.95,
                  contrast=1.05, soot=True)

    hallway_base = pixelize_bg("bg_hallway.png", "hallway_normal.png", colors=96)
    grade_variant(hallway_base, "hallway_red_night.png", tint_rgb=(0.70, 0.48, 0.52), brightness=0.62,
                  contrast=1.15, glow_rect=(190, 95, 110, 0.55), glow_color=(255, 28, 18))

    terrace_base = pixelize_bg("bg_terrace.png", "terrace_night.png", colors=96)
    grade_variant(terrace_base, "terrace_morning.png", tint_rgb=(1.12, 1.18, 1.24), add_rgb=(18, 22, 32),
                  brightness=1.32, contrast=0.98)

    pixelize_bg("bg_eliott_bedroom.png", "bedroom_day.png", colors=96)
    pixelize_bg("bg_living_room.png", "living_room_day.png", colors=96)
    pixelize_bg("bg_bathroom.png", "bathroom_day.png", colors=96)

    # Language screen background (clean retro dark charcoal + subtle red scanline vignette)
    lang_bg = Image.new("RGBA", (W, H), (14, 10, 16, 255))
    ld = ImageDraw.Draw(lang_bg)
    for y in range(0, H, 2):
        ld.line([(0, y), (W, y)], fill=(20, 14, 22, 255))
    ld.rectangle([16, 16, W - 17, H - 17], outline=(90, 22, 22, 255), width=2)
    ld.rectangle([20, 20, W - 21, H - 21], outline=(48, 14, 16, 255), width=1)
    # Subtle red HAL-like emblem near top
    ld.ellipse([W // 2 - 14, 30, W // 2 + 14, 58], fill=(60, 12, 12, 255), outline=(140, 30, 30, 255))
    ld.ellipse([W // 2 - 9, 35, W // 2 + 9, 53], fill=(210, 30, 20, 255))
    ld.ellipse([W // 2 - 4, 38, W // 2 + 2, 44], fill=(255, 190, 150, 255))
    lang_bg.save(os.path.join(BG_DIR, "bg_language.png"), "PNG")

    # Intro pure black background
    Image.new("RGBA", (W, H), (0, 0, 0, 255)).save(os.path.join(BG_DIR, "bg_intro.png"), "PNG")

    # Credits 80s synthwave grid background
    cred_bg = Image.new("RGBA", (W, H), (10, 6, 18, 255))
    cd = ImageDraw.Draw(cred_bg)
    # Subtle horizon glow
    for y in range(150, H):
        t = (y - 150) / (H - 150)
        r = int(20 + 65 * t)
        g = int(6 + 10 * t)
        b = int(24 + 28 * t)
        cd.line([(0, y), (W, y)], fill=(r, g, b, 255))
    # Perspective synth grid
    for y in [175, 186, 200, 218, 240, 265]:
        cd.line([(0, y), (W, y)], fill=(120, 25, 45, 255))
    for x in range(-200, W + 240, 48):
        cd.line([(W // 2 + (x - W // 2) // 4, 175), (x, H)], fill=(90, 20, 40, 255))
    cred_bg.save(os.path.join(BG_DIR, "bg_credits.png"), "PNG")


def make_indexed_mask(out_name, shapes):
    """Create 480x270 8-bit indexed mask PNG. Each shape = (index, 'poly'|'rect', coords)."""
    img = Image.new("P", (W, H), 0)
    # Distinct readable palette for debugging in AGS Editor
    pal = []
    for i in range(256):
        if i == 0:
            pal.extend([0, 0, 0])
        else:
            pal.extend([(i * 67 + 40) % 256, (i * 113 + 70) % 256, (i * 197 + 90) % 256])
    img.putpalette(pal)
    d = ImageDraw.Draw(img)
    for idx, kind, coords in shapes:
        if kind == "rect":
            d.rectangle(coords, fill=idx)
        elif kind == "poly":
            d.polygon(coords, fill=idx)
    img.save(os.path.join(MASK_DIR, out_name), "PNG")


def generate_masks():
    print("Generating exact room masks (walkable, walkbehind, hotspots, regions)...")
    # Kitchen (room3)
    make_indexed_mask("kitchen_walk.png", [
        (1, "poly", [(86, 124), (322, 124), (346, 185), (46, 185)]),
    ])
    make_indexed_mask("kitchen_walkbehind.png", [])
    make_indexed_mask("kitchen_hotspots.png", [
        (1, "rect", [392, 16, 466, 118]),    # hallway door
        (2, "rect", [8, 10, 104, 160]),      # terrace sliding door & latch
        (3, "rect", [118, 52, 228, 92]),     # wood table
        (4, "rect", [148, 22, 200, 68]),     # airfryer spot (on tabletop!)
        (5, "rect", [340, 82, 472, 148]),    # marble counter & sink
        (6, "rect", [244, 26, 290, 68]),     # freezer (top of fridge)
        (7, "rect", [430, 86, 472, 128]),    # sink faucet
        (8, "rect", [355, 66, 405, 106]),    # stove / metal pot
        (9, "rect", [294, 48, 336, 86]),     # built-in oven (eyebrow reflection!)
        (10, "rect", [142, 20, 214, 52]),    # wall shelves
    ])
    make_indexed_mask("kitchen_regions.png", [
        (1, "rect", [0, 118, 86, 186]),      # walk near terrace door
    ])

    # Hallway (room4) — clear of comic bookcases & walls, alcoves at all 4 doors
    make_indexed_mask("hallway_walk.png", [
        (1, "poly", [(46, 169), (436, 169), (454, 185), (30, 185)]),
        (1, "poly", [(42, 164), (78, 164), (78, 185), (28, 185)]),     # bathroom door alcove
        (1, "rect", [168, 158, 214, 174]),                              # kitchen door alcove
        (1, "rect", [276, 160, 320, 174]),                              # Eliott's bedroom door alcove
        (1, "poly", [(408, 164), (446, 164), (456, 185), (408, 185)]), # living room door alcove
    ])
    make_indexed_mask("hallway_walkbehind.png", [])
    make_indexed_mask("hallway_hotspots.png", [
        (1, "rect", [100, 46, 152, 104]),    # poster_2001
        (2, "rect", [158, 14, 226, 52]),     # poster_christine
        (3, "rect", [228, 48, 264, 96]),     # poster_gremlins
        (4, "rect", [336, 44, 392, 106]),    # poster_thething
        (5, "rect", [278, 22, 322, 44]),     # digital_clock
        (6, "rect", [160, 56, 222, 148]),    # door_kitchen
        (7, "rect", [268, 52, 328, 148]),    # door_eliott
        (8, "rect", [416, 44, 476, 166]),    # door_living_room
        (9, "rect", [14, 36, 82, 166]),      # door_bathroom
        (10, "rect", [90, 108, 156, 148]),   # comics_shelf_left
        (11, "rect", [334, 108, 396, 148]),  # comics_shelf_right
    ])
    make_indexed_mask("hallway_regions.png", [])

    # Terrace (room5) — carve trash bin, parapet pots, and round table + chairs
    make_indexed_mask("terrace_walk.png", [
        (1, "poly", [(180, 128), (376, 128), (424, 186), (78, 186), (78, 156)]),
        (0, "poly", [(0, 0), (212, 124), (212, 130), (172, 136), (150, 148), (126, 158), (78, 160), (78, 187), (0, 187)]),
        (0, "rect", [238, 122, 354, 146]),
    ])
    make_indexed_mask("terrace_walkbehind.png", [
        (1, "rect", [240, 86, 344, 144]),    # outdoor table & chairs
        (2, "rect", [2, 114, 76, 186]),      # foreground trash bin
    ])
    make_indexed_mask("terrace_hotspots.png", [
        (1, "rect", [6, 114, 78, 186]),      # trash_bin (Final A red LED!)
        (2, "rect", [244, 86, 336, 132]),    # outdoor_table
        (3, "rect", [2, 26, 134, 78]),       # clothesline
        (4, "rect", [110, 26, 330, 86]),     # palma_skyline (La Seu!)
        (5, "rect", [386, 20, 476, 164]),    # sliding_door
        (6, "rect", [94, 52, 186, 130]),     # potted_plants
    ])
    make_indexed_mask("terrace_regions.png", [])

    # Eliott's Bedroom (room6) — clear of bed, toy box, desk & chair, side walls
    make_indexed_mask("bedroom_walk.png", [
        (1, "poly", [(78, 152), (222, 152), (286, 150), (368, 154), (376, 144), (450, 186), (36, 186)]),
    ])
    make_indexed_mask("bedroom_walkbehind.png", [])
    make_indexed_mask("bedroom_hotspots.png", [
        (1, "rect", [222, 82, 282, 136]),    # toy_box
        (2, "rect", [84, 76, 220, 136]),     # bed
        (3, "rect", [96, 86, 136, 112]),     # mic_plush_spot
        (4, "rect", [286, 22, 344, 84]),     # dbz_poster
        (5, "rect", [386, 16, 472, 112]),    # window
        (6, "rect", [16, 16, 78, 164]),      # door_hallway
        (7, "rect", [288, 92, 368, 136]),    # desk
    ])
    make_indexed_mask("bedroom_regions.png", [])

    # Living Room (room7) — carve coffee table + toolbox & floor lamp base
    make_indexed_mask("living_walk.png", [
        (1, "poly", [(196, 138), (360, 138), (392, 185), (178, 185)]),
        (0, "rect", [210, 148, 282, 178]),   # center coffee table + toolbox
        (0, "rect", [344, 134, 368, 142]),   # floor lamp base
    ])
    make_indexed_mask("living_walkbehind.png", [
        (1, "rect", [208, 108, 282, 178]),   # coffee table + full open toolbox lid
    ])
    make_indexed_mask("living_hotspots.png", [
        (1, "rect", [372, 62, 434, 108]),    # tv_crt
        (2, "rect", [382, 108, 430, 128]),   # vhs_player
        (3, "rect", [432, 80, 476, 124]),    # vhs_tapes
        (4, "rect", [218, 104, 280, 146]),   # toolbox
        (5, "rect", [168, 28, 256, 128]),    # bookshelves (Crumb & Black Hole)
        (6, "rect", [272, 36, 326, 84]),     # crooked_frame
        (7, "rect", [82, 26, 152, 136]),     # door_hallway
        (8, "rect", [82, 92, 198, 160]),     # sofa
    ])
    make_indexed_mask("living_regions.png", [])

    # Bathroom (room8) — carve buckets + towel + washing machine, walk-behind sink
    make_indexed_mask("bathroom_walk.png", [
        (1, "poly", [(106, 152), (398, 152), (442, 186), (106, 186)]),
        (0, "rect", [258, 148, 394, 168]),   # buckets + towel + washing machine
    ])
    make_indexed_mask("bathroom_walkbehind.png", [
        (1, "rect", [24, 96, 114, 186]),     # foreground pedestal sink
    ])
    make_indexed_mask("bathroom_hotspots.png", [
        (1, "rect", [14, 12, 88, 86]),       # mirror
        (2, "rect", [88, 26, 124, 72]),      # medicine_cabinet
        (3, "rect", [28, 88, 114, 158]),     # sink_faucet
        (4, "rect", [192, 80, 262, 126]),    # towel_bar
        (5, "rect", [260, 118, 326, 154]),   # cleaning_bucket
        (6, "rect", [404, 10, 470, 168]),    # door_hallway
        (7, "rect", [104, 142, 162, 166]),   # slipper_spot
        (8, "rect", [312, 84, 392, 148]),    # washing_machine
    ])
    make_indexed_mask("bathroom_regions.png", [])

    # Utility blank masks for room1, room2, room9
    for name in ["lang", "intro", "credits"]:
        make_indexed_mask(f"{name}_walk.png", [])
        make_indexed_mask(f"{name}_walkbehind.png", [])
        make_indexed_mask(f"{name}_hotspots.png", [])
        make_indexed_mask(f"{name}_regions.png", [])


# --- Crisp Pixel Art Sprite Builders ---

def save_spr(img, path, overwrite=False):
    if overwrite or not os.path.exists(path):
        img.save(path, "PNG")
    return os.path.relpath(path, ROOT)


def draw_adria(facing="down", step=0, talk=0, singed=False, bandage=False):
    """Draw Adria (45yo bald Barcelona dad, 28x56 px)."""
    img = Image.new("RGBA", (28, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (24, 18, 24, 255)
    skin = (232, 186, 148, 255)
    skin_hi = (248, 214, 182, 255)
    skin_sh = (204, 154, 118, 255)
    brow_col = (66, 48, 38, 255)
    shirt = (64, 116, 156, 255)
    shirt_sh = (44, 84, 118, 255)
    shorts = (138, 122, 92, 255)
    shorts_sh = (104, 90, 66, 255)
    shoes = (76, 52, 42, 255)

    leg_off = [0, -2, 0, 2][step % 4]
    bob = [0, -1, 0, -1][step % 4]

    # Shadow
    d.ellipse([6, 50, 22, 55], fill=(0, 0, 0, 85))

    # Legs & shorts
    lx1, lx2 = 8 + leg_off, 15 - leg_off
    if facing in ("left", "right"):
        lx1, lx2 = 10 + leg_off, 14 - leg_off
    d.rectangle([lx1, 38 + bob, lx1 + 4, 49], fill=skin, outline=outline)
    d.rectangle([lx2, 38 + bob, lx2 + 4, 49], fill=skin_sh, outline=outline)
    d.rectangle([lx1 - 1, 48, lx1 + 5, 52], fill=shoes, outline=outline)
    d.rectangle([lx2 - 1, 48, lx2 + 5, 52], fill=shoes, outline=outline)
    d.rectangle([7, 30 + bob, 20, 40 + bob], fill=shorts, outline=outline)
    d.line([(14, 32 + bob), (14, 39 + bob)], fill=shorts_sh)

    # Torso (cotton t-shirt)
    d.rectangle([6, 18 + bob, 21, 32 + bob], fill=shirt, outline=outline)
    d.rectangle([16, 19 + bob, 20, 31 + bob], fill=shirt_sh)
    # Collar
    d.rectangle([11, 18 + bob, 16, 20 + bob], fill=skin)

    # Arms
    arm_sw = -leg_off
    d.rectangle([3, 19 + bob, 6, 30 + bob + arm_sw // 2], fill=shirt, outline=outline)
    d.rectangle([3, 28 + bob + arm_sw // 2, 6, 33 + bob + arm_sw // 2], fill=skin, outline=outline)
    d.rectangle([21, 19 + bob, 24, 30 + bob - arm_sw // 2], fill=shirt_sh, outline=outline)
    d.rectangle([21, 28 + bob - arm_sw // 2, 24, 33 + bob - arm_sw // 2], fill=skin_sh, outline=outline)
    if bandage:
        d.rectangle([21, 31 + bob, 24, 32 + bob], fill=(245, 228, 200, 255))

    # Bald rounded head with warm scalp highlight
    d.rounded_rectangle([7, 4 + bob, 20, 18 + bob], radius=4, fill=skin, outline=outline)
    # Subtle side shading & top scalp shine
    d.rectangle([18, 8 + bob, 19, 16 + bob], fill=skin_sh)
    d.rectangle([10, 5 + bob, 13, 6 + bob], fill=skin_hi)
    d.point([(9, 6 + bob), (14, 6 + bob)], fill=skin_hi)
    # Ears
    if facing in ("down", "up"):
        d.rectangle([6, 10 + bob, 7, 13 + bob], fill=skin, outline=outline)
        d.rectangle([20, 10 + bob, 21, 13 + bob], fill=skin_sh, outline=outline)

    if facing == "up":
        # Back of bald head with subtle neck/crown shading
        d.rectangle([10, 5 + bob, 13, 6 + bob], fill=skin_hi)
        d.rectangle([8, 15 + bob, 19, 17 + bob], fill=skin_sh)
    elif facing == "down":
        # Eyes
        d.point([(10, 11 + bob), (17, 11 + bob)], fill=outline)
        # Prominent eyebrows (right eyebrow singed stub in Act 1+)
        d.line([(9, 9 + bob), (12, 9 + bob)], fill=brow_col)
        if singed:
            d.point([(16, 9 + bob), (17, 10 + bob)], fill=(30, 22, 18, 255))  # charred stub!
            d.point([(18, 9 + bob)], fill=(90, 62, 50, 255))
        else:
            d.line([(15, 9 + bob), (18, 9 + bob)], fill=brow_col)
        # Light stubble
        for sx in range(9, 19, 2):
            d.point([(sx, 16 + bob)], fill=(150, 115, 90, 255))
        # Mouth
        if talk == 1:
            d.rectangle([12, 14 + bob, 15, 16 + bob], fill=(120, 48, 48, 255))
        elif talk == 2:
            d.line([(12, 15 + bob), (16, 15 + bob)], fill=(120, 48, 48, 255))
        else:
            d.line([(12, 15 + bob), (15, 15 + bob)], fill=skin_sh)
    elif facing == "right":
        d.rectangle([8, 10 + bob, 9, 13 + bob], fill=skin_sh)  # ear hint
        d.point([(17, 11 + bob)], fill=outline)
        if singed:
            d.point([(16, 9 + bob)], fill=(30, 22, 18, 255))
        else:
            d.line([(15, 9 + bob), (18, 9 + bob)], fill=brow_col)
        if talk > 0:
            d.rectangle([17, 14 + bob, 19, 15 + bob], fill=(120, 48, 48, 255))
    elif facing == "left":
        d.rectangle([18, 10 + bob, 19, 13 + bob], fill=skin_sh)  # ear hint
        d.point([(10, 11 + bob)], fill=outline)
        d.line([(9, 9 + bob), (12, 9 + bob)], fill=brow_col)
        if talk > 0:
            d.rectangle([8, 14 + bob, 10, 15 + bob], fill=(120, 48, 48, 255))
    return img


def draw_eliott(facing="down", step=0, talk=0, bandage=False, cyborg=False, trapped=False):
    """Draw Eliott (6yo blond Palma boy, 20x40 px)."""
    img = Image.new("RGBA", (20, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    outline = (24, 18, 24, 255)
    skin = (240, 198, 162, 255)
    hair = (242, 206, 86, 255)
    hair_sh = (204, 158, 48, 255)
    shirt = (224, 96, 52, 255)  # warm bright orange/coral tee
    shirt_sh = (182, 68, 36, 255)
    shorts = (58, 92, 138, 255)
    shoes = (214, 62, 54, 255)

    leg_off = [0, -1, 0, 1][step % 4]
    bob = [0, -1, 0, -1][step % 4]

    d.ellipse([4, 35, 16, 39], fill=(0, 0, 0, 80))

    # Legs
    d.rectangle([6 + leg_off, 28 + bob, 9 + leg_off, 35], fill=skin, outline=outline)
    d.rectangle([11 - leg_off, 28 + bob, 14 - leg_off, 35], fill=skin, outline=outline)
    d.rectangle([5 + leg_off, 34, 9 + leg_off, 37], fill=shoes, outline=outline)
    d.rectangle([11 - leg_off, 34, 15 - leg_off, 37], fill=shoes, outline=outline)
    d.rectangle([5, 24 + bob, 14, 30 + bob], fill=shorts, outline=outline)

    # Torso
    d.rectangle([4, 15 + bob, 15, 25 + bob], fill=shirt, outline=outline)
    d.rectangle([12, 16 + bob, 14, 24 + bob], fill=shirt_sh)

    if cyborg:
        # Final B: lifted shirt showing embedded steel airfryer basket in chest!
        d.rectangle([5, 16 + bob, 14, 24 + bob], fill=(58, 62, 68, 255), outline=(22, 24, 28, 255))
        d.rectangle([6, 17 + bob, 13, 22 + bob], fill=(108, 114, 122, 255))
        d.line([(6, 19 + bob), (13, 19 + bob)], fill=(30, 32, 36, 255))
        d.rectangle([8, 20 + bob, 11, 21 + bob], fill=(220, 42, 24, 255))  # glowing red handle/slot
        # Rising warm glow
        d.point([(7, 16 + bob), (12, 16 + bob)], fill=(255, 140, 80, 220))

    # Arms
    if trapped:
        d.rectangle([1, 16, 4, 23], fill=skin, outline=outline)
        d.rectangle([15, 14, 19, 19], fill=(255, 110, 90, 255), outline=outline)  # reaching right, reddened
    else:
        d.rectangle([2, 16 + bob, 4, 24 + bob], fill=skin, outline=outline)
        arm_col = (242, 240, 232, 255) if bandage else skin
        d.rectangle([15, 16 + bob, 17, 24 + bob], fill=arm_col, outline=outline)

    # Head (slightly bigger proportion for cute LucasArts kid) with golden-blond hair
    d.rectangle([4, 4 + bob, 15, 15 + bob], fill=skin, outline=outline)
    d.rectangle([4, 2 + bob, 15, 7 + bob], fill=hair, outline=outline)
    d.line([(5, 6 + bob), (14, 6 + bob)], fill=hair_sh)
    d.point([(6, 1 + bob), (11, 1 + bob)], fill=hair)  # messy blond tuft
    d.point([(7, 1 + bob), (12, 1 + bob)], fill=hair_sh)
    if facing == "up":
        d.rectangle([4, 4 + bob, 15, 11 + bob], fill=hair)
        d.rectangle([5, 9 + bob, 14, 11 + bob], fill=hair_sh)
    elif facing == "down":
        if cyborg:
            # Twin glowing HAL-9000 red lens pupils!
            d.rectangle([6, 8 + bob, 8, 10 + bob], fill=(255, 30, 20, 255))
            d.rectangle([11, 8 + bob, 13, 10 + bob], fill=(255, 30, 20, 255))
            d.point([(7, 9 + bob), (12, 9 + bob)], fill=(255, 220, 180, 255))
        else:
            d.point([(7, 9 + bob), (12, 9 + bob)], fill=outline)
        if talk == 1:
            d.rectangle([8, 12 + bob, 11, 14 + bob], fill=(120, 48, 48, 255))
        elif talk == 2:
            d.line([(8, 13 + bob), (11, 13 + bob)], fill=(120, 48, 48, 255))
        elif cyborg:
            d.line([(7, 13 + bob), (12, 13 + bob)], fill=(80, 30, 30, 255))  # eerie impassive smile
        else:
            d.line([(8, 13 + bob), (11, 13 + bob)], fill=(180, 120, 95, 255))
    elif facing == "right":
        d.rectangle([4, 4 + bob, 9, 10 + bob], fill=hair)
        d.line([(5, 9 + bob), (8, 9 + bob)], fill=hair_sh)
        d.point([(13, 9 + bob)], fill=(255, 30, 20, 255) if cyborg else outline)
    elif facing == "left":
        d.rectangle([10, 4 + bob, 15, 10 + bob], fill=hair)
        d.line([(11, 9 + bob), (14, 9 + bob)], fill=hair_sh)
        d.point([(6, 9 + bob)], fill=(255, 30, 20, 255) if cyborg else outline)
    return img


def draw_airfryer(mode="off", frame=0):
    """Draw the giant retro-industrial brushed-steel Airfryer (36x38 px)."""
    img = Image.new("RGBA", (36, 38), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    dx = 0
    if mode == "cooking":
        dx = -1 if frame % 2 == 0 else 1
    elif mode == "overdrive":
        dx = -1 if frame % 2 == 0 else 1

    # Rubber feet
    d.rectangle([7 + dx, 33, 11 + dx, 36], fill=(24, 24, 28, 255))
    d.rectangle([25 + dx, 33, 29 + dx, 36], fill=(24, 24, 28, 255))
    # Main brushed-steel industrial body
    body_col = (68, 72, 80, 255)
    if mode == "overdrive":
        body_col = (118, 56, 48, 255)
    elif mode == "destroyed":
        body_col = (44, 42, 46, 255)
    d.rounded_rectangle([4 + dx, 4, 31 + dx, 34], radius=4, fill=body_col, outline=(18, 18, 22, 255))
    d.rectangle([6 + dx, 6, 12 + dx, 32], fill=(92, 96, 106, 255) if mode != "destroyed" else (58, 54, 58, 255))
    # Side cooling vents
    for vy in (10, 14, 18):
        d.line([(26 + dx, vy), (30 + dx, vy)], fill=(24, 24, 28, 255))

    # Basket seam
    basket_dy = 4 if mode == "open_trap" else 0
    d.rectangle([7 + dx, 20 + basket_dy, 27 + dx, 32 + basket_dy], fill=(48, 50, 56, 255), outline=(18, 18, 22, 255))
    # Basket dark opening when open_trap
    if mode == "open_trap":
        d.rectangle([8 + dx, 18, 26 + dx, 22], fill=(32, 10, 8, 255))
        d.line([(10 + dx, 19), (24 + dx, 19)], fill=(220, 90, 40, 255))
        # Steam wisps
        sy = frame * 2
        d.point([(12, 14 - sy), (18, 12 - sy), (22, 15 - sy)], fill=(245, 232, 210, 190))
    # Handle
    d.rectangle([13 + dx, 23 + basket_dy, 21 + dx, 29 + basket_dy], fill=(28, 28, 32, 255), outline=(130, 134, 144, 255))

    # Central HAL-9000 red rotary dial
    eye_outer = (108, 20, 20, 255)
    eye_core = (60, 14, 14, 255)
    if mode == "off":
        eye_outer = (54, 34, 34, 255)
    elif mode == "red_eye":
        intens = [180, 255, 210][frame % 3]
        eye_core = (intens, 20, 20, 255)
    elif mode in ("cooking", "open_trap"):
        eye_core = (255, 34, 20, 255)
    elif mode == "overdrive":
        eye_outer = (255, 45, 20, 255)
        eye_core = (255, 215, 110, 255)
    elif mode == "destroyed":
        eye_outer = (32, 26, 26, 255)
        eye_core = (20, 18, 18, 255)

    d.ellipse([12 + dx, 7, 22 + dx, 17], fill=eye_outer, outline=(18, 18, 22, 255))
    d.ellipse([14 + dx, 9, 20 + dx, 15], fill=eye_core)
    if mode in ("red_eye", "cooking", "open_trap", "overdrive"):
        d.point([(16 + dx, 10)], fill=(255, 230, 210, 255))
    if mode == "destroyed":
        # Cracks & smoke
        d.line([(9, 8), (18, 15), (25, 11)], fill=(200, 220, 255, 180) if frame == 0 else (90, 90, 95, 220))
        d.ellipse([14, 0 if frame else 2, 20, 6], fill=(130, 130, 138, 150))
    return img


def draw_melting_title_frame(frame, total=12):
    """Blood-red 'AIRFRYER' title melting like wax/hot metal under extreme heat."""
    img = Image.new("RGBA", (320, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf", 48)
    except Exception:
        font = ImageFont.load_default()
    text = "AIRFRYER"
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    tx = (320 - tw) // 2
    ty = 12
    # Glow behind text
    d.text((tx, ty), text, font=font, fill=(130, 12, 12, 255))
    d.text((tx - 1, ty - 1), text, font=font, fill=(228, 24, 24, 255))
    # Melting drips grow with frame index
    if frame > 0:
        arr = np.array(img)
        rng = np.random.default_rng(99)
        drip_cols = rng.integers(tx + 4, tx + tw - 4, size=26)
        drip_len = int((frame / (total - 1)) * 34)
        for col in drip_cols:
            # Find lowest bright red pixel in column
            ys = np.where(arr[:, col, 0] > 180)[0]
            if len(ys) > 0:
                bot = ys[-1]
                length = int(drip_len * (0.4 + 0.6 * ((col * 17) % 10) / 10.0))
                for y in range(bot, min(88, bot + length)):
                    t = (y - bot) / max(1, length)
                    arr[y, col] = [int(228 - 90 * t), int(24 + 35 * (1 - t)), 16, 255]
                    if t > 0.7 and col + 1 < 320:
                        arr[y, col + 1] = [190, 20, 16, 255]
        # Slight horizontal heat wobble
        shift_img = Image.fromarray(arr, "RGBA")
        out = Image.new("RGBA", (320, 90), (0, 0, 0, 0))
        for y in range(90):
            dx = int(math.sin(y * 0.25 + frame * 0.7) * (frame * 0.18))
            row = shift_img.crop((0, y, 320, y + 1))
            out.paste(row, (dx, y))
        return out
    return img


def draw_item_icon(name):
    """Draw a crisp 32x24 pixel-art inventory icon."""
    img = Image.new("RGBA", (32, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ol = (20, 16, 20, 255)
    if name == "manual":
        d.rectangle([7, 3, 24, 20], fill=(224, 208, 146, 255), outline=ol)
        d.line([(10, 7), (21, 7)], fill=(90, 70, 48, 255))
        d.line([(10, 10), (21, 10)], fill=(90, 70, 48, 255))
        # Panicked chicken doodle!
        d.ellipse([12, 12, 19, 18], fill=(255, 244, 200, 255), outline=(140, 40, 30, 255))
        d.point([(14, 14), (17, 14)], fill=ol)
    elif name == "croquettes":
        d.rectangle([4, 6, 27, 19], fill=(168, 204, 224, 255), outline=ol)
        for cx in (9, 15, 21):
            d.ellipse([cx - 3, 10, cx + 3, 16], fill=(198, 146, 78, 255), outline=(120, 78, 32, 255))
    elif name == "kitchen_cloth":
        d.polygon([(6, 6), (25, 5), (27, 18), (5, 19)], fill=(238, 232, 220, 255), outline=ol)
        d.line([(10, 6), (10, 18)], fill=(196, 62, 54, 255), width=2)
        d.line([(20, 6), (20, 18)], fill=(196, 62, 54, 255), width=2)
    elif name == "wet_cloth":
        d.polygon([(6, 6), (25, 5), (27, 18), (5, 19)], fill=(162, 196, 224, 255), outline=ol)
        d.line([(10, 6), (10, 18)], fill=(130, 72, 92, 255), width=2)
        d.line([(20, 6), (20, 18)], fill=(130, 72, 92, 255), width=2)
        d.point([(13, 21), (19, 22), (25, 20)], fill=(96, 178, 255, 255))
    elif name == "toy_goku":
        d.rectangle([12, 8, 19, 18], fill=(236, 118, 32, 255), outline=ol)
        d.rectangle([12, 4, 19, 9], fill=(240, 198, 160, 255), outline=ol)
        d.polygon([(11, 5), (14, 1), (16, 4), (19, 1), (21, 5)], fill=(28, 26, 30, 255))
        d.rectangle([12, 18, 15, 22], fill=(42, 68, 146, 255))
        d.rectangle([16, 18, 19, 22], fill=(42, 68, 146, 255))
    elif name == "toy_batman":
        d.polygon([(7, 9), (24, 9), (26, 21), (5, 21)], fill=(38, 40, 52, 255), outline=ol)
        d.rectangle([12, 8, 19, 18], fill=(82, 86, 98, 255), outline=ol)
        d.rectangle([12, 4, 19, 8], fill=(38, 40, 52, 255), outline=ol)
        d.point([(12, 3), (19, 3)], fill=(38, 40, 52, 255))
        d.rectangle([14, 10, 17, 12], fill=(235, 205, 60, 255))
    elif name == "toy_red_car":
        d.polygon([(4, 12), (9, 7), (21, 7), (27, 12), (27, 17), (4, 17)], fill=(214, 34, 34, 255), outline=ol)
        d.rectangle([10, 9, 19, 12], fill=(164, 206, 232, 255))
        d.ellipse([6, 15, 11, 20], fill=(28, 28, 32, 255))
        d.ellipse([20, 15, 25, 20], fill=(28, 28, 32, 255))
        d.point([(26, 13)], fill=(255, 240, 140, 255))
    elif name == "golden_sculpture":
        d.ellipse([5, 5, 26, 20], fill=(218, 162, 54, 255), outline=(112, 72, 20, 255))
        d.ellipse([9, 8, 22, 16], fill=(242, 194, 86, 255))
        d.ellipse([18, 11, 24, 17], fill=(210, 42, 36, 255), outline=ol)  # Christine red wheel!
    elif name == "mic_plush":
        d.ellipse([9, 4, 22, 17], fill=(238, 132, 42, 255), outline=ol)
        d.ellipse([7, 13, 24, 21], fill=(224, 114, 32, 255), outline=ol)
        d.point([(13, 9), (18, 9)], fill=ol)
        d.ellipse([14, 11, 17, 13], fill=(92, 46, 22, 255))
    elif name == "screwdriver":
        d.line([(6, 18), (19, 7)], fill=(192, 198, 208, 255), width=3)
        d.polygon([(18, 6), (26, 3), (27, 8), (21, 11)], fill=(214, 52, 42, 255), outline=ol)
    elif name == "slipper":
        d.ellipse([4, 9, 27, 19], fill=(78, 116, 168, 255), outline=ol)
        d.ellipse([6, 11, 17, 17], fill=(168, 188, 212, 255))
    elif name == "bathroom_towel":
        d.rounded_rectangle([6, 5, 25, 19], radius=3, fill=(214, 112, 84, 255), outline=ol)
        d.line([(8, 10), (23, 10)], fill=(172, 78, 56, 255), width=2)
        d.line([(8, 15), (23, 15)], fill=(172, 78, 56, 255), width=2)
    elif name == "smartphone":
        d.rounded_rectangle([10, 2, 21, 21], radius=2, fill=(34, 36, 44, 255), outline=ol)
        d.rectangle([12, 5, 19, 17], fill=(56, 184, 168, 255))  # Wallapop teal!
        d.ellipse([13, 8, 18, 13], fill=(255, 255, 255, 255))
    elif name == "metal_pot":
        d.rectangle([7, 7, 24, 19], fill=(172, 178, 188, 255), outline=ol)
        d.ellipse([7, 5, 24, 9], fill=(92, 98, 108, 255), outline=ol)
        d.line([(3, 10), (7, 10)], fill=ol, width=2)
        d.line([(24, 10), (28, 10)], fill=ol, width=2)
    elif name == "pot_with_water":
        d.rectangle([7, 7, 24, 19], fill=(172, 178, 188, 255), outline=ol)
        d.ellipse([7, 5, 24, 9], fill=(64, 156, 232, 255), outline=ol)
        d.line([(3, 10), (7, 10)], fill=ol, width=2)
        d.line([(24, 10), (28, 10)], fill=ol, width=2)
        d.point([(12, 7), (18, 7)], fill=(210, 240, 255, 255))
    elif name == "sobrassada_toast":
        d.rounded_rectangle([5, 7, 26, 18], radius=3, fill=(198, 146, 82, 255), outline=ol)
        d.rounded_rectangle([7, 9, 24, 16], radius=2, fill=(216, 62, 34, 255))  # Mallorcan sobrassada!
        d.point([(11, 11), (18, 13), (21, 11)], fill=(238, 110, 62, 255))
    return img


def generate_sprites_and_ui(overwrite_all=False, overwrite_chars=False):
    print("Generating/syncing pixel-art sprites, animations, 16 inventory icons, and UI elements...")
    manifest = {
        "sprites": [],  # list of {id, file, alpha}
        "views": [],    # list of {name, loops: [[spriteId, ...]]}
        "items": [],    # list of {id, scriptName, spriteId, localeKey}
    }
    next_id = 1

    def add_spr(name, img, subdir="sprites", alpha=True, is_char=False):
        nonlocal next_id
        folder = os.path.join(ART, subdir)
        path = os.path.join(folder, name)
        rel = save_spr(img, path, overwrite=(overwrite_all or (overwrite_chars and is_char)))
        sid = next_id
        next_id += 1
        manifest["sprites"].append({"id": sid, "file": rel, "alpha": alpha})
        return sid

    # --- UI Cursors (slots 1..2) ---
    cur_norm = Image.new("RGBA", (15, 15), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cur_norm)
    cd.line([(7, 0), (7, 5)], fill=(255, 255, 255, 255))
    cd.line([(7, 9), (7, 14)], fill=(255, 255, 255, 255))
    cd.line([(0, 7), (5, 7)], fill=(255, 255, 255, 255))
    cd.line([(9, 7), (14, 7)], fill=(255, 255, 255, 255))
    cd.point([(7, 7)], fill=(255, 80, 60, 255))
    cur_norm_id = add_spr("cursor_cross.png", cur_norm, subdir="ui")

    cur_hi = cur_norm.copy()
    hd = ImageDraw.Draw(cur_hi)
    hd.ellipse([4, 4, 10, 10], outline=(255, 210, 60, 255))
    cur_hi_id = add_spr("cursor_cross_hi.png", cur_hi, subdir="ui")

    # --- Character Switch Portraits (28x28) ---
    def make_portrait(is_adria, active=True):
        p = Image.new("RGBA", (28, 28), (38, 28, 36, 255) if active else (24, 20, 26, 255))
        pd = ImageDraw.Draw(p)
        pd.rectangle([0, 0, 27, 27], outline=(230, 180, 70, 255) if active else (96, 84, 96, 255), width=1)
        src = draw_adria("down", 0, 0, False) if is_adria else draw_eliott("down", 0, 0)
        crop = src.crop((4, 1, 24, 21)) if is_adria else src.crop((1, 1, 19, 19))
        crop = crop.resize((22, 22), Image.Resampling.NEAREST)
        p.paste(crop, (3, 3), crop)
        return p

    p_adria_on = add_spr("portrait_adria_on.png", make_portrait(True, True), subdir="ui", is_char=True)
    p_adria_off = add_spr("portrait_adria_off.png", make_portrait(True, False), subdir="ui", is_char=True)
    p_eliott_on = add_spr("portrait_eliott_on.png", make_portrait(False, True), subdir="ui", is_char=True)
    p_eliott_off = add_spr("portrait_eliott_off.png", make_portrait(False, False), subdir="ui", is_char=True)

    manifest["ui"] = {
        "cursorNormal": cur_norm_id,
        "cursorHighlight": cur_hi_id,
        "portraitAdriaOn": p_adria_on,
        "portraitAdriaOff": p_adria_off,
        "portraitEliottOn": p_eliott_on,
        "portraitEliottOff": p_eliott_off,
    }

    # --- 16 Inventory Item Icons ---
    item_defs = [
        ("iManual", "manual"),
        ("iCroquettes", "croquettes"),
        ("iKitchenCloth", "kitchen_cloth"),
        ("iWetCloth", "wet_cloth"),
        ("iToyGoku", "toy_goku"),
        ("iToyBatman", "toy_batman"),
        ("iToyRedCar", "toy_red_car"),
        ("iGoldenSculpture", "golden_sculpture"),
        ("iMicPlush", "mic_plush"),
        ("iScrewdriver", "screwdriver"),
        ("iSlipper", "slipper"),
        ("iBathroomTowel", "bathroom_towel"),
        ("iSmartphone", "smartphone"),
        ("iMetalPot", "metal_pot"),
        ("iPotWithWater", "pot_with_water"),
        ("iSobrassadaToast", "sobrassada_toast"),
    ]
    for script_name, key in item_defs:
        sid = add_spr(f"item_{key}.png", draw_item_icon(key), subdir="items")
        manifest["items"].append({"scriptName": script_name, "key": key, "spriteId": sid})

    # --- Helper to build AGS 4-direction View ---
    def build_char_view(name, draw_fn):
        loops = []
        # AGS loop order: 0=down, 1=left, 2=right, 3=up
        for facing in ("down", "left", "right", "up"):
            frames = []
            for st in range(4):
                frames.append(add_spr(f"{name}_{facing}_{st}.png", draw_fn(facing, st, 0), is_char=True))
            loops.append(frames)
        manifest["views"].append({"name": name, "loops": loops})

    def build_talk_view(name, draw_fn):
        loops = []
        for facing in ("down", "left", "right", "up"):
            frames = []
            for tk in range(3):
                frames.append(add_spr(f"{name}_{facing}_{tk}.png", draw_fn(facing, 0, tk), is_char=True))
            loops.append(frames)
        manifest["views"].append({"name": name, "loops": loops})

    build_char_view("vAdriaWalk", lambda f, s, t: draw_adria(f, s, t, False, False))
    build_talk_view("vAdriaTalk", lambda f, s, t: draw_adria(f, s, t, False, False))
    build_char_view("vAdriaSingedWalk", lambda f, s, t: draw_adria(f, s, t, True, False))
    build_talk_view("vAdriaSingedTalk", lambda f, s, t: draw_adria(f, s, t, True, False))
    build_char_view("vEliottWalk", lambda f, s, t: draw_eliott(f, s, t, False, False, False))
    build_talk_view("vEliottTalk", lambda f, s, t: draw_eliott(f, s, t, False, False, False))
    build_char_view("vEliottBandagedWalk", lambda f, s, t: draw_eliott(f, s, t, True, False, False))
    build_talk_view("vEliottCyborgTalk", lambda f, s, t: draw_eliott(f, s, t, False, True, False))

    # Special single-frame sprites
    props = {}
    props["eliottTrapped"] = add_spr("eliott_trapped.png", draw_eliott("right", 0, 1, False, False, True), is_char=True)
    manifest["views"].append({"name": "vEliottTrapped", "loops": [[props["eliottTrapped"]]]})
    props["eliottCyborg"] = add_spr("eliott_cyborg.png", draw_eliott("down", 0, 0, False, True, False), is_char=True)

    # Airfryer FSM animation sprites
    af_modes = [
        ("off", 1),
        ("red_eye", 3),
        ("cooking", 2),
        ("open_trap", 2),
        ("overdrive", 2),
        ("destroyed", 2),
    ]
    af_loops = []
    for mode, count in af_modes:
        frames = []
        for fr in range(count):
            sid = add_spr(f"airfryer_{mode}_{fr}.png", draw_airfryer(mode, fr))
            frames.append(sid)
            if fr == 0:
                props[f"af_{mode}"] = sid
        af_loops.append(frames)
    manifest["views"].append({"name": "vAirfryer", "loops": af_loops})

    # Dangling unplugged cable
    cable = Image.new("RGBA", (14, 20), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cable)
    cd.line([(3, 0), (5, 8), (4, 15)], fill=(20, 20, 24, 255), width=2)
    cd.rectangle([2, 14, 7, 19], fill=(38, 38, 44, 255), outline=(14, 14, 16, 255))
    cd.line([(3, 19), (3, 20)], fill=(190, 196, 204, 255))
    cd.line([(6, 19), (6, 20)], fill=(190, 196, 204, 255))
    props["cableUnplugged"] = add_spr("prop_cable_unplugged.png", cable)

    # Scorched floor drag smudges (organic perspective-angled translucent soot)
    scorch = Image.new("RGBA", (120, 16), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scorch)
    rng_s = np.random.default_rng(314)
    for x in range(4, 115):
        t = (x - 4) / 110.0
        yc = 12.5 - 9.0 * t
        fade = np.sin(t * np.pi)
        for track in (-2, 2):
            for dy in (-1, 0, 1):
                if rng_s.random() < (0.35 + 0.45 * fade):
                    a = int((55 + rng_s.integers(0, 61)) * (0.45 + 0.55 * fade) * (1.0 if dy == 0 else 0.55))
                    yy = int(round(yc + track + dy))
                    if 0 <= yy < 16:
                        sd.point((x, yy), fill=(36, 20, 14, a))
    props["scorchMarks"] = add_spr("prop_scorch_marks.png", scorch)

    # Mallorcan cockroach (2 scurry frames)
    roach_frames = []
    for rf in range(2):
        r = Image.new("RGBA", (14, 10), (0, 0, 0, 0))
        rd = ImageDraw.Draw(r)
        rd.ellipse([3, 3, 11, 7], fill=(84, 46, 22, 255), outline=(36, 18, 8, 255))
        rd.line([(10, 4), (13, 2 if rf == 0 else 3)], fill=(44, 24, 12, 255))
        rd.line([(10, 6), (13, 8 if rf == 0 else 7)], fill=(44, 24, 12, 255))
        rd.point([(5, 2 + rf), (7, 8 - rf), (9, 2 + rf)], fill=(36, 18, 8, 255))
        roach_frames.append(add_spr(f"prop_cockroach_{rf}.png", r))
    props["cockroach"] = roach_frames[0]
    manifest["views"].append({"name": "vCockroach", "loops": [roach_frames]})

    # Glowing red-hot door latch
    latch = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    ld = ImageDraw.Draw(latch)
    ld.ellipse([0, 0, 13, 13], fill=(255, 65, 20, 110))
    ld.rectangle([4, 5, 10, 9], fill=(255, 175, 70, 255), outline=(220, 30, 10, 255))
    props["redHotLatch"] = add_spr("prop_red_hot_latch.png", latch)

    # Steam cloud (CRAC-XSSS!)
    steam = Image.new("RGBA", (80, 64), (0, 0, 0, 0))
    stm = ImageDraw.Draw(steam)
    for cx, cy, rad in [(26, 36, 18), (44, 28, 22), (56, 38, 16), (38, 18, 14), (18, 28, 13)]:
        stm.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(238, 242, 248, 185))
    props["steamCloud"] = add_spr("fx_steam_cloud.png", steam)

    # Wallapop trash bin glowing red LED (Final A)
    led = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    ledd = ImageDraw.Draw(led)
    ledd.ellipse([0, 0, 15, 15], fill=(255, 20, 20, 120))
    ledd.ellipse([5, 5, 10, 10], fill=(255, 40, 30, 255))
    ledd.point([(7, 6)], fill=(255, 210, 200, 255))
    props["trashLed"] = add_spr("fx_trash_led.png", led)

    # Room manual prop (small yellowed paper on wood table)
    man = draw_item_icon("manual").resize((18, 14), Image.Resampling.NEAREST)
    props["manualProp"] = add_spr("prop_manual.png", man)

    # Melting blood-red AIRFRYER title animation (12 frames)
    title_frames = []
    for tf in range(12):
        sid = add_spr(f"title_melt_{tf:02d}.png", draw_melting_title_frame(tf, 12))
        title_frames.append(sid)
    props["titleMelt0"] = title_frames[0]
    manifest["views"].append({"name": "vTitleMelt", "loops": [title_frames]})

    # Mic plushie room prop
    mic_prop = draw_item_icon("mic_plush").resize((18, 14), Image.Resampling.NEAREST)
    props["micProp"] = add_spr("prop_mic_plush.png", mic_prop)

    # Sobrassada plate room prop (terrace table Epilogue)
    sob_prop = draw_item_icon("sobrassada_toast").resize((22, 16), Image.Resampling.NEAREST)
    props["sobrassadaProp"] = add_spr("prop_sobrassada.png", sob_prop)

    # Croquette plate prop (Act 1)
    croq_prop = draw_item_icon("croquettes").resize((20, 14), Image.Resampling.NEAREST)
    props["croquettesProp"] = add_spr("prop_croquettes.png", croq_prop)

    # Flying manual vortex prop (Act 3)
    fly_man = draw_item_icon("manual").resize((16, 12), Image.Resampling.NEAREST).rotate(22, expand=True)
    props["flyingManual"] = add_spr("prop_flying_manual.png", fly_man)

    manifest["props"] = props

    # Rooms definition for AgsProjectSync.cs
    manifest["rooms"] = [
        {
            "number": 1, "name": "Language Select", "showPlayer": False,
            "bgs": ["art/backgrounds/bg_language.png"],
            "walk": "art/masks/lang_walk.png", "walkbehind": "art/masks/lang_walkbehind.png",
            "hotspots": "art/masks/lang_hotspots.png", "regions": "art/masks/lang_regions.png",
            "hotspotDefs": [], "objects": [],
        },
        {
            "number": 2, "name": "Prologue Intro", "showPlayer": False,
            "bgs": ["art/backgrounds/bg_intro.png"],
            "walk": "art/masks/intro_walk.png", "walkbehind": "art/masks/intro_walkbehind.png",
            "hotspots": "art/masks/intro_hotspots.png", "regions": "art/masks/intro_regions.png",
            "hotspotDefs": [],
            "objects": [
                {"name": "oTitleMelt", "x": 80, "y": 155, "sprite": props["titleMelt0"], "visible": False, "clickable": False},
            ],
        },
        {
            "number": 3, "name": "Kitchen", "showPlayer": True,
            "bgs": [
                "art/backgrounds/kitchen_sunset.png",
                "art/backgrounds/kitchen_night.png",
                "art/backgrounds/kitchen_afternoon.png",
                "art/backgrounds/kitchen_overdrive.png",
                "art/backgrounds/kitchen_soot_morning.png",
            ],
            "walk": "art/masks/kitchen_walk.png", "walkbehind": "art/masks/kitchen_walkbehind.png",
            "walkBehindBaselines": {},
            "hotspots": "art/masks/kitchen_hotspots.png", "regions": "art/masks/kitchen_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hHallwayDoor", "walkX": 336, "walkY": 168},
                {"id": 2, "name": "hTerraceDoor", "walkX": 78, "walkY": 158},
                {"id": 3, "name": "hWoodTable", "walkX": 170, "walkY": 140},
                {"id": 4, "name": "hAirfryer", "walkX": 172, "walkY": 140},
                {"id": 5, "name": "hSinkCounter", "walkX": 332, "walkY": 160},
                {"id": 6, "name": "hFreezer", "walkX": 265, "walkY": 136},
                {"id": 7, "name": "hFaucet", "walkX": 336, "walkY": 162},
                {"id": 8, "name": "hStove", "walkX": 328, "walkY": 154},
                {"id": 9, "name": "hOven", "walkX": 298, "walkY": 138},
                {"id": 10, "name": "hWallShelves", "walkX": 170, "walkY": 138},
            ],
            "objects": [
                {"name": "oAirfryer", "x": 156, "y": 62, "sprite": props["af_off"], "visible": True, "clickable": True},
                {"name": "oManual", "x": 130, "y": 62, "sprite": props["manualProp"], "visible": True, "clickable": True},
                {"name": "oCable", "x": 194, "y": 82, "sprite": props["cableUnplugged"], "visible": True, "clickable": True},
                {"name": "oCockroach", "x": 240, "y": 168, "sprite": props["cockroach"], "visible": False, "clickable": True},
                {"name": "oScorchMarks", "x": 54, "y": 152, "sprite": props["scorchMarks"], "visible": False, "clickable": False},
                {"name": "oRedHotLatch", "x": 400, "y": 84, "sprite": props["redHotLatch"], "visible": False, "clickable": False},
                {"name": "oSteamCloud", "x": 134, "y": 98, "sprite": props["steamCloud"], "visible": False, "clickable": False},
                {"name": "oCroquettesPlate", "x": 198, "y": 62, "sprite": props["croquettesProp"], "visible": False, "clickable": False},
                {"name": "oFlyingManual", "x": 240, "y": 60, "sprite": props["flyingManual"], "visible": False, "clickable": False},
            ],
        },
        {
            "number": 4, "name": "Hallway", "showPlayer": True,
            "bgs": [
                "art/backgrounds/hallway_normal.png",
                "art/backgrounds/hallway_red_night.png",
            ],
            "walk": "art/masks/hallway_walk.png", "walkbehind": "art/masks/hallway_walkbehind.png",
            "walkBehindBaselines": {},
            "hotspots": "art/masks/hallway_hotspots.png", "regions": "art/masks/hallway_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hPoster2001", "walkX": 128, "walkY": 174},
                {"id": 2, "name": "hPosterChristine", "walkX": 192, "walkY": 174},
                {"id": 3, "name": "hPosterGremlins", "walkX": 246, "walkY": 174},
                {"id": 4, "name": "hPosterTheThing", "walkX": 364, "walkY": 174},
                {"id": 5, "name": "hDigitalClock", "walkX": 298, "walkY": 174},
                {"id": 6, "name": "hKitchenDoor", "walkX": 190, "walkY": 164},
                {"id": 7, "name": "hEliottDoor", "walkX": 298, "walkY": 166},
                {"id": 8, "name": "hLivingDoor", "walkX": 424, "walkY": 174},
                {"id": 9, "name": "hBathroomDoor", "walkX": 58, "walkY": 174},
                {"id": 10, "name": "hComicsLeft", "walkX": 128, "walkY": 174},
                {"id": 11, "name": "hComicsRight", "walkX": 364, "walkY": 174},
            ],
            "objects": [],
        },
        {
            "number": 5, "name": "Terrace", "showPlayer": True,
            "bgs": [
                "art/backgrounds/terrace_night.png",
                "art/backgrounds/terrace_morning.png",
            ],
            "walk": "art/masks/terrace_walk.png", "walkbehind": "art/masks/terrace_walkbehind.png",
            "walkBehindBaselines": {"1": 144, "2": 186},
            "hotspots": "art/masks/terrace_hotspots.png", "regions": "art/masks/terrace_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hTrashBin", "walkX": 86, "walkY": 168},
                {"id": 2, "name": "hOutdoorTable", "walkX": 286, "walkY": 152},
                {"id": 3, "name": "hClothesline", "walkX": 136, "walkY": 164},
                {"id": 4, "name": "hPalmaSkyline", "walkX": 220, "walkY": 144},
                {"id": 5, "name": "hSlidingDoor", "walkX": 372, "walkY": 156},
                {"id": 6, "name": "hPottedPlants", "walkX": 148, "walkY": 156},
            ],
            "objects": [
                {"name": "oTerraceAirfryer", "x": 274, "y": 106, "sprite": props["af_off"], "visible": False, "clickable": True},
                {"name": "oTrashLed", "x": 38, "y": 134, "sprite": props["trashLed"], "visible": False, "clickable": False},
                {"name": "oSobrassadaPlate", "x": 280, "y": 108, "sprite": props["sobrassadaProp"], "visible": False, "clickable": True},
            ],
        },
        {
            "number": 6, "name": "Eliott Bedroom", "showPlayer": True,
            "bgs": ["art/backgrounds/bedroom_day.png"],
            "walk": "art/masks/bedroom_walk.png", "walkbehind": "art/masks/bedroom_walkbehind.png",
            "walkBehindBaselines": {},
            "hotspots": "art/masks/bedroom_hotspots.png", "regions": "art/masks/bedroom_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hToyBox", "walkX": 252, "walkY": 156},
                {"id": 2, "name": "hBed", "walkX": 156, "walkY": 158},
                {"id": 3, "name": "hMicSpot", "walkX": 116, "walkY": 158},
                {"id": 4, "name": "hDbzPoster", "walkX": 314, "walkY": 158},
                {"id": 5, "name": "hWindow", "walkX": 394, "walkY": 162},
                {"id": 6, "name": "hHallwayDoor", "walkX": 74, "walkY": 162},
                {"id": 7, "name": "hDesk", "walkX": 324, "walkY": 158},
            ],
            "objects": [
                {"name": "oMicPlush", "x": 106, "y": 106, "sprite": props["micProp"], "visible": True, "clickable": True},
            ],
        },
        {
            "number": 7, "name": "Living Room", "showPlayer": True,
            "bgs": ["art/backgrounds/living_room_day.png"],
            "walk": "art/masks/living_walk.png", "walkbehind": "art/masks/living_walkbehind.png",
            "walkBehindBaselines": {"1": 178},
            "hotspots": "art/masks/living_hotspots.png", "regions": "art/masks/living_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hTvCrt", "walkX": 362, "walkY": 156},
                {"id": 2, "name": "hVhsPlayer", "walkX": 366, "walkY": 158},
                {"id": 3, "name": "hVhsTapes", "walkX": 376, "walkY": 164},
                {"id": 4, "name": "hToolbox", "walkX": 292, "walkY": 160},
                {"id": 5, "name": "hBookshelves", "walkX": 230, "walkY": 142},
                {"id": 6, "name": "hCrookedFrame", "walkX": 306, "walkY": 146},
                {"id": 7, "name": "hHallwayDoor", "walkX": 196, "walkY": 164},
                {"id": 8, "name": "hSofa", "walkX": 194, "walkY": 168},
            ],
            "objects": [],
        },
        {
            "number": 8, "name": "Bathroom", "showPlayer": True,
            "bgs": ["art/backgrounds/bathroom_day.png"],
            "walk": "art/masks/bathroom_walk.png", "walkbehind": "art/masks/bathroom_walkbehind.png",
            "walkBehindBaselines": {"1": 186},
            "hotspots": "art/masks/bathroom_hotspots.png", "regions": "art/masks/bathroom_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hMirror", "walkX": 114, "walkY": 160},
                {"id": 2, "name": "hMedicineCabinet", "walkX": 124, "walkY": 156},
                {"id": 3, "name": "hSinkFaucet", "walkX": 114, "walkY": 164},
                {"id": 4, "name": "hTowelBar", "walkX": 228, "walkY": 158},
                {"id": 5, "name": "hCleaningBucket", "walkX": 288, "walkY": 174},
                {"id": 6, "name": "hHallwayDoor", "walkX": 398, "walkY": 174},
                {"id": 7, "name": "hSlipperSpot", "walkX": 146, "walkY": 166},
                {"id": 8, "name": "hWashingMachine", "walkX": 344, "walkY": 174},
            ],
            "objects": [],
        },
        {
            "number": 9, "name": "Credits", "showPlayer": False,
            "bgs": ["art/backgrounds/bg_credits.png"],
            "walk": "art/masks/credits_walk.png", "walkbehind": "art/masks/credits_walkbehind.png",
            "hotspots": "art/masks/credits_hotspots.png", "regions": "art/masks/credits_regions.png",
            "hotspotDefs": [], "objects": [],
        },
    ]

    with open(os.path.join(ART, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    # Generate ags-project/Constants.ash directly from manifest (UTF-8 no BOM!)
    def camel_to_upper_snake(name):
        out = []
        for i, ch in enumerate(name):
            if ch.isupper() and i > 0 and (name[i - 1].islower() or (i + 1 < len(name) and name[i + 1].islower())):
                out.append("_")
            out.append(ch.upper())
        return "".join(out)

    const_lines = [
        "// Auto-generated by tools/generate_art.py — do not edit directly.",
        f"#define SPR_CURSOR_NORM {manifest['ui']['cursorNormal']}",
        f"#define SPR_CURSOR_HI {manifest['ui']['cursorHighlight']}",
        f"#define SPR_PORTRAIT_ADRIA_ON {manifest['ui']['portraitAdriaOn']}",
        f"#define SPR_PORTRAIT_ADRIA_OFF {manifest['ui']['portraitAdriaOff']}",
        f"#define SPR_PORTRAIT_ELIOTT_ON {manifest['ui']['portraitEliottOn']}",
        f"#define SPR_PORTRAIT_ELIOTT_OFF {manifest['ui']['portraitEliottOff']}",
        "",
    ]
    for vid, vdef in enumerate(manifest["views"], start=1):
        vname = vdef["name"]
        if vname.startswith("v"):
            vname = "V_" + camel_to_upper_snake(vname[1:])
        else:
            vname = "V_" + camel_to_upper_snake(vname)
        const_lines.append(f"#define {vname} {vid}")
    const_lines.append("")
    const_path = os.path.join(ROOT, "ags-project", "Constants.ash")
    with open(const_path, "wb") as f:
        f.write("\r\n".join(const_lines).encode("utf-8"))

    print(f"Wrote art/manifest.json + ags-project/Constants.ash: {len(manifest['sprites'])} sprites, {len(manifest['views'])} views, {len(manifest['items'])} items, {len(manifest['rooms'])} rooms.")


def verify():
    mpath = os.path.join(ART, "manifest.json")
    assert os.path.exists(mpath), "manifest.json missing!"
    with open(mpath, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    for r in manifest["rooms"]:
        for bg in r["bgs"]:
            p = os.path.join(ROOT, bg)
            assert os.path.exists(p), f"Missing bg: {p}"
            im = Image.open(p)
            assert im.size == (W, H), f"Wrong bg size for {bg}: {im.size}"
        for mk in [r["walk"], r["walkbehind"], r["hotspots"], r["regions"]]:
            p = os.path.join(ROOT, mk)
            assert os.path.exists(p), f"Missing mask: {p}"
            im = Image.open(p)
            assert im.size == (W, H) and im.mode == "P", f"Bad mask {mk}: {im.size} {im.mode}"
        if r.get("showPlayer"):
            walk_im = Image.open(os.path.join(ROOT, r["walk"]))
            for hd in r.get("hotspotDefs", []):
                wx, wy = hd["walkX"], hd["walkY"]
                assert walk_im.getpixel((wx, wy)) > 0, (
                    f"Room {r['number']} ({r['name']}) hotspot {hd['name']} walk point ({wx},{wy}) is NOT walkable!"
                )
    for s in manifest["sprites"]:
        p = os.path.join(ROOT, s["file"])
        assert os.path.exists(p), f"Missing sprite: {p}"
    print(f"[verify OK] {len(manifest['rooms'])} rooms, {len(manifest['sprites'])} sprites, all dimensions, modes & hotspot walk points valid.")


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify()
    else:
        ensure_dirs()
        force = "--force" in sys.argv
        chars_only = "--characters-only" in sys.argv
        reproc_bgs = "--reprocess-backgrounds" in sys.argv
        masks_only = "--masks-only" in sys.argv
        if force or reproc_bgs or not os.path.exists(os.path.join(BG_DIR, "kitchen_sunset.png")):
            generate_backgrounds()
        if force or masks_only or not os.path.exists(os.path.join(MASK_DIR, "kitchen_walk.png")) or not os.path.exists(os.path.join(MASK_DIR, "kitchen_hotspots.png")) or not os.path.exists(os.path.join(MASK_DIR, "living_walk.png")):
            generate_masks()
        generate_sprites_and_ui(overwrite_all=force, overwrite_chars=chars_only)
        verify()
