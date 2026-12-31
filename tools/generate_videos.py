#!/usr/bin/env python3
"""Generates cross-platform AGS 3.6.3 ending shock videos (video/ending_a.ogv, video/ending_b.ogv).

Encodes strictly at 480x272 (multiple of 16), yuv420p, libtheora + 44.1 kHz stereo libvorbis
for guaranteed zero-warning decoding in both Windows AIRFRYER.exe and Linux /usr/bin/ags.

Non-destructive by default (skips existing .ogv files unless --force is passed).
"""

import argparse
from collections import deque
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "art", "raw")
AUDIO_SRC = os.path.join(ROOT, "audio", "src")
VIDEO_DIR = os.path.join(ROOT, "video")

WORK_W, WORK_H = 960, 540
OUT_W, OUT_H = 480, 272  # multiple of 16 (30x17 Theora macroblocks); 1px black border top/bottom
FPS = 24
SR = 44100


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def load_wav_mono(name):
    path = os.path.join(AUDIO_SRC, name)
    if not os.path.exists(path):
        return np.zeros(0, dtype=np.float32)
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        return np.zeros(0, dtype=np.float32)
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    if sr != SR and len(data) > 1:
        new_len = int(len(data) * SR / sr)
        data = np.interp(np.linspace(0, len(data) - 1, new_len), np.arange(len(data)), data).astype(np.float32)
    return data


def mix_at(buf, clip, start_s, gain=1.0, fade_in_s=0.0, fade_out_s=0.0):
    if len(clip) == 0:
        return
    c = clip.astype(np.float32).copy()
    if fade_in_s > 0:
        n = min(len(c), int(fade_in_s * SR))
        if n > 0:
            c[:n] *= np.linspace(0.0, 1.0, n, dtype=np.float32)
    if fade_out_s > 0:
        n = min(len(c), int(fade_out_s * SR))
        if n > 0:
            c[-n:] *= np.linspace(1.0, 0.0, n, dtype=np.float32)
    i0 = max(0, int(start_s * SR))
    if i0 >= len(buf):
        return
    n = min(len(c), len(buf) - i0)
    buf[i0:i0 + n] += c[:n] * gain


