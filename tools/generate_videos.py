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

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from generate_audio import bl_saw, lowpass, highpass, bandpass, stereo_reverb, pan_mono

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


def mix_at_stereo(buf, clip, start_s, gain=1.0, fade_in_s=0.0, fade_out_s=0.0):
    if clip.size == 0:
        return
    c = np.atleast_2d(clip).astype(np.float64).copy()
    if c.shape[0] == 1:
        c = np.vstack([c, c])
    if fade_in_s > 0:
        n = min(c.shape[1], int(fade_in_s * SR))
        if n > 0:
            c[:, :n] *= np.linspace(0.0, 1.0, n, dtype=np.float64)
    if fade_out_s > 0:
        n = min(c.shape[1], int(fade_out_s * SR))
        if n > 0:
            c[:, -n:] *= np.linspace(1.0, 0.0, n, dtype=np.float64)
    i0 = max(0, int(start_s * SR))
    if i0 >= buf.shape[1]:
        return
    n = min(c.shape[1], buf.shape[1] - i0)
    buf[:, i0:i0 + n] += c[:, :n] * gain


def _chunked_lowpass(sig, cutoff_start, cutoff_end, chunks=24, order=3, sr=SR):
    n = sig.shape[-1]
    out = np.zeros_like(sig, dtype=np.float64)
    step = max(1, int(math.ceil(n / chunks)))
    xf = min(192, step // 4)
    for k in range(chunks):
        i0 = k * step
        if i0 >= n:
            break
        i1 = min(n, i0 + step)
        pad0 = max(0, i0 - xf)
        pad1 = min(n, i1 + xf)
        frac = (k + 0.5) / chunks
        fc = cutoff_start * ((cutoff_end / cutoff_start) ** frac)
        seg = lowpass(sig[..., pad0:pad1], fc, order=order, sr=sr)
        out[..., i0:i1] = seg[..., i0 - pad0:i1 - pad0]
    return out


def synth_cinema_ping(sr=SR):
    dur = 1.45
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Bright airfryer bell partials (slightly detuned L/R for rich stereo shimmer)
    partials = [
        (1760.0, 0.42, 0.48),
        (3520.0, 0.16, 0.28),
        (4850.6, 0.20, 0.22),
        (7163.2, 0.09, 0.12),
        (9504.0, 0.05, 0.07),
    ]
    st = np.zeros((2, n), dtype=np.float64)
    att = np.minimum(1.0, t / 0.0018)
    for f0, amp, dec in partials:
        env = att * np.exp(-t / dec)
        st[0] += np.sin(2.0 * np.pi * (f0 - 0.6) * t) * env * amp
        st[1] += np.sin(2.0 * np.pi * (f0 + 0.6) * t) * env * amp
    # Crisp striker transient
    rng = np.random.default_rng(77)
    click_n = int(0.012 * sr)
    click = bandpass(rng.standard_normal(click_n), 2400, 9500, sr=sr) * np.exp(-np.arange(click_n) / (0.0022 * sr)) * 0.35
    st[:, :click_n] += click
    st = stereo_reverb(st, wet=0.28, decay=0.48, sr=sr)
    st *= np.linspace(1.0, 0.0, n) ** 0.35
    fade_end = int(0.08 * sr)
    st[:, -fade_end:] *= np.linspace(1.0, 0.0, fade_end)
    peak = float(np.max(np.abs(st)))
    if peak > 1e-6:
        st *= 0.90 / peak
    return st


def synth_cinema_clac(sr=SR):
    dur = 0.28
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(19)
    # Sharp mechanical thermostat spring snap + dual damped metallic body resonances
    snap_n = int(0.025 * sr)
    snap = highpass(rng.standard_normal(snap_n), 1400, sr=sr) * np.exp(-np.arange(snap_n) / (0.004 * sr)) * 0.85
    body = (
        0.55 * np.sin(2.0 * np.pi * 980.0 * t) * np.exp(-t / 0.014)
        + 0.42 * np.sin(2.0 * np.pi * 2380.0 * t) * np.exp(-t / 0.009)
        + 0.25 * np.sin(2.0 * np.pi * 4120.0 * t) * np.exp(-t / 0.006)
    )
    # Tiny secondary relay bounce 24ms later
    b_idx = int(0.024 * sr)
    bounce = np.zeros(n, dtype=np.float64)
    bt = t[:n - b_idx]
    bounce[b_idx:] = (0.28 * np.sin(2.0 * np.pi * 1540.0 * bt) * np.exp(-bt / 0.007))
    mono = body + bounce
    mono[:snap_n] += snap
    st = pan_mono(mono, 0.0)
    # Subtle stereo width on reflection
    st = stereo_reverb(st, wet=0.18, decay=0.30, sr=sr)
    peak = float(np.max(np.abs(st)))
    if peak > 1e-6:
        st *= 0.88 / peak
    return st


def synth_stereo_birds_breeze(duration_s, sr=SR, seed=42):
    n = int(duration_s * sr)
    rng = np.random.default_rng(seed)
    # Warm stereo Palma terrace breeze
    breeze_l = bandpass(rng.standard_normal(n), 180, 1400, order=2, sr=sr)
    breeze_r = bandpass(rng.standard_normal(n), 210, 1550, order=2, sr=sr)
    st = np.vstack([breeze_l, breeze_r]) * 0.06
    # Sparrow chirps with smooth phase-integrated pitch envelopes
    chirps = [
        (0.18, 0.14, 3400, 4900, -0.45),
        (0.36, 0.11, 3800, 5200, -0.40),
        (0.72, 0.16, 4100, 3200, 0.52),
        (1.05, 0.12, 3600, 5050, -0.25),
        (1.22, 0.15, 4400, 3500, 0.35),
        (1.62, 0.13, 3700, 4800, 0.48),
    ]
    for start_s, dur_s, f0, f1, pan in chirps:
        cn = int(dur_s * sr)
        i0 = int(start_s * sr)
        if i0 + cn >= n:
            continue
        ct = np.arange(cn, dtype=np.float64) / sr
        u = ct / dur_s
        freq = f0 + (f1 - f0) * np.sin(u * np.pi * 0.85) + 180.0 * np.sin(2.0 * np.pi * 24.0 * ct)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        env = np.sin(u * np.pi) ** 1.4
        sig = (np.sin(phase) + 0.16 * np.sin(2.0 * phase)) * env * 0.18
        st[:, i0:i0 + cn] += pan_mono(sig, pan)
    st = stereo_reverb(st, wet=0.22, decay=0.38, sr=sr)
    return st


def synth_stereo_convection_hum(duration_s, sr=SR, seed=7):
    n = int(duration_s * sr)
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)
    air_l = bandpass(rng.standard_normal(n), 140, 920, order=2, sr=sr)
    air_r = bandpass(rng.standard_normal(n), 165, 1020, order=2, sr=sr)
    mod_l = 0.82 + 0.18 * np.sin(2.0 * np.pi * 7.2 * t)
    mod_r = 0.82 + 0.18 * np.sin(2.0 * np.pi * 7.5 * t + 0.7)
    motor_l = 0.24 * np.sin(2.0 * np.pi * 55.0 * t) + 0.16 * np.sin(2.0 * np.pi * 110.3 * t) + 0.08 * np.sin(2.0 * np.pi * 165.0 * t)
    motor_r = 0.24 * np.sin(2.0 * np.pi * 55.4 * t) + 0.16 * np.sin(2.0 * np.pi * 109.7 * t) + 0.08 * np.sin(2.0 * np.pi * 166.0 * t)
    return np.vstack([air_l * 0.22 * mod_l + motor_l, air_r * 0.22 * mod_r + motor_r])


