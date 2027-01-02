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
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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


TERRACE_TWINKLE_STARS = [
    (12, 16), (62, 6), (102, 7), (146, 11), (164, 21),
    (191, 6), (229, 13), (248, 25), (299, 11), (318, 7),
]


def make_terrace_night(rgb_play, out_name, colors=96):
    """Grade the Palma terrace illustration into an atmospheric 23:40 night scene.
    Keeps terrace_morning.png untouched by operating on a copy of the base playfield.
    """
    from collections import deque

    src = np.asarray(rgb_play, dtype=np.float32)
    lum = src.mean(axis=2)
    r, g, b = src[..., 0], src[..., 1], src[..., 2]

    # 1. Base cool moonlit night grade across the entire playfield
    arr = (src - 128.0) * 1.07 + 128.0
    arr *= 0.48
    arr[..., 0] = arr[..., 0] * 0.49 + 3.0
    arr[..., 1] = arr[..., 1] * 0.57 + 5.0
    arr[..., 2] = arr[..., 2] * 0.89 + 16.0

    # 2. Pixel-accurate BFS flood-fill for the sunset sky region (x < 332, y < 46)
    # Stop at dark outlines/hills/cathedral, warm roof/building silhouettes, and hanging clothes.
    sky_w, sky_h = 332, 46
    sky = np.zeros((PLAY_H, W), dtype=bool)
    visited = np.zeros((sky_h, sky_w), dtype=bool)

    def is_laundry_interior(x, y):
        # White towel (x=29..60, y=10..45): cool neutral/blueish cloth inside dark outline
        if 29 <= x <= 60 and 10 <= y < sky_h and (r[y, x] - b[y, x] < 24.0):
            return True
        # Blue shorts (x=62..78, y=16..45): blue cloth
        if 62 <= x <= 78 and 16 <= y < sky_h and (b[y, x] > r[y, x] + 8.0 or (r[y, x] - b[y, x] < 18.0 and lum[y, x] < 165.0)):
            return True
        # Tan towel (x=82..96, y=22..45): clipped strictly inside the cloth edges
        if 82 <= x <= 96 and 22 <= y < sky_h:
            return True
        return False

    def is_sky_candidate(x, y):
        if x < 0 or x >= sky_w or y < 0 or y >= sky_h:
            return False
        if lum[y, x] < 92.0:
            return False
        if (r[y, x] - b[y, x] > 65.0) and lum[y, x] < 130.0:
            return False
        # Exclude lower cathedral/roof ochre mass below y=30
        if y >= 32 and (r[y, x] - b[y, x] > 35.0) and lum[y, x] < 135.0:
            return False
        if is_laundry_interior(x, y):
            return False
        return True

    q = deque()
    for sx in range(0, 329):
        if lum[0, sx] >= 95.0 and not is_laundry_interior(sx, 0):
            visited[0, sx] = True
            q.append((sx, 0))
    # Verified sky pockets below clothesline rope and between hanging garments
    for sx, sy in [(10, 18), (61, 20), (78, 22), (114, 24), (156, 26), (256, 20), (310, 18)]:
        if is_sky_candidate(sx, sy) and not visited[sy, sx]:
            visited[sy, sx] = True
            q.append((sx, sy))

    while q:
        cx, cy = q.popleft()
        sky[cy, cx] = True
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < sky_w and 0 <= ny < sky_h and not visited[ny, nx]:
                if is_sky_candidate(nx, ny):
                    visited[ny, nx] = True
                    q.append((nx, ny))

    # 1px soft feather on sky mask border for clean blending around spires/hills/clothesline
    sky_mask_im = Image.fromarray((sky.astype(np.uint8) * 255), "L").filter(ImageFilter.GaussianBlur(radius=0.85))
    sky_mask = np.asarray(sky_mask_im, dtype=np.float32) / 255.0

    # Deep Mediterranean night sky gradient + dim moonlit cloud wisps at y < 14
    yy, xx = np.mgrid[0:PLAY_H, 0:W]
    t_sky = np.clip(yy / 42.0, 0.0, 1.0)
    night_sky = np.empty_like(arr)
    night_sky[..., 0] = 10.0 + (20.0 - 10.0) * t_sky
    night_sky[..., 1] = 15.0 + (26.0 - 15.0) * t_sky
    night_sky[..., 2] = 36.0 + (54.0 - 36.0) * t_sky

    # Subtle cloud wisps preserved from bright upper-sky clouds (y < 14, cool/bright)
    cloud_w = np.clip((lum - 132.0) / 55.0, 0.0, 1.0) * np.clip(1.0 - yy / 15.0, 0.0, 1.0)
    # Keep left sunset glow from registering as bright clouds
    cloud_w *= np.clip((xx - 135.0) / 55.0, 0.0, 1.0)
    night_sky[..., 0] = night_sky[..., 0] * (1.0 - cloud_w * 0.55) + 30.0 * (cloud_w * 0.55)
    night_sky[..., 1] = night_sky[..., 1] * (1.0 - cloud_w * 0.55) + 38.0 * (cloud_w * 0.55)
    night_sky[..., 2] = night_sky[..., 2] * (1.0 - cloud_w * 0.55) + 66.0 * (cloud_w * 0.55)

    for c in range(3):
        arr[..., c] = arr[..., c] * (1.0 - sky_mask) + night_sky[..., c] * sky_mask

    # 3. Dimmer warm tungsten Kitchen interior & doorway light spill
    # Clip strictly above the diagonal aluminum bottom rail: y = 141 + (x - 384) * 0.71
    indoor = (src - 128.0) * 1.06 + 128.0
    indoor *= 0.56
    indoor[..., 0] *= 0.94
    indoor[..., 1] *= 0.72
    indoor[..., 2] *= 0.50
    door_bottom_y = 141.0 + (xx - 384.0) * 0.71
    indoor_mask = (xx >= 393) & (yy < door_bottom_y) & (lum >= 55.0)
    for c in range(3):
        arr[..., c] = np.where(indoor_mask, indoor[..., c], arr[..., c])

    # Warm amber light spill on the right stucco wall edge & terracotta tiles outside the doorway
    spill_floor = np.exp(-(((xx - 432.0) / 96.0) ** 2 + ((yy - 168.0) / 40.0) ** 2))
    spill_floor *= np.clip((yy - 128.0) / 18.0, 0.0, 1.0) * (yy >= door_bottom_y - 2.0)
    spill_wall = np.exp(-(((xx - 380.0) / 16.0) ** 2 + ((yy - 108.0) / 72.0) ** 2)) * (xx >= 364) * (xx <= 386)
    spill = np.clip(spill_floor + spill_wall * 0.45, 0.0, 1.0)
    arr[..., 0] += 42.0 * spill
    arr[..., 1] += 24.0 * spill
    arr[..., 2] += 8.0 * spill

    # 4. Subtle night-time details
    # 4a. Crescent moon in clear upper-right sky pocket (276, 16)
    mx, my = 276.0, 16.0
    mdist = np.sqrt((xx - mx) ** 2 + (yy - my) ** 2)
    halo = np.exp(-(mdist ** 2) / (2.0 * 9.5 ** 2)) * sky_mask
    arr[..., 0] += 10.0 * halo
    arr[..., 1] += 14.0 * halo
    arr[..., 2] += 24.0 * halo

    moon_outer = mdist <= 4.8
    moon_cut = np.sqrt((xx - (mx + 2.3)) ** 2 + (yy - (my - 1.0)) ** 2) <= 4.3
    moon_px = moon_outer & (~moon_cut) & (sky_mask > 0.65)
    arr[moon_px, 0] = 232.0
    arr[moon_px, 1] = 236.0
    arr[moon_px, 2] = 248.0

    # 4b. Deterministic 1px pixel-art stars across clear dark sky pixels
    rng_s = np.random.default_rng(2340)
    candidates = []
    for sy in range(2, 27):
        for sx in range(6, 322):
            if (sky_mask[sy, sx] > 0.95
                    and math.hypot(sx - mx, sy - my) >= 12.0
                    and all(math.hypot(sx - tx, sy - ty) >= 12.0 for tx, ty in TERRACE_TWINKLE_STARS)):
                candidates.append((sx, sy))
    rng_s.shuffle(candidates)
    placed_stars = []
    for sx, sy in candidates:
        if len(placed_stars) >= 12:
            break
        # Keep stars comfortably spaced for a clean 480x270 pixel-art night sky
        if all(math.hypot(sx - px, sy - py) >= 22.0 for px, py in placed_stars):
            placed_stars.append((sx, sy))
            bright = float(rng_s.uniform(0.72, 1.0))
            if len(placed_stars) <= 2:
                arr[sy, sx] = [225.0, 234.0, 248.0]
                for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = sx + ox, sy + oy
                    if 0 <= nx < W and 0 <= ny < PLAY_H and sky_mask[ny, nx] > 0.85:
                        arr[ny, nx] = np.clip(arr[ny, nx] + np.array([34.0, 40.0, 56.0]), 0, 255)
            else:
                arr[sy, sx] = [165.0 * bright + 18.0, 182.0 * bright + 20.0, 224.0 * bright + 24.0]

    # 4c. Palma skyline warm lit windows & subtle La Seu Cathedral floodlight uplight
    city_band = (xx >= 4) & (xx <= 326) & (yy >= 40) & (yy <= 58)
    existing_lit = city_band & (r > 205.0) & (g > 155.0) & (b > 75.0) & (sky_mask < 0.2)
    arr[existing_lit, 0] = 225.0
    arr[existing_lit, 1] = 182.0
    arr[existing_lit, 2] = 98.0

    # Extra crisp 1x2 / 2x1 warm apartment windows on genuinely dark rooftop facades
    extra_windows = [
        (16, 62, 2, 1), (42, 66, 1, 2), (146, 56, 1, 2), (312, 56, 2, 1),
    ]
    for wx, wy, ww, wh in extra_windows:
        if (np.all(sky_mask[wy:wy + wh, wx:wx + ww] < 0.2)
                and np.all(lum[wy:wy + wh, wx:wx + ww] < 80.0)
                and np.all((r - b)[wy:wy + wh, wx:wx + ww] < 38.0)):
            arr[wy:wy + wh, wx:wx + ww] = [220.0, 175.0, 92.0]

    # Subtle warm architectural floodlight uplight on La Seu Cathedral
    cath_mask = (xx >= 172) & (xx <= 224) & (yy >= 14) & (yy <= 46) & (sky_mask < 0.3)
    cath_grad = np.clip((yy - 16.0) / 26.0, 0.0, 1.0) * np.exp(-(((xx - 198.0) / 24.0) ** 2))
    cath_lift = np.where(cath_mask, cath_grad, 0.0)
    arr[..., 0] += 24.0 * cath_lift
    arr[..., 1] += 16.0 * cath_lift
    arr[..., 2] += 6.0 * cath_lift

    # 5. Quantize and save onto 480x270 canvas (keep crisp silver-white moon pixels un-shifted)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                                               dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")
    out_arr = np.array(img)
    out_arr[moon_px] = [232, 236, 248]
    canvas = Image.new("RGBA", (W, H), (16, 12, 18, 255))
    canvas.paste(Image.fromarray(out_arr, "RGB"), (0, 0))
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
    make_terrace_night(terrace_base, "terrace_night.png", colors=96)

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
        (1, "poly", [(86, 124), (294, 124), (294, 97), (314, 97), (314, 128), (336, 162), (344, 185), (46, 185)]),
        (1, "poly", [(312, 97), (422, 96), (422, 102), (312, 103)]),
    ])
    make_indexed_mask("kitchen_walkbehind.png", [
        (1, "poly", [
            (329, 71), (395, 71), (404, 77), (419, 86), (435, 95),
            (437, 89), (443, 85), (452, 85), (459, 89), (462, 96), (463, 108),
            (479, 117), (479, 187), (354, 187), (329, 128),
        ]),
        (2, "poly", [
            (365, 71), (365, 67), (372, 66), (393, 66), (399, 68), (400, 74), (395, 71),
        ]),
    ])
    make_indexed_mask("kitchen_hotspots.png", [
        (1, "rect", [392, 16, 479, 118]),    # hallway door
        (2, "rect", [8, 10, 104, 160]),      # terrace sliding door & latch
        (3, "rect", [120, 52, 226, 72]),     # wood table
        (4, "rect", [162, 28, 198, 62]),     # airfryer spot (on tabletop!)
        (5, "poly", [(330, 72), (398, 72), (479, 117), (479, 187), (364, 187), (330, 114)]),  # marble counter & sink
        (6, "rect", [246, 2, 290, 38]),      # freezer (actual upper silver door)
        (7, "rect", [430, 86, 472, 128]),    # sink faucet
        (8, "rect", [352, 66, 414, 112]),    # stove / metal pot
        (9, "rect", [290, 22, 328, 60]),     # built-in oven (eyebrow reflection!)
        (10, "rect", [144, 2, 224, 27]),     # wall shelves (clear of airfryer below)
        (11, "rect", [404, 152, 468, 186]),  # kitchen cloth (folded checkered cloth at bottom-right)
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
        (4, "rect", [340, 12, 388, 77]),     # poster_thething (raised above intercom & breaker box)
        (5, "rect", [278, 0, 320, 20]),      # digital_clock
        (6, "rect", [160, 56, 222, 148]),    # door_kitchen
        (7, "rect", [268, 52, 328, 148]),    # door_eliott
        (8, "rect", [416, 44, 476, 166]),    # door_living_room
        (9, "rect", [14, 36, 82, 166]),      # door_bathroom
        (10, "rect", [90, 108, 156, 148]),   # comics_shelf_left
        (11, "rect", [334, 80, 408, 166]),   # intercom, breaker box & hallway console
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
        (3, "rect", [329, 0, 410, 48]),      # right stucco house wall (clips birds & stars)
        (3, "poly", [(6, 0), (30, 8), (30, 12), (6, 4)]),      # left clothesline rope
        (3, "poly", [(25, 3), (62, 11), (62, 24), (25, 24)]),  # upper hanging white towel
        (3, "poly", [(62, 12), (98, 17), (98, 24), (62, 24)]), # upper blue shirt & towel
        (3, "rect", [128, 13, 136, 24]),                       # clothesline wooden pole top
        (3, "poly", [(183, 24), (187, 11), (192, 24)]),        # La Seu left spire tip
        (3, "poly", [(197, 24), (201, 13), (206, 24)]),        # La Seu right spire tip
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
        (1, "poly", [(196, 134), (360, 134), (392, 185), (178, 185)]),
        (0, "rect", [211, 146, 278, 186]),   # center coffee table + toolbox (blocks unusable 5px foreground gap)
        (0, "rect", [344, 132, 368, 140]),   # floor lamp base
    ])
    make_indexed_mask("living_walkbehind.png", [
        (1, "poly", [(228, 120), (242, 114), (245, 105), (278, 113), (272, 126), (268, 136), (254, 142), (228, 136)]),  # open toolbox + lid
        (1, "poly", [(221, 122), (270, 122), (277, 148), (277, 156), (211, 156), (211, 148)]),                          # tabletop + front apron
        (1, "rect", [215, 154, 221, 181]),   # left front leg
        (1, "rect", [267, 154, 273, 181]),   # right front leg
        (1, "rect", [220, 167, 268, 173]),   # lower shelf bar
    ])
    make_indexed_mask("living_hotspots.png", [
        (1, "rect", [372, 62, 434, 108]),    # tv_crt
        (2, "rect", [382, 108, 430, 128]),   # vhs_player
        (3, "rect", [432, 80, 476, 124]),    # vhs_tapes
        (5, "rect", [168, 28, 256, 128]),    # bookshelves (behind toolbox!)
        (4, "rect", [218, 104, 280, 146]),   # toolbox (drawn on top of shelves)
        (6, "rect", [272, 36, 326, 84]),     # crooked_frame
        (7, "rect", [82, 26, 152, 136]),     # door_hallway
        (8, "rect", [82, 92, 198, 160]),     # sofa
    ])
    make_indexed_mask("living_regions.png", [])

    # Bathroom (room8) — carve buckets + towel + washing machine, tight walk-behind sink silhouette
    make_indexed_mask("bathroom_walk.png", [
        (1, "poly", [(116, 152), (398, 152), (442, 186), (98, 186), (98, 170)]),
        (0, "rect", [258, 148, 394, 168]),   # buckets + towel + washing machine
    ])
    make_indexed_mask("bathroom_walkbehind.png", [
        # Porcelain sink basin (overhangs to x=114 only at y=96..105)
        (1, "poly", [(26, 102), (72, 94), (114, 96), (114, 105), (96, 120), (82, 126), (30, 126), (26, 114)]),
        # Porcelain pedestal column & flared base (x=54..90)
        (1, "poly", [(56, 124), (82, 124), (86, 174), (90, 186), (54, 186), (54, 174)]),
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

    # Utility blank masks for room1, room2, room9, room10
    for name in ["lang", "intro", "credits", "chapter"]:
        make_indexed_mask(f"{name}_walk.png", [])
        make_indexed_mask(f"{name}_walkbehind.png", [])
        make_indexed_mask(f"{name}_hotspots.png", [])
        make_indexed_mask(f"{name}_regions.png", [])


def generate_main_menu_bg():
    """Generate the atmospheric 480x270 Main Menu backdrop (Room 1 frame 1)."""
    from PIL import ImageFont
    im = Image.new("RGB", (W, H), (14, 15, 22))
    arr = np.zeros((H, W, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Dark brushed gunmetal gradient with faint crimson warmth from the left
    base_r = 16.0 + 18.0 * (yy / H)
    base_g = 17.0 + 9.0 * (yy / H)
    base_b = 26.0 + 10.0 * (yy / H)
    dist_eye = np.sqrt((xx - 76.0) ** 2 + (yy - 128.0) ** 2)
    halo = np.exp(-(dist_eye ** 2) / (2.0 * 78.0 ** 2))
    base_r += 96.0 * halo
    base_g += 10.0 * halo
    base_b += 12.0 * halo
    # Subtle Palma warm amber moonlight glow at far right
    dist_r = np.sqrt((xx - 452.0) ** 2 + (yy - 70.0) ** 2)
    moon = np.exp(-(dist_r ** 2) / (2.0 * 92.0 ** 2))
    base_r += 34.0 * moon
    base_g += 28.0 * moon
    base_b += 18.0 * moon
    # Dark corner vignette
    dx = (xx - W * 0.5) / (W * 0.55)
    dy = (yy - H * 0.5) / (H * 0.62)
    vig = np.clip(1.0 - 0.42 * (dx * dx + dy * dy), 0.45, 1.0)
    arr[:, :, 0] = np.clip(base_r * vig, 0, 255)
    arr[:, :, 1] = np.clip(base_g * vig, 0, 255)
    arr[:, :, 2] = np.clip(base_b * vig, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)

    # Subtle brushed horizontal scanlines (gentle atmospheric depth)
    for y in range(1, H, 2):
        row_c = im.getpixel((W // 2, y))
        d.line([(0, y), (W - 1, y)], fill=(max(0, row_c[0] - 2), max(0, row_c[1] - 2), max(0, row_c[2] - 2)), width=1) if y % 4 == 1 else None

    # Right-side Palma rooftop silhouette balancing the airfryer on the left
    d.polygon([(352, 270), (352, 210), (378, 210), (378, 178), (404, 178), (404, 152), (424, 152), (424, 178), (452, 178), (452, 200), (480, 200), (480, 270)], fill=(10, 11, 16))
    for wx, wy in [(386, 186), (394, 186), (410, 162), (434, 190), (460, 210)]:
        d.rectangle([wx, wy, wx + 4, wy + 6], fill=(120, 88, 44))
    # Subtle table shelf horizon line
    d.line([(0, 240), (W - 1, 240)], fill=(48, 22, 26), width=2)
    d.line([(0, 242), (W - 1, 242)], fill=(12, 10, 14), width=2)

    # Left-side oversized retro-industrial Airfryer silhouette + glowing HAL eye
    d.rounded_rectangle([24, 78, 128, 242], radius=16, fill=(22, 24, 30), outline=(6, 7, 10), width=2)
    d.rounded_rectangle([28, 82, 124, 238], radius=13, fill=(32, 35, 44), outline=(64, 70, 84), width=1)
    # Brushed steel top vent slots
    for vx in range(44, 112, 9):
        d.rectangle([vx, 89, vx + 4, 96], fill=(12, 14, 18))
    # Menacing crimson HAL-9000 circular eye
    d.ellipse([54, 106, 98, 150], fill=(12, 12, 16), outline=(88, 96, 112), width=2)
    d.ellipse([59, 111, 93, 145], fill=(64, 8, 10))
    d.ellipse([63, 115, 89, 141], fill=(180, 20, 22))
    d.ellipse([68, 120, 84, 136], fill=(255, 58, 38))
    d.ellipse([72, 123, 79, 130], fill=(255, 198, 168))
    # Basket recess & handle
    d.rounded_rectangle([38, 164, 114, 226], radius=6, fill=(18, 20, 26), outline=(58, 64, 78), width=1)
    d.rounded_rectangle([62, 178, 90, 212], radius=4, fill=(44, 48, 58), outline=(10, 12, 16), width=1)
    d.line([(68, 184), (68, 206)], fill=(96, 106, 124), width=2)
    # Subtle red convection glow seam around basket
    d.line([(42, 164), (110, 164)], fill=(210, 42, 34), width=1)
    d.line([(42, 225), (110, 225)], fill=(140, 28, 24), width=1)
    # (Animated rising heat wisps are drawn dynamically by oMenuAirfryer so they never double-draw)

    # Bold blood-red AIRFRYER title banner centered at top (y=12..54)
    font_path = os.path.join(ROOT, "ags-project", "AGSFNT2.TTF")
    try:
        title_font = ImageFont.truetype(font_path, 38)
    except Exception:
        title_font = ImageFont.load_default()
    title_txt = "AIRFRYER"
    tb = d.textbbox((0, 0), title_txt, font=title_font)
    tw = tb[2] - tb[0]
    tx = (W - tw) // 2
    ty = 10
    d.text((tx + 2, ty + 3), title_txt, font=title_font, fill=(10, 6, 8))
    d.text((tx + 1, ty + 1), title_txt, font=title_font, fill=(92, 10, 12))
    d.text((tx, ty), title_txt, font=title_font, fill=(238, 42, 36))
    # Subtle crisp highlight stripe across upper third
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hld = ImageDraw.Draw(hl)
    hld.text((tx, ty), title_txt, font=title_font, fill=(255, 168, 120, 180))
    hl_arr = np.array(hl)
    hl_arr[ty + 18:, :, 3] = 0
    hl_arr[:ty + 5, :, 3] = 0
    im_rgba = im.convert("RGBA")
    im_rgba.alpha_composite(Image.fromarray(hl_arr, "RGBA"))
    im_rgba.convert("RGB").save(os.path.join(BG_DIR, "bg_main_menu.png"), "PNG")


def generate_chapter_cards():
    """Generate 5 themed 480x270 full-screen LucasArts-style Chapter Title Card backgrounds."""
    print("Generating 5 themed full-screen LucasArts Chapter Card backgrounds...")
    themes = [
        # (center_rgb, edge_rgb, outer_frame, inner_frame, accent_rgb, med_dot_rgb, scanlines)
        ((48, 22, 30), (14, 7, 12), (232, 184, 75), (140, 90, 30), (206, 152, 58), (246, 210, 110), False),    # 0: Act I Sunset Gold
        ((46, 31, 18), (16, 11, 8), (224, 150, 56), (122, 72, 24), (196, 122, 46), (242, 188, 96), False),    # 1: Act II Afternoon Amber
        ((16, 24, 48), (6, 9, 18), (154, 176, 212), (60, 77, 114), (112, 136, 182), (228, 48, 40), False),    # 2: Act II Night Indigo
        ((58, 12, 16), (14, 3, 5), (232, 48, 40), (122, 18, 20), (198, 42, 34), (255, 86, 56), True),         # 3: Act III Crimson 03:14
        ((24, 42, 68), (10, 18, 30), (242, 204, 92), (100, 164, 216), (218, 186, 96), (255, 228, 132), False), # 4: Epilogue Dawn
    ]
    yy, xx = np.mgrid[0:H, 0:W]
    nx = (xx - W * 0.5) / (W * 0.52)
    ny = (yy - H * 0.5) / (H * 0.56)
    rad = np.clip(np.sqrt(nx * nx + ny * ny), 0.0, 1.0)
    vig = np.power(rad, 1.45)

    for idx, (c_rgb, e_rgb, out_f, in_f, acc, dot, scan) in enumerate(themes):
        arr = np.zeros((H, W, 4), dtype=np.uint8)
        for ch in range(3):
            vals = c_rgb[ch] * (1.0 - vig) + e_rgb[ch] * vig
            if idx == 4:
                # Subtle warm Mediterranean dawn horizon glow near bottom third
                glow = np.exp(-((yy - 208.0) / 56.0) ** 2) * (1.0 - vig * 0.5)
                dawn_rgb = (186, 132, 68)
                vals = vals * (1.0 - glow * 0.35) + dawn_rgb[ch] * (glow * 0.35)
            arr[:, :, ch] = np.clip(vals, 0, 255).astype(np.uint8)
        if scan:
            # Subtle CRT / heat scanline mood for 03:14 horror card
            arr[::2, :, :3] = (arr[::2, :, :3].astype(np.float32) * 0.86).astype(np.uint8)
        else:
            # Gentle retro 2x2 pixel grain dither so gradients feel authentic LucasArts VGA
            bayer = ((yy & 1) * 2 + (xx & 1)).astype(np.float32) - 1.5
            for ch in range(3):
                arr[:, :, ch] = np.clip(arr[:, :, ch].astype(np.float32) + bayer * 1.15, 0, 255).astype(np.uint8)
        arr[:, :, 3] = 255
        im = Image.fromarray(arr, "RGBA")
        d = ImageDraw.Draw(im)

        # Ornate retro double beveled frame
        d.rectangle([16, 14, W - 17, H - 15], outline=(*out_f, 255), width=2)
        d.rectangle([22, 20, W - 23, H - 21], outline=(*in_f, 255), width=1)

        # Corner diamond / medallion filigree
        for cx, cy in [(22, 20), (W - 23, 20), (22, H - 21), (W - 23, H - 21)]:
            d.polygon([(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)], fill=(*out_f, 255), outline=(*e_rgb, 255))
            d.rectangle([cx - 1, cy - 1, cx + 1, cy + 1], fill=(*dot, 255))

        # Top & bottom center indicator medallions
        for mx, my in [(W // 2, 14), (W // 2, H - 15)]:
            d.polygon([(mx, my - 4), (mx + 6, my), (mx, my + 4), (mx - 6, my)], fill=(*out_f, 255), outline=(*e_rgb, 255))
            d.rectangle([mx - 1, my - 1, mx + 1, my + 1], fill=(*dot, 255))

        # Symmetrical ornamental horizontal divider lines framing the title block
        for ly in (103, 147):
            d.line([(92, ly), (W - 93, ly)], fill=(*acc, 255), width=1)
            d.polygon([(88, ly), (92, ly - 3), (96, ly), (92, ly + 3)], fill=(*out_f, 255))
            d.polygon([(W - 89, ly), (W - 93, ly - 3), (W - 97, ly), (W - 93, ly + 3)], fill=(*out_f, 255))

        im.save(os.path.join(BG_DIR, f"bg_chapter_{idx}.png"), "PNG")


# --- Crisp Pixel Art Sprite Builders ---

def save_spr(img, path, overwrite=False):
    if overwrite or not os.path.exists(path):
        img.save(path, "PNG")
    return os.path.relpath(path, ROOT)


def draw_adria(facing="down", step=0, talk=0, singed=False, bandage=False, blink=False, sweat=0):
    """Draw Adria (45yo bald Barcelona dad from reference, 28x56 px) with soft 3-tone shading & talk gestures."""
    img = Image.new("RGBA", (28, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ol = (26, 18, 22, 255)
    skin_hi = (244, 204, 170, 255)
    skin = (224, 174, 138, 255)
    skin_mid = (204, 152, 118, 255)
    skin_sh = (176, 126, 94, 255)
    brow_col = (48, 34, 28, 255)
    stubble = (92, 74, 64, 255)
    stubble_lt = (138, 118, 104, 255)
    shirt_hi = (48, 52, 62, 255)
    shirt = (30, 33, 40, 255)         # black rock-band graphic tee
    shirt_sh = (19, 21, 27, 255)
    tee_red = (204, 42, 42, 255)      # crimson band logo motif
    tee_red_hi = (242, 108, 86, 255)
    wristband = (64, 206, 82, 255)    # bright green wristband (right wrist)
    wrist_hi = (128, 240, 140, 255)
    hoop_col = (220, 228, 238, 255)   # twin silver hoop earrings (left ear)
    hoop_sh = (138, 148, 164, 255)
    shorts_hi = (148, 140, 104, 255)
    shorts = (124, 116, 84, 255)      # olive-khaki shorts
    shorts_sh = (90, 82, 58, 255)
    shoe_hi = (88, 68, 62, 255)
    shoes = (58, 44, 40, 255)
    sole = (212, 206, 196, 255)

    leg_off = [0, -2, 0, 2][step % 4]
    bob = [0, -1, 0, -1][step % 4]

    # Grounded two-tier translucent elliptical contact shadow
    d.ellipse([4, 49, 24, 55], fill=(10, 6, 8, 48))
    d.ellipse([7, 50, 21, 54], fill=(8, 4, 6, 78))

    # Calves & rounded sneakers with light soles
    lx1, lx2 = 8 + leg_off, 15 - leg_off
    if facing in ("left", "right"):
        lx1, lx2 = 10 + leg_off, 14 - leg_off
    d.rounded_rectangle([lx1, 38 + bob, lx1 + 4, 49], radius=1, fill=skin, outline=ol)
    d.line([(lx1 + 1, 39 + bob), (lx1 + 1, 47)], fill=skin_hi)
    d.line([(lx1 + 3, 39 + bob), (lx1 + 3, 47)], fill=skin_mid)
    d.rounded_rectangle([lx2, 38 + bob, lx2 + 4, 49], radius=1, fill=skin_mid, outline=ol)
    d.line([(lx2 + 3, 39 + bob), (lx2 + 3, 47)], fill=skin_sh)

    # Sneakers (subtle toe highlight + crisp sole)
    d.rounded_rectangle([lx1 - 1, 48, lx1 + 5, 52], radius=1, fill=shoes, outline=ol)
    d.line([(lx1, 49), (lx1 + 3, 49)], fill=shoe_hi)
    d.line([(lx1, 51), (lx1 + 4, 51)], fill=sole)
    d.rounded_rectangle([lx2 - 1, 48, lx2 + 5, 52], radius=1, fill=shoes, outline=ol)
    d.line([(lx2, 49), (lx2 + 3, 49)], fill=shoe_hi)
    d.line([(lx2, 51), (lx2 + 4, 51)], fill=sole)

    # Olive-khaki shorts with soft leg shading & center fold
    d.rounded_rectangle([7, 30 + bob, 20, 40 + bob], radius=2, fill=shorts, outline=ol)
    d.line([(8, 31 + bob), (8, 38 + bob)], fill=shorts_hi)
    d.rectangle([16, 31 + bob, 19, 39 + bob], fill=shorts_sh)
    d.line([(13, 34 + bob), (13, 39 + bob)], fill=ol)
    d.line([(8, 31 + bob), (19, 31 + bob)], fill=shorts_sh)  # belt/waistband shadow

    # Torso (tapered black rock-band t-shirt with warm left rim highlight)
    d.polygon([(7, 18 + bob), (20, 18 + bob), (21, 31 + bob), (6, 31 + bob)], fill=shirt, outline=ol)
    d.line([(7, 19 + bob), (7, 30 + bob)], fill=shirt_hi)
    d.line([(8, 19 + bob), (13, 19 + bob)], fill=shirt_hi)
    d.rectangle([16, 19 + bob, 19, 30 + bob], fill=shirt_sh)
    d.line([(9, 29 + bob), (18, 29 + bob)], fill=shirt_sh)  # hem fold
    # Neckline
    d.polygon([(11, 18 + bob), (16, 18 + bob), (15, 20 + bob), (12, 20 + bob)], fill=skin_mid)
    d.point([(13, 19 + bob)], fill=skin)

    if facing == "down":
        # Stylized crimson rock-band chest print
        d.line([(9, 22 + bob), (18, 22 + bob)], fill=tee_red)
        d.rectangle([10, 23 + bob, 17, 27 + bob], fill=(46, 20, 24, 255))
        d.point([(10, 23 + bob), (12, 24 + bob), (14, 23 + bob), (16, 24 + bob), (17, 23 + bob)], fill=tee_red_hi)
        d.line([(11, 26 + bob), (16, 26 + bob)], fill=tee_red)
    elif facing == "right":
        d.line([(15, 22 + bob), (20, 22 + bob)], fill=tee_red)
        d.point([(17, 24 + bob), (19, 24 + bob)], fill=tee_red_hi)
    elif facing == "left":
        d.line([(7, 22 + bob), (12, 22 + bob)], fill=tee_red)
        d.point([(8, 24 + bob), (10, 24 + bob)], fill=tee_red_hi)

    # Arms (+ green wristband on right wrist, bandage option, expressive talk gesture!)
    arm_sw = -leg_off
    if talk == 1 and facing in ("down", "right", "left"):
        # Raised conversational hand gesture on viewer-left arm
        d.rounded_rectangle([3, 19 + bob, 7, 25 + bob], radius=1, fill=shirt, outline=ol)
        d.line([(4, 20 + bob), (4, 24 + bob)], fill=shirt_hi)
        d.rounded_rectangle([1, 22 + bob, 5, 27 + bob], radius=1, fill=skin, outline=ol)
        d.line([(2, 25 + bob), (5, 25 + bob)], fill=wristband)
        d.point([(2, 25 + bob)], fill=wrist_hi)
        # Right resting arm
        d.rounded_rectangle([20, 19 + bob, 24, 26 + bob], radius=1, fill=shirt_sh, outline=ol)
        d.rounded_rectangle([21, 26 + bob, 24, 32 + bob], radius=1, fill=skin_mid, outline=ol)
        if bandage:
            d.rectangle([21, 28 + bob, 24, 30 + bob], fill=(246, 232, 206, 255))
    elif talk == 2 and facing in ("down", "right", "left"):
        # Opposite lower open-palm talk beat
        d.rounded_rectangle([3, 19 + bob, 7, 25 + bob], radius=1, fill=shirt, outline=ol)
        d.rounded_rectangle([2, 25 + bob, 6, 30 + bob], radius=1, fill=skin, outline=ol)
        d.line([(2, 28 + bob), (6, 28 + bob)], fill=wristband)
        d.point([(3, 28 + bob)], fill=wrist_hi)
        d.rounded_rectangle([20, 19 + bob, 24, 24 + bob], radius=1, fill=shirt_sh, outline=ol)
        d.rounded_rectangle([22, 23 + bob, 26, 28 + bob], radius=1, fill=skin_mid, outline=ol)
        if bandage:
            d.rectangle([22, 25 + bob, 25, 27 + bob], fill=(246, 232, 206, 255))
    else:
        ry = 26 + bob + arm_sw // 2
        ly = 26 + bob - arm_sw // 2
        # Short sleeve + forearm
        d.rounded_rectangle([3, 19 + bob, 7, 25 + bob], radius=1, fill=shirt, outline=ol)
        d.line([(4, 20 + bob), (4, 24 + bob)], fill=shirt_hi)
        d.rounded_rectangle([3, ry, 6, ry + 7], radius=1, fill=skin, outline=ol)
        d.line([(4, ry + 1), (4, ry + 5)], fill=skin_hi)
        d.line([(3, ry + 4), (6, ry + 4)], fill=wristband)  # bright green wristband
        d.point([(4, ry + 4)], fill=wrist_hi)
        d.rounded_rectangle([20, 19 + bob, 24, 25 + bob], radius=1, fill=shirt_sh, outline=ol)
        d.rounded_rectangle([21, ly, 24, ly + 7], radius=1, fill=skin_mid, outline=ol)
        d.line([(23, ly + 1), (23, ly + 5)], fill=skin_sh)
        if bandage:
            d.rectangle([21, ly + 2, 24, ly + 5], fill=(246, 232, 206, 255))

    # Bald rounded head with warm 3-tone scalp highlight & jaw shading
    d.rounded_rectangle([7, 4 + bob, 20, 18 + bob], radius=4, fill=skin, outline=ol)
    d.rectangle([17, 7 + bob, 19, 15 + bob], fill=skin_mid)
    d.line([(18, 9 + bob), (18, 14 + bob)], fill=skin_sh)
    d.rectangle([10, 5 + bob, 14, 6 + bob], fill=skin_hi)
    d.point([(9, 6 + bob), (10, 7 + bob), (15, 6 + bob)], fill=skin_hi)
    # Ears (+ twin small silver hoop earrings on left ear = viewer's right in down view)
    if facing in ("down", "up"):
        d.rounded_rectangle([6, 10 + bob, 8, 13 + bob], radius=1, fill=skin, outline=ol)
        d.rounded_rectangle([19, 10 + bob, 21, 13 + bob], radius=1, fill=skin_mid, outline=ol)
        hx = 21 if facing == "down" else 6
        d.point([(hx, 12 + bob), (hx, 14 + bob)], fill=hoop_col)
        d.point([(hx, 13 + bob)], fill=hoop_sh)

    if facing == "up":
        d.rectangle([10, 5 + bob, 14, 6 + bob], fill=skin_hi)
        d.rectangle([8, 14 + bob, 19, 17 + bob], fill=skin_sh)
    elif facing == "down":
        if blink:
            d.line([(9, 11 + bob), (11, 11 + bob)], fill=skin_sh)
            d.line([(16, 11 + bob), (18, 11 + bob)], fill=skin_sh)
        else:
            d.point([(10, 11 + bob), (17, 11 + bob)], fill=ol)
            d.point([(10, 10 + bob), (17, 10 + bob)], fill=(120, 88, 70, 255))
        # Nose bridge subtle highlight
        d.point([(13, 12 + bob), (13, 13 + bob)], fill=skin_hi)
        d.point([(14, 13 + bob)], fill=skin_mid)
        if sweat > 0:
            d.point([(8, 13 + bob), (9, 13 + bob), (18, 13 + bob), (19, 13 + bob)], fill=(236, 152, 134, 255))
        # Thick dark eyebrows (right eyebrow singed stub in Act 1+, expressive lift when talking!)
        by_off = -1 if talk == 1 else 0
        d.line([(9, 9 + bob + by_off), (12, 9 + bob + by_off)], fill=brow_col)
        d.point([(10, 10 + bob + by_off)], fill=brow_col)
        if singed:
            d.point([(16, 9 + bob), (17, 10 + bob)], fill=(30, 22, 18, 255))
            d.point([(18, 9 + bob)], fill=(90, 62, 50, 255))
        else:
            d.line([(15, 9 + bob + by_off), (18, 9 + bob + by_off)], fill=brow_col)
            d.point([(17, 10 + bob + by_off)], fill=brow_col)
        # Short dark/salt-and-pepper beard stubble along cheeks & jaw
        for sx in range(8, 20, 2):
            d.point([(sx, 15 + bob)], fill=stubble_lt)
            d.point([(sx, 16 + bob)], fill=stubble)
            d.point([(sx + 1, 17 + bob)], fill=stubble)
        # Mouth
        if talk == 1:
            d.rectangle([12, 14 + bob, 15, 16 + bob], fill=(124, 48, 48, 255))
            d.line([(12, 14 + bob), (15, 14 + bob)], fill=(242, 232, 224, 255))
        elif talk == 2:
            d.line([(12, 15 + bob), (16, 15 + bob)], fill=(124, 48, 48, 255))
        else:
            d.line([(12, 15 + bob), (15, 15 + bob)], fill=skin_sh)
    elif facing == "right":
        d.rectangle([8, 10 + bob, 9, 13 + bob], fill=skin_sh)
        if blink:
            d.line([(16, 11 + bob), (18, 11 + bob)], fill=skin_sh)
        else:
            d.point([(17, 11 + bob)], fill=ol)
        if singed:
            d.point([(16, 9 + bob)], fill=(30, 22, 18, 255))
        else:
            d.line([(15, 9 + bob), (18, 9 + bob)], fill=brow_col)
        if sweat > 0:
            d.point([(16, 13 + bob), (17, 13 + bob)], fill=(236, 152, 134, 255))
        for sx in range(13, 20, 2):
            d.point([(sx, 16 + bob)], fill=stubble)
        if talk == 1:
            d.rectangle([17, 14 + bob, 19, 16 + bob], fill=(124, 48, 48, 255))
        elif talk == 2:
            d.line([(17, 15 + bob), (19, 15 + bob)], fill=(124, 48, 48, 255))
    elif facing == "left":
        # Facing left shows left ear clearly with twin silver hoop earrings
        d.rectangle([18, 10 + bob, 19, 13 + bob], fill=skin_sh)
        d.point([(18, 12 + bob), (18, 14 + bob)], fill=hoop_col)
        d.point([(19, 13 + bob)], fill=hoop_sh)
        if blink:
            d.line([(9, 11 + bob), (11, 11 + bob)], fill=skin_sh)
        else:
            d.point([(10, 11 + bob)], fill=ol)
        d.line([(9, 9 + bob), (12, 9 + bob)], fill=brow_col)
        if sweat > 0:
            d.point([(10, 13 + bob), (11, 13 + bob)], fill=(236, 152, 134, 255))
        for sx in range(8, 15, 2):
            d.point([(sx, 16 + bob)], fill=stubble)
        if talk == 1:
            d.rectangle([8, 14 + bob, 10, 16 + bob], fill=(124, 48, 48, 255))
        elif talk == 2:
            d.line([(8, 15 + bob), (10, 15 + bob)], fill=(124, 48, 48, 255))
    if sweat > 0:
        drop_col = (158, 224, 255, 235)
        dy = (sweat - 1) * 2
        if facing != "up":
            d.rectangle([18, 6 + bob + dy, 19, 7 + bob + dy], fill=drop_col)
            if sweat >= 2:
                d.point([(9, 8 + bob + (sweat % 2))], fill=drop_col)
        else:
            d.point([(18, 7 + bob + dy), (9, 8 + bob)], fill=drop_col)
        if sweat % 2 == 1 and facing != "left":
            # Raised fanning hand near temple
            d.rounded_rectangle([22, 12 + bob, 25, 19 + bob], radius=1, fill=skin, outline=ol)
            d.line([(23, 10 + bob), (26, 11 + bob)], fill=(232, 238, 248, 180))
    return img


def draw_eliott(facing="down", step=0, talk=0, bandage=False, cyborg=False, trapped=False, blink=False, holding_mic=False, trap_frame=0):
    """Draw Eliott (6yo Palma boy from reference: tousled golden-honey hair, navy graphic tee, 20x40 px) with 3-tone shading & 4-frame trapped loop."""
    img = Image.new("RGBA", (20, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ol = (26, 18, 22, 255)
    skin_hi = (248, 212, 178, 255)
    skin = (234, 188, 152, 255)
    skin_sh = (196, 146, 112, 255)
    hair_hi = (232, 192, 86, 255)     # golden-honey highlight
    hair = (182, 134, 48, 255)        # medium honey-blond
    hair_sh = (138, 94, 32, 255)      # warm shaded strands
    shirt_hi = (66, 94, 146, 255)
    shirt = (46, 70, 114, 255)        # navy/slate-blue graphic tee
    shirt_sh = (30, 48, 82, 255)
    tee_print = (232, 238, 248, 255)  # subtle crisp white chest print
    shorts_hi = (178, 154, 114, 255)
    shorts = (156, 132, 94, 255)      # warm khaki/tan shorts
    shorts_sh = (122, 100, 68, 255)
    shoe_hi = (232, 92, 80, 255)
    shoes = (202, 54, 46, 255)        # red sneakers
    sole = (238, 232, 220, 255)

    if trapped:
        # 4-frame struggling against convection pull!
        leg_off = [0, 1, 0, -1][trap_frame % 4]
        bob = [0, -1, 1, 0][trap_frame % 4]
        hair_blow = [0, -1, -2, -1][trap_frame % 4]
        tug_dy = [0, -2, 1, -1][trap_frame % 4]
    else:
        leg_off = [0, -1, 0, 1][step % 4]
        bob = [0, -1, 0, -1][step % 4]
        hair_blow = 0
        tug_dy = 0

    # Two-tier soft translucent ground shadow
    d.ellipse([2, 34, 18, 39], fill=(10, 6, 8, 46))
    d.ellipse([5, 35, 15, 39], fill=(8, 4, 6, 74))

    # Legs & red sneakers with white soles
    d.rounded_rectangle([6 + leg_off, 28 + bob, 9 + leg_off, 35], radius=1, fill=skin, outline=ol)
    d.line([(7 + leg_off, 29 + bob), (7 + leg_off, 33)], fill=skin_hi)
    d.rounded_rectangle([11 - leg_off, 28 + bob, 14 - leg_off, 35], radius=1, fill=skin_sh, outline=ol)
    d.rounded_rectangle([5 + leg_off, 34, 9 + leg_off, 37], radius=1, fill=shoes, outline=ol)
    d.line([(6 + leg_off, 35), (8 + leg_off, 35)], fill=shoe_hi)
    d.line([(6 + leg_off, 36), (8 + leg_off, 36)], fill=sole)
    d.rounded_rectangle([11 - leg_off, 34, 15 - leg_off, 37], radius=1, fill=shoes, outline=ol)
    d.line([(12 - leg_off, 35), (14 - leg_off, 35)], fill=shoe_hi)
    d.line([(12 - leg_off, 36), (14 - leg_off, 36)], fill=sole)

    # Khaki shorts with fold & shadow
    d.rounded_rectangle([5, 24 + bob, 14, 30 + bob], radius=1, fill=shorts, outline=ol)
    d.line([(6, 25 + bob), (6, 28 + bob)], fill=shorts_hi)
    d.rectangle([11, 25 + bob, 13, 29 + bob], fill=shorts_sh)
    d.line([(9, 27 + bob), (9, 29 + bob)], fill=ol)

    # Tapered navy/slate-blue graphic tee
    d.polygon([(5, 15 + bob), (14, 15 + bob), (15, 25 + bob), (4, 25 + bob)], fill=shirt, outline=ol)
    d.line([(5, 16 + bob), (5, 23 + bob)], fill=shirt_hi)
    d.rectangle([12, 16 + bob, 14, 24 + bob], fill=shirt_sh)
    if not cyborg and facing != "up":
        if facing == "down":
            d.line([(6, 19 + bob), (12, 19 + bob)], fill=tee_print)
            d.point([(7, 20 + bob), (9, 21 + bob), (11, 20 + bob)], fill=(176, 194, 224, 255))
        elif facing == "right":
            d.line([(10, 19 + bob), (14, 19 + bob)], fill=tee_print)
        elif facing == "left":
            d.line([(5, 19 + bob), (9, 19 + bob)], fill=tee_print)

    if cyborg:
        # Final B: lifted shirt showing embedded steel airfryer basket in chest!
        d.rectangle([5, 16 + bob, 14, 24 + bob], fill=(58, 62, 68, 255), outline=(22, 24, 28, 255))
        d.rectangle([6, 17 + bob, 13, 22 + bob], fill=(108, 114, 122, 255))
        d.line([(6, 19 + bob), (13, 19 + bob)], fill=(30, 32, 36, 255))
        d.rectangle([8, 20 + bob, 11, 21 + bob], fill=(220, 42, 24, 255))
        d.point([(7, 16 + bob), (12, 16 + bob)], fill=(255, 140, 80, 220))

    # Arms (+ animated struggling tug & talk gestures)
    if trapped:
        d.rounded_rectangle([1, 16 + bob - tug_dy // 2, 4, 23 + bob], radius=1, fill=skin, outline=ol)
        d.line([(2, 17 + bob - tug_dy // 2), (2, 21 + bob)], fill=skin_hi)
        # Right arm pulled straight toward the scorching Airfryer glow!
        glow_arm = (255, 132, 92, 255) if trap_frame % 2 == 0 else (255, 92, 64, 255)
        d.rounded_rectangle([15, 14 + tug_dy, 19, 19 + tug_dy], radius=1, fill=glow_arm, outline=ol)
    elif talk == 1 and facing in ("down", "right", "left"):
        d.rounded_rectangle([1, 15 + bob, 4, 22 + bob], radius=1, fill=skin, outline=ol)
        arm_col = (242, 240, 232, 255) if bandage else skin_sh
        d.rounded_rectangle([15, 16 + bob, 17, 24 + bob], radius=1, fill=arm_col, outline=ol)
    elif talk == 2 and facing in ("down", "right", "left"):
        d.rounded_rectangle([2, 16 + bob, 4, 24 + bob], radius=1, fill=skin, outline=ol)
        arm_col = (242, 240, 232, 255) if bandage else skin
        d.rounded_rectangle([15, 14 + bob, 18, 22 + bob], radius=1, fill=arm_col, outline=ol)
    else:
        d.rounded_rectangle([2, 16 + bob, 4, 24 + bob], radius=1, fill=skin, outline=ol)
        d.line([(3, 17 + bob), (3, 22 + bob)], fill=skin_hi)
        arm_col = (242, 240, 232, 255) if bandage else skin_sh
        d.rounded_rectangle([15, 16 + bob, 17, 24 + bob], radius=1, fill=arm_col, outline=ol)

    # Head with tousled medium-length golden-honey hair & ear-length locks framing face
    d.rounded_rectangle([4, 4 + bob, 15, 15 + bob], radius=3, fill=skin, outline=ol)
    d.line([(5, 6 + bob), (5, 13 + bob)], fill=skin_hi)
    d.line([(14, 7 + bob), (14, 13 + bob)], fill=skin_sh)
    # Rounded crown (ruffles slightly backward when trapped in convection wind!)
    d.rounded_rectangle([3 + hair_blow // 2, 2 + bob, 16 + hair_blow // 2, 8 + bob], radius=3, fill=hair, outline=ol)
    d.line([(5 + hair_blow // 2, 3 + bob), (13 + hair_blow // 2, 3 + bob)], fill=hair_hi)
    d.point([(7 + hair_blow, 1 + bob), (10 + hair_blow, 1 + bob), (12 + hair_blow // 2, 2 + bob)], fill=hair_hi)
    if facing == "up":
        # Full tousled back of medium-length blond hair down to nape
        d.rounded_rectangle([3, 3 + bob, 16, 14 + bob], radius=3, fill=hair, outline=ol)
        d.line([(5, 4 + bob), (13, 4 + bob)], fill=hair_hi)
        d.line([(4, 11 + bob), (15, 11 + bob)], fill=hair_sh)
        d.line([(5, 13 + bob), (14, 13 + bob)], fill=hair_sh)
        d.point([(7, 7 + bob), (12, 8 + bob)], fill=hair_hi)
    elif facing == "down":
        # Soft side-swept / parted bangs across forehead & ear-length locks framing cheeks
        d.polygon([(3, 6 + bob), (5, 6 + bob), (5, 13 + bob), (3, 14 + bob)], fill=hair, outline=ol)
        d.polygon([(14, 6 + bob), (16, 6 + bob), (16, 14 + bob), (14, 13 + bob)], fill=hair_sh, outline=ol)
        d.line([(5, 6 + bob), (9, 7 + bob)], fill=hair_hi)
        d.line([(10, 6 + bob), (14, 7 + bob)], fill=hair)
        d.point([(5, 7 + bob), (8, 8 + bob), (11, 7 + bob), (13, 8 + bob)], fill=hair_sh)
        d.point([(4, 9 + bob), (15, 10 + bob)], fill=hair_hi)
        # Big expressive dark-brown eyes
        if cyborg:
            d.rectangle([6, 9 + bob, 8, 11 + bob], fill=(255, 30, 20, 255))
            d.rectangle([11, 9 + bob, 13, 11 + bob], fill=(255, 30, 20, 255))
            d.point([(7, 10 + bob), (12, 10 + bob)], fill=(255, 220, 180, 255))
        elif blink:
            d.line([(6, 10 + bob), (8, 10 + bob)], fill=skin_sh)
            d.line([(11, 10 + bob), (13, 10 + bob)], fill=skin_sh)
        else:
            d.rectangle([6, 9 + bob, 7, 10 + bob], fill=(42, 26, 18, 255))
            d.rectangle([12, 9 + bob, 13, 10 + bob], fill=(42, 26, 18, 255))
            d.point([(6, 9 + bob), (12, 9 + bob)], fill=(128, 92, 68, 255))
        if talk == 1:
            d.rectangle([8, 12 + bob, 11, 14 + bob], fill=(124, 48, 48, 255))
            d.line([(8, 12 + bob), (11, 12 + bob)], fill=(242, 234, 226, 255))
        elif talk == 2:
            d.line([(8, 13 + bob), (11, 13 + bob)], fill=(124, 48, 48, 255))
        elif cyborg:
            d.line([(7, 13 + bob), (12, 13 + bob)], fill=(80, 30, 30, 255))
        else:
            d.line([(8, 13 + bob), (11, 13 + bob)], fill=skin_sh)
    elif facing == "right":
        d.polygon([(3 + hair_blow // 2, 4 + bob), (10 + hair_blow // 2, 4 + bob), (9 + hair_blow, 13 + bob), (3 + hair_blow, 13 + bob)], fill=hair, outline=ol)
        d.line([(5 + hair_blow // 2, 6 + bob), (9 + hair_blow // 2, 6 + bob)], fill=hair_hi)
        d.line([(5 + hair_blow, 11 + bob), (8 + hair_blow, 12 + bob)], fill=hair_sh)
        d.point([(11, 7 + bob), (13, 7 + bob)], fill=hair)  # swept front fringe
        if trapped:
            # Wide panicked eye + shouting mouth
            d.rectangle([12, 8 + bob, 14, 10 + bob], fill=(248, 248, 248, 255))
            d.point([(13, 9 + bob)], fill=ol)
            d.rectangle([12, 12 + bob, 14, 14 + bob], fill=(124, 42, 42, 255))
        elif blink and not cyborg:
            d.line([(12, 10 + bob), (14, 10 + bob)], fill=skin_sh)
        else:
            d.rectangle([12, 9 + bob, 13, 10 + bob], fill=(255, 30, 20, 255) if cyborg else (42, 26, 18, 255))
            if talk == 1:
                d.rectangle([13, 12 + bob, 14, 13 + bob], fill=(124, 48, 48, 255))
    elif facing == "left":
        d.polygon([(9, 4 + bob), (16, 4 + bob), (16, 13 + bob), (10, 13 + bob)], fill=hair, outline=ol)
        d.line([(10, 6 + bob), (14, 6 + bob)], fill=hair_hi)
        d.line([(11, 11 + bob), (14, 12 + bob)], fill=hair_sh)
        d.point([(6, 7 + bob), (8, 7 + bob)], fill=hair)  # swept front fringe
        if blink and not cyborg:
            d.line([(5, 10 + bob), (7, 10 + bob)], fill=skin_sh)
        else:
            d.rectangle([6, 9 + bob, 7, 10 + bob], fill=(255, 30, 20, 255) if cyborg else (42, 26, 18, 255))
            if talk == 1:
                d.rectangle([5, 12 + bob, 6, 13 + bob], fill=(124, 48, 48, 255))
    if holding_mic and not cyborg and not trapped:
        mx = 0 if facing in ("down", "left") else 13
        if facing == "up":
            mx = 1
        my = 17 + bob
        d.rectangle([mx, my + 2, mx + 5, my + 8], fill=(236, 126, 40, 255), outline=ol)
        d.point([(mx, my + 1), (mx + 5, my + 1)], fill=(72, 168, 68, 255))
        if facing != "up":
            d.rectangle([mx + 1, my + 3, mx + 4, my + 5], fill=(246, 236, 214, 255))
            d.point([(mx + 2, my + 4), (mx + 3, my + 4)], fill=ol)
            d.point([(mx + 2, my + 5)], fill=(236, 118, 132, 255))
        else:
            d.line([(mx + 1, my + 6), (mx + 4, my + 6)], fill=(72, 168, 68, 255))
    return img


_AIRFRYER_BASE_CACHE = None


def _get_airfryer_base():
    global _AIRFRYER_BASE_CACHE
    if _AIRFRYER_BASE_CACHE is not None:
        return _AIRFRYER_BASE_CACHE
    prop_sheet = os.path.join(RAW, "props_sheet_1.png")
    if os.path.exists(prop_sheet):
        _AIRFRYER_BASE_CACHE = extract_item_from_sheet(prop_sheet, 2, 2, 1, 1, out_w=32, out_h=31)
    else:
        _AIRFRYER_BASE_CACHE = False
    return _AIRFRYER_BASE_CACHE


def draw_airfryer(mode="off", frame=0):
    """Draw the retro-industrial brushed-steel Airfryer (32x31 px) using illustrated props_sheet_1.png base + FSM overlays."""
    dx = 0
    if mode in ("cooking", "overdrive"):
        dx = -1 if frame % 2 == 0 else 1

    base = _get_airfryer_base()
    if base:
        img = Image.new("RGBA", (32, 31), (0, 0, 0, 0))
        d_sh = ImageDraw.Draw(img)
        d_sh.ellipse([2 + dx, 27, 29 + dx, 30], fill=(14, 8, 6, 62))
        d_sh.ellipse([5 + dx, 27, 26 + dx, 30], fill=(10, 6, 6, 108))

        ba = np.array(base, dtype=np.float32)
        if mode == "overdrive":
            ba[:, :, 0] = np.clip(ba[:, :, 0] * 1.28 + 38.0, 0, 255)
            ba[:, :, 1] = np.clip(ba[:, :, 1] * 0.72, 0, 255)
            ba[:, :, 2] = np.clip(ba[:, :, 2] * 0.62, 0, 255)
        elif mode == "destroyed":
            ba[:, :, :3] = np.clip(ba[:, :, :3] * 0.56, 0, 255)
        elif mode in ("cooking", "open_trap"):
            ba[:, :, 0] = np.clip(ba[:, :, 0] * 1.08 + 10.0, 0, 255)
            ba[:, :, 1] = np.clip(ba[:, :, 1] * 0.96, 0, 255)
            ba[:, :, 2] = np.clip(ba[:, :, 2] * 0.92, 0, 255)
        tinted = Image.fromarray(ba.astype(np.uint8), "RGBA")
        img.paste(tinted, (dx, 0), base)
        d = ImageDraw.Draw(img)

        # Basket heat seam / open_trap glow & steam (lower drawer seam sits around y=18..19)
        if mode in ("cooking", "overdrive"):
            seam_col = (255, 118, 52, 235) if mode == "overdrive" and frame == 0 else (255, 68, 34, 210)
            d.line([(6 + dx, 18), (12 + dx, 18)], fill=seam_col)
            d.line([(18 + dx, 18), (24 + dx, 18)], fill=seam_col)
        elif mode == "open_trap":
            d.rectangle([6 + dx, 17, 25 + dx, 21], fill=(38, 12, 8, 255))
            d.line([(7 + dx, 19), (24 + dx, 19)], fill=(252, 118, 46, 255))
            d.line([(13 + dx, 18), (17 + dx, 18)], fill=(255, 206, 118, 255))
            sy = frame * 2
            d.point([(10, 13 - sy), (15, 11 - sy), (21, 14 - sy)], fill=(252, 238, 218, 210))

        # Central HAL-9000 eye lens centered at (15+dx, 9) -> bbox (13..17, 7..11)
        if mode == "off":
            d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(42, 14, 16, 255))
            d.point([(14 + dx, 8)], fill=(120, 68, 68, 180))
        elif mode == "red_eye":
            intens = [196, 255, 224][frame % 3]
            d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(128, 16, 16, 255))
            d.ellipse([14 + dx, 8, 16 + dx, 10], fill=(intens, 34, 24, 255))
            d.point([(14 + dx, 8)], fill=(255, 224, 206, 255))
        elif mode in ("cooking", "open_trap"):
            d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(182, 22, 16, 255))
            d.ellipse([14 + dx, 8, 16 + dx, 10], fill=(255, 68, 32, 255))
            d.point([(14 + dx, 8)], fill=(255, 238, 212, 255))
        elif mode == "overdrive":
            d.ellipse([12 + dx, 6, 18 + dx, 12], fill=(255, 48, 20, 215))
            d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(255, 138, 42, 255))
            d.ellipse([14 + dx, 8, 16 + dx, 10], fill=(255, 242, 168, 255))
        elif mode == "wink":
            if frame in (0, 3):
                d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(148, 18, 18, 255))
                d.ellipse([14 + dx, 8, 16 + dx, 10], fill=(255, 48, 28, 255))
                d.point([(14 + dx, 8)], fill=(255, 236, 214, 255))
            elif frame == 1:
                d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(48, 52, 60, 255))
                d.line([(13 + dx, 9), (17 + dx, 9)], fill=(255, 62, 34, 255))
            else:
                d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(48, 52, 60, 255))
                d.line([(12 + dx, 9), (18 + dx, 9)], fill=(255, 72, 38, 255))
                d.line([(14 + dx, 9), (16 + dx, 9)], fill=(255, 224, 176, 255))
        elif mode == "destroyed":
            d.ellipse([13 + dx, 7, 17 + dx, 11], fill=(24, 20, 22, 255))
            d.line([(8, 6), (15, 10), (22, 8)], fill=(208, 232, 255, 220) if frame == 0 else (96, 98, 106, 230))
            d.ellipse([12, 0 if frame else 1, 18, 4], fill=(138, 140, 150, 155))
        return img

    img = Image.new("RGBA", (32, 31), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    dx = 0
    if mode in ("cooking", "overdrive"):
        dx = -1 if frame % 2 == 0 else 1

    # Two-tier tabletop contact shadow
    d.ellipse([2 + dx, 27, 29 + dx, 30], fill=(14, 8, 6, 62))
    d.ellipse([5 + dx, 27, 26 + dx, 30], fill=(10, 6, 6, 108))
    # Rubber feet
    d.rectangle([6 + dx, 26, 10 + dx, 29], fill=(24, 24, 28, 255))
    d.rectangle([21 + dx, 26, 25 + dx, 29], fill=(24, 24, 28, 255))
    # Main brushed-steel industrial body with metallic left rim & top bevel
    body_col = (68, 74, 84, 255)
    hi_col = (118, 126, 140, 255)
    mid_col = (88, 94, 106, 255)
    sh_col = (46, 50, 58, 255)
    if mode == "overdrive":
        body_col = (122, 54, 46, 255)
        hi_col = (182, 92, 68, 255)
        mid_col = (146, 68, 56, 255)
        sh_col = (74, 30, 28, 255)
    elif mode == "destroyed":
        body_col = (44, 42, 46, 255)
        hi_col = (70, 66, 72, 255)
        mid_col = (56, 52, 58, 255)
        sh_col = (28, 26, 30, 255)
    d.rounded_rectangle([3 + dx, 1, 28 + dx, 27], radius=3, fill=body_col, outline=(18, 16, 20, 255))
    d.rectangle([5 + dx, 3, 10 + dx, 25], fill=mid_col)
    d.line([(4 + dx, 3), (4 + dx, 24)], fill=hi_col)
    d.line([(6 + dx, 2), (25 + dx, 2)], fill=hi_col)  # brushed top lip specular
    d.rectangle([23 + dx, 3, 27 + dx, 25], fill=sh_col)
    # Side cooling vents with ember bleed in overdrive
    for vy in (6, 9, 12):
        vcol = (255, 84, 40, 220) if mode == "overdrive" and frame == 0 else (20, 20, 24, 255)
        d.line([(23 + dx, vy), (26 + dx, vy)], fill=vcol)
        d.line([(23 + dx, vy + 1), (26 + dx, vy + 1)], fill=(12, 12, 14, 255))

    # Basket seam + hot glow line
    basket_dy = 3 if mode == "open_trap" else 0
    d.rounded_rectangle([6 + dx, 16 + basket_dy, 25 + dx, 25 + basket_dy], radius=1, fill=(46, 48, 56, 255), outline=(18, 18, 22, 255))
    d.line([(7 + dx, 17 + basket_dy), (24 + dx, 17 + basket_dy)], fill=(255, 92, 46, 220) if mode in ("cooking", "overdrive", "open_trap") else (76, 82, 92, 255))
    # Basket dark opening when open_trap
    if mode == "open_trap":
        d.rectangle([7 + dx, 14, 24 + dx, 18], fill=(32, 10, 8, 255))
        d.line([(9 + dx, 16), (22 + dx, 16)], fill=(242, 106, 48, 255))
        sy = frame * 2
        d.point([(11, 11 - sy), (16, 9 - sy), (20, 12 - sy)], fill=(250, 236, 214, 205))
    # Brushed steel handle
    d.rounded_rectangle([12 + dx, 18 + basket_dy, 19 + dx, 23 + basket_dy], radius=1, fill=(28, 30, 36, 255), outline=(146, 154, 168, 255))
    d.line([(13 + dx, 19 + basket_dy), (18 + dx, 19 + basket_dy)], fill=(192, 200, 214, 255))

    # Central HAL-9000 red rotary dial with chrome outer bezel
    eye_outer = (116, 20, 20, 255)
    eye_core = (60, 14, 14, 255)
    if mode == "off":
        eye_outer = (54, 34, 34, 255)
    elif mode == "red_eye":
        intens = [188, 255, 220][frame % 3]
        eye_core = (intens, 24, 20, 255)
    elif mode in ("cooking", "open_trap"):
        eye_core = (255, 38, 20, 255)
    elif mode == "overdrive":
        eye_outer = (255, 52, 22, 255)
        eye_core = (255, 224, 126, 255)
    elif mode == "destroyed":
        eye_outer = (32, 26, 26, 255)
        eye_core = (20, 18, 18, 255)
    elif mode == "wink":
        eye_outer = (116, 20, 20, 255)
        eye_core = (255, 42, 26, 255)

    d.ellipse([10 + dx, 3, 21 + dx, 14], outline=(168, 176, 192, 255))
    d.ellipse([11 + dx, 4, 20 + dx, 13], fill=eye_outer, outline=(18, 18, 22, 255))
    if mode == "wink":
        if frame == 0:
            d.ellipse([13 + dx, 6, 18 + dx, 11], fill=eye_core)
            d.point([(14 + dx, 7)], fill=(255, 236, 218, 255))
        elif frame == 1:
            d.ellipse([13 + dx, 6, 18 + dx, 11], fill=eye_core)
            d.rectangle([12 + dx, 5, 19 + dx, 7], fill=(56, 60, 68, 255))
            d.rectangle([12 + dx, 10, 19 + dx, 12], fill=(56, 60, 68, 255))
        elif frame == 2:
            # Conspiratorial horizontal crimson wink slit
            d.rectangle([12 + dx, 5, 19 + dx, 12], fill=(56, 60, 68, 255))
            d.rectangle([12 + dx, 8, 19 + dx, 9], fill=(255, 58, 32, 255))
            d.line([(14 + dx, 8), (17 + dx, 8)], fill=(255, 216, 168, 255))
        else:
            d.ellipse([13 + dx, 6, 18 + dx, 11], fill=eye_core)
            d.point([(14 + dx, 7), (15 + dx, 7)], fill=(255, 240, 216, 255))
    else:
        d.ellipse([13 + dx, 6, 18 + dx, 11], fill=eye_core)
        if mode in ("red_eye", "cooking", "open_trap", "overdrive"):
            d.point([(14 + dx, 7), (15, 7) if dx == 0 else (15 + dx, 7)], fill=(255, 236, 216, 255))
            d.point([(17 + dx, 10)], fill=(255, 120, 64, 210))
    if mode == "destroyed":
        d.line([(8, 5), (16, 11), (22, 8)], fill=(208, 228, 255, 210) if frame == 0 else (92, 92, 98, 230))
        d.ellipse([12, 0 if frame else 1, 18, 5], fill=(134, 134, 144, 155))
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


RAW_ITEM_SHEET_MAP = {
    # Sheet 1 (4x2)
    "manual": ("items_sheet_1.png", 4, 2, 0, 0),
    "croquettes": ("items_sheet_1.png", 4, 2, 1, 0),
    "kitchen_cloth": ("items_sheet_1.png", 4, 2, 2, 0),
    "wet_cloth": ("items_sheet_1.png", 4, 2, 3, 0),
    "metal_pot": ("items_sheet_1.png", 4, 2, 0, 1),
    "pot_with_water": ("items_sheet_1.png", 4, 2, 1, 1),
    "sobrassada_toast": ("items_sheet_1.png", 4, 2, 2, 1),
    "bathroom_towel": ("items_sheet_1.png", 4, 2, 3, 1),
    # Sheet 2 (4x2)
    "wet_towel": ("items_sheet_2.png", 4, 2, 0, 0),
    "toy_goku": ("items_sheet_2.png", 4, 2, 1, 0),
    "toy_batman": ("items_sheet_2.png", 4, 2, 2, 0),
    "toy_red_car": ("items_sheet_2.png", 4, 2, 3, 0),
    "golden_sculpture": ("items_sheet_2.png", 4, 2, 0, 1),
    "mic_plush": ("items_sheet_2.png", 4, 2, 1, 1),
    "screwdriver": ("items_sheet_2.png", 4, 2, 2, 1),
    "slipper": ("items_sheet_2.png", 4, 2, 3, 1),
    # Sheet 3 (2x2)
    "smartphone": ("items_sheet_3.png", 2, 2, 0, 0),
    "rubber_chicken": ("items_sheet_3.png", 2, 2, 1, 0),
    "wrapped_airfryer": ("items_sheet_3.png", 2, 2, 0, 1),
    "wrapped_airfryer_towel": ("items_sheet_3.png", 2, 2, 1, 1),
}

_SHEET_CELLS_CACHE = {}


def _find_sheet_item_boxes(sheet_path, cols, rows):
    """Detect exact connected-component bounding boxes for every item in a magenta-keyed grid sheet."""
    from collections import deque

    if sheet_path in _SHEET_CELLS_CACHE:
        return _SHEET_CELLS_CACHE[sheet_path]
    sheet = Image.open(sheet_path).convert("RGB")
    arr = np.array(sheet, dtype=np.int16)
    h, w, _ = arr.shape

    # Sample background RGB from outer sheet corners
    corners = [arr[2, 2], arr[2, w - 3], arr[h - 3, 2], arr[h - 3, w - 3]]
    bg_rgb = np.median(np.array(corners, dtype=np.float32), axis=0)

    def is_bg_arr(a):
        diff = a.astype(np.float32) - bg_rgb[None, None, :]
        dist = np.sqrt(np.sum(diff * diff, axis=2))
        mag = (a[:, :, 0] > 155) & (a[:, :, 2] > 155) & (a[:, :, 1] < np.minimum(a[:, :, 0], a[:, :, 2]) - 42)
        return (dist < 96.0) | mag

    # Work at 1/2 resolution for instant connected-component clustering, then scale boxes up
    fg_full = ~is_bg_arr(arr)
    # Use small cell-level BFS/row-col gap projection first: find pure-magenta horizontal row bands
    # then within each row band find pure-magenta vertical column gaps!
    row_has_fg = fg_full.sum(axis=1) > 8
    y_bands = []
    in_b = False
    for y in range(h):
        if row_has_fg[y] and not in_b:
            y0 = y
            in_b = True
        elif not row_has_fg[y] and in_b:
            if y - y0 > 40:
                y_bands.append((max(0, y0 - 2), min(h, y + 2)))
            in_b = False
    if in_b and h - y0 > 40:
        y_bands.append((max(0, y0 - 2), h))

    boxes = {}
    if len(y_bands) == rows:
        for ri, (by0, by1) in enumerate(y_bands):
            col_has_fg = fg_full[by0:by1, :].sum(axis=0) > 6
            x_bands = []
            in_x = False
            for x in range(w):
                if col_has_fg[x] and not in_x:
                    x0 = x
                    in_x = True
                elif not col_has_fg[x] and in_x:
                    if x - x0 > 35:
                        x_bands.append((max(0, x0 - 2), min(w, x + 2)))
                    in_x = False
            if in_x and w - x0 > 35:
                x_bands.append((max(0, x0 - 2), w))
            # If an item has a detached water droplet right below/beside it, merge tiny gaps < 28px
            merged = []
            for xb in x_bands:
                if merged and xb[0] - merged[-1][1] < 24 and len(x_bands) > cols:
                    merged[-1] = (merged[-1][0], xb[1])
                else:
                    merged.append(xb)
            if len(merged) == cols:
                for ci, (bx0, bx1) in enumerate(merged):
                    boxes[(ci, ri)] = (bx0, by0, bx1, by1)
            else:
                cw = w / cols
                for ci in range(cols):
                    boxes[(ci, ri)] = (int(round(ci * cw)), by0, int(round((ci + 1) * cw)), by1)
    else:
        cw = w / cols
        ch = h / rows
        for ri in range(rows):
            for ci in range(cols):
                boxes[(ci, ri)] = (int(round(ci * cw)), int(round(ri * ch)),
                                   int(round((ci + 1) * cw)), int(round((ri + 1) * ch)))

    _SHEET_CELLS_CACHE[sheet_path] = (sheet, bg_rgb, boxes)
    return _SHEET_CELLS_CACHE[sheet_path]


def extract_item_from_sheet(sheet_path, cols, rows, col, row, out_w=40, out_h=24):
    """Extract one illustrated item from a magenta-keyed grid sheet into a crisp 40x24 RGBA LucasArts icon."""
    from collections import deque

    sheet, bg_rgb, boxes = _find_sheet_item_boxes(sheet_path, cols, rows)
    x0, y0, x1, y1 = boxes[(col, row)]
    cell = np.array(sheet.crop((x0, y0, x1, y1)), dtype=np.int16)
    h, w, _ = cell.shape

    # Border-seeded 4-neighbor BFS flood fill (never erodes interior pinks/reds like El Mic's nose!)
    def is_bg_pixel(rgb):
        r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
        dist = ((r - bg_rgb[0]) ** 2 + (g - bg_rgb[1]) ** 2 + (b - bg_rgb[2]) ** 2) ** 0.5
        if dist < 96.0:
            return True
        if r > 155 and b > 155 and g < min(r, b) - 42:
            return True
        return False

    bg_mask = np.zeros((h, w), dtype=bool)
    q = deque()
    for bx in range(w):
        for by in (0, h - 1):
            if not bg_mask[by, bx] and is_bg_pixel(cell[by, bx]):
                bg_mask[by, bx] = True
                q.append((by, bx))
    for by in range(h):
        for bx in (0, w - 1):
            if not bg_mask[by, bx] and is_bg_pixel(cell[by, bx]):
                bg_mask[by, bx] = True
                q.append((by, bx))

    while q:
        cy, cx = q.popleft()
        if cy > 0 and not bg_mask[cy - 1, cx] and is_bg_pixel(cell[cy - 1, cx]):
            bg_mask[cy - 1, cx] = True
            q.append((cy - 1, cx))
        if cy + 1 < h and not bg_mask[cy + 1, cx] and is_bg_pixel(cell[cy + 1, cx]):
            bg_mask[cy + 1, cx] = True
            q.append((cy + 1, cx))
        if cx > 0 and not bg_mask[cy, cx - 1] and is_bg_pixel(cell[cy, cx - 1]):
            bg_mask[cy, cx - 1] = True
            q.append((cy, cx - 1))
        if cx + 1 < w and not bg_mask[cy, cx + 1] and is_bg_pixel(cell[cy, cx + 1]):
            bg_mask[cy, cx + 1] = True
            q.append((cy, cx + 1))

    # Also knock out enclosed pure-magenta holes (e.g., gaps between limbs/pulley/handles)
    pure_mag = (cell[:, :, 0] > 180) & (cell[:, :, 2] > 180) & (cell[:, :, 1] < 85)
    bg_mask |= pure_mag

    # Mild 2-pass magenta fringe despill on pixels touching background
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(cell, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.where(bg_mask, 0, 255).astype(np.uint8)
    for _ in range(2):
        alpha = rgba[:, :, 3] == 0
        nbr_bg = np.zeros((h, w), dtype=bool)
        nbr_bg[1:, :] |= alpha[:-1, :]
        nbr_bg[:-1, :] |= alpha[1:, :]
        nbr_bg[:, 1:] |= alpha[:, :-1]
        nbr_bg[:, :-1] |= alpha[:, 1:]
        edge = (~alpha) & nbr_bg
        er = rgba[:, :, 0].astype(np.int16)
        eg = rgba[:, :, 1].astype(np.int16)
        eb = rgba[:, :, 2].astype(np.int16)
        mag_fringe = edge & (er > 110) & (eb > 110) & (eg < np.minimum(er, eb) - 24)
        rgba[mag_fringe, 3] = 0

    # Tight-crop to foreground bounds
    ys, xs = np.where(rgba[:, :, 3] > 0)
    if len(xs) == 0:
        return Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    crop = Image.fromarray(rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1], "RGBA")

    # Downsample with aspect ratio preserved inside (out_w-2, out_h-2) leaving 1px room for crisp dark outline
    max_w, max_h = out_w - 2, out_h - 2
    scale = min(max_w / crop.width, max_h / crop.height)
    nw = max(1, int(round(crop.width * scale)))
    nh = max(1, int(round(crop.height * scale)))
    # Premultiplied resize via separate alpha prevents magenta bleed!
    c_arr = np.array(crop, dtype=np.float32)
    a_norm = c_arr[:, :, 3:4] / 255.0
    pm = np.concatenate([c_arr[:, :, :3] * a_norm, c_arr[:, :, 3:4]], axis=2)
    pm_im = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA").resize((nw, nh), Image.Resampling.LANCZOS)
    pma = np.array(pm_im, dtype=np.float32)
    mask_fg = pma[:, :, 3] >= 104
    rgb_out = np.zeros((nh, nw, 3), dtype=np.uint8)
    safe_a = np.maximum(pma[:, :, 3:4] / 255.0, 1e-4)
    un_pm = np.clip(pma[:, :, :3] / safe_a, 0, 255)
    rgb_out[mask_fg] = un_pm[mask_fg].astype(np.uint8)

    # Quantize opaque foreground to crisp retro LucasArts palette (~42 colors, no noisy dither)
    q_src = Image.fromarray(rgb_out, "RGB").quantize(colors=42, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    q_rgb = np.array(q_src, dtype=np.uint8)

    # Center onto (out_w, out_h) RGBA canvas
    canvas = np.zeros((out_h, out_w, 4), dtype=np.uint8)
    ox = (out_w - nw) // 2
    oy = (out_h - nh) // 2
    canvas[oy:oy + nh, ox:ox + nw, :3] = np.where(mask_fg[:, :, None], q_rgb, 0)
    canvas[oy:oy + nh, ox:ox + nw, 3] = np.where(mask_fg, 255, 0)

    # Ensure clean 1px dark LucasArts outline around silhouette without bloating wide items
    fg = canvas[:, :, 3] > 0
    nbr = np.zeros_like(fg)
    nbr[1:, :] |= fg[:-1, :]
    nbr[:-1, :] |= fg[1:, :]
    nbr[:, 1:] |= fg[:, :-1]
    nbr[:, :-1] |= fg[:, 1:]
    ol_px = (~fg) & nbr
    ol_rgb = np.array([20, 16, 22, 255], dtype=np.uint8)
    canvas[ol_px] = ol_rgb
    return Image.fromarray(canvas, "RGBA")


def draw_item_icon(name):
    """Return a crisp 40x24 LucasArts pixel-art inventory icon (raw sheet extractor with procedural fallback)."""
    if name in RAW_ITEM_SHEET_MAP:
        sheet_fn, cols, rows, col, row = RAW_ITEM_SHEET_MAP[name]
        sheet_path = os.path.join(RAW, sheet_fn)
        if os.path.exists(sheet_path):
            return extract_item_from_sheet(sheet_path, cols, rows, col, row, out_w=40, out_h=24)
    img = Image.new("RGBA", (32, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ol = (20, 16, 20, 255)
    if name == "manual":
        d.rounded_rectangle([7, 3, 24, 20], radius=1, fill=(232, 216, 152, 255), outline=ol)
        d.line([(8, 4), (23, 4)], fill=(250, 240, 192, 255))
        d.line([(8, 19), (23, 19)], fill=(178, 156, 102, 255))
        d.line([(10, 7), (21, 7)], fill=(96, 70, 44, 255))
        d.line([(10, 10), (21, 10)], fill=(116, 86, 56, 255))
        # Panicked chicken doodle!
        d.ellipse([12, 12, 19, 18], fill=(255, 246, 206, 255), outline=(148, 42, 30, 255))
        d.point([(14, 14), (17, 14)], fill=ol)
        d.point([(15, 16), (16, 16)], fill=(214, 96, 36, 255))
    elif name == "croquettes":
        d.rounded_rectangle([4, 6, 27, 19], radius=1, fill=(156, 196, 220, 255), outline=ol)
        d.line([(5, 7), (26, 7)], fill=(214, 238, 252, 255))
        d.line([(5, 18), (26, 18)], fill=(104, 142, 170, 255))
        for cx in (9, 15, 21):
            d.ellipse([cx - 3, 10, cx + 3, 16], fill=(208, 152, 80, 255), outline=(112, 70, 28, 255))
            d.point([(cx - 1, 11), (cx, 11)], fill=(242, 202, 128, 255))
    elif name == "kitchen_cloth":
        d.polygon([(6, 6), (25, 5), (27, 18), (5, 19)], fill=(238, 232, 220, 255), outline=ol)
        d.line([(7, 7), (24, 6)], fill=(252, 248, 240, 255))
        d.line([(6, 18), (26, 17)], fill=(190, 180, 166, 255))
        d.line([(10, 6), (10, 18)], fill=(198, 60, 52, 255), width=2)
        d.line([(20, 6), (20, 18)], fill=(198, 60, 52, 255), width=2)
    elif name == "wet_cloth":
        d.polygon([(6, 6), (25, 5), (27, 18), (5, 19)], fill=(154, 192, 224, 255), outline=ol)
        d.line([(7, 7), (24, 6)], fill=(204, 230, 250, 255))
        d.line([(6, 18), (26, 17)], fill=(106, 142, 176, 255))
        d.line([(10, 6), (10, 18)], fill=(134, 68, 92, 255), width=2)
        d.line([(20, 6), (20, 18)], fill=(134, 68, 92, 255), width=2)
        d.ellipse([12, 20, 14, 22], fill=(104, 192, 255, 255))
        d.point([(19, 22), (24, 20)], fill=(152, 224, 255, 255))
    elif name == "wet_towel":
        # Waterlogged folded coral-indigo bath towel matching item_bathroom_towel.png
        d.rounded_rectangle([6, 5, 25, 19], radius=3, fill=(152, 106, 128, 255), outline=ol)
        d.line([(8, 10), (23, 10)], fill=(108, 68, 90, 255), width=2)
        d.line([(8, 15), (23, 15)], fill=(108, 68, 90, 255), width=2)
        d.line([(9, 6), (22, 6)], fill=(192, 224, 248, 255), width=1)
        d.ellipse([10, 20, 12, 22], fill=(104, 192, 255, 255))
        d.point([(17, 22), (23, 20)], fill=(152, 224, 255, 255))
    elif name == "toy_goku":
        d.rounded_rectangle([12, 8, 19, 18], radius=1, fill=(242, 122, 30, 255), outline=ol)
        d.line([(13, 9), (13, 16)], fill=(255, 174, 88, 255))
        d.line([(12, 14), (19, 14)], fill=(42, 68, 146, 255))  # blue belt sash
        d.rounded_rectangle([12, 4, 19, 9], radius=1, fill=(242, 198, 160, 255), outline=ol)
        d.polygon([(11, 5), (14, 1), (16, 4), (19, 1), (21, 5)], fill=(28, 26, 30, 255))
        d.point([(14, 6), (17, 6)], fill=ol)
        d.rectangle([12, 18, 15, 22], fill=(42, 68, 146, 255))
        d.rectangle([16, 18, 19, 22], fill=(42, 68, 146, 255))
    elif name == "toy_batman":
        d.polygon([(7, 9), (24, 9), (26, 21), (5, 21)], fill=(36, 40, 54, 255), outline=ol)
        d.line([(8, 10), (7, 19)], fill=(66, 72, 92, 255))
        d.rectangle([12, 8, 19, 18], fill=(92, 98, 112, 255), outline=ol)
        d.line([(13, 9), (13, 17)], fill=(134, 140, 156, 255))
        d.rectangle([12, 4, 19, 8], fill=(38, 40, 52, 255), outline=ol)
        d.point([(12, 3), (19, 3)], fill=(38, 40, 52, 255))
        d.point([(14, 6), (17, 6)], fill=(238, 242, 252, 255))
        d.rectangle([14, 10, 17, 12], fill=(244, 212, 58, 255))
    elif name == "toy_red_car":
        d.polygon([(4, 12), (9, 7), (21, 7), (27, 12), (27, 17), (4, 17)], fill=(218, 36, 36, 255), outline=ol)
        d.line([(9, 8), (20, 8)], fill=(252, 118, 96, 255))
        d.line([(5, 16), (26, 16)], fill=(138, 18, 22, 255))
        d.rectangle([10, 9, 19, 12], fill=(168, 214, 242, 255))
        d.line([(11, 9), (13, 11)], fill=(232, 248, 255, 255))
        d.ellipse([6, 15, 11, 20], fill=(28, 28, 32, 255))
        d.ellipse([20, 15, 25, 20], fill=(28, 28, 32, 255))
        d.point([(8, 17), (22, 17)], fill=(182, 190, 202, 255))
        d.point([(26, 13)], fill=(255, 244, 148, 255))
    elif name == "golden_sculpture":
        d.ellipse([5, 5, 26, 20], fill=(214, 156, 46, 255), outline=(104, 64, 16, 255))
        d.ellipse([8, 7, 22, 16], fill=(246, 198, 86, 255))
        d.point([(11, 8), (12, 8), (14, 9)], fill=(255, 246, 186, 255))
        d.ellipse([18, 11, 24, 17], fill=(216, 44, 36, 255), outline=ol)  # Christine red wheel!
        d.point([(20, 13)], fill=(255, 186, 168, 255))
    elif name == "mic_plush":
        # El Mic (TV3 / 3Cat official plush reference): orange wool body, floppy green ears,
        # creamy-white stitched eye patch, black eyes, rosy-pink pom-pom nose, spiral belly button ("melic"),
        # green/yellow/orange striped dangling arms & legs, and chunky white sneakers.
        mol = (46, 26, 16, 255)
        m_ora = (244, 122, 30, 255)
        m_ohi = (255, 160, 70, 255)
        m_osh = (202, 86, 18, 255)
        m_grn = (28, 128, 62, 255)
        m_gsh = (18, 88, 42, 255)
        m_yel = (238, 210, 40, 255)
        m_wht = (244, 240, 228, 255)
        m_wsh = (196, 190, 178, 255)
        m_pnk = (198, 108, 134, 255)
        m_phi = (232, 152, 174, 255)
        m_blk = (22, 18, 20, 255)
        # Floppy forest-green ears hanging beside the head
        d.ellipse([7, 3, 11, 8], fill=m_grn, outline=mol)
        d.ellipse([20, 3, 24, 8], fill=m_grn, outline=mol)
        d.point([(9, 5), (9, 6), (22, 5), (22, 6)], fill=m_gsh)
        # Long dangling striped arms (green shoulder -> yellow band -> orange forearm & mitt)
        # Left arm (outline then color bands)
        d.polygon([(11, 9), (8, 11), (6, 16), (8, 18), (10, 16), (11, 13), (12, 11)], fill=mol)
        d.point([(9, 9), (10, 9), (8, 10), (7, 11), (22, 9), (21, 9), (23, 10), (24, 11)], fill=mol)
        d.point([(10, 10), (11, 10), (9, 11), (10, 11)], fill=m_grn)
        d.point([(8, 12), (9, 12), (10, 12)], fill=m_yel)
        d.point([(7, 13), (8, 13), (9, 13), (7, 14), (8, 14), (9, 14), (7, 15), (8, 15), (9, 15), (7, 16), (8, 16), (8, 17)], fill=m_ora)
        # Right arm (exact horizontal mirror)
        d.polygon([(20, 9), (23, 11), (25, 16), (23, 18), (21, 16), (20, 13), (19, 11)], fill=mol)
        d.point([(21, 10), (20, 10), (22, 11), (21, 11)], fill=m_grn)
        d.point([(23, 12), (22, 12), (21, 12)], fill=m_yel)
        d.point([(24, 13), (23, 13), (22, 13), (24, 14), (23, 14), (22, 14), (24, 15), (23, 15), (22, 15), (24, 16), (23, 16), (23, 17)], fill=m_ora)
        # Striped long legs (yellow thigh -> orange -> green knee -> orange ankle)
        d.rectangle([11, 16, 14, 20], fill=mol)
        d.rectangle([17, 16, 20, 20], fill=mol)
        d.line([(12, 17), (13, 17)], fill=m_yel)
        d.line([(18, 17), (19, 17)], fill=m_yel)
        d.line([(12, 18), (13, 18)], fill=m_ora)
        d.line([(18, 18), (19, 18)], fill=m_ora)
        d.line([(12, 19), (13, 19)], fill=m_grn)
        d.line([(18, 19), (19, 19)], fill=m_grn)
        # Chunky white sneakers
        d.rounded_rectangle([9, 20, 14, 23], radius=1, fill=m_wht, outline=mol)
        d.rounded_rectangle([17, 20, 22, 23], radius=1, fill=m_wht, outline=mol)
        d.line([(10, 22), (13, 22)], fill=m_wsh)
        d.line([(18, 22), (21, 22)], fill=m_wsh)
        # Plump orange torso + delicate black spiral belly button ("melic")
        d.rounded_rectangle([11, 9, 20, 16], radius=2, fill=m_ora, outline=mol)
        d.point([(12, 10), (19, 10), (12, 15), (19, 15)], fill=m_osh)
        d.point([(13, 10), (14, 10), (17, 10), (18, 10)], fill=m_ohi)
        d.point([(15, 12), (16, 12), (17, 13), (16, 14), (15, 14), (14, 13), (16, 13)], fill=m_osh)
        d.point([(15, 12), (17, 13), (16, 14), (14, 13), (15, 13)], fill=m_blk)
        # Round orange head
        d.ellipse([10, 0, 21, 9], fill=m_ora, outline=mol)
        d.point([(13, 1), (14, 1), (15, 1), (16, 1), (17, 1), (18, 1)], fill=m_ohi)
        # Crisp creamy-white stitched eye mask
        d.ellipse([12, 2, 19, 5], fill=m_wht)
        # Crisp black eyes
        d.point([(14, 3), (14, 4), (17, 3), (17, 4)], fill=m_blk)
        # Rosy-pink pom-pom nose
        d.rectangle([15, 5, 17, 7], fill=m_pnk)
        d.point([(15, 5)], fill=m_phi)
        d.point([(17, 7)], fill=(158, 72, 98, 255))
        # Subtle curved smile
        d.point([(13, 7), (14, 8), (15, 8)], fill=m_blk)
    elif name == "screwdriver":
        d.line([(6, 19), (20, 8)], fill=ol, width=4)
        d.line([(6, 18), (19, 7)], fill=(196, 204, 218, 255), width=2)
        d.line([(7, 17), (18, 7)], fill=(238, 244, 252, 255), width=1)
        d.polygon([(18, 6), (26, 3), (27, 8), (21, 11)], fill=(218, 50, 40, 255), outline=ol)
        d.line([(19, 6), (25, 4)], fill=(252, 126, 108, 255))
    elif name == "slipper":
        d.ellipse([4, 9, 27, 19], fill=(74, 112, 168, 255), outline=ol)
        d.arc([5, 10, 26, 18], 180, 360, fill=(138, 176, 224, 255))
        d.ellipse([6, 11, 17, 17], fill=(176, 196, 222, 255))
        d.line([(8, 12), (14, 12)], fill=(234, 244, 255, 255))
    elif name == "bathroom_towel":
        d.rounded_rectangle([6, 5, 25, 19], radius=3, fill=(218, 114, 84, 255), outline=ol)
        d.line([(8, 6), (23, 6)], fill=(244, 162, 128, 255))
        d.line([(8, 18), (23, 18)], fill=(148, 64, 44, 255))
        d.line([(8, 10), (23, 10)], fill=(172, 76, 54, 255), width=2)
        d.line([(8, 15), (23, 15)], fill=(172, 76, 54, 255), width=2)
    elif name == "smartphone":
        d.rounded_rectangle([10, 2, 21, 21], radius=2, fill=(32, 36, 46, 255), outline=ol)
        d.line([(11, 3), (20, 3)], fill=(96, 106, 124, 255))
        d.rectangle([12, 5, 19, 17], fill=(52, 186, 170, 255))  # Wallapop teal!
        d.line([(12, 5), (15, 5)], fill=(156, 244, 232, 255))
        d.ellipse([13, 8, 18, 13], fill=(255, 255, 255, 255))
        d.point([(15, 19)], fill=(138, 148, 164, 255))
    elif name == "metal_pot":
        d.rounded_rectangle([7, 7, 24, 19], radius=1, fill=(172, 180, 194, 255), outline=ol)
        d.rectangle([9, 8, 13, 18], fill=(224, 232, 244, 255))
        d.rectangle([20, 8, 23, 18], fill=(116, 124, 138, 255))
        d.ellipse([7, 5, 24, 9], fill=(82, 88, 100, 255), outline=ol)
        d.line([(3, 10), (7, 10)], fill=ol, width=2)
        d.line([(24, 10), (28, 10)], fill=ol, width=2)
    elif name == "pot_with_water":
        d.rounded_rectangle([7, 7, 24, 19], radius=1, fill=(172, 180, 194, 255), outline=ol)
        d.rectangle([9, 8, 13, 18], fill=(224, 232, 244, 255))
        d.rectangle([20, 8, 23, 18], fill=(116, 124, 138, 255))
        d.ellipse([7, 5, 24, 9], fill=(58, 158, 238, 255), outline=ol)
        d.line([(3, 10), (7, 10)], fill=ol, width=2)
        d.line([(24, 10), (28, 10)], fill=ol, width=2)
        d.point([(11, 7), (12, 7), (18, 7)], fill=(222, 248, 255, 255))
    elif name == "sobrassada_toast":
        d.rounded_rectangle([5, 7, 26, 18], radius=3, fill=(204, 148, 82, 255), outline=ol)
        d.line([(7, 8), (24, 8)], fill=(238, 194, 126, 255))
        d.rounded_rectangle([7, 9, 24, 16], radius=2, fill=(218, 60, 32, 255))  # Mallorcan sobrassada!
        d.point([(10, 11), (13, 12), (18, 13), (21, 11)], fill=(244, 118, 68, 255))
    elif name == "rubber_chicken":
        # Classic LucasArts Rubber Chicken with a Pulley in the Middle!
        yel = (248, 212, 52, 255)
        yel_sh = (206, 160, 26, 255)
        org = (232, 116, 36, 255)
        red = (212, 46, 40, 255)
        # Neck & body leaning horizontally like a zip-line trophy
        d.ellipse([17, 7, 26, 15], fill=yel, outline=ol)  # plump body
        d.rectangle([10, 9, 19, 13], fill=yel, outline=ol)  # neck
        d.ellipse([5, 7, 12, 14], fill=yel, outline=ol)  # goofy head
        d.line([(6, 6), (8, 5), (10, 6)], fill=red, width=2)  # red comb
        d.polygon([(5, 10), (2, 11), (5, 13)], fill=org, outline=ol)  # beak
        d.point([(8, 9), (9, 9)], fill=(255, 255, 255, 255))
        d.point([(8, 10)], fill=ol)
        d.line([(25, 9), (29, 7)], fill=yel_sh, width=2)  # tail
        d.line([(25, 12), (29, 13)], fill=org, width=2)  # rubber legs
        # Steel pulley wheel strapped cleanly to its middle!
        d.rectangle([14, 7, 17, 16], fill=(104, 114, 128, 255), outline=ol)
        d.ellipse([12, 13, 19, 20], fill=(168, 178, 194, 255), outline=ol)
        d.ellipse([14, 15, 17, 18], fill=(42, 48, 58, 255))
        d.point([(13, 14)], fill=(238, 244, 252, 255))
    elif name == "wrapped_airfryer":
        # Matte-black Airfryer dressed in a cream-and-red-striped kitchen cloth
        body_col = (34, 36, 42, 255)
        body_hi = (68, 74, 84, 255)
        cloth_bg = (238, 232, 220, 255)
        stripe = (196, 62, 54, 255)
        # Main rounded airfryer silhouette
        d.rounded_rectangle([9, 2, 22, 21], radius=3, fill=body_col, outline=ol)
        d.line([(11, 3), (20, 3)], fill=body_hi, width=1)
        d.line([(10, 4), (10, 9)], fill=body_hi, width=1)
        # Glowing crimson HAL-9000 eye peeking above the cloth wrap
        d.rectangle([14, 5, 17, 7], fill=(255, 52, 36, 255))
        d.point([(15, 5)], fill=(255, 190, 170, 255))
        # Folded cloth handles/corners tucked on left & right
        d.rounded_rectangle([4, 11, 7, 15], radius=1, fill=cloth_bg, outline=ol)
        d.rounded_rectangle([24, 11, 27, 15], radius=1, fill=cloth_bg, outline=ol)
        # Kitchen cloth draped snugly around lower/mid body
        d.polygon([(6, 9), (25, 9), (27, 20), (4, 20)], fill=cloth_bg, outline=ol)
        d.line([(10, 10), (10, 19)], fill=stripe, width=2)
        d.line([(20, 10), (20, 19)], fill=stripe, width=2)
        # Subtle dark hem shadow along bottom fold
        d.line([(5, 19), (26, 19)], fill=(186, 176, 162, 255), width=1)
        d.line([(7, 10), (24, 10)], fill=(250, 246, 238, 255), width=1)
    elif name == "wrapped_airfryer_towel":
        # Matte-black Airfryer dressed in the coral-terracotta horizontal-striped bath towel
        body_col = (34, 36, 42, 255)
        body_hi = (68, 74, 84, 255)
        towel_bg = (214, 112, 84, 255)
        band = (172, 78, 56, 255)
        towel_hi = (236, 146, 118, 255)
        towel_sh = (146, 62, 44, 255)
        # Main rounded airfryer silhouette
        d.rounded_rectangle([9, 2, 22, 21], radius=3, fill=body_col, outline=ol)
        d.line([(11, 3), (20, 3)], fill=body_hi, width=1)
        d.line([(10, 4), (10, 9)], fill=body_hi, width=1)
        # Glowing crimson HAL-9000 eye peeking above the towel wrap
        d.rectangle([14, 5, 17, 7], fill=(255, 52, 36, 255))
        d.point([(15, 5)], fill=(255, 190, 170, 255))
        # Folded thick towel corners tucked on left & right
        d.rounded_rectangle([4, 11, 7, 15], radius=1, fill=towel_bg, outline=ol)
        d.rounded_rectangle([24, 11, 27, 15], radius=1, fill=towel_bg, outline=ol)
        # Thick coral bath towel draped snugly around lower/mid body with horizontal bands
        d.polygon([(6, 9), (25, 9), (27, 20), (4, 20)], fill=towel_bg, outline=ol)
        d.line([(6, 13), (25, 13)], fill=band, width=2)
        d.line([(5, 17), (26, 17)], fill=band, width=2)
        d.line([(7, 10), (24, 10)], fill=towel_hi, width=1)
        d.line([(5, 19), (26, 19)], fill=towel_sh, width=1)
    return img


def generate_sprites_and_ui(overwrite_all=False, overwrite_chars=False, overwrite_ui=False, overwrite_patches=False, overwrite_doors=False, overwrite_props=False):
    print("Generating/syncing pixel-art sprites, animations, 18 inventory icons, and UI elements...")
    manifest = {
        "sprites": [],  # list of {id, file, alpha}
        "views": [],    # list of {name, loops: [[spriteId, ...]]}
        "items": [],    # list of {id, scriptName, spriteId, localeKey}
    }
    next_id = 1

    def add_spr(name, img, subdir="sprites", alpha=True, is_char=False, is_patch=False, is_door=False, is_prop=False):
        nonlocal next_id
        folder = os.path.join(ART, subdir)
        path = os.path.join(folder, name)
        rel = save_spr(
            img,
            path,
            overwrite=(
                overwrite_all
                or (overwrite_chars and is_char)
                or (overwrite_ui and subdir == "ui")
                or (overwrite_patches and is_patch)
                or (overwrite_doors and is_door)
                or (overwrite_props and is_prop)
            ),
        )
        sid = next_id
        next_id += 1
        manifest["sprites"].append({"id": sid, "file": rel, "alpha": alpha})
        return sid

    # --- UI Cursors (slots 1..3: dark-outlined for crisp visibility on every background) ---
    ol = (14, 16, 22, 255)
    wh = (255, 255, 255, 255)
    mint = (82, 242, 168, 255)

    cur_norm = Image.new("RGBA", (15, 15), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cur_norm)
    # Dark outer silhouette around crosshair arms & center
    cd.rectangle([6, 0, 8, 5], fill=ol)
    cd.rectangle([6, 9, 8, 14], fill=ol)
    cd.rectangle([0, 6, 5, 8], fill=ol)
    cd.rectangle([9, 6, 14, 8], fill=ol)
    cd.rectangle([6, 6, 8, 8], fill=ol)
    # Crisp white crosshair arms + red center dot
    cd.line([(7, 1), (7, 4)], fill=wh)
    cd.line([(7, 10), (7, 13)], fill=wh)
    cd.line([(1, 7), (4, 7)], fill=wh)
    cd.line([(10, 7), (13, 7)], fill=wh)
    cd.point([(7, 7)], fill=(255, 72, 54, 255))
    cur_norm_id = add_spr("cursor_cross.png", cur_norm, subdir="ui")

    cur_hi = Image.new("RGBA", (15, 15), (0, 0, 0, 0))
    hd = ImageDraw.Draw(cur_hi)
    hd.ellipse([3, 3, 11, 11], outline=ol)
    hd.ellipse([5, 5, 9, 9], outline=ol)
    hd.ellipse([4, 4, 10, 10], outline=mint)
    cur_hi.alpha_composite(cur_norm)
    cur_hi_id = add_spr("cursor_cross_hi.png", cur_hi, subdir="ui")

    # Classic 90s LucasArts pixel-art pointer arrow (tip at 1,1) for GUIs, menus & verb bar
    cur_ptr = Image.new("RGBA", (15, 15), (0, 0, 0, 0))
    pd_c = ImageDraw.Draw(cur_ptr)
    arrow_poly = [(1, 1), (1, 12), (4, 9), (6, 13), (8, 12), (6, 8), (10, 8)]
    pd_c.polygon(arrow_poly, fill=wh, outline=ol)
    # Crisp subtle mint inner accent along leading spine
    pd_c.line([(2, 3), (2, 10)], fill=mint)
    pd_c.point([(3, 8)], fill=mint)
    cur_ptr_id = add_spr("cursor_pointer.png", cur_ptr, subdir="ui")

    # --- Brushed-Steel Appliance Console UI Helpers (90s AIRFRYER theme) ---
    def make_brushed_metal(w, h, base_rgb=(38, 43, 54), seed=42, vgrad=0):
        rng_m = np.random.default_rng(seed)
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        for y in range(h):
            # Subtle brushed horizontal streak + vertical shading
            streak = int(rng_m.integers(-3, 4))
            g_off = int(round((0.5 - y / max(1, h - 1)) * vgrad))
            row_noise = rng_m.integers(-2, 3, size=w)
            for c in range(3):
                arr[y, :, c] = np.clip(base_rgb[c] + streak + g_off + row_noise, 0, 255).astype(np.uint8)
        arr[:, :, 3] = 255
        return Image.fromarray(arr, "RGBA")

    def draw_bevel(d, x0, y0, x1, y1, hi, lo):
        d.line([(x0, y0), (x1, y0)], fill=hi)
        d.line([(x0, y0), (x0, y1)], fill=hi)
        d.line([(x0, y1), (x1, y1)], fill=lo)
        d.line([(x1, y0), (x1, y1)], fill=lo)

    def draw_rivet(d, x, y):
        d.rectangle([x, y, x + 2, y + 2], fill=(20, 24, 32, 255))
        d.point([(x, y)], fill=(120, 132, 152, 255))
        d.point([(x + 1, y + 1)], fill=(66, 74, 92, 255))

    def draw_recess(d, x0, y0, x1, y1, fill_col=(12, 15, 22, 255), top_col=(6, 8, 12, 255), bot_col=(71, 80, 99, 255)):
        d.rectangle([x0, y0, x1, y1], fill=fill_col)
        draw_bevel(d, x0, y0, x1, y1, top_col, bot_col)

    def make_led(d, x, y, core=(255, 68, 48, 255), halo=(140, 28, 22, 255)):
        for lx, ly in [(x - 1, y), (x + 2, y), (x, y - 1), (x + 1, y - 1), (x, y + 2), (x + 1, y + 2), (x - 1, y + 1), (x + 2, y + 1)]:
            if 0 <= lx and 0 <= ly:
                d.point([(lx, ly)], fill=halo)
        d.rectangle([x, y, x + 1, y + 1], fill=core)
        d.point([(x, y)], fill=(255, 196, 176, 255))

    # --- Character Switch Portraits (28x28, brushed-steel 2px bevel) ---
    def make_portrait(is_adria, active=True):
        p = make_brushed_metal(28, 28, base_rgb=(42, 46, 58) if active else (26, 29, 38), seed=71 if is_adria else 72, vgrad=10)
        pd = ImageDraw.Draw(p)
        draw_recess(pd, 2, 2, 25, 25, fill_col=(36, 28, 38, 255) if active else (18, 20, 26, 255),
                    top_col=(12, 10, 14, 255), bot_col=(78, 86, 104, 255))
        if active:
            # Subtle warm-left/cool-right studio rim wash inside active portrait well
            for py in range(3, 25):
                t_r = (py - 3) / 21.0
                col = (int(48 + 20 * t_r), int(38 + 10 * t_r), int(56 - 6 * t_r), 255)
                pd.line([(3, py), (24, py)], fill=col)
            draw_bevel(pd, 1, 1, 26, 26, (82, 242, 168, 255), (38, 156, 108, 255))
            draw_bevel(pd, 0, 0, 27, 27, (132, 255, 202, 255), (24, 96, 68, 255))
        else:
            draw_bevel(pd, 1, 1, 26, 26, (72, 80, 98, 255), (20, 24, 32, 255))
            draw_bevel(pd, 0, 0, 27, 27, (12, 14, 19, 255), (12, 14, 19, 255))
        src = draw_adria("down", 0, 0, False) if is_adria else draw_eliott("down", 0, 0)
        crop = src.crop((4, 1, 24, 21)) if is_adria else src.crop((1, 1, 19, 19))
        crop = crop.resize((20, 20), Image.Resampling.NEAREST)
        p.paste(crop, (4, 4), crop)
        if active:
            # Tiny top-right glowing active status LED
            pd.rectangle([22, 3, 24, 5], fill=(120, 24, 18, 255))
            pd.point([(23, 4)], fill=(255, 86, 56, 255))
            pd.point([(22, 3)], fill=(255, 190, 160, 255))
        return p

    p_adria_on = add_spr("portrait_adria_on.png", make_portrait(True, True), subdir="ui", is_char=True)
    p_adria_off = add_spr("portrait_adria_off.png", make_portrait(True, False), subdir="ui", is_char=True)
    p_eliott_on = add_spr("portrait_eliott_on.png", make_portrait(False, True), subdir="ui", is_char=True)
    p_eliott_off = add_spr("portrait_eliott_off.png", make_portrait(False, False), subdir="ui", is_char=True)

    # --- 9-Verb Console Backdrop (480x82) ---
    verb_bg = make_brushed_metal(480, 82, base_rgb=(38, 43, 54), seed=101, vgrad=8)
    vbd = ImageDraw.Draw(verb_bg)
    # Top seam & metallic bevel lip
    vbd.line([(0, 0), (479, 0)], fill=(9, 11, 15, 255))
    vbd.line([(0, 1), (479, 1)], fill=(104, 115, 138, 255))
    vbd.line([(0, 2), (479, 2)], fill=(58, 66, 82, 255))
    # Outer vertical & bottom bevel
    vbd.line([(0, 2), (0, 81)], fill=(74, 84, 104, 255))
    vbd.line([(479, 2), (479, 81)], fill=(17, 20, 27, 255))
    vbd.line([(0, 81), (479, 81)], fill=(14, 16, 22, 255))
    vbd.line([(1, 80), (478, 80)], fill=(22, 26, 34, 255))
    # Subtle corner rivets
    for rx, ry in [(1, 77), (476, 77)]:
        draw_rivet(vbd, rx, ry)
    # Recessed Sentence / Action Line trough
    draw_recess(vbd, 6, 3, 473, 17, fill_col=(12, 15, 22, 255), top_col=(6, 8, 12, 255), bot_col=(71, 80, 99, 255))
    vbd.point([(10, 9), (11, 9), (10, 10), (11, 10)], fill=(255, 68, 48, 255))
    vbd.point([(10, 9)], fill=(255, 180, 160, 255))
    vbd.point([(468, 9), (469, 9), (468, 10), (469, 10)], fill=(82, 242, 168, 255))
    # Recessed groove seam between verb grid & inventory
    vbd.line([(238, 20), (238, 77)], fill=(16, 19, 26, 255))
    vbd.line([(239, 20), (239, 77)], fill=(10, 12, 17, 255))
    vbd.line([(240, 20), (240, 77)], fill=(76, 85, 104, 255))
    # 8 recessed inventory pockets aligned to invWindow (244,21,176,56, itemW=44, itemH=28)
    for col in range(4):
        for row in range(2):
            px0 = 244 + col * 44 + 1
            py0 = 21 + row * 28 + 1
            draw_recess(vbd, px0, py0, px0 + 41, py0 + 25,
                        fill_col=(16, 20, 29, 255), top_col=(7, 9, 14, 255), bot_col=(68, 78, 97, 255))
    spr_verb_bar_bg = add_spr("verb_bar_bg.png", verb_bg, subdir="ui", alpha=False)

    # --- Verb Button Keycaps (74x17, 3 states) ---
    def make_verb_btn(state):
        if state == "idle":
            im = make_brushed_metal(74, 17, base_rgb=(44, 51, 64), seed=111, vgrad=10)
            d = ImageDraw.Draw(im)
            draw_bevel(d, 0, 0, 73, 16, (12, 14, 19, 255), (12, 14, 19, 255))
            draw_bevel(d, 1, 1, 72, 15, (92, 104, 128, 255), (20, 24, 32, 255))
        elif state == "hover":
            im = make_brushed_metal(74, 17, base_rgb=(58, 68, 86), seed=112, vgrad=12)
            d = ImageDraw.Draw(im)
            draw_bevel(d, 0, 0, 73, 16, (12, 14, 19, 255), (12, 14, 19, 255))
            draw_bevel(d, 1, 1, 72, 15, (141, 155, 181, 255), (30, 34, 44, 255))
            d.line([(2, 15), (71, 15)], fill=(58, 178, 128, 255))
        else:  # active / pressed
            im = make_brushed_metal(74, 17, base_rgb=(17, 36, 30), seed=113, vgrad=-6)
            d = ImageDraw.Draw(im)
            draw_bevel(d, 0, 0, 73, 16, (16, 19, 25, 255), (82, 92, 112, 255))
            draw_bevel(d, 1, 1, 72, 15, (82, 242, 168, 255), (38, 156, 108, 255))
            make_led(d, 4, 7, core=(118, 255, 196, 255), halo=(28, 118, 84, 255))
        return im

    spr_btn_verb_idle = add_spr("btn_verb_idle.png", make_verb_btn("idle"), subdir="ui", alpha=False)
    spr_btn_verb_hover = add_spr("btn_verb_hover.png", make_verb_btn("hover"), subdir="ui", alpha=False)
    spr_btn_verb_active = add_spr("btn_verb_active.png", make_verb_btn("active"), subdir="ui", alpha=False)

    # --- Inventory Scroll Buttons (22x26) ---
    def make_arrow_btn(up=True, hover=False):
        im = make_brushed_metal(22, 26, base_rgb=(58, 68, 86) if hover else (44, 51, 64), seed=121 if up else 122, vgrad=10)
        d = ImageDraw.Draw(im)
        draw_bevel(d, 0, 0, 21, 25, (12, 14, 19, 255), (12, 14, 19, 255))
        draw_bevel(d, 1, 1, 20, 24, (141, 155, 181, 255) if hover else (92, 104, 128, 255), (20, 24, 32, 255))
        if hover:
            d.line([(2, 24), (19, 24)], fill=(58, 178, 128, 255))
        tri_col = (104, 248, 182, 255) if hover else (203, 211, 224, 255)
        tri_sh = (16, 18, 24, 255)
        if up:
            pts_sh = [(11, 9), (6, 17), (16, 17)]
            pts = [(11, 8), (6, 16), (16, 16)]
        else:
            pts_sh = [(11, 18), (6, 10), (16, 10)]
            pts = [(11, 17), (6, 9), (16, 9)]
        d.polygon(pts_sh, fill=tri_sh)
        d.polygon(pts, fill=tri_col)
        return im

    spr_btn_inv_up = add_spr("btn_inv_up.png", make_arrow_btn(True, False), subdir="ui", alpha=False)
    spr_btn_inv_up_hi = add_spr("btn_inv_up_hi.png", make_arrow_btn(True, True), subdir="ui", alpha=False)
    spr_btn_inv_down = add_spr("btn_inv_down.png", make_arrow_btn(False, False), subdir="ui", alpha=False)
    spr_btn_inv_down_hi = add_spr("btn_inv_down_hi.png", make_arrow_btn(False, True), subdir="ui", alpha=False)

    # --- Menu Button (22x54) ---
    def make_menu_btn(hover=False):
        im = make_brushed_metal(22, 54, base_rgb=(58, 68, 86) if hover else (44, 51, 64), seed=131, vgrad=12)
        d = ImageDraw.Draw(im)
        draw_bevel(d, 0, 0, 21, 53, (12, 14, 19, 255), (12, 14, 19, 255))
        draw_bevel(d, 1, 1, 20, 52, (141, 155, 181, 255) if hover else (92, 104, 128, 255), (20, 24, 32, 255))
        if hover:
            d.line([(2, 52), (19, 52)], fill=(58, 178, 128, 255))
        # Power LED near top
        make_led(d, 10, 7,
                 core=(255, 90, 69, 255) if hover else (217, 56, 41, 255),
                 halo=(150, 40, 28, 255) if hover else (90, 26, 20, 255))
        # Crisp 3-bar menu icon centered
        bar_col = (104, 248, 182, 255) if hover else (203, 211, 224, 255)
        for by in (22, 27, 32):
            d.rectangle([5, by + 1, 16, by + 2], fill=(14, 16, 22, 255))
            d.rectangle([5, by, 16, by + 1], fill=bar_col)
        return im

    spr_btn_menu = add_spr("btn_menu.png", make_menu_btn(False), subdir="ui", alpha=False)
    spr_btn_menu_hi = add_spr("btn_menu_hi.png", make_menu_btn(True), subdir="ui", alpha=False)

    # --- Matching HUD & Menu Panels ---
    def make_panel_bg(w, h, seed, title_rect=None, well_rect=None):
        im = make_brushed_metal(w, h, base_rgb=(38, 43, 54), seed=seed, vgrad=10)
        d = ImageDraw.Draw(im)
        draw_bevel(d, 0, 0, w - 1, h - 1, (10, 12, 16, 255), (10, 12, 16, 255))
        draw_bevel(d, 1, 1, w - 2, h - 2, (112, 124, 148, 255), (18, 21, 28, 255))
        for rx, ry in [(4, 4), (w - 7, 4), (4, h - 7), (w - 7, h - 7)]:
            draw_rivet(d, rx, ry)
        if title_rect is not None:
            tx0, ty0, tx1, ty1 = title_rect
            draw_recess(d, tx0, ty0, tx1, ty1, fill_col=(18, 21, 30, 255), top_col=(8, 10, 15, 255), bot_col=(86, 96, 118, 255))
            d.line([(tx0 + 1, ty1), (tx1 - 1, ty1)], fill=(54, 186, 132, 255))
        if well_rect is not None:
            wx0, wy0, wx1, wy1 = well_rect
            draw_recess(d, wx0, wy0, wx1, wy1, fill_col=(14, 17, 24, 255), top_col=(7, 9, 14, 255), bot_col=(72, 82, 100, 255))
        return im

    hud_temp = make_brushed_metal(86, 18, base_rgb=(42, 47, 58), seed=141, vgrad=8)
    htd = ImageDraw.Draw(hud_temp)
    draw_bevel(htd, 0, 0, 85, 17, (10, 12, 16, 255), (10, 12, 16, 255))
    draw_bevel(htd, 1, 1, 84, 16, (106, 116, 138, 255), (18, 22, 28, 255))
    draw_recess(htd, 3, 2, 82, 15, fill_col=(11, 13, 20, 255), top_col=(5, 6, 10, 255), bot_col=(68, 76, 94, 255))
    make_led(htd, 5, 8, core=(255, 58, 42, 255), halo=(110, 24, 20, 255))
    spr_hud_temp_bg = add_spr("hud_temp_bg.png", hud_temp, subdir="ui", alpha=False)

    spr_pause_menu_bg = add_spr(
        "pause_menu_bg.png",
        make_panel_bg(220, 194, seed=142, title_rect=(10, 7, 209, 27), well_rect=(12, 31, 207, 174)),
        subdir="ui", alpha=False,
    )
    spr_saveload_bg = add_spr(
        "saveload_bg.png",
        make_panel_bg(356, 236, seed=143, title_rect=(10, 7, 345, 27), well_rect=(12, 31, 343, 206)),
        subdir="ui", alpha=False,
    )
    spr_settings_bg = add_spr(
        "settings_bg.png",
        make_panel_bg(300, 252, seed=144, title_rect=(10, 7, 289, 27), well_rect=(12, 31, 287, 222)),
        subdir="ui", alpha=False,
    )
    info_bg = make_panel_bg(360, 222, seed=145, title_rect=(12, 7, 347, 28), well_rect=(12, 33, 347, 190))
    idraw = ImageDraw.Draw(info_bg)
    make_led(idraw, 20, 17, core=(255, 58, 42, 255), halo=(110, 24, 20, 255))
    make_led(idraw, 339, 17, core=(82, 242, 168, 255), halo=(28, 118, 84, 255))
    spr_info_overlay_bg = add_spr("info_overlay_bg.png", info_bg, subdir="ui", alpha=False)

    # Aged yellowed paper manual close-up (320x234) with panicked chicken inside airfryer basket
    man_bg = Image.new("RGBA", (320, 234), (234, 218, 162, 255))
    md = ImageDraw.Draw(man_bg)
    # Subtle vintage paper speckle & crease folds
    rng_m = np.random.default_rng(901)
    m_arr = np.array(man_bg, dtype=np.int16)
    noise_m = rng_m.integers(-6, 7, size=(234, 320, 1))
    m_arr[:, :, :3] = np.clip(m_arr[:, :, :3] + noise_m, 0, 255)
    man_bg = Image.fromarray(m_arr.astype(np.uint8), "RGBA")
    md = ImageDraw.Draw(man_bg)
    # Outer aged border & center fold crease
    md.rectangle([0, 0, 319, 233], outline=(92, 68, 38, 255), width=3)
    md.rectangle([6, 6, 313, 227], outline=(146, 116, 68, 255), width=1)
    md.line([(160, 4), (160, 230)], fill=(198, 176, 120, 255), width=2)
    md.line([(161, 4), (161, 230)], fill=(246, 232, 180, 255), width=1)
    # Faint coffee stain ring in top-right corner
    md.ellipse([246, 14, 298, 66], outline=(188, 152, 98, 255), width=3)
    md.ellipse([249, 17, 295, 63], outline=(212, 184, 128, 255), width=1)
    # Illegible foreign instruction pseudo-glyph bars across top
    for gy, gx1 in [(18, 138), (26, 122), (34, 146)]:
        md.rectangle([20, gy, gx1, gy + 3], fill=(98, 76, 48, 255))
    # Diagram panel frame
    md.rounded_rectangle([32, 46, 288, 158], radius=4, fill=(246, 236, 194, 255), outline=(72, 52, 32, 255), width=2)
    # Airfryer basket cross-section (center-left)
    md.rounded_rectangle([84, 72, 200, 146], radius=8, fill=(58, 60, 68, 255), outline=(22, 20, 24, 255), width=3)
    md.rounded_rectangle([92, 82, 192, 138], radius=4, fill=(238, 116, 52, 255), outline=(146, 42, 24, 255), width=2)
    # Swirling heat wave lines inside basket
    for wx in (104, 124, 162, 180):
        md.arc([wx - 6, 92, wx + 6, 128], 100, 260, fill=(255, 224, 110, 255), width=2)
    # Panicked cartoon chicken inside basket!
    ol = (26, 20, 18, 255)
    # Flapping wings
    md.polygon([(112, 112), (96, 98), (104, 118)], fill=(255, 244, 196, 255), outline=ol)
    md.polygon([(172, 112), (188, 98), (180, 118)], fill=(255, 244, 196, 255), outline=ol)
    # Plump body & head
    md.ellipse([114, 96, 170, 134], fill=(255, 246, 204, 255), outline=ol, width=2)
    md.ellipse([122, 62, 162, 102], fill=(255, 246, 204, 255), outline=ol, width=2)
    # Bright red comb
    md.polygon([(130, 64), (134, 52), (140, 62), (145, 50), (150, 62), (155, 55), (156, 65)], fill=(224, 42, 34, 255), outline=ol)
    # Huge horrified eyes + tiny pupils
    md.ellipse([127, 72, 141, 86], fill=(255, 255, 255, 255), outline=ol, width=2)
    md.ellipse([143, 72, 157, 86], fill=(255, 255, 255, 255), outline=ol, width=2)
    md.ellipse([132, 77, 136, 81], fill=ol)
    md.ellipse([148, 77, 152, 81], fill=ol)
    # Screaming open beak
    md.polygon([(136, 86), (148, 86), (142, 98)], fill=(238, 126, 28, 255), outline=ol)
    md.polygon([(139, 89), (145, 89), (142, 94)], fill=(140, 26, 26, 255))
    # Flying sweat drops
    for sx, sy in [(112, 68), (118, 58), (168, 66), (173, 78)]:
        md.ellipse([sx, sy, sx + 4, sy + 6], fill=(92, 178, 246, 255), outline=(36, 88, 146, 255))
    # Three bold red exclamation marks (!!!)
    for ex in (48, 60, 72):
        md.rectangle([ex, 62, ex + 6, 92], fill=(214, 34, 28, 255), outline=ol)
        md.rectangle([ex, 97, ex + 6, 104], fill=(214, 34, 28, 255), outline=ol)
    # Red MAX dial on right side
    md.ellipse([216, 76, 272, 132], fill=(44, 46, 54, 255), outline=ol, width=3)
    md.arc([220, 80, 268, 128], 135, 405, fill=(228, 44, 34, 255), width=4)
    md.ellipse([228, 88, 260, 120], fill=(82, 86, 98, 255), outline=ol, width=2)
    md.line([(244, 104), (262, 118)], fill=(255, 68, 44, 255), width=4)
    md.ellipse([240, 100, 248, 108], fill=(238, 242, 248, 255))
    # Caption tray box at bottom for lblManualCaption
    md.rounded_rectangle([16, 162, 304, 198], radius=3, fill=(246, 236, 194, 255), outline=(146, 116, 68, 255), width=1)
    spr_manual_popup_bg = add_spr("manual_popup_bg.png", man_bg, subdir="ui", alpha=False)

    def make_wide_btn(w, h, hover=False, seed=151):
        im = make_brushed_metal(w, h, base_rgb=(56, 66, 84) if hover else (40, 46, 58), seed=seed, vgrad=10)
        d = ImageDraw.Draw(im)
        draw_bevel(d, 0, 0, w - 1, h - 1, (10, 12, 17, 255), (10, 12, 17, 255))
        draw_bevel(d, 1, 1, w - 2, h - 2, (148, 162, 188, 255) if hover else (86, 98, 120, 255), (18, 22, 30, 255))
        if hover:
            draw_bevel(d, 1, 1, w - 2, h - 2, (82, 242, 168, 255), (38, 156, 108, 255))
        return im

    spr_menu_btn_idle = add_spr("menu_btn_idle.png", make_wide_btn(180, 20, False, 151), subdir="ui", alpha=False)
    spr_menu_btn_hover = add_spr("menu_btn_hover.png", make_wide_btn(180, 20, True, 152), subdir="ui", alpha=False)
    spr_slot_btn_idle = add_spr("slot_btn_idle.png", make_wide_btn(268, 20, False, 153), subdir="ui", alpha=False)
    spr_slot_btn_hover = add_spr("slot_btn_hover.png", make_wide_btn(268, 20, True, 154), subdir="ui", alpha=False)

    manifest["ui"] = {
        "cursorNormal": cur_norm_id,
        "cursorHighlight": cur_hi_id,
        "cursorPointer": cur_ptr_id,
        "portraitAdriaOn": p_adria_on,
        "portraitAdriaOff": p_adria_off,
        "portraitEliottOn": p_eliott_on,
        "portraitEliottOff": p_eliott_off,
        "verbBarBg": spr_verb_bar_bg,
        "btnVerbIdle": spr_btn_verb_idle,
        "btnVerbHover": spr_btn_verb_hover,
        "btnVerbActive": spr_btn_verb_active,
        "btnInvUp": spr_btn_inv_up,
        "btnInvUpHi": spr_btn_inv_up_hi,
        "btnInvDown": spr_btn_inv_down,
        "btnInvDownHi": spr_btn_inv_down_hi,
        "btnMenu": spr_btn_menu,
        "btnMenuHi": spr_btn_menu_hi,
        "hudTempBg": spr_hud_temp_bg,
        "pauseMenuBg": spr_pause_menu_bg,
        "saveLoadBg": spr_saveload_bg,
        "settingsBg": spr_settings_bg,
        "infoOverlayBg": spr_info_overlay_bg,
        "manualPopupBg": spr_manual_popup_bg,
        "menuBtnIdle": spr_menu_btn_idle,
        "menuBtnHover": spr_menu_btn_hover,
        "slotBtnIdle": spr_slot_btn_idle,
        "slotBtnHover": spr_slot_btn_hover,
    }

    # --- 18 Inventory Item Icons ---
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
        ("iRubberChicken", "rubber_chicken"),
        ("iWrappedAirfryer", "wrapped_airfryer"),
    ]
    for script_name, key in item_defs:
        sid = add_spr(f"item_{key}.png", draw_item_icon(key), subdir="items", is_prop=True)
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

    # Special sprites (+ 4-frame animated Eliott trapped struggle loop!)
    props = {}
    trapped_frames = []
    for tf in range(4):
        fname = "eliott_trapped.png" if tf == 0 else f"eliott_trapped_{tf}.png"
        trapped_frames.append(add_spr(fname, draw_eliott("right", 0, 1, False, False, True, trap_frame=tf), is_char=True))
    props["eliottTrapped"] = trapped_frames[0]
    manifest["views"].append({"name": "vEliottTrapped", "loops": [trapped_frames]})
    props["eliottCyborg"] = add_spr("eliott_cyborg.png", draw_eliott("down", 0, 0, False, True, False), is_char=True)

    # Airfryer FSM animation sprites
    af_modes = [
        ("off", 1),
        ("red_eye", 3),
        ("cooking", 2),
        ("open_trap", 2),
        ("overdrive", 2),
        ("destroyed", 2),
        ("wink", 4),
    ]
    af_loops = []
    for mode, count in af_modes:
        frames = []
        for fr in range(count):
            sid = add_spr(f"airfryer_{mode}_{fr}.png", draw_airfryer(mode, fr), is_prop=True)
            frames.append(sid)
            if fr == 0:
                props[f"af_{mode}"] = sid
        af_loops.append(frames)
    manifest["views"].append({"name": "vAirfryer", "loops": af_loops})

    # Connected power cord exiting airfryer right side, draping over table edge (22x26 px)
    cable = Image.new("RGBA", (22, 26), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cable)
    cord_pts = [(0, 3), (5, 5), (10, 7), (12, 12), (11, 18)]
    # Subtle contact shadow offset +1px right/down
    shadow_pts = [(x + 1, y + 1) for (x, y) in cord_pts]
    cd.line(shadow_pts, fill=(18, 10, 6, 95), width=2)
    # Main dark charcoal cord + subtle specular highlight on tabletop curve
    cd.line(cord_pts, fill=(22, 22, 26, 255), width=2)
    cd.line([(1, 2), (5, 4), (9, 6)], fill=(62, 66, 74, 255), width=1)
    # Crisp 2-prong Euro plug body & metallic prongs
    cd.rectangle([8, 18, 14, 23], fill=(38, 40, 46, 255), outline=(14, 14, 18, 255))
    cd.line([(10, 23), (10, 25)], fill=(204, 210, 218, 255))
    cd.line([(12, 23), (12, 25)], fill=(204, 210, 218, 255))
    props["cableUnplugged"] = add_spr("prop_cable_unplugged.png", cable)

    # Plugged-in power cord (same (193,78) bottom-left anchor -> top y=43, sweeps right into wall outlet!)
    cable_p = Image.new("RGBA", (48, 36), (0, 0, 0, 0))
    cpd = ImageDraw.Draw(cable_p)
    pcord_pts = [(0, 13), (10, 18), (22, 19), (33, 15), (41, 9), (44, 5)]
    cpd.line([(x + 1, y + 1) for (x, y) in pcord_pts], fill=(18, 10, 6, 85), width=2)
    cpd.line(pcord_pts, fill=(22, 22, 26, 255), width=2)
    cpd.line([(1, 12), (10, 17), (22, 18), (33, 14), (40, 8)], fill=(66, 70, 78, 255), width=1)
    # Black Euro plug seated squarely in oWallOutlet center (44,5 -> screen 237,47)
    cpd.rectangle([41, 2, 47, 7], fill=(38, 40, 46, 255), outline=(14, 14, 18, 255))
    cpd.point([(43, 3), (45, 3)], fill=(96, 102, 114, 255))
    props["cablePlugged"] = add_spr("prop_cable_plugged.png", cable_p, is_prop=True)

    # Recessed 90s Euro wall outlet (10x10 at x=233, y=52 -> covers x=233..242, y=43..52)
    def draw_wall_outlet(plate, bevel, well, well_ol, ol, shadow):
        im_ot = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        otd = ImageDraw.Draw(im_ot)
        otd.rectangle([1, 1, 9, 9], fill=shadow)
        otd.rounded_rectangle([0, 0, 8, 8], radius=1, fill=plate, outline=ol)
        otd.line([(1, 1), (7, 1)], fill=bevel)
        otd.ellipse([2, 2, 6, 6], fill=well, outline=well_ol)
        otd.point([(3, 4), (5, 4)], fill=(24, 18, 20, 255))
        otd.point([(4, 2), (4, 6)], fill=well_ol)
        return im_ot

    # Frame 0: warm vintage ivory plastic toned down for the golden sunset wall
    props["wallOutlet"] = add_spr(
        "prop_wall_outlet.png",
        draw_wall_outlet(
            plate=(206, 184, 146, 255),
            bevel=(224, 204, 166, 255),
            well=(172, 150, 118, 255),
            well_ol=(118, 96, 74, 255),
            ol=(86, 66, 48, 255),
            shadow=(78, 52, 36, 90),
        ),
        is_prop=True,
    )

    # Open Kitchen freezer overlays (58x36 at x=246, y=36 -> top y=1, 5 lighting frames)
    def load_bg_arr(name):
        return np.array(Image.open(os.path.join(BG_DIR, name)).convert("RGBA"), dtype=np.float32)

    kitchen_bg_names = [
        "kitchen_sunset.png",
        "kitchen_night.png",
        "kitchen_afternoon.png",
        "kitchen_overdrive.png",
        "kitchen_soot_morning.png",
    ]
    prop_sheet_path = os.path.join(RAW, "props_sheet_1.png")
    items_sheet_1 = os.path.join(RAW, "items_sheet_1.png")
    items_sheet_2 = os.path.join(RAW, "items_sheet_2.png")

    if os.path.exists(prop_sheet_path):
        fr_base = extract_item_from_sheet(prop_sheet_path, 2, 2, 0, 0, out_w=58, out_h=36)
        fr_grades = [
            ((1.02, 1.00, 0.98), (0, 0, 0)),      # 0: sunset
            ((0.68, 0.74, 0.94), (-12, -8, 10)),  # 1: night
            ((1.06, 1.06, 1.06), (6, 6, 8)),      # 2: afternoon
            ((1.22, 0.62, 0.56), (26, -8, -8)),   # 3: overdrive red sauna
            ((0.88, 0.88, 0.90), (-8, -8, -4)),   # 4: soot morning
        ]
        for ki, (mul, add) in enumerate(fr_grades):
            fa = np.array(fr_base, dtype=np.float32)
            for c_i in range(3):
                fa[:, :, c_i] = np.clip(fa[:, :, c_i] * mul[c_i] + add[c_i], 0, 255)
            props[f"freezerOpen{ki}"] = add_spr(f"door_kitchen_freezer_open_{ki}.png", Image.fromarray(fa.astype(np.uint8), "RGBA"), alpha=True, is_prop=True)
    else:
        freezer_tints = [
            (188, 218, 242),  # 0: sunset
            (110, 134, 178),  # 1: night
            (206, 234, 250),  # 2: afternoon
            (216, 116, 112),  # 3: overdrive red sauna
            (164, 184, 198),  # 4: soot morning
        ]
        for ki, kbname in enumerate(kitchen_bg_names):
            karr = load_bg_arr(kbname)
            fr_im = Image.new("RGBA", (58, 36), (0, 0, 0, 0))
            fd = ImageDraw.Draw(fr_im)
            ice_c = freezer_tints[ki]
            ice_dk = tuple(int(np.clip(c * 0.72, 0, 255)) for c in ice_c)
            ice_hi = tuple(int(np.clip(c * 1.12, 0, 255)) for c in ice_c)
            fd.rectangle([2, 1, 40, 33], fill=(*ice_c, 255), outline=(36, 30, 44, 255))
            fd.rectangle([3, 2, 39, 9], fill=(*ice_dk, 255))
            fd.line([(3, 17), (39, 17)], fill=(*ice_hi, 255), width=2)
            fd.line([(3, 19), (39, 19)], fill=(*ice_dk, 255))
            fd.point([(7, 4), (18, 5), (34, 4), (6, 24), (36, 27)], fill=(255, 255, 255, 200))
            metal_s = karr[8:30, 258:282, :3]
            door_c = tuple(int(np.clip(v * 0.92, 0, 255)) for v in np.median(metal_s.reshape(-1, 3), axis=0))
            door_dk = tuple(int(np.clip(c * 0.65, 0, 255)) for c in door_c)
            door_gasket = (232, 236, 242, 255) if ki != 3 else (224, 152, 146, 255)
            fd.polygon([(41, 1), (56, 3), (56, 34), (41, 33)], fill=(*door_c, 255), outline=(32, 24, 34, 255))
            fd.line([(42, 2), (42, 32)], fill=door_gasket, width=2)
            fd.line([(53, 5), (53, 32)], fill=(*door_dk, 255))
            props[f"freezerOpen{ki}"] = add_spr(f"door_kitchen_freezer_open_{ki}.png", fr_im, alpha=True, is_prop=True)

    # 3 clickable items inside open freezer (illustrated!)
    if os.path.exists(prop_sheet_path):
        broth_im = extract_item_from_sheet(prop_sheet_path, 2, 2, 1, 0, out_w=16, out_h=12)
        peas_im = extract_item_from_sheet(prop_sheet_path, 2, 2, 0, 1, out_w=16, out_h=12)
    else:
        broth_im = Image.new("RGBA", (16, 12), (0, 0, 0, 0))
        btd = ImageDraw.Draw(broth_im)
        btd.rounded_rectangle([1, 3, 14, 11], radius=2, fill=(164, 114, 58, 255), outline=(36, 26, 28, 255))
        btd.rectangle([0, 1, 15, 4], fill=(208, 62, 52, 255), outline=(36, 20, 22, 255))
        btd.line([(3, 6), (12, 6)], fill=(214, 236, 248, 200))
        peas_im = Image.new("RGBA", (16, 12), (0, 0, 0, 0))
        psd = ImageDraw.Draw(peas_im)
        psd.rounded_rectangle([1, 1, 14, 11], radius=2, fill=(68, 154, 72, 255), outline=(26, 48, 30, 255))
        psd.ellipse([4, 3, 7, 6], fill=(116, 202, 108, 255))
        psd.ellipse([8, 4, 11, 7], fill=(116, 202, 108, 255))
        psd.ellipse([5, 6, 8, 9], fill=(96, 182, 92, 255))
        psd.line([(2, 2), (13, 2)], fill=(224, 242, 252, 200))
    props["freezerBroth"] = add_spr("prop_freezer_broth.png", broth_im, is_prop=True)
    props["freezerPeas"] = add_spr("prop_freezer_peas.png", peas_im, is_prop=True)

    if os.path.exists(items_sheet_1):
        fcroq_im = extract_item_from_sheet(items_sheet_1, 4, 2, 1, 0, out_w=30, out_h=13)
    else:
        fcroq_im = Image.new("RGBA", (30, 13), (0, 0, 0, 0))
        fcd = ImageDraw.Draw(fcroq_im)
        fcd.rounded_rectangle([1, 1, 28, 12], radius=2, fill=(242, 226, 188, 255), outline=(54, 38, 28, 255))
        fcd.rectangle([2, 2, 27, 4], fill=(64, 128, 204, 255))
        for cx_c in (8, 15, 22):
            fcd.ellipse([cx_c - 3, 5, cx_c + 3, 10], fill=(214, 152, 58, 255), outline=(104, 62, 24, 255))
        fcd.point([(5, 3), (24, 3), (12, 6)], fill=(240, 248, 255, 255))
    props["freezerCroquettes"] = add_spr("prop_freezer_croquettes.png", fcroq_im, is_prop=True)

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

    # Mallorcan cockroach (2 scurry frames, glossy carapace + specular glint)
    roach_frames = []
    for rf in range(2):
        r = Image.new("RGBA", (14, 10), (0, 0, 0, 0))
        rd = ImageDraw.Draw(r)
        rd.ellipse([3, 3, 11, 8], fill=(10, 6, 4, 80))
        rd.ellipse([3, 2, 10, 7], fill=(84, 46, 22, 255), outline=(30, 14, 8, 255))
        rd.line([(5, 3), (8, 3)], fill=(154, 92, 48, 255))
        rd.point([(7, 4)], fill=(198, 134, 82, 220))
        rd.line([(10, 4), (13, 2 if rf == 0 else 3)], fill=(44, 24, 12, 255))
        rd.line([(10, 6), (13, 8 if rf == 0 else 7)], fill=(44, 24, 12, 255))
        rd.point([(5, 2 + rf), (7, 8 - rf), (9, 2 + rf)], fill=(36, 18, 8, 255))
        roach_frames.append(add_spr(f"prop_cockroach_{rf}.png", r, is_prop=True))
    props["cockroach"] = roach_frames[0]
    manifest["views"].append({"name": "vCockroach", "loops": [roach_frames]})

    # Glowing red-hot door latch (softer radial ember halo + molten core)
    latch = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    ld = ImageDraw.Draw(latch)
    ld.ellipse([0, 0, 13, 13], fill=(255, 58, 18, 72))
    ld.ellipse([2, 2, 11, 11], fill=(255, 92, 28, 138))
    ld.rounded_rectangle([4, 5, 10, 9], radius=1, fill=(255, 184, 72, 255), outline=(216, 32, 12, 255))
    ld.line([(5, 6), (9, 6)], fill=(255, 246, 196, 255))
    props["redHotLatch"] = add_spr("prop_red_hot_latch.png", latch, is_prop=True)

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

    # Room manual prop (18x14 extracted 1:1 from illustrated items_sheet_1.png + soft tabletop shadow)
    man = Image.new("RGBA", (18, 14), (0, 0, 0, 0))
    if os.path.exists(items_sheet_1):
        man_ic = extract_item_from_sheet(items_sheet_1, 4, 2, 0, 0, out_w=16, out_h=12)
        ImageDraw.Draw(man).ellipse([1, 9, 17, 13], fill=(16, 10, 6, 85))
        man.paste(man_ic, (1, 0), man_ic)
    else:
        man = draw_item_icon("manual").resize((18, 14), Image.Resampling.NEAREST)
    props["manualProp"] = add_spr("prop_manual.png", man, is_prop=True)

    # Melting blood-red AIRFRYER title animation (12 frames)
    title_frames = []
    for tf in range(12):
        sid = add_spr(f"title_melt_{tf:02d}.png", draw_melting_title_frame(tf, 12))
        title_frames.append(sid)
    props["titleMelt0"] = title_frames[0]
    manifest["views"].append({"name": "vTitleMelt", "loops": [title_frames]})

    # Mic plushie room prop (dedicated 20x24 photo-accurate El Mic doll with pillow shadow)
    mic_prop = Image.new("RGBA", (20, 24), (0, 0, 0, 0))
    mpd = ImageDraw.Draw(mic_prop)
    mol = (46, 26, 16, 255)
    m_ora = (244, 122, 30, 255)
    m_ohi = (255, 160, 70, 255)
    m_osh = (202, 86, 18, 255)
    m_grn = (28, 128, 62, 255)
    m_gsh = (18, 88, 42, 255)
    m_yel = (238, 210, 40, 255)
    m_wht = (244, 240, 228, 255)
    m_wsh = (196, 190, 178, 255)
    m_pnk = (198, 108, 134, 255)
    m_phi = (232, 152, 174, 255)
    m_blk = (22, 18, 20, 255)
    mpd.ellipse([2, 20, 17, 23], fill=(58, 44, 42, 85))
    # Floppy green ears
    mpd.ellipse([2, 3, 5, 8], fill=m_grn, outline=mol)
    mpd.ellipse([14, 3, 17, 8], fill=m_grn, outline=mol)
    mpd.point([(3, 5), (3, 6), (16, 5), (16, 6)], fill=m_gsh)
    # Dangling striped arms (left & right mirrored cleanly)
    mpd.polygon([(5, 9), (2, 11), (1, 16), (3, 18), (4, 16), (5, 12)], fill=mol)
    mpd.polygon([(14, 9), (17, 11), (18, 16), (16, 18), (15, 16), (14, 12)], fill=mol)
    mpd.point([(3, 9), (4, 9), (2, 10), (16, 9), (15, 9), (17, 10)], fill=mol)
    mpd.point([(4, 10), (5, 10), (3, 11), (4, 11)], fill=m_grn)
    mpd.point([(15, 10), (14, 10), (16, 11), (15, 11)], fill=m_grn)
    mpd.point([(3, 12), (4, 12), (16, 12), (15, 12)], fill=m_yel)
    mpd.point([(2, 13), (3, 13), (2, 14), (3, 14), (2, 15), (3, 15), (2, 16), (3, 16), (3, 17)], fill=m_ora)
    mpd.point([(17, 13), (16, 13), (17, 14), (16, 14), (17, 15), (16, 15), (17, 16), (16, 16), (16, 17)], fill=m_ora)
    # Striped legs (yellow thigh -> orange -> green knee)
    mpd.rectangle([6, 16, 8, 20], fill=mol)
    mpd.rectangle([11, 16, 13, 20], fill=mol)
    mpd.point([(7, 17), (12, 17)], fill=m_yel)
    mpd.point([(7, 18), (12, 18)], fill=m_ora)
    mpd.point([(7, 19), (12, 19)], fill=m_grn)
    # Chunky white sneakers
    mpd.rounded_rectangle([4, 20, 8, 23], radius=1, fill=m_wht, outline=mol)
    mpd.rounded_rectangle([11, 20, 15, 23], radius=1, fill=m_wht, outline=mol)
    mpd.line([(5, 22), (7, 22)], fill=m_wsh)
    mpd.line([(12, 22), (14, 22)], fill=m_wsh)
    # Plump orange torso + delicate black spiral belly button ("melic")
    mpd.rounded_rectangle([5, 9, 14, 16], radius=2, fill=m_ora, outline=mol)
    mpd.point([(6, 10), (13, 10), (6, 15), (13, 15)], fill=m_osh)
    mpd.point([(9, 12), (10, 12), (11, 13), (10, 14), (9, 14), (8, 13), (10, 13)], fill=m_osh)
    mpd.point([(9, 12), (11, 13), (10, 14), (8, 13), (9, 13)], fill=m_blk)
    # Round orange head + crisp white eye mask + black eyes + pink pom-pom nose
    mpd.ellipse([4, 0, 15, 9], fill=m_ora, outline=mol)
    mpd.point([(7, 1), (8, 1), (9, 1), (10, 1), (11, 1), (12, 1)], fill=m_ohi)
    mpd.ellipse([6, 2, 13, 5], fill=m_wht)
    mpd.point([(8, 3), (8, 4), (11, 3), (11, 4)], fill=m_blk)
    mpd.rectangle([9, 5, 11, 7], fill=m_pnk)
    mpd.point([(9, 5)], fill=m_phi)
    mpd.point([(11, 7)], fill=(158, 72, 98, 255))
    mpd.point([(7, 7), (8, 8), (9, 8)], fill=m_blk)
    # Room El Mic prop (20x24 extracted 1:1 from illustrated items_sheet_2.png + pillow shadow)
    if os.path.exists(items_sheet_2):
        mic_prop = Image.new("RGBA", (20, 24), (0, 0, 0, 0))
        mic_ic = extract_item_from_sheet(items_sheet_2, 4, 2, 1, 1, out_w=20, out_h=22)
        ImageDraw.Draw(mic_prop).ellipse([3, 18, 17, 23], fill=(24, 16, 14, 72))
        mic_prop.paste(mic_ic, (0, 0), mic_ic)
    props["micProp"] = add_spr("prop_mic_plush.png", mic_prop, is_prop=True)

    # Sobrassada plate room prop (24x14 Mallorcan ceramic plate with illustrated pa pagès toast!)
    sob_prop = Image.new("RGBA", (24, 14), (0, 0, 0, 0))
    spd = ImageDraw.Draw(sob_prop)
    spd.ellipse([2, 9, 21, 13], fill=(40, 32, 56, 85))
    spd.ellipse([1, 6, 22, 12], fill=(246, 244, 248, 255), outline=(58, 52, 72, 255))
    spd.ellipse([3, 7, 20, 11], outline=(112, 148, 198, 255))
    if os.path.exists(items_sheet_1):
        sob_ic = extract_item_from_sheet(items_sheet_1, 4, 2, 2, 1, out_w=19, out_h=10)
        sob_prop.paste(sob_ic, (3, 0), sob_ic)
    else:
        spd.rounded_rectangle([5, 3, 18, 9], radius=2, fill=(198, 138, 72, 255), outline=(66, 36, 24, 255))
        spd.line([(6, 8), (17, 8)], fill=(154, 96, 44, 255))
        spd.rounded_rectangle([6, 4, 17, 7], radius=1, fill=(214, 58, 30, 255))
        spd.point([(8, 5), (12, 6), (15, 5)], fill=(242, 112, 62, 255))
        spd.point([(9, 6), (14, 4)], fill=(176, 38, 20, 255))
    props["sobrassadaProp"] = add_spr("prop_sobrassada.png", sob_prop, is_prop=True)

    # Cooked croquette plate prop (20x14 Act 1 table plate: 3 crispy golden croquetes, NO freezer tray!)
    croq_prop = Image.new("RGBA", (20, 14), (0, 0, 0, 0))
    cpd_p = ImageDraw.Draw(croq_prop)
    cpd_p.ellipse([2, 9, 18, 13], fill=(18, 12, 8, 90))
    cpd_p.ellipse([1, 5, 19, 12], fill=(242, 238, 230, 255), outline=(44, 34, 32, 255))
    cpd_p.ellipse([3, 6, 17, 10], fill=(218, 212, 204, 255))
    for cx_p, cy_p in [(6, 5), (12, 5), (9, 3)]:
        cpd_p.ellipse([cx_p - 3, cy_p, cx_p + 3, cy_p + 4], fill=(208, 136, 48, 255), outline=(88, 46, 18, 255))
        cpd_p.line([(cx_p - 1, cy_p + 1), (cx_p + 1, cy_p + 1)], fill=(246, 198, 98, 255))
        cpd_p.point([(cx_p + 1, cy_p + 3)], fill=(154, 88, 28, 255))
    props["croquettesProp"] = add_spr("prop_croquettes.png", croq_prop, is_prop=True)

    # --- Act 3 Convection Vortex Climax FX (3 animated pixel-art views) ---
    # 1. Tumbling, flapping scorched manual ("com un ocell en flames"): 8 frames, 20x18
    fm_frames = []
    for f in range(8):
        im = Image.new("RGBA", (20, 18), (0, 0, 0, 0))
        fd = ImageDraw.Draw(im)
        theta = (2.0 * math.pi * f) / 8.0
        flap = math.sin(theta * 2.0)  # open V-pages flapping like wings
        cx, cy = 10.0, 9.0
        ca, sa = math.cos(theta), math.sin(theta)
        def rot_pt(px, py):
            return (round(cx + px * ca - py * sa), round(cy + px * sa + py * ca))
        # Foreshorten height slightly at edge-on phases (f=2,6)
        wing_y = 2.6 + flap * 2.0
        span_x = 6.2 - abs(math.sin(theta)) * 1.4
        spine_h = 3.2 - abs(math.cos(theta + 0.6)) * 0.9
        # Left & right open pages
        left_poly = [
            rot_pt(0.0, -spine_h * 0.5),
            rot_pt(-span_x, -wing_y),
            rot_pt(-span_x * 0.9, spine_h * 0.8 - wing_y * 0.2),
            rot_pt(0.0, spine_h),
        ]
        right_poly = [
            rot_pt(0.0, -spine_h * 0.5),
            rot_pt(span_x, -wing_y),
            rot_pt(span_x * 0.9, spine_h * 0.8 - wing_y * 0.2),
            rot_pt(0.0, spine_h),
        ]
        parch = (244, 224, 158, 255)
        parch_sh = (212, 178, 108, 255)
        ink_ol = (46, 26, 18, 255)
        fd.polygon(left_poly, fill=parch, outline=ink_ol)
        fd.polygon(right_poly, fill=parch_sh, outline=ink_ol)
        # Spine crease & faint printed text lines
        fd.line([rot_pt(0.0, -spine_h * 0.5), rot_pt(0.0, spine_h)], fill=(128, 92, 48, 255))
        fd.point([rot_pt(-span_x * 0.45, -wing_y * 0.35), rot_pt(-span_x * 0.35, 0.4), rot_pt(span_x * 0.42, -wing_y * 0.3)], fill=(96, 72, 44, 255))
        # Glowing scorched orange-red outer wingtips & trailing ember sparks
        for tip_pt in [left_poly[1], right_poly[1], left_poly[2]]:
            tx, ty = max(0, min(19, tip_pt[0])), max(0, min(17, tip_pt[1]))
            fd.point([(tx, ty)], fill=(255, 118, 34, 255))
        spark1 = (max(0, min(19, left_poly[1][0] + (f % 3) - 1)), max(0, min(17, left_poly[1][1] - 2)))
        spark2 = (max(0, min(19, right_poly[2][0] + 1)), max(0, min(17, right_poly[2][1] - 1 + (f % 2))))
        spark3 = (max(0, min(19, int(cx - ca * 7.5))), max(0, min(17, int(cy - sa * 6.0))))
        fd.point([spark1], fill=(255, 226, 112, 255))
        fd.point([spark2], fill=(255, 92, 32, 235))
        fd.point([spark3], fill=(255, 168, 52, 220))
        fm_frames.append(add_spr(f"flying_manual_{f}.png", im, is_prop=True))
    props["flyingManual"] = fm_frames[0]
    manifest["views"].append({"name": "vFlyingManual", "loops": [fm_frames]})

    # 2. Tumbling loose torn yellowed pages: 6 frames, 14x12
    vp_shapes = [
        [(2, 4), (7, 2), (11, 5), (6, 8)],   # wide fluttering tilt
        [(4, 2), (9, 3), (10, 8), (5, 7)],   # upright curl
        [(2, 6), (7, 5), (12, 6), (7, 7)],   # thin edge-on flip
        [(3, 7), (6, 3), (11, 3), (8, 8)],   # diagonal tumble
        [(5, 2), (8, 5), (7, 10), (4, 6)],   # vertical flip
        [(2, 3), (8, 4), (11, 8), (5, 7)],   # S-fold glide
    ]
    vp_frames = []
    for f, poly in enumerate(vp_shapes):
        im = Image.new("RGBA", (14, 12), (0, 0, 0, 0))
        vd = ImageDraw.Draw(im)
        vd.polygon(poly, fill=(242, 220, 152, 255), outline=(62, 36, 20, 255))
        # Tiny faint text mark & singed corner spark
        cx_p = sum(p[0] for p in poly) // 4
        cy_p = sum(p[1] for p in poly) // 4
        vd.point([(cx_p, cy_p), (min(13, cx_p + 1), cy_p)], fill=(120, 88, 52, 255))
        vd.point([poly[2]], fill=(255, 118, 34, 255))
        sp = (max(0, min(13, poly[0][0] - (f % 2))), max(0, min(11, poly[0][1] - 1)))
        vd.point([sp], fill=(255, 214, 96, 235))
        vp_frames.append(add_spr(f"vortex_page_{f}.png", im, is_prop=True))
    props["vortexPage0"] = vp_frames[0]
    manifest["views"].append({"name": "vVortexPage", "loops": [vp_frames]})

    # 3. Translucent swirling convection heat-wind ribbons & rising embers: 6 frames, 192x104
    cv_frames = []
    rng_cv = np.random.default_rng(314)
    ember_defs = [
        (float(rng_cv.uniform(0, 2 * math.pi)), float(rng_cv.uniform(36, 88)), float(rng_cv.uniform(16, 40)),
         int(rng_cv.choice([1, 2])), int(rng_cv.integers(0, 3)))
        for _ in range(18)
    ]
    ember_cols = [(255, 250, 200), (255, 224, 108), (255, 128, 44)]
    ribbon_specs = [
        # (rx, ry, cy_off, tilt_rad, num_arcs, arc_len, speed_dir, width, rgb_head, rgb_tail)
        (84.0, 36.0, 2.0, -0.08, 3, 1.25, 1, 3, (255, 246, 192), (255, 132, 48)),
        (62.0, 26.0, -1.0, 0.06, 2, 1.45, 1, 2, (255, 252, 218), (255, 178, 68)),
        (42.0, 17.0, -3.0, -0.05, 2, 1.35, 1, 2, (255, 255, 230), (255, 196, 86)),
    ]
    for f in range(6):
        im = Image.new("RGBA", (192, 104), (0, 0, 0, 0))
        cd = ImageDraw.Draw(im)
        phase = (2.0 * math.pi * f) / 6.0
        for rx, ry, cy_off, tilt, num_arcs, arc_len, sdir, w, c_head, c_tail in ribbon_specs:
            ct, st = math.cos(tilt), math.sin(tilt)
            for ai in range(num_arcs):
                a_base = phase * sdir + (2.0 * math.pi * ai) / num_arcs
                steps = 28
                for si in range(steps):
                    t = si / float(steps - 1)  # 0=tail -> 1=leading head
                    a0 = a_base + t * arc_len
                    a1 = a0 + arc_len / float(steps) + 0.02
                    # Taper alpha smoothly at both ends so arcs look like wind streaks
                    fade = math.sin(t * math.pi)
                    alpha = int(235 * (fade ** 0.65) * (0.65 + 0.35 * t))
                    if alpha < 16:
                        continue
                    x0 = 96.0 + rx * math.cos(a0) * ct - ry * math.sin(a0) * st
                    y0 = 52.0 + cy_off + rx * math.cos(a0) * st + ry * math.sin(a0) * ct
                    x1 = 96.0 + rx * math.cos(a1) * ct - ry * math.sin(a1) * st
                    y1 = 52.0 + cy_off + rx * math.cos(a1) * st + ry * math.sin(a1) * ct
                    r = int(c_tail[0] * (1.0 - t) + c_head[0] * t)
                    g = int(c_tail[1] * (1.0 - t) + c_head[1] * t)
                    b = int(c_tail[2] * (1.0 - t) + c_head[2] * t)
                    cd.line([(round(x0), round(y0)), (round(x1), round(y1))], fill=(r, g, b, alpha), width=w)
        # Rising spiraling ember sparks
        for a_init, erx, ery, sz, cidx in ember_defs:
            ang = a_init + phase
            ex = round(96.0 + math.cos(ang) * erx)
            ey = round(58.0 + math.sin(ang) * ery - ((f * 4 + int(a_init * 10)) % 22))
            if 1 <= ex < 190 and 1 <= ey < 102:
                cr, cg, cb = ember_cols[cidx]
                ea = 235 if sz == 1 else 210
                if sz == 1:
                    cd.point([(ex, ey)], fill=(cr, cg, cb, ea))
                else:
                    cd.rectangle([ex, ey, ex + 1, ey + 1], fill=(cr, cg, cb, ea))
        cv_frames.append(add_spr(f"convection_vortex_{f}.png", im, is_prop=True))
    props["convectionVortex0"] = cv_frames[0]
    manifest["views"].append({"name": "vConvectionVortex", "loops": [cv_frames]})

    # --- Clean-patch sprites so every pickup item visibly vanishes from backgrounds ---
    def load_bg_arr(name):
        return np.array(Image.open(os.path.join(BG_DIR, name)).convert("RGBA"), dtype=np.float32)

    # 1. Bathroom empty towel bar (56x68 at x=196, y=128 -> bbox x=196..251, y=61..128)
    bath_arr = load_bg_arr("bathroom_day.png")
    bath_patch = np.zeros((68, 56, 4), dtype=np.uint8)
    tile_src = bath_arr[61:129, 166:196, :3]  # 30px = 2 clean turquoise tile columns
    for y in range(68):
        gy = 61 + y
        # Match warm spotlight gradient across x=195..252
        l_col = bath_arr[gy, 193:196, :3].mean(axis=0)
        r_col = bath_arr[gy, 252:255, :3].mean(axis=0)
        l_lum = max(1.0, float(l_col.mean()))
        r_lum = max(1.0, float(r_col.mean()))
        for x in range(56):
            tx = (x + 2) % 30
            base = tile_src[y, tx].copy()
            # Boost center slightly to follow the bathroom overhead spotlight cone
            t = x / 55.0
            arch = 1.0 + 0.14 * np.sin(t * np.pi)
            edge_tint = l_col * (1.0 - t) + r_col * t
            edge_lum = max(1.0, float(edge_tint.mean()))
            blended = base * (0.68 * arch) + edge_tint * (0.32 * (base.mean() / edge_lum))
            bath_patch[y, x, :3] = np.clip(blended, 0, 255).astype(np.uint8)
            bath_patch[y, x, 3] = 255
    # Restore continuous chrome towel bar (y=64..70 -> local y=3..9) + subtle shadow below
    bar_strip = bath_arr[64:71, 189:195, :3].mean(axis=1)  # vertical profile of chrome rod
    for y_off in range(7):
        bath_patch[3 + y_off, :, :3] = np.clip(bar_strip[y_off], 0, 255).astype(np.uint8)
    # Soft 2px drop shadow under chrome rod
    for sy, mult in [(10, 0.72), (11, 0.86)]:
        bath_patch[sy, :, :3] = np.clip(bath_patch[sy, :, :3].astype(np.float32) * mult, 0, 255).astype(np.uint8)
    props["patchNoTowel"] = add_spr("patch_bath_no_towel.png", Image.fromarray(bath_patch, "RGBA"), alpha=False, is_patch=True)

    # 2. Bathroom slipper room prop (visible on bathmat until picked up, 20x12)
    slip_raw = draw_item_icon("slipper")
    slip_bbox = slip_raw.getbbox()
    slip_crop = slip_raw.crop(slip_bbox).resize((18, 9), Image.Resampling.NEAREST)
    # Bathroom rug slipper prop (20x12 extracted 1:1 from illustrated items_sheet_2.png + floor shadow)
    slip_prop = Image.new("RGBA", (20, 12), (0, 0, 0, 0))
    ImageDraw.Draw(slip_prop).ellipse([2, 7, 18, 11], fill=(30, 22, 16, 85))
    if os.path.exists(items_sheet_2):
        slip_ic = extract_item_from_sheet(items_sheet_2, 4, 2, 3, 1, out_w=19, out_h=11)
        slip_prop.paste(slip_ic, (1, 0), slip_ic)
    else:
        slip_prop.paste(slip_crop, (1, 1), slip_crop)
    props["slipperProp"] = add_spr("prop_slipper.png", slip_prop, alpha=True, is_prop=True)

    # 3. Kitchen empty marble counter (56x32 at x=406, y=185 -> 5 lighting frames)
    kitchen_bg_names = [
        "kitchen_sunset.png",
        "kitchen_night.png",
        "kitchen_afternoon.png",
        "kitchen_overdrive.png",
        "kitchen_soot_morning.png",
    ]
    for ki, kbname in enumerate(kitchen_bg_names):
        karr = load_bg_arr(kbname).astype(np.float32)
        rng_k = np.random.default_rng(500 + ki)
        pw, ph = 64, 32
        gx0, gy0 = 404, 155

        # Sample clean flat marble strictly clear of the sink rim, cabinet bevel, and cloth shadows:
        #   - right_clean: cool shaded marble to the right of the cloth (gx=466..476, gy=158..172)
        #   - left_clean: warmer marble just right of the diagonal counter lip (gx=408..415, gy=164..168)
        right_clean = np.median(karr[158:172, 466:476, :3], axis=(0, 1))
        left_clean = np.median(karr[157:160, 400:406, :3], axis=(0, 1))
        left_tone = 0.65 * left_clean + 0.35 * right_clean

        cp = np.zeros((ph, pw, 4), dtype=np.uint8)
        for y in range(ph):
            for x in range(pw):
                # Distance right from the diagonal counter lip (gx = 398 + y * 0.67)
                lip_x = (398.0 + (gy0 + y - 155.0) * 0.67) - gx0
                t = np.clip((x - lip_x) / 36.0, 0.0, 1.0)
                col = (1.0 - t) * left_tone + t * right_clean
                # Subtle organic marble grain matching the surrounding 480x188 countertop
                vein = 0.9 * np.sin((x * 0.16 + y * 0.31)) + float(rng_k.uniform(-1.5, 1.5))
                cp[y, x, :3] = np.clip(col + vein, 0, 255).astype(np.uint8)
                cp[y, x, 3] = 255

        # Tight diagonal polygon hugging the folded cloth + its right/bottom cast shadow
        mask_im = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(mask_im).polygon(
            [(4, 4), (56, 3), (62, 18), (62, 26), (57, 29), (14, 29), (6, 20), (3, 10)],
            fill=255,
        )
        mask_im = mask_im.filter(ImageFilter.GaussianBlur(radius=1.5))
        mask_arr = np.array(mask_im)
        mask_arr[0, :] = 0
        mask_arr[ph - 1, :] = 0
        cp[:, :, 3] = mask_arr
        props[f"patchNoCloth{ki}"] = add_spr(f"patch_kitchen_no_cloth_{ki}.png", Image.fromarray(cp, "RGBA"), alpha=True, is_patch=True)

    # 4. Kitchen empty stovetop burner (44x36 at x=361, y=97 -> 5 lighting frames)
    # Tightly alpha-masked to the pot + both handles; column-matches cabinet/wall/doorframe
    # and perspective-clones the clean front burner row onto the rear grate.
    pot_mask_im = Image.new("L", (44, 36), 0)
    pmd = ImageDraw.Draw(pot_mask_im)
    pmd.rectangle([2, 9, 6, 15], fill=255)    # left handle (gx=363..367, gy=71..77)
    pmd.rectangle([5, 5, 41, 35], fill=255)   # pot rim & body (gx=366..402, gy=67..97)
    pmd.rectangle([37, 11, 43, 17], fill=255) # right handle (gx=398..404, gy=73..79)
    pot_mask = np.array(pot_mask_im)

    for ki, kbname in enumerate(kitchen_bg_names):
        karr = load_bg_arr(kbname)
        rng_p = np.random.default_rng(600 + ki)
        pp = np.zeros((36, 44, 4), dtype=np.uint8)
        ppw = np.zeros((18, 44, 4), dtype=np.uint8)
        for y in range(36):
            gy = 62 + y
            for x in range(44):
                if pot_mask[y, x] == 0:
                    continue
                gx = 361 + x
                edge_y = 72.0 if gx <= 393 else 72.0 + (gx - 393) * 0.52
                edge_yi = int(round(edge_y))
                stove_right_x = 401.0 + (gy - 89) * 0.90 if gy >= 89 else -1.0
                if gy < edge_yi - 1:
                    # Above counter: cream cabinet, cabinet outline, wall, brown doorframe, hallway
                    if gx <= 371:
                        col = karr[gy, 350 + (gx - 361) % 10, :3]
                    elif gx == 372:
                        col = karr[62, 372, :3]
                    else:
                        col = karr[60 + ((gy - 67) % 4), gx, :3]
                    if y < 18:
                        ppw[y, x, :3] = np.clip(col, 0, 255).astype(np.uint8)
                        ppw[y, x, 3] = 255
                elif gy == edge_yi - 1:
                    # 1px natural counter back-edge shadow line
                    pp[y, x, :3] = np.clip(karr[71, 350 + (x % 8), :3], 0, 255).astype(np.uint8)
                    pp[y, x, 3] = 255
                elif gy < 89 or gx > stove_right_x:
                    # Clean bright marble counter surface
                    grain = float(rng_p.integers(-2, 3))
                    col = karr[min(gy, 87), 344 + (x % 14), :3].astype(np.float32) + grain
                    pp[y, x, :3] = np.clip(col, 0, 255).astype(np.uint8)
                    pp[y, x, 3] = 255
                else:
                    # Empty rear stovetop burners: perspective-clone clean front burner row
                    sy = min(karr.shape[0] - 1, gy + 10)
                    sx = min(karr.shape[1] - 1, gx + 10)
                    pp[y, x, :3] = np.clip(karr[sy, sx, :3], 0, 255).astype(np.uint8)
                    pp[y, x, 3] = 255
        props[f"patchNoPot{ki}"] = add_spr(f"patch_kitchen_no_pot_{ki}.png", Image.fromarray(pp, "RGBA"), alpha=True, is_patch=True)
        props[f"patchNoPotWall{ki}"] = add_spr(f"patch_kitchen_no_pot_wall_{ki}.png", Image.fromarray(ppw, "RGBA"), alpha=True, is_patch=True)

    # 5. Bedroom empty toy box & clean rug (60x48 at x=230, y=138 -> bbox x=230..289, y=91..138)
    bed_arr = load_bg_arr("bedroom_day.png")
    bed_patch = bed_arr[91:139, 230:290].copy()
    # Replace toys poking above chest lip (x=233..271 -> local x=3..41, y=91..101 -> local y=0..10)
    dark_row = bed_arr[86:91, 234:270, :3].mean(axis=0)  # clean dark brown interior strip
    for y in range(11):
        darken = 0.92 - (y * 0.03)
        for x in range(3, 42):
            sx = min(35, max(0, x - 4))
            bed_patch[y, x, :3] = np.clip(dark_row[sx] * darken, 0, 255)
    # Erase red car (local x=33..57, y=28..45): restore chest bottom-right wood + woven rug bands
    for y in range(27, 37):
        for x in range(33, 44):
            bed_patch[y, x, :3] = bed_arr[91 + y, 252 + (x - 33) % 10, :3]
    for y in range(35, 46):
        for x in range(33, 58):
            # Mirror clean left side of the symmetric woven rug (center around global x=256 -> local x=26)
            src_x = max(218, min(255, 256 - (230 + x - 256)))
            bed_patch[y, x, :3] = bed_arr[91 + y, src_x, :3]
    props["patchNoToys"] = add_spr("patch_bedroom_no_toys.png", Image.fromarray(bed_patch.astype(np.uint8), "RGBA"), alpha=False, is_patch=True)

    # 6. Living room clean coffee table (28x12 at x=220, y=146 -> bbox x=220..247, y=135..146)
    # Alpha-masked strictly to the tool footprint below the red toolbox outline.
    liv_arr = load_bg_arr("living_room_day.png")
    rng_l = np.random.default_rng(707)
    tool_mask = Image.new("L", (28, 12), 0)
    ImageDraw.Draw(tool_mask).polygon(
        [(1, 2), (8, 2), (13, 3), (16, 4), (24, 5), (25, 6), (26, 8), (25, 10), (24, 11), (17, 11), (12, 9), (6, 8), (1, 6), (0, 4)],
        fill=255,
    )
    mask_arr = np.array(tool_mask)
    mask_bool = mask_arr > 0
    buf = liv_arr[134:148, 219:249, :3].astype(np.float32).copy()
    for _ in range(120):
        avg = 0.25 * (buf[:-2, 1:-1] + buf[2:, 1:-1] + buf[1:-1, :-2] + buf[1:-1, 2:])
        buf[1:-1, 1:-1][mask_bool] = avg[mask_bool]
    grain = rng_l.integers(-2, 3, size=(12, 28, 1)).astype(np.float32)
    liv_patch = np.zeros((12, 28, 4), dtype=np.uint8)
    liv_patch[:, :, :3] = np.clip(buf[1:-1, 1:-1] + grain, 0, 255).astype(np.uint8)
    liv_patch[:, :, 3] = mask_arr
    props["patchNoTool"] = add_spr("patch_living_no_tool.png", Image.fromarray(liv_patch, "RGBA"), alpha=True, is_patch=True)

    # --- Pixel-matched, lighting-matched Door Overlays (20 sprites) ---
    hall_bg_names = ["hallway_normal.png", "hallway_red_night.png"]
    terrace_bg_names = ["terrace_night.png", "terrace_morning.png"]

    def make_panel_door_rgb(w, h, base_col, dark_col, hi_col, edge_col, handle_side="right", handle_y_frac=0.54, under_glow=None):
        """Draw a crisp 4-panel wooden door matching the repo's 90s LucasArts pixel-art style."""
        im = Image.new("RGBA", (w, h), (*base_col, 255))
        d = ImageDraw.Draw(im)
        # Subtle vertical wood grain
        rng_w = np.random.default_rng(w * 31 + h)
        for x in range(w):
            delta = int(rng_w.integers(-5, 6))
            col = tuple(int(np.clip(c + delta, 0, 255)) for c in base_col) + (255,)
            d.line([(x, 0), (x, h - 1)], fill=col)
        # Outer frame outline
        d.rectangle([0, 0, w - 1, h - 1], outline=(*edge_col, 255))
        d.line([(1, 1), (w - 2, 1)], fill=(*hi_col, 255))
        # 4 recessed panels (2x2 or 1x2 when narrow)
        px_l = max(5, w // 7)
        px_r = w - 1 - px_l
        mid_x = w // 2
        top_y0 = max(6, int(h * 0.08))
        top_y1 = int(h * 0.44)
        bot_y0 = int(h * 0.56)
        bot_y1 = min(h - 7, int(h * 0.90))
        panels = []
        if w >= 42:
            panels = [
                (px_l, top_y0, mid_x - 2, top_y1),
                (mid_x + 2, top_y0, px_r, top_y1),
                (px_l, bot_y0, mid_x - 2, bot_y1),
                (mid_x + 2, bot_y0, px_r, bot_y1),
            ]
        else:
            panels = [(px_l, top_y0, px_r, top_y1), (px_l, bot_y0, px_r, bot_y1)]
        for x0, y0, x1, y1 in panels:
            d.rectangle([x0, y0, x1, y1], fill=(*dark_col, 255), outline=(*edge_col, 255))
            d.line([(x0 + 1, y1 - 1), (x1 - 1, y1 - 1)], fill=(*hi_col, 255))
            d.line([(x1 - 1, y0 + 1), (x1 - 1, y1 - 1)], fill=(*hi_col, 255))
            d.rectangle([x0 + 2, y0 + 2, x1 - 2, y1 - 2], fill=(*base_col, 255))
        # Brass knob or metallic lever handle
        hy = int(h * handle_y_frac)
        if handle_side == "right":
            hx = w - max(6, w // 8)
            d.ellipse([hx - 2, hy - 2, hx + 2, hy + 2], fill=(214, 168, 72, 255), outline=(*edge_col, 255))
            d.point([(hx - 1, hy - 1)], fill=(252, 224, 146, 255))
        else:
            hx = max(6, w // 8)
            d.rectangle([hx - 2, hy - 2, hx + 2, hy + 3], fill=(168, 174, 184, 255), outline=(*edge_col, 255))
            d.rectangle([hx - 1, hy, hx + 6, hy + 2], fill=(208, 214, 224, 255), outline=(*edge_col, 255))
        if under_glow is not None:
            d.rectangle([1, h - 3, w - 2, h - 2], fill=(*under_glow, 255))
        return im

    # 1. Hallway -> Bathroom closed door (56x173 at x=29, y=187, 2 lighting frames)
    for hi, hname in enumerate(hall_bg_names):
        harr = load_bg_arr(hname)
        wood_sample = harr[50:120, 278:320, :3]
        base_c = tuple(int(np.clip(v * (0.76 if hi == 1 else 0.90), 0, 255)) for v in np.median(wood_sample.reshape(-1, 3), axis=0))
        dark_c = tuple(int(np.clip(c * 0.66, 0, 255)) for c in base_c)
        hi_c = tuple(int(np.clip(c * 1.24, 0, 255)) for c in base_c)
        edge_c = tuple(int(np.clip(c * 0.30, 0, 255)) for c in base_c)
        door_flat = make_panel_door_rgb(56, 173, base_c, dark_c, hi_c, edge_c, handle_side="right", handle_y_frac=0.52)
        # Apply subtle natural depth vignette (top/bottom doorway shadow) so it sits natively in frame
        df_arr = np.array(door_flat, dtype=np.float32)
        for ly in range(173):
            v_shade = 1.0 - 0.22 * (ly / 172.0) ** 1.8
            if ly < 10:
                v_shade *= 0.72 + 0.28 * (ly / 10.0)
            df_arr[ly, :, :3] *= v_shade
        for lx in range(56):
            h_shade = 0.88 + 0.12 * np.sin((lx / 55.0) * np.pi)
            df_arr[:, lx, :3] *= h_shade
        src_arr = np.clip(df_arr, 0, 255).astype(np.uint8)
        # Perspective shear matching exact measured opening:
        # top edge (29,15)->(84,35); bottom perspective line y_global = 199 - lx * 0.50 clipped to y<=187
        dst_arr = np.zeros((173, 56, 4), dtype=np.uint8)
        for lx in range(56):
            t = lx / 55.0
            y_top = int(round(20.0 * t))
            y_persp_bot = (199.0 - lx * 0.50) - 15.0
            y_bot = min(172, int(round(y_persp_bot)))
            span = max(1.0, y_persp_bot - y_top)
            for ly in range(y_top, y_bot + 1):
                sy_f = (ly - y_top) / span * 172.0
                sy0 = min(172, max(0, int(sy_f)))
                sy1 = min(172, sy0 + 1)
                frac = sy_f - sy0
                rgb = src_arr[sy0, lx, :3] * (1.0 - frac) + src_arr[sy1, lx, :3] * frac
                dst_arr[ly, lx, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
                dst_arr[ly, lx, 3] = 255
        # Crisp dark outline along inner frame edges + exact slanted bottom threshold
        bath_closed = Image.fromarray(dst_arr, "RGBA")
        bd = ImageDraw.Draw(bath_closed)
        bd.line([(0, 0), (55, 20)], fill=(*edge_c, 255), width=2)
        bd.line([(0, 0), (0, 172)], fill=(*edge_c, 255))
        bd.line([(55, 20), (55, 156)], fill=(*edge_c, 255))
        bd.line([(0, 172), (24, 172)], fill=(18, 8, 6, 255))
        bd.line([(24, 172), (55, 156)], fill=(18, 8, 6, 255))
        props[f"doorHallBathClosed{hi}"] = add_spr(f"door_hall_bath_closed_{hi}.png", bath_closed, alpha=True, is_door=True)

    # 2. Hallway -> Kitchen closed door (54x126 at x=164, y=163, 2 lighting frames)
    for hi, hname in enumerate(hall_bg_names):
        harr = load_bg_arr(hname)
        bed_crop = harr[38:164, 272:325, :3].astype(np.uint8)
        kit_door = Image.fromarray(bed_crop, "RGB").resize((54, 126), Image.Resampling.NEAREST).convert("RGBA")
        kd = ImageDraw.Draw(kit_door)
        kd.rectangle([0, 0, 53, 125], outline=(24, 10, 8, 255))
        if hi == 1:
            # Eerie crimson Act 3 sauna light leaking under the closed kitchen door!
            kd.rectangle([2, 123, 51, 125], fill=(255, 58, 30, 255))
            kd.line([(4, 122), (49, 122)], fill=(195, 28, 16, 255))
        props[f"doorHallKitchenClosed{hi}"] = add_spr(f"door_hall_kitchen_closed_{hi}.png", kit_door, alpha=False, is_door=True)

    # 3. Hallway -> Eliott's Bedroom open doorway (54x126 at x=272, y=163, 2 lighting frames)
    bed_full = load_bg_arr("bedroom_day.png")
    for hi, hname in enumerate(hall_bg_names):
        # Crop warm bedroom interior (wall, bed edge, terracotta tiles, window light)
        peek = bed_full[36:182, 82:216, :3].astype(np.float32)
        if hi == 1:
            # Match red-night hallway lighting
            peek[:, :, 0] = np.clip(peek[:, :, 0] * 0.62 + 24, 0, 255)
            peek[:, :, 1] = np.clip(peek[:, :, 1] * 0.24, 0, 255)
            peek[:, :, 2] = np.clip(peek[:, :, 2] * 0.22, 0, 255)
        else:
            peek = np.clip(peek * 0.86, 0, 255)
        peek_im = Image.fromarray(peek.astype(np.uint8), "RGB").resize((54, 126), Image.Resampling.BILINEAR).convert("RGBA")
        # Darken top & left edges for doorway depth
        pd_arr = np.array(peek_im, dtype=np.float32)
        for y in range(14):
            pd_arr[y, :, :3] *= 0.62 + 0.38 * (y / 14.0)
        for x in range(8):
            pd_arr[:, x, :3] *= 0.60 + 0.40 * (x / 8.0)
        # Copy authentic hand-painted inward-swung Kitchen door leaf (already lit for normal & red night!)
        harr = load_bg_arr(hname)
        swung_leaf = harr[38:164, 209:217, :3]
        for lx in range(46, 54):
            src_x = lx - 46
            top_clip = max(0, int(round(12 - src_x * 2.0)))
            bot_clip = min(125, int(round(115 + src_x * 1.6)))
            for ly in range(top_clip, bot_clip + 1):
                pd_arr[ly, lx, :3] = swung_leaf[ly, src_x, :3]
                pd_arr[ly, lx, 3] = 255
        peek_im = Image.fromarray(np.clip(pd_arr, 0, 255).astype(np.uint8), "RGBA")
        od = ImageDraw.Draw(peek_im)
        # Thin dark top lintel bevel & left jamb shadow
        od.line([(0, 0), (53, 0)], fill=(20, 8, 6, 255))
        od.line([(0, 0), (0, 125)], fill=(28, 12, 8, 255))
        props[f"doorHallEliottOpen{hi}"] = add_spr(f"door_hall_eliott_open_{hi}.png", peek_im, alpha=False, is_door=True)

    # 4. Bedroom -> Hallway open doorway (42x188 at x=32, y=187, 1 frame — preserves both wooden doorframes!)
    hall_full = load_bg_arr("hallway_normal.png")
    bed_peek_src = hall_full[16:184, 326:402, :3].astype(np.float32)
    bed_peek = np.array(Image.fromarray(np.clip(bed_peek_src, 0, 255).astype(np.uint8), "RGB").resize((42, 188), Image.Resampling.BILINEAR).convert("RGBA"))
    bed_open_arr = np.zeros((188, 42, 4), dtype=np.uint8)
    for lx in range(42):
        gx = 32 + lx
        t = lx / 41.0
        # Exact measured floor line inside inner jambs (x=32..73)
        y_bot = min(187, int(round(187.0 - max(0.0, gx - 35.0) * 0.80)))
        for ly in range(0, min(188, y_bot + 1)):
            shade = 0.78 + 0.22 * (1.0 - t * 0.55)
            bed_open_arr[ly, lx, :3] = np.clip(bed_peek[ly, lx, :3] * shade, 0, 255).astype(np.uint8)
            bed_open_arr[ly, lx, 3] = 255
    bed_open_im = Image.fromarray(bed_open_arr, "RGBA")
    bod = ImageDraw.Draw(bed_open_im)
    # Narrow inward-swung wooden door edge along right inner hinge jamb
    bod.polygon([(37, 0), (41, 0), (41, 157), (37, 160)], fill=(196, 102, 42, 255), outline=(74, 24, 14, 255))
    bod.line([(38, 0), (38, 159)], fill=(236, 144, 68, 255))
    bod.line([(3, 187), (41, 157)], fill=(74, 24, 14, 255), width=1)
    bod.line([(0, 0), (0, 187)], fill=(74, 24, 14, 255))
    props["doorBedroomHallOpen"] = add_spr("door_bedroom_hall_open.png", bed_open_im, alpha=True, is_door=True)

    # 5. Bathroom -> Hallway open doorway (40x188 at x=414, y=187, 1 frame — preserves both wooden doorframes!)
    bath_peek_src = hall_full[16:184, 92:162, :3].astype(np.float32)
    bath_peek = np.array(Image.fromarray(np.clip(bath_peek_src, 0, 255).astype(np.uint8), "RGB").resize((40, 188), Image.Resampling.BILINEAR).convert("RGBA"))
    bath_open_arr = np.zeros((188, 40, 4), dtype=np.uint8)
    for lx in range(40):
        gx = 414 + lx
        t = lx / 39.0
        # Exact measured floor line inside inner jambs (x=414..453)
        y_bot = min(187, int(round(174.0 + (gx - 414.0) * 0.62)))
        for ly in range(0, min(188, y_bot + 1)):
            shade = 0.80 + 0.20 * (t * 0.6 + 0.4)
            bath_open_arr[ly, lx, :3] = np.clip(bath_peek[ly, lx, :3] * shade, 0, 255).astype(np.uint8)
            bath_open_arr[ly, lx, 3] = 255
    bath_open_im = Image.fromarray(bath_open_arr, "RGBA")
    btod = ImageDraw.Draw(bath_open_im)
    # Narrow inward-swung wooden door edge along left inner hinge jamb
    btod.polygon([(0, 0), (4, 0), (4, 176), (0, 174)], fill=(168, 118, 58, 255), outline=(68, 41, 49, 255))
    btod.line([(3, 0), (3, 175)], fill=(208, 156, 88, 255))
    btod.line([(0, 174), (21, 187)], fill=(68, 41, 49, 255), width=1)
    btod.line([(39, 0), (39, 187)], fill=(68, 41, 49, 255))
    props["doorBathHallOpen"] = add_spr("door_bath_hall_open.png", bath_open_im, alpha=True, is_door=True)

    # 6. Kitchen -> Terrace open sliding glass door (93x163 at x=14, y=162, 5 lighting frames)
    for ki, kbname in enumerate(kitchen_bg_names):
        karr = load_bg_arr(kbname)
        op = np.zeros((163, 93, 4), dtype=np.uint8)
        stile_s = karr[20:100, 55:60, :3]
        stile_c = tuple(int(v) for v in np.median(stile_s.reshape(-1, 3), axis=0))
        stile_dk = tuple(int(np.clip(c * 0.62, 0, 255)) for c in stile_c)
        stile_hi = tuple(int(np.clip(c * 1.48, 0, 255)) for c in stile_c)
        # Soft open-air brightness lift on the right open side ONLY (keeps crisp background untouched!)
        for ly in range(163):
            for lx in range(47, 86):
                gx = 14 + lx
                sill_y = 141.0 - (gx - 20.0) * (33.0 / 78.0)
                if ly <= sill_y - 1:
                    op[ly, lx] = (255, 248, 228, 24)
        op_im = Image.fromarray(op, "RGBA")
        od_k = ImageDraw.Draw(op_im)
        # Stacked sliding-door stile directly over existing mullion (global x=53..60 -> local x=39..46)
        od_k.rectangle([39, 0, 46, 126], fill=(*stile_c, 255), outline=(*stile_dk, 255))
        od_k.line([(44, 0), (44, 125)], fill=(*stile_hi, 255))
        # Vertical metallic pull handle on stacked left pane edge
        od_k.rectangle([36, 56, 38, 72], fill=(184, 188, 198, 255), outline=(28, 24, 30, 255))
        # Recessed open aluminum floor track along exact sill (global x=61..100 -> local 47..86)
        od_k.line([(47, 124), (86, 107)], fill=(120, 116, 124, 210), width=2)
        od_k.line([(47, 126), (86, 109)], fill=(36, 30, 38, 210), width=2)
        # Subtle diagonal glass glints ONLY on stacked left pane (local x=8..32)
        od_k.line([(8, 22), (24, 6)], fill=(255, 248, 232, 95), width=2)
        od_k.line([(12, 30), (30, 12)], fill=(255, 248, 232, 70), width=1)
        props[f"doorKitchenTerraceOpen{ki}"] = add_spr(f"door_kitchen_terrace_open_{ki}.png", op_im, alpha=True, is_door=True)

    # 7. Kitchen -> Hallway closed door (79x119 at x=394, y=118, 5 lighting frames)
    kwb = np.array(Image.open(os.path.join(MASK_DIR, "kitchen_walkbehind.png")))
    for ki, kbname in enumerate(kitchen_bg_names):
        karr = load_bg_arr(kbname)
        wood_s = karr[14:64, 446:466, :3]
        base_c = tuple(int(v) for v in np.median(wood_s.reshape(-1, 3), axis=0))
        dark_c = tuple(int(np.clip(c * 0.65, 0, 255)) for c in base_c)
        hi_c = tuple(int(np.clip(c * 1.24, 0, 255)) for c in base_c)
        edge_c = tuple(int(np.clip(c * 0.34, 0, 255)) for c in base_c)

        kh = Image.new("RGBA", (79, 119), (0, 0, 0, 0))
        # Restore kitchen wall behind old swung-open door (lx=50..77 -> global x=444..471)
        # Sample strictly from clean right wall (x=472..478) to avoid the light switch on the left!
        rng_kw = np.random.default_rng(707 + ki)
        kh_arr = np.array(kh)
        for gy in range(109):
            r_med = np.median(karr[gy, 472:479, :3].astype(np.float32), axis=0)
            for lx in range(50, 78):
                noise = rng_kw.integers(-2, 3, size=3)
                rgb = r_med + noise
                kh_arr[gy, lx, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
                kh_arr[gy, lx, 3] = 255
        kh = Image.fromarray(kh_arr, "RGBA")
        khd = ImageDraw.Draw(kh)
        # Right wooden doorframe trim (lx=46..49 -> global x=440..443, left jamb x=394..397 stays original!)
        khd.rectangle([46, 0, 49, 99], fill=(*base_c, 255))
        khd.line([(46, 0), (46, 99)], fill=(*dark_c, 255))
        khd.line([(49, 0), (49, 99)], fill=(*edge_c, 255))
        # Closed 4-panel wooden door leaf (42x98 at lx=4 -> global x=398..439, y=0..97)
        door_im = make_panel_door_rgb(42, 98, base_c, dark_c, hi_c, edge_c, handle_side="left", handle_y_frac=0.57)
        kh.paste(door_im, (4, 0))

        # Pixel-perfect foreground mask from kitchen_walkbehind.png (preserves pot, marble counter & chrome faucet!)
        kh_arr = np.array(kh)
        for ly in range(119):
            for lx in range(79):
                if kwb[ly, 394 + lx] == 1:
                    kh_arr[ly, lx, 3] = 0
        props[f"doorKitchenHallClosed{ki}"] = add_spr(
            f"door_kitchen_hall_closed_{ki}.png",
            Image.fromarray(kh_arr, "RGBA"),
            alpha=True,
            is_door=True,
        )

    # 8. Terrace -> Kitchen closed sliding glass door (48x188 at x=432, y=187, 2 lighting frames)
    for ti, tname in enumerate(terrace_bg_names):
        sc = np.zeros((188, 48, 4), dtype=np.uint8)
        tint = np.array([58, 76, 118], dtype=np.float32) if ti == 0 else np.array([196, 224, 242], dtype=np.float32)
        alpha_glass = 128 if ti == 0 else 96
        for lx in range(6, 48):
            gx = 432 + lx
            rail_y = min(187, int(round(174.0 + (gx - 435.0) * 0.684)))
            for ly in range(rail_y):
                sc[ly, lx, :3] = tint.astype(np.uint8)
                sc[ly, lx, 3] = alpha_glass
        sc_im = Image.fromarray(sc, "RGBA")
        scd = ImageDraw.Draw(sc_im)
        # Clean aluminum vertical stile flush with existing track stile (gx=433..437 -> lx=1..5)
        scd.rectangle([1, 0, 5, 174], fill=(56, 62, 76, 255), outline=(22, 24, 34, 255))
        scd.line([(4, 0), (4, 172)], fill=(122, 134, 152, 255))
        # Vertical metallic pull handle
        scd.rectangle([6, 80, 8, 104], fill=(182, 190, 202, 255), outline=(26, 28, 36, 255))
        # Crisp diagonal white glass specular streaks clipped cleanly to glass region
        if ti == 0:
            streaks = [
                ([(12, 48), (40, 12)], (185, 205, 240, 95), 3),
                ([(16, 62), (44, 26)], (185, 205, 240, 70), 2),
                ([(14, 138), (38, 106)], (185, 205, 240, 65), 2),
            ]
        else:
            streaks = [
                ([(12, 48), (40, 12)], (245, 250, 255, 130), 3),
                ([(16, 62), (44, 26)], (245, 250, 255, 95), 2),
                ([(14, 138), (38, 106)], (245, 250, 255, 85), 2),
            ]
        glass_fx = Image.new("RGBA", (48, 188), (0, 0, 0, 0))
        gfd = ImageDraw.Draw(glass_fx)
        for pts, col, w in streaks:
            gfd.line(pts, fill=col, width=w)
        gfx_arr = np.array(glass_fx)
        for lx in range(48):
            gx = 432 + lx
            rail_y = min(187, int(round(174.0 + (gx - 435.0) * 0.684)))
            if lx < 8:
                gfx_arr[:, lx, 3] = 0
            else:
                gfx_arr[max(0, rail_y - 2):, lx, 3] = 0
        sc_im.alpha_composite(Image.fromarray(gfx_arr, "RGBA"))
        scd = ImageDraw.Draw(sc_im)
        # Bottom aluminum glass rail nested flush inside exact diagonal track (433,173)->(454,187)
        scd.line([(1, 173), (22, 187)], fill=(48, 54, 68, 255), width=4)
        scd.line([(1, 171), (24, 187)], fill=(132, 144, 162, 255), width=1)
        props[f"doorTerraceSlidingClosed{ti}"] = add_spr(f"door_terrace_sliding_closed_{ti}.png", sc_im, alpha=True, is_door=True)

    # 9. Running Kitchen faucet water stream (4-frame 24x40 animation aligned to spout at (439..440, 109))
    def draw_faucet_water_frame(frame_idx):
        im = Image.new("RGBA", (24, 40), (0, 0, 0, 0))
        wd = ImageDraw.Draw(im)
        shift = 2 * frame_idx
        # Straight, seamless icy-blue water column + bright cyan-white core (no horizontal kink)
        wd.rectangle([10, 0, 13, 35], fill=(120, 214, 255, 195))
        wd.rectangle([11, 0, 12, 35], fill=(220, 248, 255, 235))
        # Downward-scrolling translucent 1px edge shimmer along left/right edges (ly >= 8)
        for sy in range(shift, 35, 8):
            if sy >= 8:
                wd.line([(9, sy), (9, min(34, sy + 2))], fill=(135, 222, 255, 130))
            ry = sy + 4
            if 8 <= ry < 35:
                wd.line([(14, ry), (14, min(34, ry + 2))], fill=(135, 222, 255, 130))
        # Downward-scrolling bright white foam/droplet highlights every 8px
        for sy in range(shift, 35, 8):
            wd.line([(11, sy), (12, min(35, sy + 2))], fill=(255, 255, 255, 250))
        # Animated splash crown & concentric basin ripples centered inside the sink (ly=34..39)
        rx_out = (7, 9, 8, 6)[frame_idx]
        rx_in = (3, 4, 5, 4)[frame_idx]
        wd.ellipse([11 - rx_out, 35, 12 + rx_out, 39], outline=(180, 238, 255, 185))
        wd.ellipse([11 - rx_in, 34, 12 + rx_in, 37], fill=(235, 252, 255, 235), outline=(255, 255, 255, 245))
        # Sparkling flying spray droplets cycling positions per frame
        drops = [
            [(7, 30), (17, 29), (5, 34), (19, 33), (9, 27)],
            [(6, 28), (18, 31), (4, 33), (17, 35), (15, 27)],
            [(8, 31), (16, 28), (6, 35), (18, 32), (10, 29)],
            [(5, 30), (19, 29), (7, 34), (16, 33), (14, 28)],
        ][frame_idx]
        for dx, dy in drops:
            wd.point([(dx, dy)], fill=(245, 253, 255, 240))
            if (dx + dy + frame_idx) % 2 == 0:
                wd.point([(dx, dy + 1)], fill=(120, 214, 255, 170))
        return im

    water_frames = []
    for fr in range(4):
        sid = add_spr(f"faucet_water_{fr}.png", draw_faucet_water_frame(fr), is_prop=True)
        water_frames.append(sid)
    props["faucetWater0"] = water_frames[0]
    manifest["views"].append({"name": "vFaucetWater", "loops": [water_frames]})

    # 10. Hallway unified blinking red 7-segment digital clock (5 loops x 2 frames, 31x13 inside x=284..314, y=3..15)
    seg_map = {
        "0": ["a", "b", "c", "d", "e", "f"],
        "1": ["b", "c"],
        "2": ["a", "b", "g", "e", "d"],
        "3": ["a", "b", "c", "d", "g"],
        "4": ["b", "c", "f", "g"],
        "5": ["a", "f", "g", "c", "d"],
        "6": ["a", "f", "g", "c", "d", "e"],
        "7": ["a", "b", "c"],
        "8": ["a", "b", "c", "d", "e", "f", "g"],
        "9": ["a", "b", "c", "d", "f", "g"],
    }
    def draw_7seg_digit(dd, ox, oy, ch, col):
        segs = {
            "a": (ox + 1, oy, ox + 3, oy),
            "b": (ox + 4, oy + 1, ox + 4, oy + 3),
            "c": (ox + 4, oy + 5, ox + 4, oy + 7),
            "d": (ox + 1, oy + 8, ox + 3, oy + 8),
            "e": (ox, oy + 5, ox, oy + 7),
            "f": (ox, oy + 1, ox, oy + 3),
            "g": (ox + 1, oy + 4, ox + 3, oy + 4),
        }
        for sname in seg_map.get(ch, []):
            dd.line(segs[sname], fill=col, width=1)

    clock_specs = [
        # (digits, prefix, glass_col, inner_col, ghost_col, led_col, colon_off_col)
        ("0314", "hallway_clock",       (22, 5, 7, 255), (38, 8, 10, 255), (54, 14, 14, 255), (255, 62, 44, 255), (96, 18, 16, 255)),  # Loop 0: Act 3 crimson
        ("2015", "hallway_clock_act1",  (20, 7, 8, 255), (26, 9, 10, 255), (44, 14, 14, 255), (238, 66, 48, 255), (62, 18, 16, 255)),  # Loop 1: Act 1 sunset
        ("1730", "hallway_clock_act2",  (20, 7, 8, 255), (26, 9, 10, 255), (44, 14, 14, 255), (238, 66, 48, 255), (62, 18, 16, 255)),  # Loop 2: Act 2 afternoon
        ("2340", "hallway_clock_act2n", (20, 7, 8, 255), (26, 9, 10, 255), (44, 14, 14, 255), (238, 66, 48, 255), (62, 18, 16, 255)),  # Loop 3: Act 2 night
        ("0930", "hallway_clock_act4",  (20, 7, 8, 255), (26, 9, 10, 255), (44, 14, 14, 255), (238, 66, 48, 255), (62, 18, 16, 255)),  # Loop 4: Act 4 epilogue
    ]
    clock_loops = []
    for digits, prefix, glass_col, inner_col, ghost_col, led_col, colon_off_col in clock_specs:
        loop_frames = []
        for cf in range(2):
            cim = Image.new("RGBA", (31, 13), glass_col)
            cd = ImageDraw.Draw(cim)
            cd.rectangle([1, 1, 29, 11], fill=inner_col)
            digit_xs = [2, 9, 17, 24]
            for ox in digit_xs:
                draw_7seg_digit(cd, ox, 2, "8", ghost_col)
            for ox, ch in zip(digit_xs, digits):
                draw_7seg_digit(cd, ox, 2, ch, led_col)
            if cf == 0:
                cd.point([(15, 4), (15, 8)], fill=led_col)
            else:
                cd.point([(15, 4), (15, 8)], fill=colon_off_col)
            loop_frames.append(add_spr(f"{prefix}_{cf}.png", cim, is_prop=True))
        clock_loops.append(loop_frames)
    props["hallwayClock0"] = clock_loops[0][0]
    manifest["views"].append({"name": "vHallwayClock", "loops": clock_loops})

    # 11. Living Room CRT TV static (4-frame 30x42 masked to exact inner CRT glass)
    tv_mask_im = Image.new("L", (30, 42), 0)
    ImageDraw.Draw(tv_mask_im).polygon([(1, 1), (29, 0), (29, 41), (1, 37)], fill=255)
    tv_mask = np.array(tv_mask_im)
    tv_frames = []
    for tf in range(4):
        rng_tv = np.random.default_rng(880 + tf)
        arr_tv = np.zeros((42, 30, 4), dtype=np.uint8)
        snow = rng_tv.integers(95, 228, size=(42, 30)).astype(np.int16)
        bar_y = (tf * 11 + 4) % 42
        for y in range(42):
            scan_mult = 0.72 if (y % 2 == 1) else 1.0
            if abs(y - bar_y) <= 2:
                scan_mult += 0.25
            for x in range(30):
                if tv_mask[y, x] == 0:
                    continue
                v = int(np.clip(snow[y, x] * scan_mult, 20, 250))
                arr_tv[y, x, 0] = int(v * 0.78)
                arr_tv[y, x, 1] = int(v * 0.90)
                arr_tv[y, x, 2] = v
                arr_tv[y, x, 3] = 240
        tv_im = Image.fromarray(arr_tv, "RGBA")
        # Subtle eerie HAL-9000 crimson eye glint on frame 2
        if tf == 2:
            td = ImageDraw.Draw(tv_im)
            td.ellipse([12, 17, 18, 23], fill=(220, 32, 28, 210))
            td.ellipse([14, 19, 16, 21], fill=(255, 190, 160, 235))
        tv_frames.append(add_spr(f"tv_static_{tf}.png", tv_im, is_prop=True))

    def apply_tv_mask_scanlines(rgb_arr):
        out = np.zeros((42, 30, 4), dtype=np.uint8)
        for y in range(42):
            mult = 0.78 if (y % 2 == 1) else 1.0
            for x in range(30):
                if tv_mask[y, x] == 0:
                    continue
                out[y, x, 0] = int(np.clip(rgb_arr[y, x, 0] * mult, 0, 255))
                out[y, x, 1] = int(np.clip(rgb_arr[y, x, 1] * mult, 0, 255))
                out[y, x, 2] = int(np.clip(rgb_arr[y, x, 2] * mult, 0, 255))
                out[y, x, 3] = 242
        return Image.fromarray(out, "RGBA")

    # Loop 1: Plats Bruts (TV3 sitcom — warm flat + two arguing silhouettes + TV3 tri-bar badge)
    tv_plats = []
    for tf in range(4):
        im = Image.new("RGB", (30, 42), (186, 138, 74))
        d = ImageDraw.Draw(im)
        # Background warm living-room wall, doorway & kitchen counter
        d.rectangle([0, 0, 29, 10], fill=(154, 108, 56))
        d.rectangle([10, 6, 18, 26], fill=(116, 78, 42))
        d.rectangle([0, 28, 29, 41], fill=(138, 92, 52))
        d.line([(0, 28), (29, 28)], fill=(232, 194, 118))
        # Tiny classic TV3 tri-bar logo (red/yellow/blue) in top-right
        d.rectangle([22, 4, 23, 8], fill=(230, 46, 38))
        d.rectangle([24, 4, 25, 8], fill=(250, 212, 44))
        d.rectangle([26, 4, 27, 8], fill=(44, 128, 224))
        # Two expressive sitcom silhouettes gesturing across the counter
        arm_l = [(-1, -4), (2, -7), (0, -2), (3, -6)][tf]
        arm_r = [(1, -5), (-2, -2), (-3, -7), (0, -3)][tf]
        bob_l = 1 if tf in (1, 3) else 0
        bob_r = 1 if tf in (0, 2) else 0
        # Left character (Lopes)
        d.ellipse([5, 13 + bob_l, 10, 18 + bob_l], fill=(38, 30, 28))
        d.rectangle([4, 19 + bob_l, 11, 28], fill=(48, 58, 82))
        d.line([(10, 21 + bob_l), (11 + arm_l[0], 21 + bob_l + arm_l[1])], fill=(232, 188, 148), width=2)
        # Right character (David)
        d.ellipse([18, 12 + bob_r, 23, 17 + bob_r], fill=(46, 34, 26))
        d.rectangle([17, 18 + bob_r, 24, 28], fill=(148, 58, 44))
        d.line([(17, 20 + bob_r), (16 + arm_r[0], 20 + bob_r + arm_r[1])], fill=(232, 188, 148), width=2)
        tv_plats.append(add_spr(f"tv_plats_{tf}.png", apply_tv_mask_scanlines(np.array(im)), is_prop=True))

    # Loop 2: Pixies Live Concert VHS (90s alt-rock club stage lights, bassist & shouting singer)
    tv_pixies = []
    beam_cols = [
        ((232, 52, 168), (44, 214, 232)),
        ((44, 214, 232), (246, 172, 42)),
        ((246, 172, 42), (232, 52, 168)),
        ((220, 48, 84), (72, 232, 162)),
    ]
    for tf in range(4):
        im = Image.new("RGB", (30, 42), (18, 12, 28))
        d = ImageDraw.Draw(im)
        c1, c2 = beam_cols[tf]
        # Sweeping spotlight cones
        d.polygon([(6, 0), (14, 0), (12 + tf, 34), (0, 34)], fill=(c1[0] // 2, c1[1] // 2, c1[2] // 2))
        d.polygon([(18, 0), (26, 0), (29, 34), (16 - tf, 34)], fill=(c2[0] // 2, c2[1] // 2, c2[2] // 2))
        # Stage deck & glowing orange amp stack
        d.rectangle([0, 31, 29, 41], fill=(28, 18, 36))
        d.rectangle([2, 22, 8, 32], fill=(42, 32, 38))
        d.point([(4, 24), (6, 24)], fill=(255, 164, 52))
        # Guitarist & singer silhouettes bobbing
        sy = tf % 2
        d.ellipse([10, 14 + sy, 14, 18 + sy], fill=(12, 10, 16))
        d.rectangle([9, 18 + sy, 15, 31], fill=(12, 10, 16))
        d.line([(8, 22 + sy), (17, 19 - sy)], fill=c1, width=2)  # electric guitar neck flash
        d.ellipse([19, 13 + (1 - sy), 23, 17 + (1 - sy)], fill=(12, 10, 16))
        d.rectangle([18, 17 + (1 - sy), 24, 31], fill=(12, 10, 16))
        d.line([(20, 15), (20, 31)], fill=(180, 190, 210))  # mic stand
        # Subtle flashing crowd pixels
        for cx in range(2, 28, 4):
            cy = 35 + ((cx + tf) % 3)
            d.ellipse([cx, cy, cx + 3, cy + 4], fill=(10, 8, 14))
        tv_pixies.append(add_spr(f"tv_pixies_{tf}.png", apply_tv_mask_scanlines(np.array(im)), is_prop=True))

    # Loop 3: Dragon Ball Z (Vegeta energy clash / glowing cyan-blue beam & golden aura)
    tv_vegeta = []
    for tf in range(4):
        im = Image.new("RGB", (30, 42), (14, 20, 56))
        d = ImageDraw.Draw(im)
        # Dramatic speed-lines sky
        for ly in range(2, 40, 4):
            ox = (tf * 5 + ly) % 8
            d.line([(ox, ly), (ox + 10, ly)], fill=(38, 62, 128))
        # Golden spiky Super Saiyan aura (left)
        ax = 7
        ay = 22
        glow = 8 + (tf % 2) * 2
        d.polygon([
            (ax, ay - glow - 5), (ax + 4, ay - 6), (ax + glow, ay - 2),
            (ax + 5, ay + 6), (ax, ay + 12), (ax - 5, ay + 6), (ax - glow, ay - 1)
        ], fill=(252, 216, 64))
        # Spiky hair + dark silhouette
        d.polygon([(ax - 4, 15), (ax - 1, 9), (ax + 1, 12), (ax + 4, 8), (ax + 5, 16)], fill=(255, 240, 120))
        d.rectangle([ax - 2, 16, ax + 3, 29], fill=(28, 46, 118))
        # Electric cyan-blue energy beam blasting right across CRT
        bw = 4 + (tf % 2) * 2
        d.rectangle([10, 20 - bw // 2 - 2, 29, 20 + bw // 2 + 2], fill=(42, 178, 255))
        d.rectangle([11, 20 - bw // 2, 29, 20 + bw // 2], fill=(176, 244, 255))
        d.line([(11, 20), (29, 20)], fill=(255, 255, 255))
        # Crackling arcs
        d.point([(14 + tf * 3, 14), (16 + tf * 2, 26), (22, 13 + (tf % 3)), (24, 27 - (tf % 3))], fill=(255, 255, 180))
        tv_vegeta.append(add_spr(f"tv_vegeta_{tf}.png", apply_tv_mask_scanlines(np.array(im)), is_prop=True))

    # Loop 4: Subliminal pulsing HAL-9000 crimson eye across CRT
    tv_hal = []
    for tf in range(4):
        im = Image.new("RGB", (30, 42), (16, 2, 4))
        d = ImageDraw.Draw(im)
        r_outer = [9, 11, 13, 11][tf]
        r_mid = [5, 7, 8, 6][tf]
        r_core = [2, 3, 4, 3][tf]
        d.ellipse([15 - r_outer, 20 - r_outer, 15 + r_outer, 20 + r_outer], fill=(92, 8, 12))
        d.ellipse([15 - r_mid, 20 - r_mid, 15 + r_mid, 20 + r_mid], fill=(228, 28, 24))
        d.ellipse([15 - r_core, 20 - r_core, 15 + r_core, 20 + r_core], fill=(255, 196, 124))
        d.point([(15, 20), (16, 20), (15, 19)], fill=(255, 255, 255))
        # Scanline glare
        glare_y = (tf * 9 + 6) % 42
        d.line([(0, glare_y), (29, glare_y)], fill=(255, 86, 68))
        tv_hal.append(add_spr(f"tv_hal_{tf}.png", apply_tv_mask_scanlines(np.array(im)), is_prop=True))

    props["tvStatic0"] = tv_frames[0]
    manifest["views"].append({"name": "vTvStatic", "loops": [tv_frames, tv_plats, tv_pixies, tv_vegeta, tv_hal]})

    # 12. Living Room straightened picture frame patch (54x60 at x=272, y=70)
    liv_arr = np.array(Image.open(os.path.join(BG_DIR, "living_room_day.png")).convert("RGBA"), dtype=np.float32)
    wall_p = np.zeros((60, 54, 4), dtype=np.uint8)
    for y in range(60):
        gy = 11 + y
        l_col = liv_arr[gy, 263:271, :3].mean(axis=0)
        r_col = liv_arr[gy, 326:334, :3].mean(axis=0)
        for x in range(54):
            t = x / 53.0
            wall_p[y, x, :3] = np.clip(l_col * (1.0 - t) + r_col * t, 0, 255).astype(np.uint8)
            wall_p[y, x, 3] = 255
    # Crop crooked frame, rotate counter-clockwise +5.5 deg to straighten, paste with soft shadow
    crop_f = Image.open(os.path.join(BG_DIR, "living_room_day.png")).convert("RGBA").crop((273, 13, 325, 68))
    rot_f = crop_f.rotate(5.5, resample=Image.Resampling.BICUBIC, expand=True)
    # Trim slightly to clean inner wooden rectangle avoiding tilted cream wall corners
    rw, rh = rot_f.size
    straight_f = rot_f.crop((9, 8, rw - 9, rh - 8)).resize((42, 48), Image.Resampling.NEAREST)
    patch_im = Image.fromarray(wall_p, "RGBA")
    pd_f = ImageDraw.Draw(patch_im)
    pd_f.rectangle([7, 7, 48, 54], fill=(120, 92, 62, 255))
    patch_im.paste(straight_f, (6, 6), straight_f)
    # Feather outer 2px edges for seamless blend into living_room_day.png
    fmask = Image.new("L", (54, 60), 0)
    ImageDraw.Draw(fmask).rectangle([2, 2, 51, 57], fill=255)
    fmask = fmask.filter(ImageFilter.GaussianBlur(radius=1.0))
    pa = np.array(patch_im)
    pa[:, :, 3] = np.array(fmask)
    props["frameStraight"] = add_spr("patch_living_frame_straight.png", Image.fromarray(pa, "RGBA"), alpha=True, is_patch=True)

    item_sids = {it["scriptName"]: it["spriteId"] for it in manifest["items"]}
    props["itemWrappedAirfryerCloth"] = item_sids["iWrappedAirfryer"]
    props["itemWrappedAirfryerTowel"] = add_spr(
        "item_wrapped_airfryer_towel.png",
        draw_item_icon("wrapped_airfryer_towel"),
        subdir="items",
        is_prop=True,
    )
    props["itemWetCloth"] = item_sids["iWetCloth"]
    props["itemWetTowel"] = add_spr(
        "item_wet_towel.png",
        draw_item_icon("wet_towel"),
        subdir="items",
        is_prop=True,
    )

    # --- Pillar 2 Views (appended AFTER vTvStatic so View IDs 1..18 remain unchanged!) ---
    def build_idle_view(name, draw_fn):
        loops = []
        for facing in ("down", "left", "right", "up"):
            frames = []
            for fi in range(4):
                frames.append(add_spr(f"{name}_{facing}_{fi}.png", draw_fn(facing, fi), is_char=True))
            loops.append(frames)
        manifest["views"].append({"name": name, "loops": loops})

    build_idle_view("vAdriaIdle", lambda f, i: draw_adria(f, 0, 0, False, False, blink=(i == 1), sweat=0))
    build_idle_view("vAdriaSingedIdle", lambda f, i: draw_adria(f, 0, 0, True, False, blink=(i == 1), sweat=0))
    build_idle_view("vAdriaSweatIdle", lambda f, i: draw_adria(f, 0, 0, True, False, blink=(i == 2), sweat=(i % 3) + 1))
    build_idle_view("vEliottIdle", lambda f, i: draw_eliott(f, 0, 0, False, False, False, blink=(i == 1), holding_mic=False))
    build_char_view("vEliottMicWalk", lambda f, s, t: draw_eliott(f, s, t, False, False, False, blink=False, holding_mic=True))

    # Electric blue short-circuit sparks (Act 3.3 pot smash, 4 frames 64x56)
    spark_frames = []
    rng_sp = np.random.default_rng(3140)
    for sf in range(4):
        sim = Image.new("RGBA", (64, 56), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sim)
        for _ in range(5):
            ang = rng_sp.uniform(0, 6.28)
            r0 = rng_sp.uniform(4, 12)
            r1 = rng_sp.uniform(18, 29)
            x0, y0 = int(32 + np.cos(ang) * r0), int(28 + np.sin(ang) * r0)
            xm, ym = int(32 + np.cos(ang + rng_sp.uniform(-0.4, 0.4)) * ((r0 + r1) * 0.5)), int(28 + np.sin(ang + rng_sp.uniform(-0.4, 0.4)) * ((r0 + r1) * 0.5))
            x1, y1 = int(32 + np.cos(ang) * r1), int(28 + np.sin(ang) * r1)
            sd.line([(x0, y0), (xm, ym), (x1, y1)], fill=(70, 190, 255, 220), width=3)
            sd.line([(x0, y0), (xm, ym), (x1, y1)], fill=(235, 252, 255, 255), width=1)
        for _ in range(8):
            px, py = int(rng_sp.integers(8, 56)), int(rng_sp.integers(6, 50))
            col = (255, 240, 160, 245) if rng_sp.random() < 0.3 else (120, 224, 255, 240)
            sd.rectangle([px, py, px + 1, py + 1], fill=col)
        spark_frames.append(add_spr(f"fx_electric_sparks_{sf}.png", sim, is_prop=True))
    props["electricSparks0"] = spark_frames[0]
    manifest["views"].append({"name": "vElectricSparks", "loops": [spark_frames]})

    # Terrace twinkling night stars (4 frames 330x36, strictly inside clear night sky)
    star_frames = []
    for stf in range(4):
        stm = Image.new("RGBA", (330, 36), (0, 0, 0, 0))
        std = ImageDraw.Draw(stm)
        for idx, (sx, sy) in enumerate(TERRACE_TWINKLE_STARS):
            phase = (idx + stf) % 4
            if phase == 0:
                std.point([(sx, sy)], fill=(255, 252, 236, 240))
                std.point([(sx - 1, sy), (sx + 1, sy), (sx, sy - 1), (sx, sy + 1)], fill=(180, 206, 255, 165))
            elif phase == 1:
                std.point([(sx, sy)], fill=(228, 236, 255, 190))
            elif phase == 2:
                std.point([(sx, sy)], fill=(176, 196, 232, 110))
        star_frames.append(add_spr(f"fx_terrace_stars_{stf}.png", stm, is_prop=True))
    props["terraceStars0"] = star_frames[0]
    manifest["views"].append({"name": "vTerraceStars", "loops": [star_frames]})

    # Distant Palma morning swifts gliding across the Terrace sky (4 frames 64x16)
    bird_frames = []
    wing_dy = [-2, 0, 2, 0]
    bird_offsets = [(8, 5), (28, 10), (48, 4)]
    for bf in range(4):
        bim = Image.new("RGBA", (64, 16), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bim)
        for bidx, (bx, by) in enumerate(bird_offsets):
            wy = wing_dy[(bf + bidx) % 4]
            bd.line([(bx - 4, by + wy), (bx, by), (bx + 4, by + wy)], fill=(52, 62, 82, 225), width=1)
            bd.point([(bx, by + 1)], fill=(38, 46, 64, 235))
        bird_frames.append(add_spr(f"fx_terrace_birds_{bf}.png", bim, is_prop=True))
    props["terraceBirds0"] = bird_frames[0]
    manifest["views"].append({"name": "vTerraceBirds", "loops": [bird_frames]})

    # Act 3 thermal red-orange perimeter heat vignette (480x188 RGBA, transparent center)
    yy, xx = np.mgrid[0:188, 0:480]
    dist_x = np.minimum(xx, 479 - xx) / 36.0
    dist_y = np.minimum(yy, 187 - yy) / 28.0
    edge = 1.0 - np.clip(np.minimum(dist_x, dist_y), 0.0, 1.0)
    vign = np.zeros((188, 480, 4), dtype=np.uint8)
    vign[:, :, 0] = 235
    vign[:, :, 1] = np.clip(42 + (1.0 - edge) * 32, 0, 255).astype(np.uint8)
    vign[:, :, 2] = 18
    vign[:, :, 3] = np.clip((edge ** 1.7) * 165.0, 0, 165).astype(np.uint8)
    props["heatVignette"] = add_spr("fx_heat_vignette.png", Image.fromarray(vign, "RGBA"), is_prop=True)

    # Extra idle views for Eliott holding Mic & Epilogue bandage (appended AFTER vTerraceBirds!)
    build_idle_view("vEliottMicIdle", lambda f, i: draw_eliott(f, 0, 0, False, False, False, blink=(i == 1), holding_mic=True))
    build_idle_view("vEliottBandagedIdle", lambda f, i: draw_eliott(f, 0, 0, True, False, False, blink=(i == 1), holding_mic=False))

    # Living Room CRT TV ambient floor/cabinet light spill (140x120 RGBA: bezel bloom + floor pool)
    gy, gx = np.mgrid[0:120, 0:140]
    halo = np.clip(1.0 - np.sqrt(((gx - 94.0) / 44.0) ** 2 + ((gy - 34.0) / 32.0) ** 2), 0.0, 1.0)
    pool = np.clip(1.0 - np.sqrt(((gx - 68.0) / 82.0) ** 2 + ((gy - 82.0) / 36.0) ** 2), 0.0, 1.0)
    gfall = np.clip(np.maximum(halo * 0.45, pool), 0.0, 1.0) ** 1.35
    glow_blue = np.zeros((120, 140, 4), dtype=np.uint8)
    glow_blue[:, :, 0] = 56
    glow_blue[:, :, 1] = 178
    glow_blue[:, :, 2] = 255
    glow_blue[:, :, 3] = np.clip(gfall * 96.0, 0, 96).astype(np.uint8)
    props["tvGlowBlue"] = add_spr("fx_tv_glow_blue.png", Image.fromarray(glow_blue, "RGBA"), is_prop=True)

    glow_red = np.zeros((120, 140, 4), dtype=np.uint8)
    glow_red[:, :, 0] = 255
    glow_red[:, :, 1] = 36
    glow_red[:, :, 2] = 26
    glow_red[:, :, 3] = np.clip(gfall * 115.0, 0, 115).astype(np.uint8)
    props["tvGlowRed"] = add_spr("fx_tv_glow_red.png", Image.fromarray(glow_red, "RGBA"), is_prop=True)

    # Brushed-steel Wallapop modal panel & framed buttons (appended AFTER tvGlowRed so IDs 1..431 never shift!)
    walla_bg = make_panel_bg(260, 186, seed=146, title_rect=(10, 7, 249, 27), well_rect=(12, 31, 247, 146))
    wd = ImageDraw.Draw(walla_bg)
    wd.line([(11, 27), (248, 27)], fill=(19, 193, 172, 255), width=1)
    make_led(wd, 18, 17, core=(255, 58, 42, 255), halo=(110, 24, 20, 255))
    make_led(wd, 241, 17, core=(82, 242, 168, 255), halo=(28, 118, 84, 255))
    manifest["ui"]["wallapopBg"] = add_spr("wallapop_bg.png", walla_bg, subdir="ui", alpha=False)
    manifest["ui"]["wallaBtnSendIdle"] = add_spr("walla_btn_send_idle.png", make_wide_btn(114, 22, False, 155), subdir="ui", alpha=False)
    manifest["ui"]["wallaBtnSendHover"] = add_spr("walla_btn_send_hover.png", make_wide_btn(114, 22, True, 156), subdir="ui", alpha=False)
    manifest["ui"]["wallaBtnCloseIdle"] = add_spr("walla_btn_close_idle.png", make_wide_btn(64, 22, False, 157), subdir="ui", alpha=False)
    manifest["ui"]["wallaBtnCloseHover"] = add_spr("walla_btn_close_hover.png", make_wide_btn(64, 22, True, 158), subdir="ui", alpha=False)

    # --- v0.4.0 Phase 2 sprites & views (appended AFTER ID 436 so IDs 1..436 never shift!) ---
    # 1. Custom character action animations (vAdriaAction: 3 loops, vEliottAction: 1 loop)
    def draw_adria_action(kind, frame):
        img = Image.new("RGBA", (28, 56), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ol = (20, 16, 20, 255)
        skin = (224, 174, 138, 255)
        skin_hi = (242, 202, 168, 255)
        skin_sh = (192, 142, 108, 255)
        shirt = (30, 32, 38, 255)
        shirt_sh = (18, 20, 25, 255)
        tee_red = (204, 42, 42, 255)
        wristband = (64, 204, 78, 255)
        hoop = (214, 222, 232, 255)
        shorts = (126, 118, 86, 255)
        shoes = (62, 46, 42, 255)
        pot = (164, 172, 184, 255)
        pot_hi = (218, 226, 236, 255)

        lean = 0
        bob = 0
        if kind == 0:  # reach / pickup
            lean = [0, 2, 2, 0][frame]
            bob = [0, 2, 2, 0][frame]
        elif kind == 1:  # Act 1 steam-blast recoil
            lean = [-1, -2, -2, -1][frame]
            bob = [0, -2, -1, 0][frame]
        elif kind == 2:  # Act 3.3 overhead pot-swinging smash
            lean = [-1, 0, 2, 1][frame]
            bob = [-1, 0, 2, 0][frame]

        d.ellipse([6, 50, 22, 55], fill=(0, 0, 0, 85))
        # Legs & shorts
        d.rectangle([8, 38 + bob, 12, 49], fill=skin, outline=ol)
        d.rectangle([15, 38 + bob, 19, 49], fill=skin_sh, outline=ol)
        d.rectangle([7, 48, 13, 52], fill=shoes, outline=ol)
        d.rectangle([14, 48, 20, 52], fill=shoes, outline=ol)
        d.rectangle([7, 30 + bob, 20, 40 + bob], fill=shorts, outline=ol)
        # Torso
        tx = 6 + lean
        d.rectangle([tx, 18 + bob, tx + 15, 32 + bob], fill=shirt, outline=ol)
        d.rectangle([tx + 10, 19 + bob, tx + 14, 31 + bob], fill=shirt_sh)
        d.line([(tx + 3, 22 + bob), (tx + 12, 22 + bob)], fill=tee_red)
        # Head (bald, stubble, twin hoops on left ear)
        hx = 7 + lean
        d.rounded_rectangle([hx, 4 + bob, hx + 13, 18 + bob], radius=4, fill=skin, outline=ol)
        d.rectangle([hx + 3, 5 + bob, hx + 6, 6 + bob], fill=skin_hi)
        d.rectangle([hx + 13, 10 + bob, hx + 14, 13 + bob], fill=skin_sh, outline=ol)
        d.point([(hx + 14, 12 + bob), (hx + 14, 14 + bob)], fill=hoop)
        d.line([(hx + 2, 9 + bob), (hx + 5, 9 + bob)], fill=(48, 36, 30, 255))
        # Short dark/salt-and-pepper beard stubble along jaw across all action poses
        for sx in range(hx + 1, hx + 13, 2):
            d.point([(sx, 16 + bob)], fill=(116, 90, 74, 255))
            d.point([(sx, 17 + bob)], fill=(86, 66, 56, 255))
        if kind == 1:
            # Startled wide eyes + singed right eyebrow stub + open gasp
            d.point([(hx + 8, 9 + bob), (hx + 9, 10 + bob)], fill=(30, 22, 18, 255))
            d.rectangle([hx + 2, 11 + bob, hx + 4, 12 + bob], fill=(250, 250, 255, 255))
            d.point([(hx + 3, 11 + bob)], fill=ol)
            d.rectangle([hx + 9, 11 + bob, hx + 11, 12 + bob], fill=(250, 250, 255, 255))
            d.point([(hx + 10, 11 + bob)], fill=ol)
            d.rectangle([hx + 5, 14 + bob, hx + 8, 16 + bob], fill=(120, 48, 48, 255))
            # Both hands raised shielding singed eyebrow!
            d.rectangle([tx - 3, 12 + bob, tx, 22 + bob], fill=skin, outline=ol)
            d.line([(tx - 3, 18 + bob), (tx, 18 + bob)], fill=wristband)
            d.rectangle([tx + 15, 11 + bob, tx + 18, 22 + bob], fill=skin_sh, outline=ol)
        elif kind == 0:
            # Full second eyebrow + eyes
            d.line([(hx + 8, 9 + bob), (hx + 11, 9 + bob)], fill=(48, 36, 30, 255))
            d.point([(hx + 3, 11 + bob), (hx + 10, 11 + bob)], fill=ol)
            # Reaching arm forward-right
            ext = [0, 3, 4, 1][frame]
            d.rectangle([tx - 3, 20 + bob, tx, 30 + bob], fill=shirt, outline=ol)
            d.rectangle([tx - 3, 28 + bob, tx, 32 + bob], fill=skin, outline=ol)
            d.line([(tx - 3, 30 + bob), (tx, 30 + bob)], fill=wristband)
            d.rectangle([tx + 14, 19 + bob, tx + 18 + ext, 23 + bob], fill=skin, outline=ol)
        elif kind == 2:
            # Charred singed right-eyebrow stub during Act 3.3 pot smash
            d.point([(hx + 8, 9 + bob), (hx + 9, 10 + bob)], fill=(30, 22, 18, 255))
            d.point([(hx + 3, 11 + bob), (hx + 10, 11 + bob)], fill=ol)
            d.line([(hx + 4, 15 + bob), (hx + 9, 15 + bob)], fill=(120, 48, 48, 255))
            # Overhead -> mid -> slam -> recoil pot swing
            py = [1, 8, 22, 12][frame]
            px = [8, 14, 15, 13][frame]
            d.rectangle([tx + 12, min(20 + bob, py + 4), tx + 16, max(24 + bob, py + 8)], fill=skin, outline=ol)
            d.rectangle([tx - 3, min(18 + bob, py + 6), tx, 26 + bob], fill=shirt, outline=ol)
            d.line([(tx - 3, 24 + bob), (tx, 24 + bob)], fill=wristband)
            d.rounded_rectangle([px, py, px + 10, py + 9], radius=2, fill=pot, outline=ol)
            d.line([(px + 1, py + 2), (px + 8, py + 2)], fill=pot_hi)
            if frame == 2:
                # Metallic impact spark burst
                for sx, sy in [(px + 11, py + 2), (px + 12, py + 6), (px + 9, py - 1)]:
                    d.point([(sx, sy)], fill=(255, 240, 140, 255))
        return img

    def draw_eliott_crouch(frame):
        img = Image.new("RGBA", (20, 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ol = (22, 16, 20, 255)
        skin = (234, 188, 152, 255)
        hair_hi = (226, 184, 78, 255)
        hair = (182, 134, 48, 255)
        hair_sh = (142, 98, 34, 255)
        shirt = (48, 72, 116, 255)
        shorts = (158, 134, 96, 255)
        shoes = (204, 56, 48, 255)
        drop = [0, 4, 5, 1][frame]
        d.ellipse([4, 35, 16, 39], fill=(0, 0, 0, 80))
        # Bent knees / crouched legs
        d.rectangle([5, 31, 9, 36], fill=skin, outline=ol)
        d.rectangle([11, 31, 15, 36], fill=skin, outline=ol)
        d.rectangle([4, 34, 9, 37], fill=shoes, outline=ol)
        d.rectangle([11, 34, 16, 37], fill=shoes, outline=ol)
        d.rectangle([5, 24 + drop // 2, 14, 30 + drop // 2], fill=shorts, outline=ol)
        # Lowered torso + reaching arm
        d.rectangle([4, 15 + drop, 15, 25 + drop], fill=shirt, outline=ol)
        d.rectangle([2, 17 + drop, 4, 25 + drop], fill=skin, outline=ol)
        d.rectangle([15, 17 + drop, 18, 26 + drop], fill=skin, outline=ol)
        # Head with tousled honey-blond hair
        d.rounded_rectangle([4, 4 + drop, 15, 15 + drop], radius=3, fill=skin, outline=ol)
        d.rounded_rectangle([3, 2 + drop, 16, 8 + drop], radius=3, fill=hair, outline=ol)
        d.line([(5, 3 + drop), (13, 3 + drop)], fill=hair_hi)
        d.polygon([(3, 6 + drop), (5, 6 + drop), (5, 13 + drop), (3, 14 + drop)], fill=hair, outline=ol)
        d.polygon([(14, 6 + drop), (16, 6 + drop), (16, 14 + drop), (14, 13 + drop)], fill=hair_sh, outline=ol)
        d.rectangle([6, 9 + drop, 7, 10 + drop], fill=(42, 26, 18, 255))
        d.rectangle([12, 9 + drop, 13, 10 + drop], fill=(42, 26, 18, 255))
        return img

    adria_action_loops = []
    for k in range(3):
        lframes = []
        for f in range(4):
            lframes.append(add_spr(f"adria_action_{k}_{f}.png", draw_adria_action(k, f), is_char=True))
        adria_action_loops.append(lframes)
    manifest["views"].append({"name": "vAdriaAction", "loops": adria_action_loops})

    eliott_action_loops = [[add_spr(f"eliott_action_0_{f}.png", draw_eliott_crouch(f), is_char=True) for f in range(4)]]
    manifest["views"].append({"name": "vEliottAction", "loops": eliott_action_loops})

    # 2. Animated Main Menu Airfryer overlay (108x190 RGBA aligned at (22, 244) over bg_main_menu.png)
    menu_af_frames = []
    for f in range(4):
        im_m = Image.new("RGBA", (108, 190), (0, 0, 0, 0))
        md = ImageDraw.Draw(im_m)
        # Breathing HAL-9000 crimson eye glow centered at (54, 74) -> screen (76, 128)
        eye_a = [40, 88, 128, 82][f]
        md.ellipse([26, 46, 82, 102], fill=(220, 26, 20, eye_a // 3))
        md.ellipse([36, 56, 72, 92], fill=(255, 48, 30, eye_a))
        md.ellipse([44, 64, 64, 84], fill=(255, 118, 72, min(255, eye_a + 35)))
        md.ellipse([49, 68, 58, 77], fill=(255, 224, 190, min(255, eye_a + 60)))
        # Pulsing convection heat seam across basket
        seam_a = [120, 190, 255, 175][f]
        md.line([(20, 110), (88, 110)], fill=(255, 62, 38, seam_a), width=2)
        md.line([(20, 171), (88, 171)], fill=(220, 44, 30, seam_a // 2), width=1)
        # Rising heat wisps drifting cleanly above the chassis top bezel (screen y=55..75)
        shift = f * 2
        for wx, wy in [(28, 9), (54, 5), (80, 9)]:
            y0 = wy - shift
            if y0 >= 0:
                md.arc([wx - 5, y0, wx + 5, y0 + 12], 115, 245, fill=(255, 96, 56, [150, 195, 145, 90][f]), width=1)
        menu_af_frames.append(add_spr(f"fx_menu_airfryer_{f}.png", im_m, is_prop=True))
    props["menuAirfryer"] = menu_af_frames[0]
    manifest["views"].append({"name": "vMenuAirfryer", "loops": [menu_af_frames]})

    # 3. Swaying Kitchen terrace curtain (24x111 RGBA at (103, 110), matching painted hem y=108..110)
    curtain_frames = []
    for f in range(4):
        im_c = Image.new("RGBA", (24, 111), (0, 0, 0, 0))
        cd = ImageDraw.Draw(im_c)
        sway = [0, 3, 5, 2][f]
        pts = [(2, 0), (14, 0), (14 + sway // 2, 42), (16 + sway, 80), (14 + sway, 107), (2, 110)]
        cd.polygon(pts, fill=(244, 224, 186, 112))
        cd.line([(13, 0), (13 + sway // 2, 42), (15 + sway, 80), (13 + sway, 107)], fill=(255, 244, 218, 170))
        cd.line([(7, 0), (7 + sway // 3, 56), (7 + sway // 2, 109)], fill=(208, 176, 132, 98))
        cd.line([(2, 110), (14 + sway, 107)], fill=(196, 162, 118, 120))
        curtain_frames.append(add_spr(f"fx_kitchen_curtain_{f}.png", im_c, is_prop=True))
    props["kitchenCurtain"] = curtain_frames[0]
    manifest["views"].append({"name": "vKitchenCurtain", "loops": [curtain_frames]})

    # 4. Rattling Kitchen wall-shelf jars & mugs vibration ticks (80x26 RGBA at (144, 28), top=3)
    mugs_frames = []
    for f in range(4):
        im_mg = Image.new("RGBA", (80, 26), (0, 0, 0, 0))
        mgd = ImageDraw.Draw(im_mg)
        jx = [-1, 1, 0, 1][f]
        jy = [0, -1, 0, -1][f]
        alpha_main = [190, 225, 160, 215][f]
        alpha_rim = [150, 210, 120, 195][f]
        tick_col = (255, 232, 180, alpha_main)
        rim_col = (255, 248, 218, alpha_rim)
        # Aligned to actual shelf items: left wide jar (9..19,13..22), tall jar (23..31,11..22), mugs (53..61,14..22 & 65..73,14..22)
        items = [(9, 13, 19, 22), (23, 11, 31, 22), (53, 14, 61, 22), (65, 14, 73, 22)]
        for x0, y0, x1, y1 in items:
            # Tiny side rattle ticks
            lx = x0 - 2 + jx
            rx = x1 + 2 + jx
            ty0 = y0 + 2 + jy
            ty1 = min(y1 - 2, y0 + 5) + jy
            mgd.line([(lx, ty0), (lx, ty1)], fill=tick_col)
            mgd.line([(rx, ty0 + 1), (rx, min(y1 - 1, ty1 + 1))], fill=tick_col)
            # Subtle clink shimmer dot on top rim alternating across frames
            if (f % 2 == 0 and x0 < 40) or (f % 2 == 1 and x0 >= 40):
                mgd.line([(x0 + 2, y0 + jy), (x1 - 2, y0 + jy)], fill=rim_col)
        mugs_frames.append(add_spr(f"fx_shelf_mugs_{f}.png", im_mg, is_prop=True))
    props["shelfMugs"] = mugs_frames[0]
    manifest["views"].append({"name": "vShelfMugs", "loops": [mugs_frames]})

    # 5. Save-slot empty thumbnail placeholder (40x22 opaque UI)
    thumb_im = Image.new("RGBA", (40, 22), (16, 18, 25, 255))
    td = ImageDraw.Draw(thumb_im)
    draw_bevel(td, 0, 0, 39, 21, (10, 12, 16, 255), (68, 76, 94, 255))
    td.line([(12, 11), (27, 11)], fill=(44, 50, 64, 255))
    manifest["ui"]["thumbEmpty"] = add_spr("thumb_empty.png", thumb_im, subdir="ui", alpha=False)

    # 6. Optional retro CRT scanline + soft screen-edge vignette overlay (480x270 RGBA UI)
    crt_arr = np.zeros((H, W, 4), dtype=np.uint8)
    crt_arr[1::2, :, 3] = 34
    yy_c, xx_c = np.mgrid[0:H, 0:W].astype(np.float32)
    dx_c = (xx_c - W * 0.5) / (W * 0.5)
    dy_c = (yy_c - H * 0.5) / (H * 0.5)
    vig_c = np.clip((dx_c * dx_c + dy_c * dy_c - 0.65) / 1.35, 0.0, 1.0)
    crt_arr[:, :, 3] = np.clip(crt_arr[:, :, 3].astype(np.float32) + vig_c * 42.0, 0, 76).astype(np.uint8)
    manifest["ui"]["crtScanlines"] = add_spr("fx_scanlines.png", Image.fromarray(crt_arr, "RGBA"), subdir="ui", alpha=True)

    # 7. Classic LucasArts topic-based TALK TO menu panel & buttons (appended strictly at end to keep IDs 1..466 stable)
    talk_bg = Image.new("RGBA", (480, 82), (24, 28, 36, 255))
    tbd = ImageDraw.Draw(talk_bg)
    for ty in range(82):
        tone = 26 + ((ty * 11) // 82) % 3
        tbd.line([(0, ty), (479, ty)], fill=(tone, tone + 4, tone + 12, 255))
    draw_bevel(tbd, 0, 0, 479, 81, (84, 96, 118, 255), (10, 12, 16, 255))
    tbd.rectangle([6, 3, 473, 78], fill=(16, 20, 28, 255), outline=(46, 54, 70, 255))
    tbd.line([(7, 4), (472, 4)], fill=(8, 10, 15, 255))
    # Tiny amber & mint appliance LED corner pips matching verb_bar_bg
    tbd.rectangle([2, 3, 4, 5], fill=(224, 156, 52, 255))
    tbd.rectangle([475, 3, 477, 5], fill=(82, 242, 168, 255))
    tbd.rectangle([2, 76, 4, 78], fill=(82, 242, 168, 255))
    tbd.rectangle([475, 76, 477, 78], fill=(224, 156, 52, 255))
    manifest["ui"]["talkMenuBg"] = add_spr("talk_menu_bg.png", talk_bg, subdir="ui", alpha=False)

    tbtn_idle = Image.new("RGBA", (460, 17), (20, 24, 34, 255))
    tid = ImageDraw.Draw(tbtn_idle)
    tid.line([(0, 16), (459, 16)], fill=(36, 44, 60, 255))
    manifest["ui"]["talkBtnIdle"] = add_spr("talk_btn_idle.png", tbtn_idle, subdir="ui", alpha=False)

    tbtn_hover = Image.new("RGBA", (460, 17), (31, 43, 61, 255))
    thd = ImageDraw.Draw(tbtn_hover)
    thd.rectangle([0, 0, 459, 16], outline=(216, 168, 72, 255))
    thd.rectangle([0, 0, 3, 16], fill=(238, 184, 76, 255))
    manifest["ui"]["talkBtnHover"] = add_spr("talk_btn_hover.png", tbtn_hover, subdir="ui", alpha=False)

    # --- v0.4.1 Ambient Room Life (appended strictly AFTER View ID 33 & Sprite ID 469!) ---
    # 8. Rising convection heat shimmer wisps above Kitchen Airfryer (38x26 RGBA at (163, 33))
    af_heat_frames = []
    for f in range(4):
        im_h = Image.new("RGBA", (38, 26), (0, 0, 0, 0))
        hd = ImageDraw.Draw(im_h)
        for idx_w, bx in enumerate((9, 19, 29)):
            wy = 22 - ((f * 5 + idx_w * 7) % 20)
            wx = bx + [0, 1, 0, -1][(f + idx_w) % 4]
            a = max(45, 190 - abs(wy - 12) * 10)
            hd.arc([wx - 3, wy - 4, wx + 3, wy + 4], 110, 250, fill=(255, 148, 86, a), width=1)
            hd.arc([wx - 2, wy - 9, wx + 4, wy - 1], 290, 70, fill=(255, 224, 176, max(35, a - 40)), width=1)
        af_heat_frames.append(add_spr(f"fx_airfryer_heat_{f}.png", im_h, is_prop=True))
    props["airfryerHeat"] = af_heat_frames[0]
    manifest["views"].append({"name": "vAirfryerHeat", "loops": [af_heat_frames]})

    # 9. Kitchen microwave subtle blinking green clock LED (10x6 RGBA at (357, 43))
    mw_frames = []
    for f in range(2):
        im_mw = Image.new("RGBA", (10, 6), (0, 0, 0, 0))
        mwd = ImageDraw.Draw(im_mw)
        if f == 0:
            mwd.rectangle([2, 1, 7, 3], fill=(22, 68, 42, 140))
            mwd.point([(3, 2), (5, 2), (6, 2)], fill=(96, 244, 148, 235))
        else:
            mwd.rectangle([2, 1, 7, 3], fill=(16, 44, 28, 110))
            mwd.point([(3, 2), (6, 2)], fill=(68, 196, 114, 185))
        mw_frames.append(add_spr(f"fx_microwave_led_{f}.png", im_mw, is_prop=True))
    props["microwaveLed"] = mw_frames[0]
    manifest["views"].append({"name": "vMicrowaveLed", "loops": [mw_frames]})

    # 10. Hallway breaker box LED (10x7 RGBA at (371, 92): Loop 0 green idle, Loop 1 red Act 3)
    hl_green = []
    hl_red = []
    for f in range(2):
        im_g = Image.new("RGBA", (10, 7), (0, 0, 0, 0))
        gd = ImageDraw.Draw(im_g)
        if f == 0:
            gd.rectangle([1, 1, 8, 5], fill=(42, 188, 74, 105))
            gd.rectangle([2, 2, 7, 4], fill=(92, 252, 116, 245))
        else:
            gd.rectangle([2, 2, 7, 4], fill=(34, 148, 56, 180))
        hl_green.append(add_spr(f"fx_hallway_led_g_{f}.png", im_g, is_prop=True))

        im_r = Image.new("RGBA", (10, 7), (0, 0, 0, 0))
        rd = ImageDraw.Draw(im_r)
        if f == 0:
            rd.rectangle([1, 1, 8, 5], fill=(238, 38, 28, 145))
            rd.rectangle([2, 2, 7, 4], fill=(255, 86, 56, 250))
        else:
            rd.rectangle([2, 2, 7, 4], fill=(116, 20, 18, 185))
        hl_red.append(add_spr(f"fx_hallway_led_r_{f}.png", im_r, is_prop=True))
    props["hallwayLed"] = hl_green[0]
    manifest["views"].append({"name": "vHallwayLed", "loops": [hl_green, hl_red]})

    # 11. Hallway Act 3 pulsing crimson doorway bleed (70x118 RGBA at (160, 164))
    bleed_frames = []
    for f in range(4):
        im_b = Image.new("RGBA", (70, 118), (0, 0, 0, 0))
        ba = np.zeros((118, 70, 4), dtype=np.uint8)
        yy_b, xx_b = np.mgrid[0:118, 0:70].astype(np.float32)
        cx_b, cy_b = 35.0, 68.0
        dist_b = np.sqrt(((xx_b - cx_b) / 36.0) ** 2 + ((yy_b - cy_b) / 62.0) ** 2)
        amp_b = [24.0, 46.0, 64.0, 40.0][f]
        alpha_b = np.clip((1.0 - dist_b) * amp_b, 0.0, 72.0)
        ba[:, :, 0] = 255
        ba[:, :, 1] = 36
        ba[:, :, 2] = 22
        ba[:, :, 3] = alpha_b.astype(np.uint8)
        bleed_frames.append(add_spr(f"fx_hallway_bleed_{f}.png", Image.fromarray(ba, "RGBA"), is_prop=True))
    props["hallwayBleed"] = bleed_frames[0]
    manifest["views"].append({"name": "vHallwayBleed", "loops": [bleed_frames]})

    # 12. Bedroom warm drifting sunbeam dust motes (88x86 RGBA at (350, 120))
    mote_seeds = [(12, 16), (28, 32), (46, 20), (62, 44), (22, 58), (54, 66), (72, 28), (38, 52)]
    mote_frames = []
    for f in range(4):
        im_mt = Image.new("RGBA", (88, 86), (0, 0, 0, 0))
        mtd = ImageDraw.Draw(im_mt)
        for i_m, (mx, my) in enumerate(mote_seeds):
            dx_m = [0, 1, 2, 1][(f + i_m) % 4]
            dy_m = [0, -1, 0, 1][(f + i_m) % 4]
            a_m = [110, 200, 155, 85][(f + i_m) % 4]
            mtd.point([(mx + dx_m, my + dy_m)], fill=(255, 242, 198, a_m))
            if (f + i_m) % 4 == 1:
                mtd.point([(mx + dx_m + 1, my + dy_m)], fill=(255, 234, 174, 80))
        mote_frames.append(add_spr(f"fx_bedroom_motes_{f}.png", im_mt, is_prop=True))
    props["bedroomMotes"] = mote_frames[0]
    manifest["views"].append({"name": "vBedroomMotes", "loops": [mote_frames]})

    # 13. Living Room VCR blinking 12:00 LED (16x6 RGBA at (386, 118))
    vcr_frames = []
    for f in range(2):
        im_v = Image.new("RGBA", (16, 6), (0, 0, 0, 0))
        vd = ImageDraw.Draw(im_v)
        if f == 0:
            vd.rectangle([1, 1, 13, 4], fill=(16, 36, 26, 120))
            vd.point([(3, 2), (3, 3), (5, 2), (6, 2), (6, 3), (8, 2), (10, 2), (11, 3), (12, 2)], fill=(96, 242, 154, 240))
        else:
            vd.point([(2, 2)], fill=(242, 112, 56, 210))
        vcr_frames.append(add_spr(f"fx_vcr_led_{f}.png", im_v, is_prop=True))
    props["vcrLed"] = vcr_frames[0]
    manifest["views"].append({"name": "vVcrLed", "loops": [vcr_frames]})

    # 14. Bathroom slow faucet water drip (10x12 RGBA at (64, 102))
    drip_frames = []
    for f in range(6):
        im_dr = Image.new("RGBA", (10, 12), (0, 0, 0, 0))
        drd = ImageDraw.Draw(im_dr)
        if f == 0:
            drd.point([(5, 1)], fill=(176, 232, 255, 160))
        elif f == 1:
            drd.rectangle([5, 1, 6, 2], fill=(162, 224, 255, 220))
        elif f == 2:
            drd.rectangle([5, 3, 6, 5], fill=(138, 214, 255, 235))
            drd.point([(5, 3)], fill=(238, 252, 255, 245))
        elif f == 3:
            drd.rectangle([5, 6, 6, 8], fill=(132, 208, 255, 235))
        elif f == 4:
            # Tiny splash ring in sink basin
            drd.line([(3, 10), (7, 10)], fill=(196, 240, 255, 195))
            drd.point([(2, 9), (8, 9)], fill=(220, 246, 255, 130))
        # f == 5 empty beat for natural slow drip rhythm
        drip_frames.append(add_spr(f"fx_bath_drip_{f}.png", im_dr, is_prop=True))
    props["bathDrip"] = drip_frames[0]
    manifest["views"].append({"name": "vBathDrip", "loops": [drip_frames]})

    # 15. In-sink wetting cloth/towel & filling pot animations (Views 41 & 42)
    def _load_sink_pair(dry_name, wet_name, size):
        d_im = Image.open(os.path.join(ITEM_DIR, dry_name)).convert("RGBA")
        w_im = Image.open(os.path.join(ITEM_DIR, wet_name)).convert("RGBA")
        d_rs = d_im.resize(size, Image.Resampling.LANCZOS)
        w_rs = w_im.resize(size, Image.Resampling.LANCZOS)
        for img_s in (d_rs, w_rs):
            px = img_s.load()
            for yy in range(size[1]):
                for xx in range(size[0]):
                    r, g, b, a = px[xx, yy]
                    px[xx, yy] = (r, g, b, 255 if a >= 110 else 0)
        return d_rs, w_rs

    sink_cloth_dry, sink_cloth_wet = _load_sink_pair("item_kitchen_cloth.png", "item_wet_cloth.png", (26, 16))
    sink_towel_dry, sink_towel_wet = _load_sink_pair("item_bathroom_towel.png", "item_wet_towel.png", (26, 16))
    sink_pot_empty, sink_pot_full = _load_sink_pair("item_metal_pot.png", "item_pot_with_water.png", (28, 18))

    # Measure the elliptical open water cavity on the resized (28x18) pot sprite
    _pot_water_mask = np.zeros((18, 28), dtype=bool)
    _pe_arr = np.array(sink_pot_empty, dtype=np.int16)
    _pf_arr = np.array(sink_pot_full, dtype=np.int16)
    for _yy in range(1, 11):
        for _xx in range(4, 24):
            if _pf_arr[_yy, _xx, 3] > 0 and _pe_arr[_yy, _xx, 3] > 0:
                _b_gain = _pf_arr[_yy, _xx, 2] - _pe_arr[_yy, _xx, 2]
                _g_gain = _pf_arr[_yy, _xx, 1] - _pe_arr[_yy, _xx, 1]
                _lum_gain = (int(_pf_arr[_yy, _xx, 0]) + int(_pf_arr[_yy, _xx, 1]) + int(_pf_arr[_yy, _xx, 2])) - (
                    int(_pe_arr[_yy, _xx, 0]) + int(_pe_arr[_yy, _xx, 1]) + int(_pe_arr[_yy, _xx, 2])
                )
                if (_b_gain > 22 and _g_gain > 12) or _lum_gain > 70:
                    _pot_water_mask[_yy, _xx] = True
    # Fallback cavity ellipse if sprite diff was too sparse
    if int(_pot_water_mask.sum()) < 18:
        for _yy in range(2, 9):
            for _xx in range(6, 22):
                if ((_xx - 13.5) / 7.5) ** 2 + ((_yy - 5.2) / 2.9) ** 2 <= 1.0:
                    _pot_water_mask[_yy, _xx] = True
    _wm_ys = np.where(_pot_water_mask)[0]
    _wm_y_top = int(_wm_ys.min())
    _wm_y_bot = int(_wm_ys.max())

    def draw_sink_action_frame(item_kind, frame_idx, canvas_h, spout_y, item_y):
        im = Image.new("RGBA", (36, canvas_h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(im)
        stream_cx = 17  # aligns x=16..19 to spout nozzle center
        shift = (2 * frame_idx) % 6

        if item_kind in (0, 1):
            dry_s = sink_cloth_dry if item_kind == 0 else sink_towel_dry
            wet_s = sink_cloth_wet if item_kind == 0 else sink_towel_wet
            iw, ih = dry_s.size
            ix = (36 - iw) // 2
            iy = item_y
            # Subtle dark basin contact shadow beneath cloth/towel
            sd.ellipse([ix + 1, iy + ih - 4, ix + iw - 2, iy + ih], fill=(10, 16, 24, 115))
            # Ripples around the cloth on the basin floor
            r_out = (11, 13, 14, 12, 14, 15)[frame_idx]
            sd.arc([17 - r_out, iy + 3, 18 + r_out, iy + ih + 1], start=195, end=345, fill=(170, 232, 255, 130))
            if frame_idx >= 2:
                sd.arc([17 - r_out - 1, iy + 4, 18 + r_out + 1, iy + ih + 2], start=10, end=170, fill=(140, 218, 255, 110))

            # Radial spreading wetness mask centered under the stream impact
            radius = (2.5, 6.0, 9.5, 13.0, 16.5, 99.0)[frame_idx]
            cx_loc = iw * 0.5
            cy_loc = 5.5
            d_arr = np.array(dry_s, dtype=np.uint8)
            blended = d_arr.copy()
            for yy in range(ih):
                for xx in range(iw):
                    if d_arr[yy, xx, 3] == 0:
                        continue
                    dist = math.hypot((xx - cx_loc) * 0.9, (yy - cy_loc) * 1.15)
                    r, g, b, a = int(d_arr[yy, xx, 0]), int(d_arr[yy, xx, 1]), int(d_arr[yy, xx, 2]), int(d_arr[yy, xx, 3])
                    if dist <= radius or frame_idx == 5:
                        # Cool drenched saturation tint matched to wet_cloth (blue-slate) / wet_towel (plum-coral)
                        if item_kind == 0:
                            nr = max(0, int(r * 0.50 + 22))
                            ng = max(0, int(g * 0.64 + 34))
                            nb = min(255, int(b * 0.78 + 56))
                        else:
                            nr = max(0, int(r * 0.64))
                            ng = max(0, int(g * 0.52 + 8))
                            nb = min(255, int(b * 0.78 + 38))
                        if frame_idx < 5 and dist >= radius - 1.8:
                            # Darker wet leading rim so the spreading soak line reads crisply
                            nr, ng, nb = int(nr * 0.78), int(ng * 0.80), int(nb * 0.86)
                        blended[yy, xx] = (nr, ng, nb, a)
            im.alpha_composite(Image.fromarray(blended, "RGBA"), dest=(ix, iy))

            impact_y = iy + 6
            # Draw stream from spout down to top impact point on the cloth
            sd.rectangle([stream_cx - 1, spout_y, stream_cx + 2, impact_y], fill=(116, 212, 255, 198))
            sd.rectangle([stream_cx, spout_y, stream_cx + 1, impact_y], fill=(224, 248, 255, 240))
            for sy in range(spout_y + shift, impact_y, 6):
                sd.line([(stream_cx, sy), (stream_cx + 1, min(impact_y, sy + 1))], fill=(255, 255, 255, 252))
            # Subtle translucent splash crown & bouncing droplets so wet fabric folds stay visible
            crown_r = (2, 3, 3, 4, 3, 3)[frame_idx]
            sd.ellipse([stream_cx - crown_r, impact_y - 1, stream_cx + 1 + crown_r, impact_y + 1],
                       fill=(212, 246, 255, 175), outline=(255, 255, 255, 215))
            drop_sets = [
                [(12, impact_y - 3), (23, impact_y - 2), (10, impact_y + 1), (25, impact_y + 2)],
                [(11, impact_y - 5), (24, impact_y - 4), (13, impact_y - 1), (22, impact_y + 1)],
                [(10, impact_y - 3), (25, impact_y - 3), (14, impact_y - 5), (21, impact_y - 1)],
                [(12, impact_y - 6), (23, impact_y - 5), (9, impact_y - 2), (26, impact_y)],
                [(11, impact_y - 4), (24, impact_y - 2), (15, impact_y - 6), (20, impact_y - 4)],
                [(13, impact_y - 5), (22, impact_y - 4), (10, impact_y - 1), (25, impact_y - 1)],
            ][frame_idx]
            for dx, dy in drop_sets:
                if 0 <= dx < 36 and 0 <= dy < canvas_h:
                    sd.point([(dx, dy)], fill=(246, 253, 255, 245))
                    if dy + 1 < canvas_h and (dx + frame_idx) % 2 == 0:
                        sd.point([(dx, dy + 1)], fill=(120, 214, 255, 175))
            # Hanging cold water drips along bottom edge once saturated
            if frame_idx >= 4:
                drip_ys = [iy + ih - 2, iy + ih - 1]
                for dx_d in (ix + 7, ix + 13, ix + 19):
                    if 0 <= dx_d < 36:
                        for dy_d in drip_ys:
                            if 0 <= dy_d < canvas_h:
                                sd.point([(dx_d, dy_d)], fill=(182, 234, 255, 235))
                        if frame_idx == 5 and iy + ih < canvas_h:
                            sd.point([(dx_d, iy + ih)], fill=(238, 252, 255, 245))
            # Extra sheen beads on final drenched frame
            if frame_idx == 5:
                sd.point([(ix + 8, iy + 5), (ix + 16, iy + 8), (ix + 11, iy + 11), (ix + 18, iy + 4)], fill=(235, 252, 255, 245))
        else:
            # Metal pot filling inside its open elliptical mouth (stream never bleeds on front wall)
            iw, ih = sink_pot_empty.size
            ix = (36 - iw) // 2
            iy = item_y
            sd.ellipse([ix + 2, iy + ih - 4, ix + iw - 3, iy + ih], fill=(10, 14, 22, 130))

            fill_frac = (0.0, 0.25, 0.50, 0.75, 0.95, 1.0)[frame_idx]
            pot_arr = _pe_arr.copy() if frame_idx < 5 else _pf_arr.copy()
            water_row = int(round(_wm_y_bot - fill_frac * (_wm_y_bot - _wm_y_top)))
            if 0 < frame_idx < 5:
                for yy in range(_wm_y_top, _wm_y_bot + 1):
                    if yy >= water_row:
                        for xx in range(28):
                            if _pot_water_mask[yy, xx]:
                                if yy == water_row:
                                    # Churning icy-cyan/white meniscus line
                                    pot_arr[yy, xx] = (196, 244, 255, 255) if (xx + frame_idx) % 3 else (248, 254, 255, 255)
                                else:
                                    pot_arr[yy, xx] = _pf_arr[yy, xx]
            im.alpha_composite(Image.fromarray(pot_arr.astype(np.uint8), "RGBA"), dest=(ix, iy))

            # Stream stops strictly inside the pot mouth at the current water surface
            surf_y = iy + (_wm_y_bot if frame_idx == 0 else max(_wm_y_top + 1, water_row))
            surf_y = min(surf_y, iy + 8)
            sd.rectangle([stream_cx - 1, spout_y, stream_cx + 2, surf_y], fill=(116, 212, 255, 200))
            sd.rectangle([stream_cx, spout_y, stream_cx + 1, surf_y], fill=(224, 248, 255, 242))
            for sy in range(spout_y + shift, surf_y, 6):
                sd.line([(stream_cx, sy), (stream_cx + 1, min(surf_y, sy + 1))], fill=(255, 255, 255, 252))

            # Slim translucent splash foam right inside the pot rim so rising water stays crisp
            foam_r = (1, 2, 3, 3, 3, 2)[frame_idx]
            sd.ellipse([stream_cx - foam_r, surf_y - 1, stream_cx + 1 + foam_r, surf_y + 1],
                       fill=(220, 248, 255, 190), outline=(255, 255, 255, 225))
            # Cold spray droplets hopping over the pot rim
            pot_drops = [
                [(15, surf_y - 2), (21, surf_y - 2)],
                [(13, surf_y - 4), (22, surf_y - 3), (17, surf_y - 5)],
                [(12, surf_y - 3), (23, surf_y - 4), (15, surf_y - 6)],
                [(11, surf_y - 4), (24, surf_y - 3), (19, surf_y - 5)],
                [(12, surf_y - 5), (23, surf_y - 5), (14, surf_y - 2), (22, surf_y - 2)],
                [(11, surf_y - 4), (24, surf_y - 4), (16, surf_y - 6), (20, surf_y - 2)],
            ][frame_idx]
            for dx, dy in pot_drops:
                if 0 <= dx < 36 and 0 <= dy < canvas_h:
                    sd.point([(dx, dy)], fill=(246, 253, 255, 245))
            if frame_idx == 5:
                # Subtle brimming sparkle inside rim
                sd.point([(ix + 9, iy + 5), (ix + 19, iy + 4)], fill=(255, 255, 255, 255))

        return im

    _sink_names = ("cloth", "towel", "pot")
    k_sink_loops = []
    for _ki, _kn in enumerate(_sink_names):
        _iy = 24 if _ki in (0, 1) else 21
        k_sink_loops.append([
            add_spr(f"fx_kitchen_sink_{_kn}_{_fr}.png", draw_sink_action_frame(_ki, _fr, 42, 2, _iy), is_prop=True)
            for _fr in range(6)
        ])
    props["kitchenSinkAction"] = k_sink_loops[0][0]
    manifest["views"].append({"name": "vKitchenSinkAction", "loops": k_sink_loops})

    b_sink_loops = []
    for _bi, _bn in enumerate(_sink_names):
        _iy = 12 if _bi in (0, 1) else 10
        b_sink_loops.append([
            add_spr(f"fx_bath_sink_{_bn}_{_fr}.png", draw_sink_action_frame(_bi, _fr, 30, 7, _iy), is_prop=True)
            for _fr in range(6)
        ])
    props["bathSinkAction"] = b_sink_loops[0][0]
    manifest["views"].append({"name": "vBathSinkAction", "loops": b_sink_loops})

    # 16. Living Room red-handled screwdriver prop matching item_screwdriver.png (28x12 over erased wrench patch)
    scr_im = Image.open(os.path.join(SPR_DIR, "patch_living_no_tool.png")).convert("RGBA").copy()
    scd = ImageDraw.Draw(scr_im)
    # Soft warm contact shadow on the wooden coffee table under blade & handle
    scd.line([(3, 5), (14, 8)], fill=(72, 38, 20, 145), width=2)
    scd.line([(14, 9), (24, 10)], fill=(64, 32, 16, 155), width=2)
    # Silver flathead shaft & bevel tip pointing upper-left (1,3) -> (13,6)
    ol_s = (32, 22, 24, 255)
    scd.line([(1, 3), (13, 6)], fill=ol_s, width=3)
    scd.line([(2, 3), (13, 6)], fill=(166, 180, 198, 255), width=1)
    scd.line([(3, 3), (12, 5)], fill=(236, 244, 255, 255), width=1)
    # Flathead tip bevel + shiny glint
    scd.point([(1, 3), (2, 4)], fill=(214, 224, 236, 255))
    scd.point([(1, 2), (2, 2)], fill=ol_s)
    # Silver collar ferrule joining shaft & handle
    scd.line([(13, 5), (13, 7)], fill=ol_s, width=1)
    scd.point([(13, 5)], fill=(236, 244, 255, 255))
    scd.point([(13, 6)], fill=(154, 168, 186, 255))
    # Chunky ribbed crimson-red handle on lower-right (14..25, 5..10) matching item_screwdriver.png
    ol_r = (44, 14, 18, 255)
    handle_poly = [(14, 5), (16, 4), (24, 6), (25, 8), (24, 10), (22, 10), (14, 8)]
    scd.polygon(handle_poly, fill=(204, 36, 48, 255), outline=ol_r)
    # Top glossy crimson-pink highlight strip
    scd.line([(15, 5), (23, 7)], fill=(252, 114, 122, 255), width=1)
    # Bottom deep shaded rim
    scd.line([(15, 8), (23, 9)], fill=(128, 18, 26, 255), width=1)
    # Ribbed grip flutes echoing the inventory icon
    for rx, ry in [(17, 6), (19, 7), (21, 7), (23, 8)]:
        scd.point([(rx, ry)], fill=(116, 16, 24, 255))
    props["livingScrewdriver"] = add_spr("prop_living_screwdriver.png", scr_im, alpha=True, is_prop=True)

    # 17. Lighting-matched Kitchen wall outlet variants 1..4 (appended to preserve sprite IDs 1..535)
    outlet_palettes = [
        # 1: kitchen_night
        ((118, 102, 106, 255), (134, 118, 124, 255), (92, 78, 84, 255), (62, 50, 56, 255), (42, 32, 38, 255), (32, 22, 28, 95)),
        # 2: kitchen_afternoon
        ((216, 204, 166, 255), (232, 222, 184, 255), (182, 170, 138, 255), (126, 114, 90, 255), (90, 78, 60, 255), (88, 72, 50, 85)),
        # 3: kitchen_overdrive
        ((204, 104, 66, 255), (224, 124, 82, 255), (162, 74, 46, 255), (108, 44, 28, 255), (76, 26, 18, 255), (68, 20, 14, 105)),
        # 4: kitchen_soot_morning
        ((158, 140, 116, 255), (174, 156, 132, 255), (128, 112, 92, 255), (88, 74, 60, 255), (62, 50, 40, 255), (50, 40, 32, 95)),
    ]
    for _oi, _pal in enumerate(outlet_palettes, start=1):
        props[f"wallOutlet{_oi}"] = add_spr(f"prop_wall_outlet_{_oi}.png", draw_wall_outlet(*_pal), is_prop=True)

    # 18. Act 2 Adria wall-drilling animation (appended to preserve sprites 1..539 & views 1..42)
    def draw_adria_drill(frame):
        """Back/up view of bald Adria (28x56) holding a jittering yellow/black corded power drill."""
        img = Image.new("RGBA", (28, 56), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ol = (26, 18, 22, 255)
        skin_hi = (244, 204, 170, 255)
        skin = (224, 174, 138, 255)
        skin_mid = (204, 152, 118, 255)
        skin_sh = (176, 126, 94, 255)
        shirt_hi = (48, 52, 62, 255)
        shirt = (30, 33, 40, 255)
        shirt_sh = (19, 21, 27, 255)
        wristband = (64, 206, 82, 255)
        wrist_hi = (128, 240, 140, 255)
        hoop_col = (220, 228, 238, 255)
        hoop_sh = (138, 148, 164, 255)
        shorts_hi = (148, 140, 104, 255)
        shorts = (124, 116, 84, 255)
        shorts_sh = (90, 82, 58, 255)
        shoe_hi = (88, 68, 62, 255)
        shoes = (58, 44, 40, 255)
        sole = (212, 206, 196, 255)
        drill_y = (238, 192, 42, 255)
        drill_y_hi = (255, 228, 104, 255)
        drill_blk = (42, 44, 52, 255)
        steel = (196, 206, 220, 255)
        steel_hi = (242, 248, 255, 255)

        jx = [0, 1, 0, -1][frame % 4]
        jy = [0, -1, 1, 0][frame % 4]

        # Grounded contact shadow
        d.ellipse([4, 49, 24, 55], fill=(10, 6, 8, 48))
        d.ellipse([7, 50, 21, 54], fill=(8, 4, 6, 78))

        # Calves & sneakers (slightly braced wide stance)
        d.rounded_rectangle([8, 38, 12, 49], radius=1, fill=skin, outline=ol)
        d.line([(9, 39), (9, 47)], fill=skin_hi)
        d.rounded_rectangle([15, 38, 19, 49], radius=1, fill=skin_mid, outline=ol)
        d.line([(18, 39), (18, 47)], fill=skin_sh)
        d.rounded_rectangle([7, 48, 13, 52], radius=1, fill=shoes, outline=ol)
        d.line([(8, 49), (11, 49)], fill=shoe_hi)
        d.line([(8, 51), (12, 51)], fill=sole)
        d.rounded_rectangle([14, 48, 20, 52], radius=1, fill=shoes, outline=ol)
        d.line([(15, 49), (18, 49)], fill=shoe_hi)
        d.line([(15, 51), (19, 51)], fill=sole)

        # Olive-khaki shorts
        d.rounded_rectangle([7, 30, 20, 40], radius=2, fill=shorts, outline=ol)
        d.line([(8, 31), (8, 38)], fill=shorts_hi)
        d.rectangle([16, 31, 19, 39], fill=shorts_sh)
        d.line([(13, 34), (13, 39)], fill=ol)
        d.line([(8, 31), (19, 31)], fill=shorts_sh)

        # Back torso (black tee) with subtle shoulder recoil from drilling
        d.polygon([(7, 18 + (jy if jy > 0 else 0)), (20, 18), (21, 31), (6, 31)], fill=shirt, outline=ol)
        d.line([(7, 19), (7, 30)], fill=shirt_hi)
        d.rectangle([16, 19, 19, 30], fill=shirt_sh)
        d.line([(9, 29), (18, 29)], fill=shirt_sh)

        # Left arm bracing slightly outward/up
        d.rounded_rectangle([3, 19, 7, 25], radius=1, fill=shirt, outline=ol)
        d.line([(4, 20), (4, 24)], fill=shirt_hi)
        d.rounded_rectangle([3, 24, 6, 30], radius=1, fill=skin, outline=ol)
        d.line([(4, 25), (4, 29)], fill=skin_hi)

        # Hanging black power cord swaying gently from drill handle down right side
        cord_sw = [0, 1, 0, -1][frame % 4]
        cord_pts = [
            (24 + jx, 19 + jy),
            (25 + cord_sw, 26),
            (24, 33),
            (26 - cord_sw, 40),
            (25, 48),
        ]
        d.line(cord_pts, fill=(24, 22, 26, 255), width=1)

        # Raised right arm (viewer's RIGHT in back view) with green wristband gripping drill
        d.rounded_rectangle([19, 17, 24, 23], radius=1, fill=shirt_sh, outline=ol)
        d.rounded_rectangle([20, 11 + jy, 24, 19], radius=1, fill=skin_mid, outline=ol)
        d.line([(20, 15 + jy), (24, 15 + jy)], fill=wristband)
        d.point([(21, 15 + jy)], fill=wrist_hi)
        # Hand wrapping drill grip
        d.rounded_rectangle([21 + jx, 10 + jy, 25 + jx, 14 + jy], radius=1, fill=skin, outline=ol)

        # Yellow & black corded power drill pointing up toward wall frame
        bx, by = 22 + jx, 6 + jy
        # Pistol grip handle
        d.rectangle([bx, by + 4, bx + 2, by + 11], fill=drill_blk, outline=ol)
        # Motor body (yellow housing + black vents)
        d.rounded_rectangle([bx - 2, by, bx + 4, by + 6], radius=1, fill=drill_y, outline=ol)
        d.line([(bx - 1, by + 1), (bx + 2, by + 1)], fill=drill_y_hi)
        d.point([(bx + 2, by + 3), (bx + 2, by + 4)], fill=drill_blk)
        # Black chuck + spinning steel bit
        d.rectangle([bx, by - 2, bx + 2, by], fill=drill_blk, outline=ol)
        d.line([(bx + 1, by - 5), (bx + 1, by - 2)], fill=steel, width=1)
        if frame % 2 == 0:
            d.point([(bx + 1, by - 4)], fill=steel_hi)
        else:
            d.point([(bx + 1, by - 5)], fill=steel_hi)

        # Drifting white plaster dust puffs near drill tip
        puff_sets = [
            [(bx - 1, by - 5, 220), (bx + 4, by - 4, 190), (bx + 3, by - 2, 130)],
            [(bx - 2, by - 4, 210), (bx + 3, by - 6, 230), (bx + 5, by - 1, 120)],
            [(bx - 3, by - 3, 180), (bx + 2, by - 5, 200), (bx + 4, by + 1, 140), (bx - 1, by - 6, 160)],
            [(bx - 1, by - 3, 190), (bx + 4, by - 3, 210), (bx + 2, by - 6, 150)],
        ]
        for px, py, pa in puff_sets[frame % 4]:
            if 0 <= px < 28 and 0 <= py < 56:
                d.point([(px, py)], fill=(244, 238, 228, pa))
                if px + 1 < 28 and pa >= 200:
                    d.point([(px + 1, py)], fill=(224, 218, 208, pa - 70))

        # Bald rounded head (back view) + twin silver hoop earrings on left ear (viewer's LEFT)
        d.rounded_rectangle([7, 4, 20, 18], radius=4, fill=skin, outline=ol)
        d.rectangle([17, 7, 19, 15], fill=skin_mid)
        d.line([(18, 9), (18, 14)], fill=skin_sh)
        d.rectangle([10, 5, 14, 6], fill=skin_hi)
        d.point([(9, 6), (10, 7), (15, 6)], fill=skin_hi)
        d.rectangle([8, 14, 19, 17], fill=skin_sh)
        # Ears
        d.rounded_rectangle([6, 10, 8, 13], radius=1, fill=skin, outline=ol)
        d.rounded_rectangle([19, 10, 21, 13], radius=1, fill=skin_mid, outline=ol)
        # Twin silver hoops on anatomical left ear (viewer's LEFT in back view)
        d.point([(6, 12), (6, 14)], fill=hoop_col)
        d.point([(6, 13)], fill=hoop_sh)

        return img

    drill_frames = [
        add_spr(f"adria_drill_{_df}.png", draw_adria_drill(_df), is_char=True)
        for _df in range(4)
    ]
    manifest["views"].append({"name": "vAdriaDrill", "loops": [drill_frames]})

    manifest["props"] = props

    # Rooms definition for AgsProjectSync.cs
    manifest["rooms"] = [
        {
            "number": 1, "name": "Language Select", "showPlayer": False,
            "bgs": ["art/backgrounds/bg_language.png", "art/backgrounds/bg_main_menu.png"],
            "walk": "art/masks/lang_walk.png", "walkbehind": "art/masks/lang_walkbehind.png",
            "hotspots": "art/masks/lang_hotspots.png", "regions": "art/masks/lang_regions.png",
            "hotspotDefs": [],
            "objects": [
                {"name": "oMenuAirfryer", "x": 22, "y": 244, "sprite": props["menuAirfryer"], "visible": False, "clickable": False},
            ],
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
            "walkBehindBaselines": {"1": 128, "2": 128},
            "hotspots": "art/masks/kitchen_hotspots.png", "regions": "art/masks/kitchen_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hHallwayDoor", "walkX": 416, "walkY": 98},
                {"id": 2, "name": "hTerraceDoor", "walkX": 78, "walkY": 158},
                {"id": 3, "name": "hWoodTable", "walkX": 170, "walkY": 140},
                {"id": 4, "name": "hAirfryer", "walkX": 172, "walkY": 140},
                {"id": 5, "name": "hSinkCounter", "walkX": 332, "walkY": 160},
                {"id": 6, "name": "hFreezer", "walkX": 265, "walkY": 136},
                {"id": 7, "name": "hFaucet", "walkX": 336, "walkY": 162},
                {"id": 8, "name": "hStove", "walkX": 328, "walkY": 154},
                {"id": 9, "name": "hOven", "walkX": 298, "walkY": 138},
                {"id": 10, "name": "hWallShelves", "walkX": 170, "walkY": 138},
                {"id": 11, "name": "hKitchenCloth", "walkX": 332, "walkY": 160},
            ],
            "objects": [
                {"name": "oAirfryer", "x": 166, "y": 60, "sprite": props["af_off"], "visible": True, "clickable": True},
                {"name": "oManual", "x": 136, "y": 59, "sprite": props["manualProp"], "visible": True, "clickable": True},
                {"name": "oCable", "x": 193, "y": 78, "sprite": props["cableUnplugged"], "visible": True, "clickable": True},
                {"name": "oCockroach", "x": 240, "y": 168, "sprite": props["cockroach"], "visible": False, "clickable": True},
                {"name": "oScorchMarks", "x": 54, "y": 152, "sprite": props["scorchMarks"], "visible": False, "clickable": False},
                {"name": "oRedHotLatch", "x": 399, "y": 63, "sprite": props["redHotLatch"], "visible": False, "clickable": False},
                {"name": "oSteamCloud", "x": 134, "y": 98, "sprite": props["steamCloud"], "visible": False, "clickable": False},
                {"name": "oCroquettesPlate", "x": 200, "y": 58, "sprite": props["croquettesProp"], "visible": False, "clickable": True},
                {"name": "oFlyingManual", "x": 240, "y": 60, "sprite": props["flyingManual"], "visible": False, "clickable": False},
                {"name": "oPatchNoCloth", "x": 404, "y": 186, "sprite": props["patchNoCloth0"], "visible": False, "clickable": False},
                {"name": "oPatchNoPot", "x": 361, "y": 97, "sprite": props["patchNoPot0"], "visible": False, "clickable": False},
                {"name": "oPatchNoPotWall", "x": 361, "y": 79, "sprite": props["patchNoPotWall0"], "visible": False, "clickable": False},
                {"name": "oDoorTerraceOpen", "x": 14, "y": 162, "sprite": props["doorKitchenTerraceOpen0"], "visible": False, "clickable": False},
                {"name": "oDoorHallwayClosed", "x": 394, "y": 118, "sprite": props["doorKitchenHallClosed0"], "visible": False, "clickable": False},
                {"name": "oWallOutlet", "x": 233, "y": 52, "sprite": props["wallOutlet"], "visible": True, "clickable": True},
                {"name": "oFreezerOpen", "x": 246, "y": 36, "sprite": props["freezerOpen0"], "visible": False, "clickable": False},
                {"name": "oFreezerBroth", "x": 250, "y": 16, "sprite": props["freezerBroth"], "visible": False, "clickable": True},
                {"name": "oFreezerPeas", "x": 269, "y": 16, "sprite": props["freezerPeas"], "visible": False, "clickable": True},
                {"name": "oFreezerCroquettes", "x": 252, "y": 31, "sprite": props["freezerCroquettes"], "visible": False, "clickable": True},
                {"name": "oFaucetWater", "x": 428, "y": 148, "sprite": props["faucetWater0"], "visible": False, "clickable": False},
                {"name": "oConvectionVortex", "x": 84, "y": 104, "sprite": props["convectionVortex0"], "visible": False, "clickable": False},
                {"name": "oVortexPage1", "x": 200, "y": 76, "sprite": props["vortexPage0"], "visible": False, "clickable": False},
                {"name": "oVortexPage2", "x": 160, "y": 64, "sprite": props["vortexPage0"], "visible": False, "clickable": False},
                {"name": "oElectricSparks", "x": 150, "y": 74, "sprite": props["electricSparks0"], "visible": False, "clickable": False},
                {"name": "oHeatVignette", "x": 0, "y": 187, "sprite": props["heatVignette"], "visible": False, "clickable": False},
                {"name": "oKitchenCurtain", "x": 103, "y": 110, "sprite": props["kitchenCurtain"], "visible": False, "clickable": False},
                {"name": "oShelfMugs", "x": 144, "y": 28, "sprite": props["shelfMugs"], "visible": False, "clickable": False},
                {"name": "oAirfryerHeat", "x": 163, "y": 33, "sprite": props["airfryerHeat"], "visible": False, "clickable": False},
                {"name": "oMicrowaveLed", "x": 357, "y": 43, "sprite": props["microwaveLed"], "visible": True, "clickable": False},
                {"name": "oSinkAction", "x": 422, "y": 148, "sprite": props["kitchenSinkAction"], "visible": False, "clickable": False},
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
            "objects": [
                {"name": "oDoorBathClosed", "x": 29, "y": 187, "sprite": props["doorHallBathClosed0"], "visible": True, "clickable": False},
                {"name": "oDoorKitchenClosed", "x": 164, "y": 163, "sprite": props["doorHallKitchenClosed0"], "visible": False, "clickable": False},
                {"name": "oDoorEliottOpen", "x": 272, "y": 163, "sprite": props["doorHallEliottOpen0"], "visible": False, "clickable": False},
                {"name": "oHallwayClock", "x": 284, "y": 15, "sprite": props["hallwayClock0"], "visible": True, "clickable": False},
                {"name": "oHallwayConsoleLed", "x": 371, "y": 92, "sprite": props["hallwayLed"], "visible": True, "clickable": False},
                {"name": "oHallwayRedBleed", "x": 160, "y": 164, "sprite": props["hallwayBleed"], "visible": False, "clickable": False},
            ],
        },
        {
            "number": 5, "name": "Terrace", "showPlayer": True,
            "bgs": [
                "art/backgrounds/terrace_night.png",
                "art/backgrounds/terrace_morning.png",
            ],
            "walk": "art/masks/terrace_walk.png", "walkbehind": "art/masks/terrace_walkbehind.png",
            "walkBehindBaselines": {"1": 144, "2": 186, "3": 5},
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
                {"name": "oTerraceAirfryer", "x": 273, "y": 97, "sprite": props["af_off"], "visible": False, "clickable": True},
                {"name": "oTrashLed", "x": 38, "y": 134, "sprite": props["trashLed"], "visible": False, "clickable": False},
                {"name": "oSobrassadaPlate", "x": 276, "y": 96, "sprite": props["sobrassadaProp"], "visible": False, "clickable": True},
                {"name": "oDoorSlidingClosed", "x": 432, "y": 187, "sprite": props["doorTerraceSlidingClosed0"], "visible": True, "clickable": False},
                {"name": "oTerraceStars", "x": 0, "y": 35, "sprite": props["terraceStars0"], "visible": False, "clickable": False},
                {"name": "oTerraceBirds", "x": 80, "y": 18, "sprite": props["terraceBirds0"], "visible": False, "clickable": False},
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
                {"name": "oPatchNoToys", "x": 230, "y": 138, "sprite": props["patchNoToys"], "visible": False, "clickable": False},
                {"name": "oDoorHallwayOpen", "x": 32, "y": 187, "sprite": props["doorBedroomHallOpen"], "visible": False, "clickable": False},
                {"name": "oBedroomMotes", "x": 350, "y": 120, "sprite": props["bedroomMotes"], "visible": True, "clickable": False},
            ],
        },
        {
            "number": 7, "name": "Living Room", "showPlayer": True,
            "bgs": ["art/backgrounds/living_room_day.png"],
            "walk": "art/masks/living_walk.png", "walkbehind": "art/masks/living_walkbehind.png",
            "walkBehindBaselines": {"1": 181},
            "hotspots": "art/masks/living_hotspots.png", "regions": "art/masks/living_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hTvCrt", "walkX": 362, "walkY": 156},
                {"id": 2, "name": "hVhsPlayer", "walkX": 366, "walkY": 158},
                {"id": 3, "name": "hVhsTapes", "walkX": 376, "walkY": 164},
                {"id": 4, "name": "hToolbox", "walkX": 292, "walkY": 160},
                {"id": 5, "name": "hBookshelves", "walkX": 230, "walkY": 140},
                {"id": 6, "name": "hCrookedFrame", "walkX": 306, "walkY": 146},
                {"id": 7, "name": "hHallwayDoor", "walkX": 196, "walkY": 164},
                {"id": 8, "name": "hSofa", "walkX": 194, "walkY": 168},
            ],
            "objects": [
                {"name": "oPatchNoTool", "x": 220, "y": 146, "sprite": props["livingScrewdriver"], "visible": True, "clickable": False},
                {"name": "oTvStatic", "x": 380, "y": 92, "sprite": props["tvStatic0"], "visible": False, "clickable": False},
                {"name": "oFrameStraight", "x": 272, "y": 70, "sprite": props["frameStraight"], "visible": False, "clickable": False},
                {"name": "oTvGlow", "x": 300, "y": 176, "sprite": props["tvGlowBlue"], "visible": False, "clickable": False},
                {"name": "oVcrLed", "x": 386, "y": 118, "sprite": props["vcrLed"], "visible": True, "clickable": False},
            ],
        },
        {
            "number": 8, "name": "Bathroom", "showPlayer": True,
            "bgs": ["art/backgrounds/bathroom_day.png"],
            "walk": "art/masks/bathroom_walk.png", "walkbehind": "art/masks/bathroom_walkbehind.png",
            "walkBehindBaselines": {"1": 186},
            "hotspots": "art/masks/bathroom_hotspots.png", "regions": "art/masks/bathroom_regions.png",
            "hotspotDefs": [
                {"id": 1, "name": "hMirror", "walkX": 122, "walkY": 162},
                {"id": 2, "name": "hMedicineCabinet", "walkX": 128, "walkY": 156},
                {"id": 3, "name": "hSinkFaucet", "walkX": 122, "walkY": 166},
                {"id": 4, "name": "hTowelBar", "walkX": 228, "walkY": 158},
                {"id": 5, "name": "hCleaningBucket", "walkX": 288, "walkY": 174},
                {"id": 6, "name": "hHallwayDoor", "walkX": 398, "walkY": 174},
                {"id": 7, "name": "hSlipperSpot", "walkX": 146, "walkY": 166},
                {"id": 8, "name": "hWashingMachine", "walkX": 344, "walkY": 174},
            ],
            "objects": [
                {"name": "oPatchNoTowel", "x": 196, "y": 128, "sprite": props["patchNoTowel"], "visible": False, "clickable": False},
                {"name": "oSlipper", "x": 132, "y": 160, "sprite": props["slipperProp"], "visible": True, "clickable": True},
                {"name": "oDoorHallwayOpen", "x": 414, "y": 187, "sprite": props["doorBathHallOpen"], "visible": False, "clickable": False},
                {"name": "oBathDrip", "x": 64, "y": 102, "sprite": props["bathDrip"], "visible": True, "clickable": False},
                {"name": "oBathSinkAction", "x": 51, "y": 118, "sprite": props["bathSinkAction"], "visible": False, "clickable": False},
            ],
        },
        {
            "number": 9, "name": "Credits", "showPlayer": False,
            "bgs": ["art/backgrounds/bg_credits.png"],
            "walk": "art/masks/credits_walk.png", "walkbehind": "art/masks/credits_walkbehind.png",
            "hotspots": "art/masks/credits_hotspots.png", "regions": "art/masks/credits_regions.png",
            "hotspotDefs": [], "objects": [],
        },
        {
            "number": 10, "name": "Chapter Card", "showPlayer": False,
            "bgs": [
                "art/backgrounds/bg_chapter_0.png",
                "art/backgrounds/bg_chapter_1.png",
                "art/backgrounds/bg_chapter_2.png",
                "art/backgrounds/bg_chapter_3.png",
                "art/backgrounds/bg_chapter_4.png",
            ],
            "walk": "art/masks/chapter_walk.png", "walkbehind": "art/masks/chapter_walkbehind.png",
            "hotspots": "art/masks/chapter_hotspots.png", "regions": "art/masks/chapter_regions.png",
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
        f"#define SPR_CURSOR_POINTER {manifest['ui']['cursorPointer']}",
        f"#define SPR_PORTRAIT_ADRIA_ON {manifest['ui']['portraitAdriaOn']}",
        f"#define SPR_PORTRAIT_ADRIA_OFF {manifest['ui']['portraitAdriaOff']}",
        f"#define SPR_PORTRAIT_ELIOTT_ON {manifest['ui']['portraitEliottOn']}",
        f"#define SPR_PORTRAIT_ELIOTT_OFF {manifest['ui']['portraitEliottOff']}",
        f"#define SPR_BTN_VERB_IDLE {manifest['ui']['btnVerbIdle']}",
        f"#define SPR_BTN_VERB_HOVER {manifest['ui']['btnVerbHover']}",
        f"#define SPR_BTN_VERB_ACTIVE {manifest['ui']['btnVerbActive']}",
        f"#define SPR_PATCH_NO_CLOTH_0 {manifest['props']['patchNoCloth0']}",
        f"#define SPR_PATCH_NO_CLOTH_1 {manifest['props']['patchNoCloth1']}",
        f"#define SPR_PATCH_NO_CLOTH_2 {manifest['props']['patchNoCloth2']}",
        f"#define SPR_PATCH_NO_CLOTH_3 {manifest['props']['patchNoCloth3']}",
        f"#define SPR_PATCH_NO_CLOTH_4 {manifest['props']['patchNoCloth4']}",
        f"#define SPR_PATCH_NO_POT_0 {manifest['props']['patchNoPot0']}",
        f"#define SPR_PATCH_NO_POT_1 {manifest['props']['patchNoPot1']}",
        f"#define SPR_PATCH_NO_POT_2 {manifest['props']['patchNoPot2']}",
        f"#define SPR_PATCH_NO_POT_3 {manifest['props']['patchNoPot3']}",
        f"#define SPR_PATCH_NO_POT_4 {manifest['props']['patchNoPot4']}",
        f"#define SPR_PATCH_NO_POT_WALL_0 {manifest['props']['patchNoPotWall0']}",
        f"#define SPR_PATCH_NO_POT_WALL_1 {manifest['props']['patchNoPotWall1']}",
        f"#define SPR_PATCH_NO_POT_WALL_2 {manifest['props']['patchNoPotWall2']}",
        f"#define SPR_PATCH_NO_POT_WALL_3 {manifest['props']['patchNoPotWall3']}",
        f"#define SPR_PATCH_NO_POT_WALL_4 {manifest['props']['patchNoPotWall4']}",
        f"#define SPR_DOOR_HALL_BATH_CLOSED_0 {manifest['props']['doorHallBathClosed0']}",
        f"#define SPR_DOOR_HALL_BATH_CLOSED_1 {manifest['props']['doorHallBathClosed1']}",
        f"#define SPR_DOOR_HALL_KITCHEN_CLOSED_0 {manifest['props']['doorHallKitchenClosed0']}",
        f"#define SPR_DOOR_HALL_KITCHEN_CLOSED_1 {manifest['props']['doorHallKitchenClosed1']}",
        f"#define SPR_DOOR_HALL_ELIOTT_OPEN_0 {manifest['props']['doorHallEliottOpen0']}",
        f"#define SPR_DOOR_HALL_ELIOTT_OPEN_1 {manifest['props']['doorHallEliottOpen1']}",
        f"#define SPR_DOOR_BEDROOM_HALL_OPEN {manifest['props']['doorBedroomHallOpen']}",
        f"#define SPR_DOOR_BATH_HALL_OPEN {manifest['props']['doorBathHallOpen']}",
        f"#define SPR_DOOR_KITCHEN_TERRACE_OPEN_0 {manifest['props']['doorKitchenTerraceOpen0']}",
        f"#define SPR_DOOR_KITCHEN_TERRACE_OPEN_1 {manifest['props']['doorKitchenTerraceOpen1']}",
        f"#define SPR_DOOR_KITCHEN_TERRACE_OPEN_2 {manifest['props']['doorKitchenTerraceOpen2']}",
        f"#define SPR_DOOR_KITCHEN_TERRACE_OPEN_3 {manifest['props']['doorKitchenTerraceOpen3']}",
        f"#define SPR_DOOR_KITCHEN_TERRACE_OPEN_4 {manifest['props']['doorKitchenTerraceOpen4']}",
        f"#define SPR_DOOR_KITCHEN_HALL_CLOSED_0 {manifest['props']['doorKitchenHallClosed0']}",
        f"#define SPR_DOOR_KITCHEN_HALL_CLOSED_1 {manifest['props']['doorKitchenHallClosed1']}",
        f"#define SPR_DOOR_KITCHEN_HALL_CLOSED_2 {manifest['props']['doorKitchenHallClosed2']}",
        f"#define SPR_DOOR_KITCHEN_HALL_CLOSED_3 {manifest['props']['doorKitchenHallClosed3']}",
        f"#define SPR_DOOR_KITCHEN_HALL_CLOSED_4 {manifest['props']['doorKitchenHallClosed4']}",
        f"#define SPR_DOOR_TERRACE_SLIDING_CLOSED_0 {manifest['props']['doorTerraceSlidingClosed0']}",
        f"#define SPR_DOOR_TERRACE_SLIDING_CLOSED_1 {manifest['props']['doorTerraceSlidingClosed1']}",
        f"#define SPR_CABLE_UNPLUGGED {manifest['props']['cableUnplugged']}",
        f"#define SPR_CABLE_PLUGGED {manifest['props']['cablePlugged']}",
        f"#define SPR_FREEZER_OPEN_0 {manifest['props']['freezerOpen0']}",
        f"#define SPR_FREEZER_OPEN_1 {manifest['props']['freezerOpen1']}",
        f"#define SPR_FREEZER_OPEN_2 {manifest['props']['freezerOpen2']}",
        f"#define SPR_FREEZER_OPEN_3 {manifest['props']['freezerOpen3']}",
        f"#define SPR_FREEZER_OPEN_4 {manifest['props']['freezerOpen4']}",
        f"#define SPR_ITEM_WRAPPED_AIRFRYER_CLOTH {manifest['props']['itemWrappedAirfryerCloth']}",
        f"#define SPR_ITEM_WRAPPED_AIRFRYER_TOWEL {manifest['props']['itemWrappedAirfryerTowel']}",
        f"#define SPR_ITEM_WET_CLOTH {manifest['props']['itemWetCloth']}",
        f"#define SPR_ITEM_WET_TOWEL {manifest['props']['itemWetTowel']}",
        f"#define SPR_TV_GLOW_BLUE {manifest['props']['tvGlowBlue']}",
        f"#define SPR_TV_GLOW_RED {manifest['props']['tvGlowRed']}",
        f"#define SPR_THUMB_EMPTY {manifest['ui']['thumbEmpty']}",
        f"#define SPR_PATCH_NO_TOOL {manifest['props']['patchNoTool']}",
        f"#define SPR_LIVING_SCREWDRIVER {manifest['props']['livingScrewdriver']}",
        f"#define SPR_WALL_OUTLET_0 {manifest['props']['wallOutlet']}",
        f"#define SPR_WALL_OUTLET_1 {manifest['props']['wallOutlet1']}",
        f"#define SPR_WALL_OUTLET_2 {manifest['props']['wallOutlet2']}",
        f"#define SPR_WALL_OUTLET_3 {manifest['props']['wallOutlet3']}",
        f"#define SPR_WALL_OUTLET_4 {manifest['props']['wallOutlet4']}",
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
        ui_only = "--ui-only" in sys.argv
        patches_only = "--patches-only" in sys.argv
        doors_only = "--doors-only" in sys.argv
        props_only = "--props-only" in sys.argv
        chapters_only = "--chapters-only" in sys.argv
        if force or reproc_bgs or not os.path.exists(os.path.join(BG_DIR, "kitchen_sunset.png")):
            generate_backgrounds()
        if force or chapters_only or not os.path.exists(os.path.join(BG_DIR, "bg_chapter_0.png")):
            generate_chapter_cards()
        if force or not os.path.exists(os.path.join(BG_DIR, "bg_main_menu.png")):
            generate_main_menu_bg()
        if force or masks_only or not os.path.exists(os.path.join(MASK_DIR, "kitchen_walk.png")) or not os.path.exists(os.path.join(MASK_DIR, "chapter_walk.png")):
            generate_masks()
        generate_sprites_and_ui(overwrite_all=force, overwrite_chars=chars_only, overwrite_ui=ui_only, overwrite_patches=patches_only, overwrite_doors=doors_only, overwrite_props=props_only)
        verify()