def synth_loop_clip(clip, target_s, fade_in_s=0.1, fade_out_s=0.1):
    target_n = int(target_s * SR)
    if len(clip) == 0:
        return np.zeros(target_n, dtype=np.float32)
    reps = int(math.ceil(target_n / len(clip))) + 1
    out = np.tile(clip, reps)[:target_n].copy()
    fi = min(target_n, int(fade_in_s * SR))
    fo = min(target_n, int(fade_out_s * SR))
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def write_stereo_wav(path, mono_l, mono_r=None):
    if mono_r is None:
        mono_r = mono_l
    left = np.tanh(mono_l * 0.95)
    right = np.tanh(mono_r * 0.95)
    inter = np.empty(len(left) * 2, dtype=np.int16)
    inter[0::2] = np.clip(left * 32000.0, -32767, 32767).astype(np.int16)
    inter[1::2] = np.clip(right * 32000.0, -32767, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(inter.tobytes())


def build_audio_ending_a(duration_s, wav_path):
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    lbuf = np.zeros(n, dtype=np.float32)
    rbuf = np.zeros(n, dtype=np.float32)

    birds = load_wav_mono("sfx_birds_palma.wav")
    clac = load_wav_mono("sfx_clac.wav")
    hum = load_wav_mono("sfx_fan_hum.wav")
    ping = load_wav_mono("sfx_ping.wav")

    # 0.0 - 2.3s: peaceful morning birds that fade into dread
    birds_bed = synth_loop_clip(birds, 2.35, fade_in_s=0.05, fade_out_s=0.65)
    mix_at(lbuf, birds_bed, 0.0, gain=0.55)
    mix_at(rbuf, birds_bed, 0.0, gain=0.50)

    # 1.2 - 4.8s: eerie low sub-bass synth drone swelling with the zoom
    drone_env = np.clip((t - 1.2) / 1.4, 0.0, 1.0) * (t < 4.80).astype(np.float32)
    drone_env *= np.where(t > 4.65, np.clip((4.80 - t) / 0.15, 0.0, 1.0), 1.0)
    drone_l = (0.40 * np.sin(2 * math.pi * 55.0 * t) + 0.22 * np.sin(2 * math.pi * 110.4 * t) + 0.14 * np.sin(2 * math.pi * 58.27 * t)) * drone_env
    drone_r = (0.40 * np.sin(2 * math.pi * 55.3 * t) + 0.22 * np.sin(2 * math.pi * 109.7 * t) + 0.14 * np.sin(2 * math.pi * 58.00 * t)) * drone_env
    lbuf += drone_l
    rbuf += drone_r

    # 2.60s: metallic CLAC! as the red LED ignites
    mix_at(lbuf, clac, 2.60, gain=1.05)
    mix_at(rbuf, clac, 2.60, gain=1.05)

    # 2.65 - 4.78s: rising convection hum
    hum_bed = synth_loop_clip(hum, 2.13, fade_in_s=0.12, fade_out_s=0.05)
    ramp = np.linspace(0.35, 1.0, len(hum_bed), dtype=np.float32)
    mix_at(lbuf, hum_bed * ramp, 2.65, gain=0.68)
    mix_at(rbuf, hum_bed * ramp, 2.65, gain=0.68)

    # 3.80s: subtle sub-bass thud on snap-zoom
    boom_t = np.arange(int(0.6 * SR), dtype=np.float32) / SR
    boom = np.sin(2 * math.pi * (88.0 * np.exp(-boom_t * 5.0) + 32.0) * boom_t) * np.exp(-boom_t * 4.5)
    mix_at(lbuf, boom, 3.80, gain=0.60)
    mix_at(rbuf, boom, 3.80, gain=0.60)

    # 4.80 - 4.95s: dead silence -> 4.95s cheerful PING!
    mix_at(lbuf, ping, 4.95, gain=0.95)
    mix_at(rbuf, ping, 4.95, gain=0.95)

    write_stereo_wav(wav_path, lbuf, rbuf)


def build_audio_ending_b(duration_s, wav_path):
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    lbuf = np.zeros(n, dtype=np.float32)
    rbuf = np.zeros(n, dtype=np.float32)

    clac = load_wav_mono("sfx_clac.wav")
    hum = load_wav_mono("sfx_fan_hum.wav")
    ping = load_wav_mono("sfx_ping.wav")

    # 0.20s: sharp metallic CLAC! as the steel chest basket sits cracked open
    mix_at(lbuf, clac, 0.20, gain=1.05)
    mix_at(rbuf, clac, 0.20, gain=1.05)

    # 0.0 - 5.80s: eerie rising convection hum
    hum_bed = synth_loop_clip(hum, 5.80, fade_in_s=0.10, fade_out_s=0.06)
    hum_t = np.arange(len(hum_bed), dtype=np.float32) / SR
    hum_gain = np.where(hum_t < 3.30, 0.28 + 0.25 * (hum_t / 3.30), 0.72 + 0.25 * ((hum_t - 3.30) / 2.50))
    mix_at(lbuf, hum_bed * hum_gain, 0.0, gain=0.72)
    mix_at(rbuf, hum_bed * hum_gain, 0.0, gain=0.72)

    # 0.4 - 3.30s: rising dissonant tension riser (minor second + fifth)
    riser_mask = ((t >= 0.4) & (t < 3.30)).astype(np.float32)
    u = np.clip((t - 0.4) / 2.90, 0.0, 1.0)
    riser_l = (0.28 * np.sin(2 * math.pi * (65.0 + 45.0 * u * u) * t)
               + 0.16 * np.sin(2 * math.pi * (69.0 + 48.0 * u * u) * t)) * (u ** 1.6) * riser_mask
    riser_r = (0.28 * np.sin(2 * math.pi * (65.4 + 45.2 * u * u) * t)
               + 0.16 * np.sin(2 * math.pi * (68.6 + 47.8 * u * u) * t)) * (u ** 1.6) * riser_mask
    lbuf += riser_l
    rbuf += riser_r

    # 3.30s: BRUTAL SONIC HORROR IMPACT (sub-bass drop + sawtooth horror brass stab!)
    imp_len = int(2.45 * SR)
    it = np.arange(imp_len, dtype=np.float32) / SR
    sub = np.sin(2 * math.pi * (120.0 * np.exp(-it * 6.5) + 34.0) * it) * np.exp(-it * 1.45)
    # Dissonant 80s horror synth chord (C#2, D2, G#2, G3 -> eerie tritone + minor 2nd)
    stab = np.zeros(imp_len, dtype=np.float32)
    for freq, amp in [(69.3, 0.22), (73.4, 0.22), (103.8, 0.16), (196.0, 0.12), (207.7, 0.12)]:
        saw = 2.0 * ((freq * it) % 1.0) - 1.0
        stab += saw * amp
    stab *= np.exp(-it * 1.8) * np.minimum(1.0, it / 0.015)
    # Tiny crunch transient
    rng = np.random.default_rng(666)
    noise = rng.standard_normal(int(0.12 * SR)).astype(np.float32) * np.exp(-np.arange(int(0.12 * SR)) / (0.03 * SR))
    mix_at(lbuf, sub * 0.78 + stab * 0.75, 3.30, gain=1.0)
    mix_at(rbuf, sub * 0.78 + stab * 0.72, 3.30, gain=1.0)
    mix_at(lbuf, noise, 3.30, gain=0.45)
    mix_at(rbuf, noise, 3.30, gain=0.45)

    # 5.80 - 5.95s: dead silence -> 5.95s cheerful PING!
    mix_at(lbuf, ping, 5.95, gain=0.98)
    mix_at(rbuf, ping, 5.95, gain=0.98)

    write_stereo_wav(wav_path, lbuf, rbuf)


def make_vignette(w, h, strength, tint_rgb=(20, 0, 0)):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.5)
    ny = (yy - h * 0.5) / (h * 0.5)
    r = np.sqrt(nx * nx + ny * ny)
    alpha = np.clip((r - 0.45) / 0.95, 0.0, 1.0) ** 1.6 * strength
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 0] = tint_rgb[0]
    arr[:, :, 1] = tint_rgb[1]
    arr[:, :, 2] = tint_rgb[2]
    arr[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def draw_hal_eye(canvas, cx, cy, radius, intensity, ring=True):
    if intensity <= 0.01:
        return
    # Additive-style layered crimson bloom
    bloom_r = int(radius * (3.6 + 1.8 * intensity))
    size = bloom_r * 2 + 4
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    mid = size // 2
    # Outer warm crimson halo
    for step, mult, col in [
        (3.4, 0.16, (255, 16, 12)),
        (2.4, 0.28, (255, 28, 18)),
        (1.6, 0.48, (255, 42, 24)),
        (1.15, 0.78, (255, 58, 28)),
    ]:
        rr = radius * step
        a = int(min(255, 255 * mult * intensity))
        d.ellipse([mid - rr, mid - rr, mid + rr, mid + rr], fill=(*col, a))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=max(1.5, radius * 0.55)))

    # Crisp HAL-9000 lens ring + bright core + hot specular highlight
    ld = ImageDraw.Draw(layer)
    if ring:
        rr = radius * 1.02
        ld.ellipse([mid - rr, mid - rr, mid + rr, mid + rr],
                   fill=(160, 8, 8, int(245 * min(1.0, intensity))),
                   outline=(50, 8, 10, int(240 * min(1.0, intensity))),
                   width=max(1, int(radius * 0.14)))
    ir = radius * 0.72
    ld.ellipse([mid - ir, mid - ir, mid + ir, mid + ir],
               fill=(255, 46, 22, int(255 * min(1.0, intensity))))
    core_r = radius * 0.42
    ld.ellipse([mid - core_r, mid - core_r, mid + core_r, mid + core_r],
               fill=(255, 190, 95, int(255 * min(1.0, intensity))))
    spec_r = max(1.5, radius * 0.22)
    sx = mid - radius * 0.20
    sy = mid - radius * 0.22
    ld.ellipse([sx - spec_r, sy - spec_r, sx + spec_r, sy + spec_r],
               fill=(255, 255, 240, int(255 * min(1.0, intensity))))
    canvas.alpha_composite(layer, (int(cx - mid), int(cy - mid)))