def write_stereo_wav(path, stereo_2xN, target_rms=0.18, peak_limit=0.88):
    st = np.atleast_2d(stereo_2xN).astype(np.float64).copy()
    if st.shape[0] == 1:
        st = np.vstack([st, st])
    # Remove DC offset per channel
    st -= np.mean(st, axis=1, keepdims=True)
    # Gentle RMS normalization capped so sparse SFX endings keep clean dynamics
    rms = float(np.sqrt(np.mean(st ** 2)))
    if rms > 1e-6:
        gain = min(target_rms / rms, 2.2)
        st *= gain
    # Soft-knee analog-style saturation + strict peak ceiling
    drive = 1.15
    st = np.tanh(st * drive) / math.tanh(drive)
    peak = float(np.max(np.abs(st)))
    if peak > peak_limit:
        st *= peak_limit / peak
    inter = np.empty(st.shape[1] * 2, dtype=np.int16)
    inter[0::2] = np.clip(st[0] * 32767.0, -32767, 32767).astype(np.int16)
    inter[1::2] = np.clip(st[1] * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(inter.tobytes())


def build_audio_ending_a(duration_s, wav_path):
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((2, n), dtype=np.float64)

    clac = synth_cinema_clac(SR)
    ping = synth_cinema_ping(SR)

    # 0.0 - 2.35s: peaceful stereo morning birds & breeze fading into dread
    birds_bed = synth_stereo_birds_breeze(2.35, SR, seed=42)
    mix_at_stereo(st, birds_bed, 0.0, gain=0.85, fade_in_s=0.05, fade_out_s=0.65)

    # 1.2 - 4.78s: dark Prophet-5 detuned stereo synth drone swelling with the zoom
    d_n = int(3.58 * SR)
    dt = np.arange(d_n, dtype=np.float64) / SR
    drone = np.zeros((2, d_n), dtype=np.float64)
    drone[0] = (
        0.34 * np.sin(2.0 * np.pi * 55.0 * dt)
        + 0.22 * bl_saw(dt, 55.0 * 0.996, sr=SR, max_h=12)
        + 0.16 * bl_saw(dt, 58.27 * 1.003, sr=SR, max_h=10)
        + 0.12 * bl_saw(dt, 110.2, sr=SR, max_h=8)
    )
    drone[1] = (
        0.34 * np.sin(2.0 * np.pi * 55.3 * dt)
        + 0.22 * bl_saw(dt, 55.0 * 1.004, sr=SR, max_h=12)
        + 0.16 * bl_saw(dt, 58.27 * 0.997, sr=SR, max_h=10)
        + 0.12 * bl_saw(dt, 109.7, sr=SR, max_h=8)
    )
    drone = _chunked_lowpass(drone, 210, 620, chunks=18, sr=SR)
    drone = stereo_reverb(drone, wet=0.30, decay=0.52, sr=SR)
    mix_at_stereo(st, drone, 1.20, gain=0.72, fade_in_s=1.20, fade_out_s=0.14)

    # 2.60s: crisp 44.1 kHz stereo CLAC! as the red LED ignites
    mix_at_stereo(st, clac, 2.60, gain=0.95)

    # 2.65 - 4.78s: rising stereo convection turbine hum
    hum_bed = synth_stereo_convection_hum(2.13, SR, seed=7)
    hum_bed = _chunked_lowpass(hum_bed, 420, 1500, chunks=16, sr=SR)
    ramp = np.linspace(0.32, 1.0, hum_bed.shape[1], dtype=np.float64)
    mix_at_stereo(st, hum_bed * ramp, 2.65, gain=0.68, fade_in_s=0.12, fade_out_s=0.06)

    # 3.80s: phase-integrated sub-bass thud on snap-zoom
    boom_t = np.arange(int(0.75 * SR), dtype=np.float64) / SR
    boom_freq = 88.0 * np.exp(-boom_t * 5.2) + 32.0
    boom_phase = 2.0 * np.pi * np.cumsum(boom_freq) / SR
    boom = np.sin(boom_phase) * np.exp(-boom_t * 4.2)
    boom_st = stereo_reverb(pan_mono(boom, 0.0), wet=0.22, decay=0.42, sr=SR)
    mix_at_stereo(st, boom_st, 3.80, gain=0.70, fade_out_s=0.08)

    # Enforce razor-clean dead-silence beat 4.80 - 4.95s before cheerful PING!
    s_cut = int(4.76 * SR)
    s_zero = int(4.80 * SR)
    s_ping = int(4.95 * SR)
    st[:, s_cut:s_zero] *= np.linspace(1.0, 0.0, s_zero - s_cut)
    st[:, s_zero:s_ping] = 0.0

    # 4.95s: cheerful 44.1 kHz stereo PING!
    mix_at_stereo(st, ping, 4.95, gain=0.92)

    write_stereo_wav(wav_path, st, target_rms=0.17, peak_limit=0.88)


def build_audio_ending_b(duration_s, wav_path):
    n = int(duration_s * SR)
    st = np.zeros((2, n), dtype=np.float64)

    clac = synth_cinema_clac(SR)
    ping = synth_cinema_ping(SR)

    # 0.20s: sharp 44.1 kHz stereo CLAC! as the steel chest basket sits cracked open
    mix_at_stereo(st, clac, 0.20, gain=0.95)

    # 0.0 - 5.80s: rising stereo convection hum
    hum_bed = synth_stereo_convection_hum(5.80, SR, seed=11)
    hum_t = np.arange(hum_bed.shape[1], dtype=np.float64) / SR
    hum_gain = np.where(hum_t < 3.30, 0.26 + 0.26 * (hum_t / 3.30), 0.72 + 0.24 * ((hum_t - 3.30) / 2.50))
    mix_at_stereo(st, hum_bed * hum_gain, 0.0, gain=0.62, fade_in_s=0.10, fade_out_s=0.06)

    # 0.40 - 3.30s: phase-integrated dissonant horror riser (minor 2nd, LP opens 280 -> 1600 Hz)
    rn = int(2.90 * SR)
    rt = np.arange(rn, dtype=np.float64) / SR
    u = rt / 2.90
    f1_l = 65.0 + 48.0 * (u ** 2)
    f2_l = 69.0 + 51.0 * (u ** 2)
    f1_r = 65.4 + 48.4 * (u ** 2)
    f2_r = 68.6 + 50.6 * (u ** 2)
    riser = np.zeros((2, rn), dtype=np.float64)
    p1_l = 2.0 * np.pi * np.cumsum(f1_l) / SR
    p2_l = 2.0 * np.pi * np.cumsum(f2_l) / SR
    p1_r = 2.0 * np.pi * np.cumsum(f1_r) / SR
    p2_r = 2.0 * np.pi * np.cumsum(f2_r) / SR
    riser[0] = (0.28 * np.sin(p1_l) + 0.14 * np.sin(2.0 * p1_l) + 0.20 * np.sin(p2_l)) * (u ** 1.5)
    riser[1] = (0.28 * np.sin(p1_r) + 0.14 * np.sin(2.0 * p1_r) + 0.20 * np.sin(p2_r)) * (u ** 1.5)
    riser = _chunked_lowpass(riser, 280, 1600, chunks=18, sr=SR)
    mix_at_stereo(st, riser, 0.40, gain=0.82, fade_out_s=0.04)

    # 3.30s: BRUTAL CARPENTER HORROR BRASS STAB (band-limited detuned saws + phase-integrated sub drop + dark hall reverb!)
    imp_len = int(2.45 * SR)
    it = np.arange(imp_len, dtype=np.float64) / SR
    sub_freq = 125.0 * np.exp(-it * 6.4) + 32.0
    sub_phase = 2.0 * np.pi * np.cumsum(sub_freq) / SR
    sub = np.sin(sub_phase) * np.exp(-it * 1.45)

    # Dissonant 80s horror chord: C#2, D2, G#2, G3, G#3
    chord = [(69.30, 0.22), (73.42, 0.22), (103.83, 0.16), (196.00, 0.12), (207.65, 0.12)]
    stab = np.zeros((2, imp_len), dtype=np.float64)
    for freq, amp in chord:
        stab[0] += bl_saw(it, freq * 0.996, sr=SR, max_h=16) * amp
        stab[1] += bl_saw(it, freq * 1.004, sr=SR, max_h=16) * amp
    stab = _chunked_lowpass(stab, 2600, 520, chunks=20, sr=SR)
    stab_env = np.exp(-it * 1.75) * np.minimum(1.0, it / 0.015)
    stab *= stab_env

    impact = stab * 0.85 + pan_mono(sub * 0.78, 0.0)
    # Filtered crunch transient
    rng = np.random.default_rng(666)
    cr_n = int(0.14 * SR)
    crunch = bandpass(rng.standard_normal(cr_n), 450, 4800, sr=SR) * np.exp(-np.arange(cr_n) / (0.03 * SR)) * 0.48
    impact[:, :cr_n] += pan_mono(crunch, 0.0)
    impact = stereo_reverb(impact, wet=0.34, decay=0.58, sr=SR)
    mix_at_stereo(st, impact, 3.30, gain=0.95, fade_out_s=0.10)

    # Enforce razor-clean dead-silence beat 5.80 - 5.95s before cheerful PING!
    s_cut = int(5.76 * SR)
    s_zero = int(5.80 * SR)
    s_ping = int(5.95 * SR)
    st[:, s_cut:s_zero] *= np.linspace(1.0, 0.0, s_zero - s_cut)
    st[:, s_zero:s_ping] = 0.0

    # 5.95s: cheerful 44.1 kHz stereo PING!
    mix_at_stereo(st, ping, 5.95, gain=0.94)

    write_stereo_wav(wav_path, st, target_rms=0.18, peak_limit=0.88)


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
        "-c:a", "libvorbis", "-ar", "44100", "-ac", "2", "-q:a", "6",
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