def draw_steam_wisps(canvas, origin_x, origin_y, spread_x, t_sec, alpha_mult, tint=(242, 240, 245)):
    if alpha_mult <= 0.01:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(7):
        phase = (t_sec * 0.75 + k * 0.145) % 1.0
        px = origin_x + (k - 3) * (spread_x * 0.26) + math.sin(t_sec * 3.1 + k * 1.7) * 14.0
        py = origin_y - phase * 115.0
        rad = 14.0 + phase * 32.0
        a = int(math.sin(phase * math.pi) * 95.0 * alpha_mult)
        if a > 2:
            d.ellipse([px - rad, py - rad * 0.75, px + rad, py + rad * 0.75], fill=(*tint, a))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=9.0))
    canvas.alpha_composite(layer)


def apply_crt_scanlines(arr):
    out = arr.astype(np.float32)
    out[1::2, :, :] *= 0.90
    return np.clip(out, 0, 255).astype(np.uint8)


def crop_zoom(img, cx, cy, zoom, shake_x=0.0, shake_y=0.0):
    cw = WORK_W / zoom
    ch = WORK_H / zoom
    x0 = cx - cw * 0.5 + shake_x
    y0 = cy - ch * 0.5 + shake_y
    x0 = max(0.0, min(WORK_W - cw, x0))
    y0 = max(0.0, min(WORK_H - ch, y0))
    return img.crop((int(round(x0)), int(round(y0)), int(round(x0 + cw)), int(round(y0 + ch)))).resize(
        (OUT_W, 270), Image.Resampling.BILINEAR
    )


def pad_to_480x272(im270):
    out = Image.new("RGB", (OUT_W, OUT_H), (0, 0, 0))
    out.paste(im270.convert("RGB"), (0, 1))
    return out


def encode_ogv(frame_dir, wav_path, out_path):
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", os.path.join(frame_dir, "frame_%04d.png"),
        "-i", wav_path,
        "-c:v", "libtheora", "-q:v", "8", "-pix_fmt", "yuv420p",
        "-c:a", "libvorbis", "-ar", "44100", "-ac", "2", "-q:a", "5",
        out_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr)
        sys.exit(1)


def generate_ending_a(force=False):
    out_path = os.path.join(VIDEO_DIR, "ending_a.ogv")
    if os.path.exists(out_path) and not force:
        print(f"[skip] {out_path} already exists (use --force to regenerate).")
        return
    src_path = os.path.join(RAW_DIR, "ending_a_closeup.png")
    assert os.path.exists(src_path), f"Missing {src_path}"
    base = Image.open(src_path).convert("RGBA").resize((WORK_W, WORK_H), Image.Resampling.LANCZOS)

    duration_s = 5.5
    total_frames = int(round(duration_s * FPS))
    eye_x, eye_y = 484, 200  # center of dark shadow gap under trash bin lid (960x540)
    rng = np.random.default_rng(101)

    with tempfile.TemporaryDirectory() as tmp:
        wav_path = os.path.join(tmp, "audio.wav")
        build_audio_ending_a(duration_s, wav_path)

        for f in range(total_frames):
            t = f / FPS
            if t >= 5.05:
                frame = Image.new("RGB", (OUT_W, OUT_H), (0, 0, 0))
            elif t >= 4.95:
                # 2-frame blinding crimson flash on PING!
                frame = Image.new("RGB", (OUT_W, OUT_H), (225, 24, 18) if f % 2 == 0 else (255, 195, 165))
            else:
                canvas = base.copy()
                # Camera path: calm -> slow push-in -> snap-zoom on crimson eye
                if t < 1.5:
                    zoom = 1.0 + 0.02 * (t / 1.5)
                    cx, cy = WORK_W * 0.5, WORK_H * 0.5
                    shake_x = shake_y = 0.0
                elif t < 3.8:
                    p = smoothstep((t - 1.5) / 2.3)
                    zoom = 1.02 + 0.42 * p
                    cx = WORK_W * 0.5 + (eye_x - WORK_W * 0.5) * p
                    cy = WORK_H * 0.5 + (eye_y - WORK_H * 0.5) * p
                    if t >= 2.6:
                        amp = 3.2 * math.exp(-(t - 2.6) * 2.0) + 1.2
                        shake_x = rng.uniform(-amp, amp)
                        shake_y = rng.uniform(-amp, amp)
                    else:
                        shake_x = shake_y = 0.0
                else:
                    p = ease_out_cubic((t - 3.8) / 0.95)
                    zoom = 1.44 + 0.96 * p
                    cx, cy = float(eye_x), float(eye_y)
                    amp = 2.6 + 2.4 * p
                    shake_x = rng.uniform(-amp, amp)
                    shake_y = rng.uniform(-amp, amp)

                # Crimson LED ignition at 2.60s
                if t >= 2.60:
                    ign = min(1.0, (t - 2.60) / 0.16)
                    flicker = 0.92 + 0.08 * math.sin(t * 37.0)
                    intensity = (0.85 * ign + 0.35 * smoothstep((t - 3.8) / 0.95)) * flicker
                    # Warm red bounce glow inside the dark bin cavity
                    glow_box = Image.new("RGBA", (WORK_W, WORK_H), (0, 0, 0, 0))
                    gd = ImageDraw.Draw(glow_box)
                    gd.ellipse([eye_x - 240, eye_y - 52, eye_x + 240, eye_y + 62],
                               fill=(255, 24, 16, int(68 * min(1.0, intensity))))
                    glow_box = glow_box.filter(ImageFilter.GaussianBlur(radius=24))
                    canvas.alpha_composite(glow_box)
                    draw_steam_wisps(canvas, eye_x, eye_y - 8, 120, t, min(1.0, (t - 2.60) / 0.8) * 0.72, tint=(245, 210, 205))
                    draw_hal_eye(canvas, eye_x, eye_y, 20, intensity, ring=True)
                    vig = make_vignette(WORK_W, WORK_H, 0.42 + 0.36 * smoothstep((t - 2.60) / 2.2), tint_rgb=(36, 0, 0))
                    canvas.alpha_composite(vig)
                else:
                    vig = make_vignette(WORK_W, WORK_H, 0.18 + 0.24 * smoothstep((t - 1.5) / 1.1), tint_rgb=(10, 0, 4))
                    canvas.alpha_composite(vig)

                # Slight dim into dead-silence beat right before PING!
                if t >= 4.80:
                    dim = Image.new("RGBA", (WORK_W, WORK_H), (0, 0, 0, int(190 * ((t - 4.80) / 0.15))))
                    canvas.alpha_composite(dim)

                im270 = crop_zoom(canvas, cx, cy, zoom, shake_x, shake_y).convert("RGB")
                im270 = Image.fromarray(apply_crt_scanlines(np.array(im270)))
                frame = pad_to_480x272(im270)

            frame.save(os.path.join(tmp, f"frame_{f:04d}.png"), "PNG")

        os.makedirs(VIDEO_DIR, exist_ok=True)
        encode_ogv(tmp, wav_path, out_path)
    print(f"[video OK] {out_path} ({os.path.getsize(out_path) / 1024:.1f} KB, {total_frames} frames)")


def strip_ending_b_background(img_rgb):
    """Flood-fill remove the sunny terrace background around Eliott onto a pure-black void."""
    arr = np.array(img_rgb.convert("RGB"), dtype=np.uint8)
    # If the source already has a pure dark/black void background, return it directly so
    # dark clothing (e.g. Eliott's navy-blue tee) is never eroded by the legacy flood-fill.
    corner_means = [
        arr[:20, :20].mean(),
        arr[:20, -20:].mean(),
        arr[-20:, :20].mean(),
        arr[-20:, -20:].mean(),
    ]
    if max(corner_means) < 18.0:
        return img_rgb.convert("RGBA")
    h, w, _ = arr.shape
    dark = arr.max(axis=2) < 48

    x0 = int(w * 0.287)
    x1 = int(w * 0.745)
    bot_l = int(w * 0.316)
    bot_r = int(w * 0.628)

    bg = np.zeros((h, w), dtype=bool)
    bg[:, :x0] = True
    bg[:, x1:] = True

    q = deque()
    for y in range(h):
        for x in (x0, x1 - 1):
            if not dark[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for x in range(x0, x1):
        if not dark[0, x] and not bg[0, x]:
            bg[0, x] = True
            q.append((0, x))
    for x in range(x0, bot_l):
        if not dark[h - 1, x] and not bg[h - 1, x]:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for x in range(bot_r, x1):
        if not dark[h - 1, x] and not bg[h - 1, x]:
            bg[h - 1, x] = True
            q.append((h - 1, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and x0 <= nx < x1 and not bg[ny, nx] and not dark[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    fg = ~bg
    # Keep only the single largest 4-connected foreground component (Eliott)
    visited = np.zeros((h, w), dtype=bool)
    best_count = 0
    best_coords = None
    for sy in range(h):
        for sx in range(x0, x1):
            if fg[sy, sx] and not visited[sy, sx]:
                comp = [(sy, sx)]
                visited[sy, sx] = True
                idx = 0
                while idx < len(comp):
                    cy, cx = comp[idx]
                    idx += 1
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < h and x0 <= nx < x1 and fg[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            comp.append((ny, nx))
                if len(comp) > best_count:
                    best_count = len(comp)
                    best_coords = comp

    keep = np.zeros((h, w), dtype=bool)
    if best_coords:
        ys, xs = zip(*best_coords)
        keep[np.array(ys), np.array(xs)] = True

    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, 3] = 255
    out[keep, :3] = arr[keep]
    return Image.fromarray(out, "RGBA")


def generate_ending_b(force=False):
    out_path = os.path.join(VIDEO_DIR, "ending_b.ogv")
    if os.path.exists(out_path) and not force:
        print(f"[skip] {out_path} already exists (use --force to regenerate).")
        return
    src_path = os.path.join(RAW_DIR, "ending_b_closeup.png")
    assert os.path.exists(src_path), f"Missing {src_path}"
    raw_im = Image.open(src_path).convert("RGB")
    base = strip_ending_b_background(raw_im).resize((WORK_W, WORK_H), Image.Resampling.LANCZOS)

    duration_s = 6.5
    total_frames = int(round(duration_s * FPS))
    # Measured pixel centers on 960x540 working canvas
    basket_x, basket_y = 484, 434
    left_eye = (423, 232)
    right_eye = (532, 232)
    eyes_mid = ((left_eye[0] + right_eye[0]) * 0.5, (left_eye[1] + right_eye[1]) * 0.5)
    rng = np.random.default_rng(202)

    with tempfile.TemporaryDirectory() as tmp:
        wav_path = os.path.join(tmp, "audio.wav")
        build_audio_ending_b(duration_s, wav_path)

        for f in range(total_frames):
            t = f / FPS
            if t >= 6.05:
                frame = Image.new("RGB", (OUT_W, OUT_H), (0, 0, 0))
            elif t >= 5.95:
                # 2-frame blinding white-crimson flash on PING!
                frame = Image.new("RGB", (OUT_W, OUT_H), (255, 220, 210) if f % 2 == 0 else (235, 22, 16))
            else:
                canvas = base.copy()

                # Always pulse subtle warm orange-red glow & steam from chest airfryer basket
                pulse = 0.78 + 0.22 * math.sin(t * 7.5)
                chest_glow = Image.new("RGBA", (WORK_W, WORK_H), (0, 0, 0, 0))
                cd = ImageDraw.Draw(chest_glow)
                cd.ellipse([basket_x - 70, basket_y - 26, basket_x + 70, basket_y + 24],
                           fill=(255, 76, 20, int(115 * pulse)))
                chest_glow = chest_glow.filter(ImageFilter.GaussianBlur(radius=14))
                canvas.alpha_composite(chest_glow)
                draw_steam_wisps(canvas, basket_x, basket_y - 12, 56, t, 0.78, tint=(255, 232, 220))

                # Camera path: chest basket -> ominous slow tilt up to face -> twin crimson eyes push-in
                if t < 1.55:
                    zoom = 1.68 - 0.08 * (t / 1.55)
                    cx, cy = float(basket_x), 424.0
                    shake_x = shake_y = 0.0
                elif t < 3.30:
                    p = smoothstep((t - 1.55) / 1.75)
                    zoom = 1.60 - 0.35 * p
                    cx = basket_x + (eyes_mid[0] - basket_x) * p
                    cy = 424.0 + (eyes_mid[1] + 22.0 - 424.0) * p
                    shake_x = shake_y = 0.0
                else:
                    p = ease_out_cubic((t - 3.30) / 2.45)
                    zoom = 1.25 + 0.65 * p
                    cx = eyes_mid[0]
                    cy = eyes_mid[1] + 18.0 * (1.0 - p)
                    amp = 9.0 * math.exp(-(t - 3.30) * 3.8) + 1.8 * p
                    shake_x = rng.uniform(-amp, amp)
                    shake_y = rng.uniform(-amp, amp)

                # Twin HAL-9000 crimson pupils snap-ignite at 3.30s!
                if t >= 3.30:
                    ign = min(1.0, (t - 3.30) / 0.12)
                    flicker = 0.93 + 0.07 * math.sin(t * 43.0)
                    intensity = (0.95 * ign + 0.30 * smoothstep((t - 3.30) / 2.0)) * flicker
                    # Crimson face glow bounce
                    fg = Image.new("RGBA", (WORK_W, WORK_H), (0, 0, 0, 0))
                    fgd = ImageDraw.Draw(fg)
                    fgd.ellipse([eyes_mid[0] - 180, eyes_mid[1] - 90, eyes_mid[0] + 180, eyes_mid[1] + 110],
                                fill=(255, 22, 14, int(52 * min(1.0, intensity))))
                    fg = fg.filter(ImageFilter.GaussianBlur(radius=28))
                    canvas.alpha_composite(fg)
                    draw_hal_eye(canvas, left_eye[0], left_eye[1], 22, intensity, ring=True)
                    draw_hal_eye(canvas, right_eye[0], right_eye[1], 22, intensity, ring=True)
                    vig = make_vignette(WORK_W, WORK_H, 0.45 + 0.35 * smoothstep((t - 3.30) / 2.2), tint_rgb=(42, 0, 0))
                    canvas.alpha_composite(vig)
                else:
                    vig = make_vignette(WORK_W, WORK_H, 0.22 + 0.18 * smoothstep((t - 1.55) / 1.75), tint_rgb=(18, 2, 0))
                    canvas.alpha_composite(vig)

                # Brief shock flash on exact impact beat (3.30s)
                if 3.30 <= t < 3.40:
                    fl = Image.new("RGBA", (WORK_W, WORK_H), (255, 40, 20, 120))
                    canvas.alpha_composite(fl)

                # Brief dim into dead silence right before PING!
                if t >= 5.80:
                    dim = Image.new("RGBA", (WORK_W, WORK_H), (0, 0, 0, int(195 * ((t - 5.80) / 0.15))))
                    canvas.alpha_composite(dim)

                im270 = crop_zoom(canvas, cx, cy, zoom, shake_x, shake_y).convert("RGB")
                im270 = Image.fromarray(apply_crt_scanlines(np.array(im270)))
                frame = pad_to_480x272(im270)

            frame.save(os.path.join(tmp, f"frame_{f:04d}.png"), "PNG")

        os.makedirs(VIDEO_DIR, exist_ok=True)
        encode_ogv(tmp, wav_path, out_path)
    print(f"[video OK] {out_path} ({os.path.getsize(out_path) / 1024:.1f} KB, {total_frames} frames)")


def verify():
    assert shutil.which("ffprobe"), "ffprobe not found on PATH"
    for name in ("ending_a.ogv", "ending_b.ogv"):
        path = os.path.join(VIDEO_DIR, name)
        assert os.path.isfile(path), f"Missing video: {path}"
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,pix_fmt,sample_rate,channels",
             "-of", "default=noprint_wrappers=1", path],
            capture_output=True, text=True, check=True,
        )
        out = res.stdout
        assert "codec_name=theora" in out, f"{name}: expected theora\n{out}"
        assert "width=480" in out and "height=272" in out, f"{name}: expected 480x272\n{out}"
        assert "pix_fmt=yuv420p" in out, f"{name}: expected yuv420p\n{out}"
        assert "codec_name=vorbis" in out, f"{name}: expected vorbis\n{out}"
        assert "sample_rate=44100" in out and "channels=2" in out, f"{name}: expected 44100Hz stereo\n{out}"
        print(f"[verify OK] {name}: {os.path.getsize(path) / 1024:.1f} KB, theora 480x272 yuv420p + vorbis 44.1kHz stereo")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Overwrite existing .ogv files")
    parser.add_argument("--verify", action="store_true", help="Verify existing .ogv streams with ffprobe")
    args = parser.parse_args()

    if args.verify and not args.force:
        verify()
        return

    generate_ending_a(force=args.force)
    generate_ending_b(force=args.force)
    verify()


if __name__ == "__main__":
    main()
