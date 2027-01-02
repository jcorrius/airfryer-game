#!/usr/bin/env python3
"""Generate 44.1 kHz stereo multi-section 80s/90s synth BGM tracks, musical stings & Foley SFX (.ogg)."""

import json
import os
import subprocess
import sys
import wave
import numpy as np
from scipy.signal import butter, lfilter

SAMPLE_RATE = 22050
BGM_SR = 44100
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT_DIR, "ags-project", "Audio")
TMP_DIR = os.path.join(ROOT_DIR, "audio", "src")

BGM_FILES = [
    "bgm_main_title.ogg",
    "bgm_palma_calm.ogg",
    "bgm_act2_mischief.ogg",
    "bgm_suspense_low.ogg",
    "bgm_heat_rising.ogg",
    "bgm_overdrive_sauna.ogg",
    "bgm_credits_synth.ogg",
]
STEREO_STING_FILES = [
    "sfx_pirate_sting.ogg",
    "sfx_pixies_riff.ogg",
]


def midi_to_freq(midi_note):
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def lowpass(signal, cutoff, order=3, sr=SAMPLE_RATE):
    nyq = 0.5 * sr
    b, a = butter(order, max(min(cutoff / nyq, 0.99), 0.001), btype="low")
    return lfilter(b, a, signal, axis=-1)


def highpass(signal, cutoff, order=2, sr=SAMPLE_RATE):
    nyq = 0.5 * sr
    b, a = butter(order, max(min(cutoff / nyq, 0.99), 0.001), btype="high")
    return lfilter(b, a, signal, axis=-1)


def bandpass(signal, low, high, order=2, sr=SAMPLE_RATE):
    nyq = 0.5 * sr
    lo = max(min(low / nyq, 0.98), 0.001)
    hi = max(min(high / nyq, 0.99), lo + 0.001)
    b, a = butter(order, [lo, hi], btype="band")
    return lfilter(b, a, signal, axis=-1)


def saw(t, freq):
    phase = (t * freq) % 1.0
    return 2.0 * phase - 1.0


def pulse(t, freq, duty=0.5):
    phase = (t * freq) % 1.0
    return np.where(phase < duty, 1.0, -1.0)


def bl_saw(t, freq, sr=BGM_SR, max_h=16):
    """Band-limited warm sawtooth oscillator (zero harsh aliasing)."""
    nyq_limit = 0.42 * sr
    n_h = min(max_h, int(nyq_limit / max(freq, 1.0)))
    if n_h < 1:
        return np.zeros_like(t)
    out = np.zeros_like(t, dtype=np.float64)
    w = 2.0 * np.pi * freq * t
    for k in range(1, n_h + 1):
        out += np.sin(k * w) / (k ** 1.06)
    return out * 0.62


def bl_square(t, freq, sr=BGM_SR, max_h=11):
    """Band-limited warm odd-harmonic square oscillator."""
    nyq_limit = 0.42 * sr
    n_h = min(max_h, int(nyq_limit / max(freq, 1.0)))
    if n_h < 1:
        return np.zeros_like(t)
    out = np.zeros_like(t, dtype=np.float64)
    w = 2.0 * np.pi * freq * t
    for k in range(1, n_h + 1, 2):
        out += np.sin(k * w) / (k ** 1.04)
    return out * 0.78


def env_ad(n, attack_s=0.005, decay_s=0.2, sr=SAMPLE_RATE):
    t = np.arange(n) / sr
    a = np.clip(t / max(attack_s, 1e-4), 0.0, 1.0)
    d = np.exp(-t / max(decay_s, 1e-4))
    return a * d


def env_adsr(n, attack_s=0.01, decay_s=0.1, sustain=0.6, release_s=0.1, sr=SAMPLE_RATE):
    t = np.arange(n) / sr
    dur = n / sr
    env = np.full(n, sustain, dtype=np.float64)
    a_end = min(attack_s, dur)
    d_end = min(attack_s + decay_s, dur)
    r_start = max(dur - release_s, d_end)
    mask_a = t < a_end
    mask_d = (t >= a_end) & (t < d_end)
    mask_r = t >= r_start
    if a_end > 0:
        env[mask_a] = t[mask_a] / a_end
    if d_end > a_end:
        env[mask_d] = 1.0 - (1.0 - sustain) * ((t[mask_d] - a_end) / (d_end - a_end))
    if release_s > 0 and dur > r_start:
        env[mask_r] = sustain * np.clip(1.0 - (t[mask_r] - r_start) / release_s, 0.0, 1.0)
    return env


def pan_mono(sig, pan=0.0):
    """Equal-power mono-to-stereo panner; pan in [-1.0 (L), +1.0 (R)]."""
    p = float(np.clip(pan, -1.0, 1.0))
    angle = (p + 1.0) * (np.pi * 0.25)
    return np.vstack([sig * np.cos(angle), sig * np.sin(angle)])


def add_reverb(sig, delays_ms=(37, 73, 127), decays=(0.35, 0.25, 0.18), sr=SAMPLE_RATE):
    out = sig.copy()
    for d_ms, dec in zip(delays_ms, decays):
        d = int(sr * d_ms / 1000.0)
        if d < len(sig):
            buf = np.zeros_like(sig)
            buf[d:] = sig[:-d] * dec
            out += buf
    return out


def _allpass_1d(x, delay_n, gain=0.5):
    if delay_n < 1:
        return x
    b = np.zeros(delay_n + 1, dtype=np.float64)
    a = np.zeros(delay_n + 1, dtype=np.float64)
    b[0] = -gain
    b[delay_n] = 1.0
    a[0] = 1.0
    a[delay_n] = -gain
    return lfilter(b, a, x)


def _comb_1d(x, delay_n, gain=0.5):
    if delay_n < 1:
        return np.zeros_like(x)
    a = np.zeros(delay_n + 1, dtype=np.float64)
    a[0] = 1.0
    a[delay_n] = -gain
    return lfilter([1.0], a, x)


def stereo_reverb(stereo, wet=0.22, decay=0.46, sr=BGM_SR):
    """True stereo algorithmic Schroeder reverb (decorrelated prime combs + series all-pass)."""
    delays_l = [29.7, 37.1, 41.1, 43.7]
    delays_r = [31.3, 38.9, 42.3, 46.1]
    ap_l = [5.0, 1.7]
    ap_r = [5.3, 1.9]
    out = np.zeros_like(stereo, dtype=np.float64)
    for ch, (c_ms_list, ap_ms_list) in enumerate([(delays_l, ap_l), (delays_r, ap_r)]):
        # Gentle cross-feed so mono-panned instruments bloom organically in both ears
        src = stereo[ch] * 0.78 + stereo[1 - ch] * 0.22
        acc = np.zeros_like(src)
        for d_ms in c_ms_list:
            d_n = int(sr * d_ms / 1000.0)
            g = decay ** (d_ms / 38.0)
            acc += _comb_1d(src, d_n, gain=min(g, 0.80))
        acc *= 0.25
        for d_ms in ap_ms_list:
            acc = _allpass_1d(acc, int(sr * d_ms / 1000.0), gain=0.48)
        acc = highpass(acc, 180, order=2, sr=sr)
        acc = lowpass(acc, 3800, order=2, sr=sr)
        out[ch] = acc
    return stereo * (1.0 - wet * 0.28) + out * wet


def ping_pong_delay(stereo, delay_s, feedback=0.24, wet=0.14, sr=BGM_SR):
    """Tempo-synced stereo ping-pong delay with warm damped repeats."""
    d_n = max(1, int(round(delay_s * sr)))
    if d_n >= stereo.shape[1]:
        return stereo
    buf = np.zeros_like(stereo, dtype=np.float64)
    # 3 filtered stereo bounce taps
    tap_gain = 1.0
    src_l = lowpass(stereo[0], 2600, order=2, sr=sr)
    src_r = lowpass(stereo[1], 2600, order=2, sr=sr)
    for tap in range(1, 4):
        off = tap * d_n
        if off >= stereo.shape[1]:
            break
        tap_gain *= feedback if tap > 1 else 1.0
        if tap % 2 == 1:
            buf[0, off:] += src_r[:-off] * tap_gain
            buf[1, off:] += src_l[:-off] * tap_gain * 0.65
        else:
            buf[0, off:] += src_l[:-off] * tap_gain * 0.65
            buf[1, off:] += src_r[:-off] * tap_gain
    return stereo + buf * wet


def tail_wrap_loop(stereo, loop_n):
    """Fold reverb/delay/cymbal tail seamlessly back into the loop start (zero click)."""
    tail_n = stereo.shape[1] - loop_n
    if tail_n <= 0:
        return stereo[:, :loop_n]
    out = stereo[:, :loop_n].copy()
    wrap = min(tail_n, loop_n)
    out[:, :wrap] += stereo[:, loop_n:loop_n + wrap]
    return out


def crossfade_loop(audio, xf_ms=80, sr=SAMPLE_RATE):
    """Make a mono audio buffer loop seamlessly by crossfading its tail into its start."""
    xf = min(int(sr * xf_ms / 1000.0), len(audio) // 8)
    if xf <= 1:
        return audio
    out = audio.copy()
    fade = np.linspace(0.0, 1.0, xf)
    tail = out[-xf:].copy()
    out[:xf] = out[:xf] * fade + tail * (1.0 - fade)
    return out[:-xf]


def write_ogg(name, audio, gain=0.85, sr=SAMPLE_RATE):
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    peak = np.max(np.abs(audio))
    if peak > 1e-6:
        audio = audio / peak * gain
    pcm = np.clip(audio * 32767.0, -32767, 32767).astype(np.int16)
    wav_path = os.path.join(TMP_DIR, name.replace(".ogg", ".wav"))
    ogg_path = os.path.join(OUT_DIR, name)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-c:a", "libvorbis", "-q:a", "4", ogg_path],
        check=True,
    )
    size_kb = os.path.getsize(ogg_path) / 1024.0
    print(f"  [audio] {name:24s} {len(audio)/sr:5.2f}s  mono   {sr}Hz  ({size_kb:5.1f} KB)")


def write_ogg_stereo(name, stereo, sr=BGM_SR, target_rms=0.175, peak_limit=0.88, q=5):
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    x = np.asarray(stereo, dtype=np.float64)
    # Remove any DC offset
    x = x - x.mean(axis=1, keepdims=True)
    # Scale toward target RMS first, then soft-knee limit so loudness matches across tracks
    rms_raw = float(np.sqrt(np.mean(x ** 2)))
    if rms_raw > 1e-6:
        x = x * (target_rms / rms_raw)
    # Gentle analog soft-knee saturation for glue + headroom
    x = np.tanh(x / 0.90) * 0.90
    peak = float(np.max(np.abs(x)))
    if peak > peak_limit:
        x = x * (peak_limit / peak)
    rms_final = float(np.sqrt(np.mean(x ** 2)))
    peak_final = float(np.max(np.abs(x)))
    peak_db = 20.0 * np.log10(max(peak_final, 1e-6))

    interleaved = np.empty(x.shape[1] * 2, dtype=np.int16)
    interleaved[0::2] = np.clip(x[0] * 32767.0, -32767, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(x[1] * 32767.0, -32767, 32767).astype(np.int16)
    wav_path = os.path.join(TMP_DIR, name.replace(".ogg", ".wav"))
    ogg_path = os.path.join(OUT_DIR, name)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(interleaved.tobytes())
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-c:a", "libvorbis", "-q:a", str(q), ogg_path],
        check=True,
    )
    size_kb = os.path.getsize(ogg_path) / 1024.0
    print(f"  [bgm]   {name:24s} {x.shape[1]/sr:5.2f}s  stereo {sr}Hz  rms={rms_final:.3f} peak={peak_db:5.1f}dB  ({size_kb:6.1f} KB)")


# --- 44.1 kHz Stereo Retro Instruments ---

def synth_pad_chord(n, notes, sr=BGM_SR, cutoff=1300, detune=0.0042, attack_s=0.22, release_s=0.28):
    """Wide Juno-60 / Prophet-5 stereo chord pad."""
    t = np.arange(n) / sr
    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)
    for idx, note in enumerate(notes):
        f = midi_to_freq(note)
        # Alternate slight panning across chord voices for lush width
        pan = (-0.55 + 1.1 * (idx / max(len(notes) - 1, 1))) if len(notes) > 1 else 0.0
        v_l = bl_saw(t, f * (1.0 - detune), sr, 10) + 0.45 * np.sin(2.0 * np.pi * f * t)
        v_r = bl_saw(t, f * (1.0 + detune), sr, 10) + 0.45 * np.sin(2.0 * np.pi * f * t)
        v_c = bl_saw(t, f, sr, 8) * 0.40
        angle = (pan + 1.0) * (np.pi * 0.25)
        L += (v_l * 0.72 + v_c) * np.cos(angle)
        R += (v_r * 0.72 + v_c) * np.sin(angle)
    norm = 1.0 / max(len(notes), 1)
    stereo = np.vstack([L * norm, R * norm])
    stereo = lowpass(stereo, cutoff, order=3, sr=sr)
    env = env_adsr(n, attack_s=attack_s, decay_s=0.30, sustain=0.72, release_s=release_s, sr=sr)
    return stereo * env


def synth_bass_note(n, freq, sr=BGM_SR, cutoff=560, grit=0.0, pluck=0.82):
    """Moog / SH-101 punchy analog bass note (sub-sine + filtered band-limited saw)."""
    t = np.arange(n) / sr
    sub = np.sin(2.0 * np.pi * (freq * 0.5) * t) * 0.48
    body = bl_saw(t, freq, sr, 12) * 0.68 + bl_square(t, freq, sr, 7) * 0.22
    w = lowpass(body, cutoff, order=3, sr=sr) + lowpass(sub, max(cutoff * 0.85, 180), order=2, sr=sr)
    if grit > 0:
        w = np.tanh(w * (1.0 + grit * 2.4)) / (1.0 + grit * 0.75)
    amp = env_ad(n, attack_s=0.004, decay_s=max(0.08, (n / sr) * pluck), sr=sr)
    return w * amp


def synth_arp_note(n, freq, sr=BGM_SR, style="bell", cutoff=2200):
    """Crisp chord-locked arpeggiator pluck."""
    t = np.arange(n) / sr
    if style == "marimba":
        w = (
            np.sin(2.0 * np.pi * freq * t) * 0.76
            + np.sin(2.0 * np.pi * freq * 3.98 * t) * 0.24 * np.exp(-t * 36.0)
        )
        return w * env_ad(n, 0.002, min(0.18, (n / sr) * 0.72), sr=sr)
    if style == "carpenter":
        w = (
            np.sin(2.0 * np.pi * freq * t) * 0.58
            + bl_saw(t, freq * 1.002, sr, 8) * 0.30
            + np.sin(2.0 * np.pi * freq * 2.0 * t) * 0.22 * np.exp(-t * 14.0)
        )
        return lowpass(w, cutoff, order=3, sr=sr) * env_ad(n, 0.003, min(0.22, (n / sr) * 0.78), sr=sr)
    if style == "pizz":
        w = (
            bl_square(t, freq, sr, 6) * 0.35
            + np.sin(2.0 * np.pi * freq * t) * 0.65
            + np.sin(2.0 * np.pi * freq * 2.0 * t) * 0.22 * np.exp(-t * 28.0)
        )
        return lowpass(w, 1600, order=2, sr=sr) * env_ad(n, 0.002, min(0.11, (n / sr) * 0.52), sr=sr)
    # Default synth bell/saw arp
    w = bl_saw(t, freq * 1.003, sr, 10) * 0.55 + bl_square(t, freq * 0.997, sr, 7) * 0.35
    return lowpass(w, cutoff, order=3, sr=sr) * env_ad(n, 0.003, min(0.20, (n / sr) * 0.68), sr=sr)


def synth_lead_note(n, freq, sr=BGM_SR, style="brass", vib_rate=5.3, vib_depth=0.0045):
    """Expressive track-specific melodic lead with delayed vibrato."""
    t = np.arange(n) / sr
    dur = n / sr
    vib_env = np.clip((t - 0.14) / 0.18, 0.0, 1.0)
    vib = 1.0 + vib_depth * vib_env * np.sin(2.0 * np.pi * vib_rate * t)
    phase = 2.0 * np.pi * np.cumsum(freq * vib) / sr

    if style == "rhodes":
        mod = np.sin(2.0 * phase) * (0.85 * np.exp(-t * 7.5) + 0.12)
        w = np.sin(phase + mod) * 0.78 + np.sin(3.0 * phase) * 0.12 * np.exp(-t * 16.0)
        w *= 0.88 + 0.12 * np.sin(2.0 * np.pi * 4.2 * t)  # gentle tremolo
        env = env_adsr(n, 0.008, 0.16, 0.58, min(0.18, dur * 0.28), sr=sr)
        return pan_mono(w * env, -0.06)

    if style == "marimba":
        w = (
            np.sin(phase) * 0.76
            + np.sin(2.0 * phase) * 0.22 * np.exp(-t * 14.0)
            + np.sin(4.0 * phase) * 0.24 * np.exp(-t * 42.0)
        )
        env = env_ad(n, 0.002, min(0.30, dur * 0.80), sr=sr)
        return pan_mono(w * env, 0.14)

    if style == "carpenter":
        w = (
            np.sin(phase) * 0.62
            + np.sin(2.0 * phase) * 0.30 * np.exp(-t * 4.8)
            + np.sin(3.004 * phase) * 0.16 * np.exp(-t * 9.5)
        )
        env = env_adsr(n, 0.006, 0.22, 0.42, min(0.28, dur * 0.34), sr=sr)
        return pan_mono(w * env, 0.0)

    if style == "pizz":
        w = (
            np.sin(phase) * 0.70
            + np.sin(2.0 * phase) * 0.28 * np.exp(-t * 22.0)
            + np.sin(3.0 * phase) * 0.14 * np.exp(-t * 34.0)
        )
        env = env_ad(n, 0.002, min(0.16, dur * 0.58), sr=sr)
        return pan_mono(w * env, -0.10)

    if style == "synthwave":
        # Wide dual-detuned chorus saw + FM sparkle
        p_l = 2.0 * np.pi * np.cumsum(freq * vib * 0.996) / sr
        p_r = 2.0 * np.pi * np.cumsum(freq * vib * 1.004) / sr
        w_l = np.sin(p_l + 0.55 * np.sin(2.0 * p_l)) * 0.55 + np.sin(2.0 * p_l) * 0.20 + np.sin(3.0 * p_l) * 0.12
        w_r = np.sin(p_r + 0.55 * np.sin(2.0 * p_r)) * 0.55 + np.sin(2.0 * p_r) * 0.20 + np.sin(3.0 * p_r) * 0.12
        st = lowpass(np.vstack([w_l, w_r]), 3100, order=3, sr=sr)
        env = env_adsr(n, 0.018, 0.12, 0.68, min(0.18, dur * 0.26), sr=sr)
        return st * env

    # Default: "brass" (rich analog saw swell)
    p_l = 2.0 * np.pi * np.cumsum(freq * vib * 0.995) / sr
    p_r = 2.0 * np.pi * np.cumsum(freq * vib * 1.005) / sr
    w_l = sum(np.sin(k * p_l) / (k ** 1.08) for k in range(1, 9)) * 0.55
    w_r = sum(np.sin(k * p_r) / (k ** 1.08) for k in range(1, 9)) * 0.55
    st = lowpass(np.vstack([w_l, w_r]), 2100, order=3, sr=sr)
    env = env_adsr(n, 0.025, 0.15, 0.66, min(0.16, dur * 0.24), sr=sr)
    return st * env


def render_drum_track(total_n, loop_bars, bpm, style, sr=BGM_SR, rng=None):
    """Stereo 80s drum machine with sub-kick, gated snare, hats, rim/shaker, tom fills & crashes."""
    if rng is None:
        rng = np.random.default_rng(1984)
    beat_s = 60.0 / bpm
    step16_s = beat_s / 4.0
    out = np.zeros((2, total_n), dtype=np.float64)

    def add_mono(s0, sig, pan=0.0, amp=1.0):
        if s0 >= total_n:
            return
        ln = min(len(sig), total_n - s0)
        st = pan_mono(sig[:ln] * amp, pan)
        out[:, s0:s0 + ln] += st

    def make_kick(amp=0.85, punch=155.0):
        kn = int(0.22 * sr)
        kt = np.arange(kn) / sr
        kf = punch * np.exp(-kt * 26.0) + 42.0
        k = np.sin(2.0 * np.pi * np.cumsum(kf) / sr) * np.exp(-kt * 13.0)
        click = bandpass(rng.standard_normal(kn), 1200, 4200, sr=sr) * np.exp(-kt * 160.0) * 0.16
        return (k + click) * amp

    def make_snare(amp=0.62, gated=True):
        sn_n = int((0.22 if gated else 0.14) * sr)
        st = np.arange(sn_n) / sr
        body = np.sin(2.0 * np.pi * 188.0 * st) * np.exp(-st * 28.0) * 0.42
        noise = bandpass(rng.standard_normal(sn_n), 850, 5200, sr=sr)
        if gated:
            env_s = np.where(st < 0.13, np.exp(-st * 7.0), np.exp(-0.91) * np.exp(-(st - 0.13) * 48.0))
        else:
            env_s = np.exp(-st * 22.0)
        return (body + noise * env_s * 0.85) * amp

    def make_hat(open_hat=False, amp=0.22):
        hn = int((0.18 if open_hat else 0.042) * sr)
        ht = np.arange(hn) / sr
        dec = 16.0 if open_hat else 72.0
        return highpass(rng.standard_normal(hn), 6200, sr=sr) * np.exp(-ht * dec) * amp

    def make_rim(amp=0.24):
        rn = int(0.055 * sr)
        rt = np.arange(rn) / sr
        return (np.sin(2.0 * np.pi * 1720.0 * rt) * np.exp(-rt * 110.0) +
                bandpass(rng.standard_normal(rn), 900, 3200, sr=sr) * np.exp(-rt * 135.0) * 0.45) * amp

    def make_shaker(amp=0.14):
        shn = int(0.06 * sr)
        sht = np.arange(shn) / sr
        return bandpass(rng.standard_normal(shn), 4500, 9500, sr=sr) * np.sin(np.pi * np.clip(sht / 0.06, 0, 1)) * amp

    def make_tom(freq_t, amp=0.45):
        tn = int(0.26 * sr)
        tt = np.arange(tn) / sr
        f = freq_t * (1.0 + 0.45 * np.exp(-tt * 22.0))
        return np.sin(2.0 * np.pi * np.cumsum(f) / sr) * np.exp(-tt * 11.5) * amp

    def make_crash(amp=0.26):
        cn = int(1.35 * sr)
        ct = np.arange(cn) / sr
        return highpass(rng.standard_normal(cn), 4200, sr=sr) * np.exp(-ct * 2.8) * amp

    for bar in range(loop_bars):
        b0 = int(round(bar * 16 * step16_s * sr))
        is_turn = ((bar + 1) % 8 == 0)
        is_section = (bar % 8 == 0)

        if style == "bossa_light":
            for stp in (0, 6, 10):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.46, 125.0), 0.0)
            for stp in (0, 3, 6, 10, 12):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_rim(0.20), -0.26)
            for stp in range(0, 16, 2):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_shaker(0.11 if stp % 4 == 0 else 0.07), 0.28)
            if is_section and bar > 0:
                add_mono(b0, make_crash(0.13), 0.18)

        elif style == "mischief":
            for stp in (0, 6, 8, 14):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.56, 140.0), 0.0)
            for stp in (4, 12):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_rim(0.28), -0.22)
            for stp in range(0, 16, 2):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_hat(stp == 14, 0.18 if stp % 4 == 2 else 0.11), 0.24)
            if is_turn:
                for i_t, (stp, fq, pn) in enumerate([(12, 220, -0.35), (13, 185, 0.0), (14, 148, 0.35)]):
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_tom(fq, 0.30), pn)

        elif style == "carpenter_pulse":
            if bar >= 4:
                for stp in (0, 8):
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.50, 115.0), 0.0)
                if bar >= 8:
                    add_mono(b0 + int(round(12 * step16_s * sr)), make_snare(0.26, gated=True), 0.0)
                    for stp in (2, 6, 10, 14):
                        add_mono(b0 + int(round(stp * step16_s * sr)), make_hat(False, 0.09), 0.26)
            if is_section and bar >= 8:
                add_mono(b0, make_crash(0.14), -0.20)

        elif style == "title_groove":
            if bar >= 8:
                for stp in (0, 6, 8):
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.72, 145.0), 0.0)
                for stp in (4, 12):
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_snare(0.52, gated=True), 0.0)
                for stp in range(0, 16, 2):
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_hat(stp == 14, 0.17 if stp % 4 == 2 else 0.11), 0.24)
                if is_section:
                    add_mono(b0, make_crash(0.22), 0.20)
                if is_turn:
                    for stp, fq, pn in [(12, 230, -0.4), (13, 190, -0.1), (14, 155, 0.2), (15, 125, 0.45)]:
                        add_mono(b0 + int(round(stp * step16_s * sr)), make_tom(fq, 0.36), pn)
            else:
                add_mono(b0, make_kick(0.45, 118.0), 0.0)

        elif style == "synthwave_drive":
            for stp in (0, 4, 8, 12):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.80, 158.0), 0.0)
            for stp in (4, 12):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_snare(0.62, gated=True), 0.0)
            for stp in range(16):
                amp_h = 0.21 if stp % 4 == 2 else (0.14 if stp % 2 == 0 else 0.08)
                add_mono(b0 + int(round(stp * step16_s * sr)), make_hat(stp == 14, amp_h), 0.25)
            if is_section:
                add_mono(b0, make_crash(0.24), -0.22 if (bar // 8) % 2 else 0.22)
            if is_turn:
                # Snare build + tom fill
                for stp in (8, 10, 12, 13, 14, 15):
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_snare(0.32 + 0.06 * (stp - 8), gated=False), 0.0)

        elif style == "overdrive_boss":
            for stp in (0, 3, 6, 8, 10, 14):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.86, 170.0), 0.0)
            for stp in (4, 12):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_snare(0.68, gated=True), 0.0)
            for stp in range(16):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_hat(stp % 8 == 6, 0.20 if stp % 2 == 0 else 0.11), 0.26)
            if is_section:
                add_mono(b0, make_crash(0.28), 0.24)
            if is_turn:
                for stp, fq, pn in [(10, 260, -0.45), (11, 230, -0.25), (12, 195, 0.0), (13, 165, 0.22), (14, 140, 0.38), (15, 118, 0.50)]:
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_tom(fq, 0.42), pn)

        elif style == "credits_80s":
            for stp in (0, 6, 8):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_kick(0.76, 152.0), 0.0)
            for stp in (4, 12):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_snare(0.58, gated=True), 0.0)
            for stp in range(0, 16, 2):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_hat(stp == 14, 0.20 if stp % 4 == 2 else 0.12), 0.24)
            for stp in (2, 10):
                add_mono(b0 + int(round(stp * step16_s * sr)), make_shaker(0.10), -0.24)
            if is_section:
                add_mono(b0, make_crash(0.25), -0.20 if (bar // 8) % 2 else 0.20)
            if is_turn:
                for stp, fq, pn in [(12, 240, -0.35), (13, 200, -0.10), (14, 165, 0.15), (15, 132, 0.40)]:
                    add_mono(b0 + int(round(stp * step16_s * sr)), make_tom(fq, 0.38), pn)

    return out


def compose_track(
    bpm,
    chords,
    bass_patterns,
    arp_pattern,
    melody_events,
    drum_style,
    pad_cutoff=1300,
    pad_gain=0.26,
    bass_cutoff=560,
    bass_gain=0.38,
    bass_grit=0.0,
    bass_sub_drone=False,
    arp_style="bell",
    arp_gain=0.18,
    arp_cutoff=2200,
    arp_rate=2,  # 2=8th notes, 4=16th notes
    arp_start_bar=0,
    lead_gain=0.34,
    stab_events=None,
    drum_gain=0.40,
    reverb_wet=0.24,
    reverb_decay=0.48,
    delay_wet=0.14,
    delay_fb=0.24,
    seed=100,
):
    """Render a seamless 44.1 kHz stereo multi-section track with tail-wrap looping."""
    sr = BGM_SR
    bars = len(chords)
    beat_s = 60.0 / bpm
    bar_s = beat_s * 4.0
    loop_n = int(round(bars * bar_s * sr))
    tail_n = int(round(2.5 * sr))
    total_n = loop_n + tail_n
    rng = np.random.default_rng(seed)

    mix = np.zeros((2, total_n), dtype=np.float64)
    lead_bus = np.zeros((2, total_n), dtype=np.float64)

    for bar, chord in enumerate(chords):
        b0 = int(round(bar * bar_s * sr))
        # Pad follows exact bar chord with slow breathing cutoff modulation
        pad_n = min(int(round((bar_s + 0.24) * sr)), total_n - b0)
        sweep = 0.80 + 0.28 * np.sin(2.0 * np.pi * (bar / max(bars, 1)))
        pad = synth_pad_chord(pad_n, chord, sr=sr, cutoff=pad_cutoff * sweep)
        mix[:, b0:b0 + pad_n] += pad * pad_gain

        # Deep brooding Moog sub-drone for Carpenter suspense
        if bass_sub_drone:
            dn = min(int(round((bar_s + 0.08) * sr)), total_n - b0)
            dt = np.arange(dn) / sr
            f_sub = midi_to_freq(chord[0] - 12)
            drone = (np.sin(2.0 * np.pi * f_sub * dt) * 0.65 + bl_saw(dt, f_sub, sr, 4) * 0.22)
            drone = lowpass(drone, 220, order=2, sr=sr) * env_adsr(dn, 0.12, 0.15, 0.85, 0.18, sr=sr)
            mix[:, b0:b0 + dn] += pan_mono(drone, 0.0) * 0.28

        # Chord-locked analog bass
        bpat = bass_patterns[bar % len(bass_patterns)]
        step_s = bar_s / len(bpat)
        for si, item in enumerate(bpat):
            if item is None:
                continue
            deg, oct_shift = item
            midi_b = chord[deg % len(chord)] - 12 + oct_shift
            s0 = b0 + int(round(si * step_s * sr))
            bn = min(int(round(step_s * 0.96 * sr)), total_n - s0)
            if bn > 0:
                bn_sig = synth_bass_note(bn, midi_to_freq(midi_b), sr=sr, cutoff=bass_cutoff * sweep, grit=bass_grit)
                mix[:, s0:s0 + bn] += pan_mono(bn_sig, 0.0) * bass_gain

        # Chord-locked stereo arpeggiator
        if bar >= arp_start_bar and arp_pattern:
            a_steps = 4 * arp_rate
            a_step_s = bar_s / a_steps
            for ai in range(a_steps):
                pat_val = arp_pattern[ai % len(arp_pattern)]
                if pat_val is None:
                    continue
                deg, oct_shift = pat_val
                midi_a = chord[deg % len(chord)] + oct_shift
                s0 = b0 + int(round(ai * a_step_s * sr))
                an = min(int(round(a_step_s * 1.15 * sr)), total_n - s0)
                if an > 0:
                    pan_a = -0.34 if (ai % 2 == 0) else 0.34
                    a_sig = synth_arp_note(an, midi_to_freq(midi_a), sr=sr, style=arp_style, cutoff=arp_cutoff * sweep)
                    lead_bus[:, s0:s0 + an] += pan_mono(a_sig, pan_a) * arp_gain

    # Expressive melodic lead line (bar_pos, dur_beats, midi_note, style, vel)
    for bar_pos, dur_beats, midi_n, lstyle, vel in melody_events:
        s0 = int(round(bar_pos * bar_s * sr))
        ln = min(int(round(dur_beats * beat_s * sr)), total_n - s0)
        if ln > 0:
            lsig = synth_lead_note(ln, midi_to_freq(midi_n), sr=sr, style=lstyle)
            lead_bus[:, s0:s0 + ln] += lsig * lead_gain * vel

    # Optional dramatic orchestral-synth / brass stabs
    if stab_events:
        for bar_pos, dur_beats, stab_notes, vel in stab_events:
            s0 = int(round(bar_pos * bar_s * sr))
            ln = min(int(round(dur_beats * beat_s * sr)), total_n - s0)
            if ln > 0:
                st_sig = synth_pad_chord(ln, stab_notes, sr=sr, cutoff=2400, detune=0.0055, attack_s=0.012, release_s=0.14)
                lead_bus[:, s0:s0 + ln] += st_sig * vel

    # Dotted-8th stereo ping-pong delay on melodic/arp bus only (keeps bass & kick tight!)
    if delay_wet > 0:
        lead_bus = ping_pong_delay(lead_bus, 0.75 * beat_s, feedback=delay_fb, wet=delay_wet, sr=sr)

    mix += lead_bus

    # Stereo retro drums
    if drum_style and drum_gain > 0:
        mix += render_drum_track(total_n, bars, bpm, drum_style, sr=sr, rng=rng) * drum_gain

    # True stereo reverb + tail-wrap seamless loop
    mix = stereo_reverb(mix, wet=reverb_wet, decay=reverb_decay, sr=sr)
    return tail_wrap_loop(mix, loop_n)


def _motif_minor(start_bar, root=62, style="brass", vel=1.0, stretch=1.0):
    """Signature 4-note AIRFRYER leitmotif: root -> m3 -> 5th -> #4/b5 menace -> resolution."""
    b = start_bar
    s = stretch
    return [
        (b, 0.75 * s, root, style, vel),
        (b + 0.1875 * s, 0.75 * s, root + 3, style, vel),
        (b + 0.375 * s, 1.0 * s, root + 7, style, vel * 1.05),
        (b + 0.625 * s, 1.35 * s, root + 6, style, vel * 1.08),
    ]


def generate_bgm():
    print("Generating 44.1 kHz stereo multi-section BGM tracks...")

    # 1. Main Title Theme (104 BPM, 24 bars ~55.4s, D minor spooky-cheeky AIRFRYER signature)
    title_chords = [
        [50, 53, 57], [46, 50, 53], [48, 52, 55], [45, 49, 52],
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52, 55],
        # Section A' (drums kick in!)
        [50, 53, 57], [46, 50, 53], [48, 52, 55], [45, 49, 52],
        [50, 53, 57], [53, 57, 60], [46, 50, 53], [45, 49, 52, 55],
        # Section B (cheeky major-wink bridge!)
        [53, 57, 60], [48, 52, 55], [50, 53, 57], [46, 50, 53],
        [53, 57, 60], [48, 52, 55], [43, 46, 50], [45, 49, 52, 55],
    ]
    title_mel = []
    title_mel += _motif_minor(0, 62, "carpenter", 0.85)
    title_mel += [(1.0, 2.0, 65, "carpenter", 0.82), (2.0, 1.5, 67, "carpenter", 0.86), (2.5, 1.5, 64, "carpenter", 0.84), (3.0, 3.0, 61, "carpenter", 0.90)]
    title_mel += _motif_minor(4, 62, "carpenter", 0.88)
    title_mel += [(5.0, 1.8, 69, "carpenter", 0.92), (5.5, 1.8, 67, "carpenter", 0.88), (6.0, 2.0, 65, "carpenter", 0.86), (6.5, 1.5, 62, "carpenter", 0.84), (7.0, 2.8, 64, "brass", 0.90)]
    # A' soaring brass motif
    title_mel += _motif_minor(8, 62, "brass", 1.0)
    title_mel += [(9.0, 1.8, 69, "brass", 1.0), (9.5, 1.2, 67, "brass", 0.94), (10.0, 2.0, 72, "brass", 1.02), (10.5, 1.5, 70, "brass", 0.95), (11.0, 2.8, 69, "brass", 1.0)]
    title_mel += _motif_minor(12, 74, "brass", 0.92)
    title_mel += [(13.0, 2.0, 77, "brass", 0.95), (13.5, 1.5, 76, "brass", 0.90), (14.0, 2.0, 74, "brass", 0.94), (14.5, 1.2, 72, "brass", 0.88), (15.0, 3.0, 69, "brass", 0.96)]
    # Bridge (playful marimba + warm brass!)
    title_mel += [(16.0, 0.9, 69, "marimba", 0.92), (16.25, 0.9, 72, "marimba", 0.95), (16.5, 1.5, 77, "marimba", 1.0),
                  (17.0, 1.0, 76, "marimba", 0.95), (17.5, 1.2, 72, "marimba", 0.90),
                  (18.0, 1.5, 74, "marimba", 0.95), (18.5, 1.2, 72, "marimba", 0.90),
                  (19.0, 2.5, 70, "brass", 0.90),
                  (20.0, 1.2, 72, "brass", 0.94), (20.5, 1.2, 77, "brass", 0.98),
                  (21.0, 1.5, 76, "brass", 0.96), (21.5, 1.2, 72, "brass", 0.90),
                  (22.0, 2.0, 74, "brass", 0.95), (22.5, 1.2, 70, "brass", 0.90),
                  (23.0, 3.2, 69, "brass", 1.0)]
    write_ogg_stereo(
        "bgm_main_title.ogg",
        compose_track(
            104, title_chords,
            bass_patterns=[[(0, 0), None, (0, 0), None, (0, 0), (2, -12), (0, 0), None]],
            arp_pattern=[(0, 12), (1, 12), (2, 12), (1, 12), (0, 24), (2, 12), (1, 12), (2, 12)],
            melody_events=title_mel,
            drum_style="title_groove",
            pad_cutoff=1150, pad_gain=0.28, bass_cutoff=520, bass_gain=0.38,
            arp_style="carpenter", arp_gain=0.16, arp_cutoff=2100, arp_rate=2, arp_start_bar=0,
            lead_gain=0.34, drum_gain=0.40, reverb_wet=0.28, reverb_decay=0.52, delay_wet=0.16, seed=101,
        ),
        target_rms=0.17,
    )

    # 2. Palma Calm (96 BPM, 24 bars = 60.0s, C major sunny Mediterranean Michael Land vibe)
    palma_chords = [
        [48, 52, 55, 59], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 52],
        [48, 52, 55, 59], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 55],
        # Section A' (marimba + Rhodes dialogue)
        [48, 52, 55, 59], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 52],
        [48, 52, 55, 59], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 57],
        # Section B (warm sunny bridge Em7 -> Am7 -> Dm9 -> G13)
        [52, 55, 59, 62], [45, 48, 52, 55], [50, 53, 57, 60], [43, 47, 50, 52],
        [52, 55, 59, 62], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 55],
    ]
    palma_mel = [
        # Bright major inversion of the AIRFRYER motif
        (0.0, 1.0, 72, "rhodes", 0.90), (0.25, 0.9, 76, "rhodes", 0.88), (0.5, 1.5, 79, "rhodes", 0.95),
        (1.0, 1.8, 76, "rhodes", 0.88), (1.5, 1.2, 72, "rhodes", 0.82),
        (2.0, 1.4, 69, "rhodes", 0.88), (2.5, 1.2, 72, "rhodes", 0.85),
        (3.0, 2.2, 74, "rhodes", 0.90), (3.625, 0.8, 71, "marimba", 0.82),
        (4.0, 1.0, 72, "rhodes", 0.92), (4.25, 0.9, 76, "rhodes", 0.88), (4.5, 1.6, 81, "rhodes", 0.96),
        (5.0, 1.5, 79, "rhodes", 0.92), (5.5, 1.4, 76, "rhodes", 0.86),
        (6.0, 1.8, 74, "rhodes", 0.88), (6.5, 1.2, 72, "rhodes", 0.84),
        (7.0, 2.6, 71, "rhodes", 0.90),
        # A' sunny marimba lead
        (8.0, 0.8, 72, "marimba", 0.94), (8.25, 0.8, 74, "marimba", 0.90), (8.5, 0.9, 76, "marimba", 0.96), (8.75, 0.8, 79, "marimba", 0.94),
        (9.0, 1.2, 76, "marimba", 0.92), (9.5, 1.4, 72, "rhodes", 0.86),
        (10.0, 0.9, 69, "marimba", 0.92), (10.25, 0.9, 72, "marimba", 0.90), (10.5, 1.2, 77, "marimba", 0.96),
        (11.0, 2.2, 74, "rhodes", 0.90),
        (12.0, 0.8, 76, "marimba", 0.94), (12.25, 0.8, 79, "marimba", 0.96), (12.5, 1.4, 84, "marimba", 1.0),
        (13.0, 1.2, 81, "marimba", 0.92), (13.5, 1.2, 79, "marimba", 0.90),
        (14.0, 1.5, 77, "marimba", 0.94), (14.5, 1.2, 74, "marimba", 0.88),
        (15.0, 2.8, 76, "rhodes", 0.92),
        # Bridge
        (16.0, 1.8, 79, "rhodes", 0.94), (16.5, 1.4, 76, "rhodes", 0.88),
        (17.0, 1.8, 72, "rhodes", 0.90), (17.5, 1.2, 76, "marimba", 0.86),
        (18.0, 1.6, 74, "rhodes", 0.92), (18.5, 1.2, 77, "rhodes", 0.90),
        (19.0, 2.4, 79, "rhodes", 0.95),
        (20.0, 1.2, 76, "marimba", 0.92), (20.25, 1.0, 79, "marimba", 0.94), (20.5, 1.4, 83, "marimba", 0.96),
        (21.0, 1.6, 81, "rhodes", 0.94), (21.5, 1.2, 76, "rhodes", 0.88),
        (22.0, 1.8, 77, "rhodes", 0.94), (22.5, 1.2, 74, "rhodes", 0.88),
        (23.0, 2.6, 74, "rhodes", 0.92), (23.75, 0.8, 71, "marimba", 0.86),
    ]
    write_ogg_stereo(
        "bgm_palma_calm.ogg",
        compose_track(
            96, palma_chords,
            bass_patterns=[[(0, 0), None, None, (2, 0), None, None, (1, 0), None]],
            arp_pattern=[(0, 12), (1, 12), (2, 12), (3, 12), (2, 12), (1, 12), (2, 12), None],
            melody_events=palma_mel,
            drum_style="bossa_light",
            pad_cutoff=1250, pad_gain=0.23, bass_cutoff=480, bass_gain=0.35,
            arp_style="marimba", arp_gain=0.16, arp_cutoff=2400, arp_rate=2, arp_start_bar=0,
            lead_gain=0.36, drum_gain=0.34, reverb_wet=0.24, reverb_decay=0.45, delay_wet=0.12, seed=102,
        ),
        target_rms=0.165,
    )

    # 3. Act 2 Mischief (114 BPM, 24 bars ~50.5s, A minor sneaky Day-of-the-Tentacle vibe)
    misc_chords = [
        [45, 48, 52], [50, 53, 57], [41, 45, 48], [40, 44, 47, 50],
        [45, 48, 52], [50, 53, 57], [48, 52, 55], [40, 44, 47, 50],
        # Section A' (playful call-and-response)
        [45, 48, 52], [50, 53, 57], [41, 45, 48], [40, 44, 47, 50],
        [45, 48, 52], [43, 47, 50], [41, 45, 48], [40, 44, 47, 50],
        # Section B (sneaky Attic / living-room exploration bridge)
        [48, 52, 55], [43, 47, 50], [50, 53, 57], [40, 44, 47, 50],
        [48, 52, 55], [43, 47, 50], [41, 45, 48], [40, 44, 47, 50],
    ]
    misc_mel = [
        (0.0, 0.5, 69, "pizz", 0.96), (0.25, 0.5, 72, "pizz", 0.90), (0.5, 0.5, 76, "pizz", 0.94), (0.75, 0.5, 75, "pizz", 0.92),
        (1.0, 0.7, 74, "marimba", 0.95), (1.5, 0.6, 69, "pizz", 0.88),
        (2.0, 0.6, 72, "pizz", 0.92), (2.25, 0.6, 69, "pizz", 0.86), (2.5, 0.9, 65, "marimba", 0.92),
        (3.0, 1.4, 68, "marimba", 0.95), (3.5, 0.6, 64, "pizz", 0.84),
        (4.0, 0.5, 69, "pizz", 0.96), (4.25, 0.5, 72, "pizz", 0.92), (4.5, 0.7, 76, "marimba", 0.96), (4.75, 0.6, 74, "pizz", 0.90),
        (5.0, 0.8, 77, "marimba", 0.95), (5.5, 0.6, 74, "pizz", 0.88),
        (6.0, 0.9, 76, "marimba", 0.94), (6.5, 0.6, 72, "pizz", 0.88),
        (7.0, 1.5, 71, "marimba", 0.96),
        # A' octave bounce
        (8.0, 0.5, 76, "marimba", 0.96), (8.25, 0.5, 72, "pizz", 0.90), (8.5, 0.8, 81, "marimba", 1.0),
        (9.0, 0.6, 77, "pizz", 0.92), (9.5, 0.6, 74, "pizz", 0.90),
        (10.0, 0.8, 72, "marimba", 0.94), (10.5, 0.6, 77, "pizz", 0.92),
        (11.0, 1.4, 76, "marimba", 0.96), (11.5, 0.6, 71, "pizz", 0.88),
        (12.0, 0.5, 69, "pizz", 0.95), (12.25, 0.5, 72, "pizz", 0.92), (12.5, 0.7, 76, "marimba", 0.98),
        (13.0, 0.8, 79, "marimba", 0.95), (13.5, 0.6, 74, "pizz", 0.88),
        (14.0, 0.9, 77, "marimba", 0.96), (14.5, 0.6, 72, "pizz", 0.90),
        (15.0, 1.6, 76, "brass", 0.92),
        # Bridge
        (16.0, 1.0, 72, "marimba", 0.94), (16.5, 0.8, 76, "marimba", 0.92),
        (17.0, 1.0, 74, "marimba", 0.94), (17.5, 0.8, 71, "pizz", 0.88),
        (18.0, 1.0, 77, "marimba", 0.95), (18.5, 0.8, 74, "pizz", 0.90),
        (19.0, 1.4, 76, "pizz", 0.92), (19.5, 0.8, 68, "pizz", 0.88),
        (20.0, 0.8, 79, "marimba", 0.96), (20.5, 0.8, 76, "pizz", 0.90),
        (21.0, 0.9, 74, "marimba", 0.94), (21.5, 0.6, 71, "pizz", 0.88),
        (22.0, 1.0, 72, "marimba", 0.95), (22.5, 0.8, 69, "pizz", 0.90),
        (23.0, 1.6, 68, "marimba", 0.96),
    ]
    write_ogg_stereo(
        "bgm_act2_mischief.ogg",
        compose_track(
            114, misc_chords,
            bass_patterns=[[(0, 0), None, (0, 12), None, (2, 0), None, (0, 0), (1, 0)]],
            arp_pattern=[(0, 12), None, (2, 12), (1, 12), None, (2, 12), (0, 24), None],
            melody_events=misc_mel,
            drum_style="mischief",
            pad_cutoff=1050, pad_gain=0.18, bass_cutoff=640, bass_gain=0.38,
            arp_style="pizz", arp_gain=0.19, arp_cutoff=1900, arp_rate=2, arp_start_bar=0,
            lead_gain=0.35, drum_gain=0.38, reverb_wet=0.20, reverb_decay=0.40, delay_wet=0.14, seed=103,
        ),
        target_rms=0.17,
    )

    # 4. Suspense Low (108 BPM, 24 bars = 53.3s, authentic John Carpenter nocturnal dread)
    susp_chords = [
        [50, 53, 57], [50, 53, 57], [46, 50, 53], [45, 49, 52],
        [50, 53, 57], [50, 53, 57], [43, 46, 50], [45, 49, 52, 55],
        # Section A' (cold bell motif emerges)
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52],
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52, 55],
        # Section B (Phrygian horror bridge: Eb -> Dm -> C#dim7 -> A7)
        [51, 55, 58], [50, 53, 57], [49, 52, 55, 58], [45, 49, 52, 55],
        [51, 55, 58], [50, 53, 57], [46, 50, 53], [45, 49, 52, 55],
    ]
    susp_mel = []
    susp_mel += _motif_minor(8, 62, "carpenter", 0.96, stretch=1.6)
    susp_mel += _motif_minor(12, 74, "carpenter", 0.88, stretch=1.6)
    susp_mel += [
        (16.0, 3.2, 75, "carpenter", 0.96), (17.0, 3.2, 74, "carpenter", 0.95),
        (18.0, 2.2, 73, "carpenter", 0.98), (18.5, 1.8, 70, "carpenter", 0.90),
        (19.0, 3.4, 69, "carpenter", 0.94),
        (20.0, 3.0, 75, "brass", 0.82), (21.0, 3.0, 74, "brass", 0.84),
        (22.0, 2.8, 70, "carpenter", 0.92), (23.0, 3.4, 69, "carpenter", 0.94),
    ]
    write_ogg_stereo(
        "bgm_suspense_low.ogg",
        compose_track(
            108, susp_chords,
            bass_patterns=[[(0, 0), None, (0, 0), None, (0, 0), None, (0, 0), (2, -12)]],
            arp_pattern=[(2, 12), (0, 12), (1, 12), (0, 12), (2, 12), (0, 12), (1, 12), (0, 24)],
            melody_events=susp_mel,
            drum_style="carpenter_pulse",
            pad_cutoff=760, pad_gain=0.28, bass_cutoff=390, bass_gain=0.38, bass_grit=0.18, bass_sub_drone=True,
            arp_style="carpenter", arp_gain=0.20, arp_cutoff=1850, arp_rate=2, arp_start_bar=0,
            lead_gain=0.32, drum_gain=0.36, reverb_wet=0.34, reverb_decay=0.58, delay_wet=0.22, delay_fb=0.32, seed=104,
        ),
        target_rms=0.17,
    )

    # 5. Heat Rising (132 BPM, 28 bars ~50.9s, driving 03:14 Escape-from-New-York sauna tension)
    heat_chords = [
        [50, 53, 57], [50, 53, 57], [46, 50, 53], [48, 52, 55],
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52, 55],
        # Section A' (menacing brass motif)
        [50, 53, 57], [46, 50, 53], [48, 52, 55], [45, 49, 52],
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52, 55],
        # Section B (rising claustrophobic tension)
        [51, 55, 58], [50, 53, 57], [49, 52, 55, 58], [45, 49, 52, 55],
        [51, 55, 58], [48, 52, 55], [50, 53, 57], [45, 49, 52, 55],
        # Turnaround sprint
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52, 55],
    ]
    heat_mel = []
    heat_mel += _motif_minor(8, 62, "brass", 1.0)
    heat_mel += [(9.0, 1.5, 70, "brass", 0.96), (9.5, 1.5, 69, "brass", 0.94), (10.0, 1.8, 72, "brass", 1.0), (11.0, 2.5, 69, "brass", 0.98)]
    heat_mel += _motif_minor(12, 74, "synthwave", 0.96)
    heat_mel += [(13.0, 1.5, 79, "synthwave", 1.0), (13.5, 1.2, 77, "synthwave", 0.96), (14.0, 1.8, 74, "synthwave", 0.98), (15.0, 2.6, 73, "brass", 1.0)]
    heat_mel += [(16.0, 2.0, 75, "brass", 1.0), (17.0, 2.0, 74, "brass", 0.98), (18.0, 2.0, 73, "brass", 1.0), (19.0, 2.4, 76, "brass", 1.0),
                 (20.0, 2.0, 75, "synthwave", 1.0), (21.0, 2.0, 72, "synthwave", 0.96), (22.0, 1.5, 74, "synthwave", 1.0), (23.0, 2.5, 76, "brass", 1.02)]
    heat_mel += _motif_minor(24, 74, "synthwave", 1.02)
    heat_mel += [(25.0, 1.8, 82, "synthwave", 1.0), (26.0, 1.8, 79, "synthwave", 0.98), (27.0, 2.8, 73, "brass", 1.04)]
    heat_stabs = [
        (0.0, 0.7, [50, 53, 57, 62], 0.30), (2.0, 0.7, [46, 50, 53, 58], 0.28),
        (4.0, 0.7, [50, 53, 57, 62], 0.32), (6.0, 0.7, [43, 46, 50, 55], 0.30),
        (7.5, 0.6, [45, 49, 52, 55], 0.34),
    ]
    write_ogg_stereo(
        "bgm_heat_rising.ogg",
        compose_track(
            132, heat_chords,
            bass_patterns=[[(0, 0), (0, 12), (0, 0), (0, 12), (0, 0), (0, 12), (2, -12), (0, 12)]],
            arp_pattern=[(0, 12), (2, 12), (1, 12), (0, 24), (0, 12), (2, 12), (1, 12), (2, 12)],
            melody_events=heat_mel,
            stab_events=heat_stabs,
            drum_style="synthwave_drive",
            pad_cutoff=1250, pad_gain=0.22, bass_cutoff=680, bass_gain=0.40, bass_grit=0.28,
            arp_style="bell", arp_gain=0.18, arp_cutoff=2500, arp_rate=2, arp_start_bar=0,
            lead_gain=0.35, drum_gain=0.46, reverb_wet=0.24, reverb_decay=0.46, delay_wet=0.16, seed=105,
        ),
        target_rms=0.19,
    )

    # 6. Overdrive Sauna (158 BPM, 32 bars ~48.6s, frantic boss-fight convection climax)
    over_chords = [
        [50, 53, 57], [50, 53, 57], [46, 50, 53], [45, 49, 52, 55],
        [50, 53, 57], [44, 50, 53, 56], [46, 50, 53], [45, 49, 52, 55],
        [50, 53, 57], [53, 57, 60], [46, 50, 53], [45, 49, 52, 55],
        [50, 53, 57], [44, 50, 53, 56], [43, 46, 50], [45, 49, 52, 55],
        # Bridge (screaming siren climb!)
        [51, 55, 58], [50, 53, 57], [49, 52, 55, 58], [45, 49, 52, 55],
        [51, 55, 58], [48, 52, 55], [46, 50, 53], [45, 49, 52, 55],
        # Final double-time motif sprint
        [50, 53, 57], [46, 50, 53], [44, 50, 53, 56], [45, 49, 52, 55],
        [50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52, 55],
    ]
    over_mel = []
    for bar_s_i in (0, 8, 24):
        over_mel += _motif_minor(bar_s_i, 74, "synthwave", 1.0)
        over_mel += [(bar_s_i + 1.0, 0.9, 86, "synthwave", 1.0), (bar_s_i + 1.5, 0.9, 85, "synthwave", 0.96),
                     (bar_s_i + 2.0, 1.4, 82, "synthwave", 1.0), (bar_s_i + 2.5, 0.9, 81, "synthwave", 0.95),
                     (bar_s_i + 3.0, 2.2, 79, "synthwave", 1.0), (bar_s_i + 3.5, 1.2, 76, "brass", 1.0)]
    for bar_s_i in (4, 12, 28):
        over_mel += [(bar_s_i, 1.0, 81, "synthwave", 1.0), (bar_s_i + 0.5, 1.0, 86, "synthwave", 1.02),
                     (bar_s_i + 1.0, 1.4, 80, "synthwave", 1.0), (bar_s_i + 1.5, 1.0, 77, "synthwave", 0.96),
                     (bar_s_i + 2.0, 1.6, 82, "synthwave", 1.0), (bar_s_i + 3.0, 2.2, 85, "brass", 1.04)]
    over_mel += [
        (16.0, 1.8, 87, "synthwave", 1.0), (17.0, 1.8, 86, "synthwave", 1.0), (18.0, 1.8, 85, "synthwave", 1.02), (19.0, 2.2, 81, "brass", 1.04),
        (20.0, 1.8, 87, "synthwave", 1.0), (21.0, 1.8, 84, "synthwave", 0.98), (22.0, 1.8, 82, "synthwave", 1.0), (23.0, 2.4, 85, "brass", 1.05),
    ]
    over_stabs = [
        (b, 0.55, over_chords[b] + [over_chords[b][0] + 12], 0.34)
        for b in (0, 2, 4, 6, 15, 16, 18, 23, 24, 26, 28, 30, 31)
    ]
    write_ogg_stereo(
        "bgm_overdrive_sauna.ogg",
        compose_track(
            158, over_chords,
            bass_patterns=[[(0, 0), (0, 12), (0, 0), (0, 12), (0, 0), (0, 12), (0, 0), (2, 0)]],
            arp_pattern=[(0, 12), (1, 12), (2, 12), (0, 24), (2, 12), (1, 12), (0, 12), (2, 24)],
            melody_events=over_mel,
            stab_events=over_stabs,
            drum_style="overdrive_boss",
            pad_cutoff=1550, pad_gain=0.22, bass_cutoff=820, bass_gain=0.42, bass_grit=0.42,
            arp_style="bell", arp_gain=0.19, arp_cutoff=2900, arp_rate=2, arp_start_bar=0,
            lead_gain=0.35, drum_gain=0.50, reverb_wet=0.22, reverb_decay=0.42, delay_wet=0.15, delay_fb=0.26, seed=106,
        ),
        target_rms=0.20,
    )

    # 7. Credits Synth Anthem (118 BPM, 32 bars ~65.1s, nostalgic 80s Am -> C major triumph!)
    cred_chords = [
        # Verse (nostalgic minor)
        [45, 48, 52], [41, 45, 48], [48, 52, 55], [43, 47, 50],
        [45, 48, 52], [41, 45, 48], [50, 53, 57], [40, 44, 47, 50],
        # Chorus (soaring synthwave!)
        [48, 52, 55, 59], [43, 47, 50, 55], [45, 48, 52, 55], [41, 45, 48, 52],
        [48, 52, 55, 59], [43, 47, 50, 55], [41, 45, 48, 52], [43, 47, 50, 55],
        # Bridge (triumphant Airfryer motif in bright C major!)
        [45, 48, 52], [41, 45, 48], [48, 52, 55], [43, 47, 50],
        [41, 45, 48], [50, 53, 57], [43, 47, 50], [43, 47, 50, 55],
        # Final Anthem Chorus
        [48, 52, 55, 59], [43, 47, 50, 55], [45, 48, 52, 55], [41, 45, 48, 52],
        [48, 52, 55, 59], [43, 47, 50, 55], [41, 45, 48, 52], [43, 47, 50, 55],
    ]
    cred_mel = [
        # Verse
        (0.0, 1.8, 76, "synthwave", 0.92), (0.5, 1.4, 72, "synthwave", 0.88),
        (1.0, 1.8, 77, "synthwave", 0.94), (1.5, 1.2, 72, "synthwave", 0.86),
        (2.0, 2.0, 79, "synthwave", 0.96), (2.5, 1.2, 76, "synthwave", 0.90),
        (3.0, 2.6, 74, "synthwave", 0.94),
        (4.0, 1.6, 76, "synthwave", 0.92), (4.5, 1.4, 72, "synthwave", 0.88),
        (5.0, 1.8, 77, "synthwave", 0.94), (5.5, 1.2, 76, "synthwave", 0.90),
        (6.0, 1.8, 74, "synthwave", 0.94), (6.5, 1.2, 77, "synthwave", 0.92),
        (7.0, 2.6, 76, "brass", 0.96),
        # Chorus (bars 8..15)
        (8.0, 1.5, 79, "synthwave", 1.0), (8.5, 1.2, 84, "synthwave", 1.04),
        (9.0, 1.8, 83, "synthwave", 1.0), (9.5, 1.2, 79, "synthwave", 0.94),
        (10.0, 2.0, 81, "synthwave", 1.0), (10.5, 1.2, 76, "synthwave", 0.92),
        (11.0, 2.6, 77, "synthwave", 0.98),
        (12.0, 1.5, 79, "synthwave", 1.0), (12.5, 1.2, 84, "synthwave", 1.04),
        (13.0, 1.8, 83, "synthwave", 1.0), (13.5, 1.2, 86, "synthwave", 1.04),
        (14.0, 2.0, 81, "synthwave", 1.0), (14.5, 1.2, 77, "synthwave", 0.94),
        (15.0, 2.8, 79, "brass", 1.02),
        # Bridge quoting motif
        (16.0, 0.9, 72, "rhodes", 0.92), (16.25, 0.9, 76, "rhodes", 0.92), (16.5, 1.5, 79, "rhodes", 0.96),
        (17.0, 1.8, 77, "rhodes", 0.94), (17.5, 1.2, 72, "rhodes", 0.88),
        (18.0, 1.8, 79, "brass", 0.96), (18.5, 1.2, 76, "brass", 0.90),
        (19.0, 2.6, 74, "brass", 0.96),
        (20.0, 1.8, 77, "synthwave", 0.96), (21.0, 1.8, 74, "synthwave", 0.96),
        (22.0, 1.8, 79, "synthwave", 0.98), (23.0, 2.8, 83, "brass", 1.02),
        # Final soaring chorus (bars 24..31)
        (24.0, 1.5, 84, "synthwave", 1.04), (24.5, 1.2, 79, "synthwave", 0.98),
        (25.0, 1.8, 83, "synthwave", 1.02), (25.5, 1.2, 79, "synthwave", 0.96),
        (26.0, 2.0, 81, "synthwave", 1.02), (26.5, 1.2, 76, "synthwave", 0.94),
        (27.0, 2.6, 77, "synthwave", 1.0),
        (28.0, 1.5, 84, "synthwave", 1.04), (28.5, 1.2, 86, "synthwave", 1.05),
        (29.0, 1.8, 83, "synthwave", 1.02), (29.5, 1.2, 79, "synthwave", 0.98),
        (30.0, 2.0, 81, "synthwave", 1.02), (30.5, 1.2, 77, "synthwave", 0.96),
        (31.0, 3.0, 79, "brass", 1.04),
    ]
    write_ogg_stereo(
        "bgm_credits_synth.ogg",
        compose_track(
            118, cred_chords,
            bass_patterns=[[(0, 0), None, (0, 0), (0, 12), (0, 0), None, (2, -12), (0, 0)]],
            arp_pattern=[(0, 12), (1, 12), (2, 12), (0, 24), (2, 12), (1, 12), (2, 12), (0, 24)],
            melody_events=cred_mel,
            drum_style="credits_80s",
            pad_cutoff=1450, pad_gain=0.28, bass_cutoff=620, bass_gain=0.38, bass_grit=0.08,
            arp_style="bell", arp_gain=0.17, arp_cutoff=2550, arp_rate=2, arp_start_bar=0,
            lead_gain=0.35, drum_gain=0.42, reverb_wet=0.28, reverb_decay=0.52, delay_wet=0.18, delay_fb=0.28, seed=107,
        ),
        target_rms=0.185,
    )


def generate_sfx():
    print("Generating Foley SFX & upgraded stereo musical stings...")
    rng = np.random.default_rng(123)

    # CLAC! (heavy metallic basket slam + sub-bass punch)
    n = int(0.45 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    sub = np.sin(2.0 * np.pi * np.cumsum(140 * np.exp(-t * 22) + 34) / SAMPLE_RATE) * np.exp(-t * 11)
    metal = (
        np.sin(2.0 * np.pi * 620 * t) * 0.5
        + np.sin(2.0 * np.pi * 1340 * t) * 0.4
        + np.sin(2.0 * np.pi * 2410 * t) * 0.3
    ) * np.exp(-t * 28)
    click = bandpass(rng.standard_normal(n), 800, 5000) * np.exp(-t * 60)
    write_ogg("sfx_clac.ogg", add_reverb(sub * 1.1 + metal * 0.7 + click * 0.9, (29, 67), (0.3, 0.15)), gain=0.92)

    # PFFFT-XSSS! (hot air burst & sizzling oil)
    n = int(1.1 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    noise = rng.standard_normal(n)
    whoosh = bandpass(noise, 350, 2200) * np.clip(t / 0.04, 0, 1) * np.exp(-t * 2.8)
    sizzle = highpass(noise, 3800) * np.clip((t - 0.08) / 0.06, 0, 1) * np.exp(-(t - 0.08).clip(0) * 2.0)
    write_ogg("sfx_pffft_xsss.ogg", whoosh * 0.9 + sizzle * 0.7, gain=0.80)

    # PING! (cheerful yet sinister reverberant metallic timer bell)
    n = int(1.6 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    bell = (
        np.sin(2.0 * np.pi * 2093.0 * t) * 0.7
        + np.sin(2.0 * np.pi * 4186.0 * t) * 0.35
        + np.sin(2.0 * np.pi * 5588.0 * t) * 0.22
        + np.sin(2.0 * np.pi * 3140.0 * t) * 0.18
    ) * np.exp(-t * 2.9)
    strike = highpass(rng.standard_normal(n), 4000) * np.exp(-t * 140) * 0.3
    write_ogg("sfx_ping.ogg", add_reverb(bell + strike, (83, 179, 311), (0.38, 0.24, 0.12)), gain=0.88)

    # Fan hum (loopable deep convection turbine)
    n = int(2.5 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    hum = (
        np.sin(2.0 * np.pi * 72.0 * t) * 0.45
        + np.sin(2.0 * np.pi * 144.0 * t) * 0.28
        + np.sin(2.0 * np.pi * 216.0 * t) * 0.15
        + 0.18 * bandpass(rng.standard_normal(n), 180, 950)
    )
    hum *= 0.88 + 0.12 * np.sin(2.0 * np.pi * 4.0 * t)
    write_ogg("sfx_fan_hum.ogg", hum, gain=0.70)

    # Breathing (labored rapid breaths for Prologue)
    n = int(2.8 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    env = np.zeros(n)
    for center, width, amp in [(0.55, 0.22, 0.9), (1.35, 0.20, 1.0), (2.15, 0.24, 0.85)]:
        env += amp * np.exp(-((t - center) ** 2) / (2 * width ** 2))
    breath = bandpass(rng.standard_normal(n), 300, 1600) * env
    write_ogg("sfx_breathing.ogg", breath, gain=0.72)

    # Palma rooftop birds ambience (gentle chirps)
    n = int(4.0 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    birds = np.zeros(n)
    for start_s, f0, f1, dur in [(0.3, 2800, 3900, 0.12), (0.48, 3500, 2900, 0.10), (1.4, 2400, 3600, 0.14),
                                 (1.62, 3300, 4100, 0.09), (2.6, 3000, 2200, 0.13), (3.1, 2700, 3800, 0.11),
                                 (3.26, 3600, 4300, 0.10)]:
        s = int(start_s * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        ct = np.arange(ln) / SAMPLE_RATE
        freq = np.linspace(f0, f1, ln)
        birds[s:s + ln] += np.sin(2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.sin(np.pi * ct / dur) * 0.45
    breeze = bandpass(rng.standard_normal(n), 150, 650) * 0.08
    write_ogg("sfx_birds_palma.ogg", add_reverb(birds + breeze, (95, 210), (0.25, 0.12)), gain=0.65)

    # Intermittent power drill (Act 2 living room)
    n = int(2.2 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    gate = ((t > 0.1) & (t < 0.75)) | ((t > 1.05) & (t < 1.9))
    dr = saw(t, 165.0) * 0.5 + bandpass(rng.standard_normal(n), 600, 2600) * 0.5
    dr = lowpass(dr, 1800) * gate.astype(np.float64)
    write_ogg("sfx_drill.ogg", dr, gain=0.60)

    # Eyebrow sizzle
    n = int(0.65 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    sz = highpass(rng.standard_normal(n), 3200) * np.exp(-t * 4.5) * (0.6 + 0.4 * np.sin(2 * np.pi * 45 * t))
    write_ogg("sfx_eyebrow_sizzle.ogg", sz, gain=0.78)

    # Dual stomach growl
    n = int(1.2 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    f = 95.0 - 30.0 * (t / 1.2) + 12.0 * np.sin(2 * np.pi * 9 * t)
    gr = np.sin(2.0 * np.pi * np.cumsum(f) / SAMPLE_RATE) * np.sin(np.pi * t / 1.2)
    gr += 0.35 * lowpass(rng.standard_normal(n), 280) * np.sin(np.pi * t / 1.2)
    write_ogg("sfx_stomach_growl.ogg", gr, gain=0.75)

    # Door slam BANG!
    n = int(0.65 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    bang = np.sin(2 * np.pi * np.cumsum(160 * np.exp(-t * 20) + 32) / SAMPLE_RATE) * np.exp(-t * 8)
    wood = bandpass(rng.standard_normal(n), 180, 1400) * np.exp(-t * 18)
    write_ogg("sfx_door_slam.ogg", add_reverb(bang * 1.2 + wood * 0.9, (43, 97), (0.35, 0.18)), gain=0.94)

    # Door open (brass latch snick + short wooden hinge creak)
    n = int(0.32 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    latch_env = np.exp(-t / 0.015) * (t < 0.06)
    latch_sig = bandpass(rng.standard_normal(n), 1400, 3800) * latch_env * 1.2
    creak_t = np.clip((t - 0.08) / 0.22, 0.0, 1.0)
    creak_gate = ((t >= 0.08) & (t <= 0.30)).astype(np.float64) * np.sin(np.pi * creak_t)
    creak_freq = np.where(creak_t < 0.5, 240.0 + 240.0 * creak_t, 360.0 - 140.0 * (creak_t - 0.5))
    creak_phase = np.cumsum(creak_freq) / SAMPLE_RATE
    creak_raw = (2.0 * (creak_phase % 1.0) - 1.0) * 0.55 + np.where((creak_phase % 1.0) < 0.3, 0.45, -0.45)
    creak_sig = bandpass(creak_raw, 300, 1600) * creak_gate * 0.55
    write_ogg("sfx_door_open.ogg", add_reverb(latch_sig + creak_sig, (29, 61), (0.22, 0.10)), gain=0.78)

    # Door close (solid wooden panel thud + latch snick)
    n = int(0.28 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    thud = np.sin(2.0 * np.pi * np.cumsum(95.0 - 53.0 * np.clip(t / 0.12, 0.0, 1.0)) / SAMPLE_RATE) * np.exp(-t * 16.0)
    thud_wood = bandpass(rng.standard_normal(n), 180, 900) * np.exp(-t * 22.0) * 0.85
    snick_t = np.maximum(t - 0.06, 0.0)
    snick = bandpass(rng.standard_normal(n), 1600, 4200) * np.exp(-snick_t / 0.010) * (t >= 0.06) * 0.75
    write_ogg("sfx_door_close.ogg", add_reverb(thud * 1.1 + thud_wood + snick, (31, 67), (0.24, 0.10)), gain=0.84)

    # Sliding glass door (aluminum track rumble + rail hiss + frame stop)
    n = int(0.42 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    slide_env = np.clip(t / 0.04, 0.0, 1.0) * np.clip((0.36 - t) / 0.04, 0.0, 1.0) * (t <= 0.36)
    noise_s = rng.standard_normal(n)
    rumble = bandpass(noise_s, 260, 1100) * slide_env * 0.75
    hiss = bandpass(rng.standard_normal(n), 1800, 3200) * slide_env * 0.35
    stop_t = np.maximum(t - 0.36, 0.0)
    stop_thud = np.sin(2.0 * np.pi * np.cumsum(140.0 * np.exp(-stop_t * 35.0) + 45.0) / SAMPLE_RATE) * np.exp(-stop_t * 36.0) * (t >= 0.36) * 0.9
    stop_clink = bandpass(rng.standard_normal(n), 900, 2600) * np.exp(-stop_t * 48.0) * (t >= 0.36) * 0.55
    write_ogg("sfx_door_slide.ogg", add_reverb(rumble + hiss + stop_thud + stop_clink, (23, 53), (0.18, 0.08)), gain=0.80)

    # CRAC-XSSS! (cold water thermal shock + massive steam cloud)
    n = int(1.8 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    crac = bandpass(rng.standard_normal(n), 400, 3500) * np.exp(-t * 26) * 1.4
    steam = highpass(rng.standard_normal(n), 2000) * np.clip(t / 0.05, 0, 1) * np.exp(-t * 1.2)
    write_ogg("sfx_crac_xsss.ogg", crac + steam * 0.95, gain=0.76)

    # CLANG! (metal pot hitting digital panel + spark pop)
    n = int(0.95 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    clang = (
        np.sin(2 * np.pi * 410 * t) * 0.6
        + np.sin(2 * np.pi * 890 * t) * 0.45
        + np.sin(2 * np.pi * 1675 * t) * 0.35
        + np.sin(2 * np.pi * 2390 * t) * 0.25
    ) * np.exp(-t * 6.5)
    spark = highpass(rng.standard_normal(n), 4500) * np.exp(-t * 35) * 0.5
    write_ogg("sfx_clang.ogg", add_reverb(clang + spark, (37, 89), (0.3, 0.16)), gain=0.80)

    # Wallapop notification ding
    n = int(0.55 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    d1 = np.sin(2 * np.pi * 1046.5 * t) * np.exp(-t * 9.0)
    d2 = np.where(t > 0.11, np.sin(2 * np.pi * 1318.5 * (t - 0.11)) * np.exp(-(t - 0.11) * 7.5), 0.0)
    write_ogg("sfx_wallapop_ding.ogg", d1 * 0.65 + d2 * 0.75, gain=0.78)

    # Subtle UI click
    n = int(0.06 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    click = np.sin(2 * np.pi * 1100 * t) * np.exp(-t * 90)
    write_ogg("sfx_ui_click.ogg", click, gain=0.55)

    # Loopable running cold tap water (Act 3 kitchen sink)
    rng_w = np.random.default_rng(777)
    n = int(2.0 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    n1 = rng_w.standard_normal(n)
    n2 = rng_w.standard_normal(n)
    n3 = rng_w.standard_normal(n)
    stream = bandpass(n1, 750, 3600) * 0.65
    burble = bandpass(n2, 240, 680) * (0.45 + 0.15 * np.sin(2.0 * np.pi * 5.5 * t))
    drops = bandpass(n3, 3400, 6500) * 0.25 * (0.7 + 0.3 * np.sin(2.0 * np.pi * 11.0 * t))
    water = stream + burble + drops
    write_ogg("sfx_faucet_water.ogg", crossfade_loop(water, 60), gain=0.78)

    # Crisp CRT channel switch + brief static burst (Living Room TV)
    rng_tv = np.random.default_rng(1989)
    n = int(0.35 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    cl = np.sin(2 * np.pi * 1600 * t) * np.exp(-t * 140) * 0.7
    st = bandpass(rng_tv.standard_normal(n), 900, 5200) * np.exp(-t * 7.5) * 0.85
    write_ogg("sfx_tv_static.ogg", cl + st, gain=0.60)

    # Upgraded 44.1 kHz STEREO 80s fuzzy bass + dual-tracked alt-rock chord sting (Pixies VHS)
    sr_s = BGM_SR
    n = int(2.0 * sr_s)
    t = np.arange(n) / sr_s
    riff = np.zeros((2, n), dtype=np.float64)
    roots = [82.41, 138.59, 103.83, 110.0]
    seg = int(0.45 * sr_s)
    for i, f0 in enumerate(roots):
        s0 = i * seg
        s1 = min(n, s0 + seg)
        lt = np.arange(s1 - s0) / sr_s
        env_r = np.minimum(1.0, lt / 0.010) * np.exp(-lt * 2.5)
        bass = np.tanh((np.sin(2 * np.pi * f0 * lt) + 0.55 * bl_saw(lt, f0, sr_s, 6)) * 2.3) * 0.50
        # Dual-tracked stereo fuzz guitar power chords (panned L/R with micro-detune!)
        g_l = np.tanh((bl_saw(lt, f0 * 3.99, sr_s, 8) + 0.7 * bl_saw(lt, f0 * 5.98, sr_s, 6)) * 1.9) * 0.28
        g_r = np.tanh((bl_saw(lt, f0 * 4.01, sr_s, 8) + 0.7 * bl_saw(lt, f0 * 6.02, sr_s, 6)) * 1.9) * 0.28
        riff[0, s0:s1] += (bass + g_l) * env_r
        riff[1, s0:s1] += (bass + g_r) * env_r
        # Crisp punchy kick + snare accents
        if i % 2 == 0:
            kn = min(int(0.14 * sr_s), s1 - s0)
            kt = np.arange(kn) / sr_s
            kick = np.sin(2 * np.pi * np.cumsum(145 * np.exp(-kt * 28) + 46) / sr_s) * np.exp(-kt * 16) * 0.55
            riff[:, s0:s0 + kn] += kick
        else:
            sn = min(int(0.11 * sr_s), s1 - s0)
            st_n = np.arange(sn) / sr_s
            snare = bandpass(rng_tv.standard_normal(sn), 900, 4800, sr=sr_s) * np.exp(-st_n * 24) * 0.42
            riff[:, s0:s0 + sn] += snare
    riff = bandpass(riff, 60, 4400, order=2, sr=sr_s)
    riff = stereo_reverb(riff, wet=0.22, decay=0.40, sr=sr_s)
    tail_fade = np.minimum(1.0, (2.0 - t) / 0.16)
    write_ogg_stereo("sfx_pixies_riff.ogg", riff * tail_fade, sr=sr_s, target_rms=0.19, peak_limit=0.86, q=5)

    # Soft fabric pat + gentle warm plushie squeak (Mic pickup / drop / talk)
    rng_m = np.random.default_rng(313)
    n = int(0.18 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    pat = bandpass(rng_m.standard_normal(n), 320, 1400) * np.exp(-t * 36) * 0.55
    freq = 620.0 + 380.0 * np.sin(np.pi * np.clip(t / 0.13, 0.0, 1.0))
    phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    sq = np.sin(phase) * np.exp(-((t - 0.055) / 0.038) ** 2) * 0.45
    write_ogg("sfx_plush_squeak.ogg", pat + sq, gain=0.55)

    # Low muffled thermal relay / heartbeat thump-tick (Act 3 >= 70 C)
    n = int(0.16 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    th1 = np.sin(2 * np.pi * 68 * t) * np.exp(-t * 28) * 0.85
    th2 = np.sin(2 * np.pi * 54 * np.maximum(0.0, t - 0.075)) * (t >= 0.075) * np.exp(-(t - 0.075) * 34) * 0.55
    tk = np.sin(2 * np.pi * 1950 * t) * np.exp(-t * 160) * 0.18
    write_ogg("sfx_heat_tick.ogg", th1 + th2 + tk, gain=0.50)

    # --- Ambient Room Beds (seamless crossfaded loops) ---
    rng_a = np.random.default_rng(707)
    n = int(4.25 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    breeze = bandpass(rng_a.standard_normal(n), 180, 950) * (0.55 + 0.35 * np.sin(2.0 * np.pi * 0.48 * t))
    chirps = np.zeros(n)
    for t0, f0, f1 in [(0.75, 2900, 3800), (1.02, 3200, 2600), (2.55, 3100, 4100), (2.78, 3500, 2950)]:
        s0 = int(t0 * SAMPLE_RATE)
        cn = int(0.11 * SAMPLE_RATE)
        ct = np.arange(cn) / SAMPLE_RATE
        cf = f0 + (f1 - f0) * (ct / 0.11)
        chirps[s0:s0 + cn] += np.sin(2.0 * np.pi * np.cumsum(cf) / SAMPLE_RATE) * np.sin(np.pi * ct / 0.11) * 0.24
    write_ogg("sfx_amb_terrace_day.ogg", crossfade_loop(breeze * 0.65 + chirps, 250), gain=0.45)

    n = int(4.25 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    night_air = bandpass(rng_a.standard_normal(n), 120, 620) * (0.45 + 0.25 * np.sin(2.0 * np.pi * 0.35 * t))
    pulse_env = (np.sin(2.0 * np.pi * 1.5 * t) > 0.15).astype(np.float64)
    pulse_env = lowpass(pulse_env, 14)
    crick = (np.sin(2.0 * np.pi * 4180 * t) + 0.35 * np.sin(2.0 * np.pi * 4320 * t)) * pulse_env * (0.5 + 0.5 * np.sin(2.0 * np.pi * 19.0 * t))
    write_ogg("sfx_amb_terrace_night.ogg", crossfade_loop(night_air * 0.70 + crick * 0.16, 250), gain=0.40)

    n = int(3.2 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    hum = (
        np.sin(2.0 * np.pi * 50.0 * t) * 0.55
        + np.sin(2.0 * np.pi * 100.0 * t) * 0.32
        + np.sin(2.0 * np.pi * 150.0 * t) * 0.14
        + lowpass(rng_a.standard_normal(n), 220) * 0.16
    )
    write_ogg("sfx_amb_kitchen_fridge.ogg", crossfade_loop(hum, 200), gain=0.42)

    n = int(2.0 * SAMPLE_RATE)
    clk = np.zeros(n)
    for t0, freq_t, amp in [(0.02, 2350, 0.90), (1.02, 1820, 0.68)]:
        s0 = int(t0 * SAMPLE_RATE)
        cn = int(0.045 * SAMPLE_RATE)
        ct = np.arange(cn) / SAMPLE_RATE
        clk[s0:s0 + cn] += (
            np.sin(2.0 * np.pi * freq_t * ct) * np.exp(-ct * 145) * 0.55
            + bandpass(rng_a.standard_normal(cn), 900, 3800) * np.exp(-ct * 170) * 0.55
        ) * amp
    write_ogg("sfx_amb_hallway_clock.ogg", clk, gain=0.50)

    # --- Micro-Foley SFX (44.1 kHz realistic two-stage heel-to-toe sneaker footsteps) ---
    def make_footstep(surface, variant, sr=BGM_SR):
        seed_f = (9101 if surface == "tile" else 9201) + variant * 37
        rng_f = np.random.default_rng(seed_f)
        dur_f = 0.125
        n_f = int(dur_f * sr)
        t_f = np.arange(n_f) / sr
        # Warm pink-weighted noise (never harsh raw white noise)
        w1 = lowpass(rng_f.standard_normal(n_f), 3200, order=2, sr=sr)
        w2 = lowpass(rng_f.standard_normal(n_f), 4200, order=2, sr=sr)
        toe_delay = (0.024 if variant == 0 else 0.028)
        dt = np.maximum(0.0, t_f - toe_delay)
        toe_mask = (t_f >= toe_delay).astype(np.float64)

        if surface == "tile":
            # Soft damped rubber-heel thump + warm ceramic tap
            f_h = (96.0 if variant == 0 else 90.0) * np.exp(-t_f * 46.0) + 46.0
            heel_thump = np.sin(2.0 * np.pi * np.cumsum(f_h) / sr) * np.exp(-t_f * 48.0) * 0.56
            heel_tap = bandpass(w1, 320, 1150, order=2, sr=sr) * np.exp(-t_f * 58.0) * 0.72
            # Delicate rubber sole forefoot placement + tiny crisp tile micro-click
            toe_scuff = bandpass(w2, 1100, 2900, order=2, sr=sr) * np.exp(-dt * 72.0) * toe_mask * 0.30
            toe_click = bandpass(w2, 2600, 4800, order=2, sr=sr) * np.exp(-dt * 130.0) * toe_mask * 0.10
            sig = heel_thump + heel_tap + toe_scuff + toe_click
            sig = add_reverb(sig, delays_ms=(11, 23), decays=(0.14, 0.06), sr=sr)
            sig = lowpass(sig, 4200, order=2, sr=sr)
        else:
            # Warm hollow wooden floorboard/rug heel thump + cushioned forefoot brush
            f_h = (84.0 if variant == 0 else 78.0) * np.exp(-t_f * 36.0) + 40.0
            heel_thump = np.sin(2.0 * np.pi * np.cumsum(f_h) / sr) * np.exp(-t_f * 38.0) * 0.66
            heel_wood = bandpass(w1, 140, 520, order=2, sr=sr) * np.exp(-t_f * 42.0) * 0.76
            toe_brush = bandpass(w2, 450, 1650, order=2, sr=sr) * np.exp(-dt * 56.0) * toe_mask * 0.26
            sig = heel_thump + heel_wood + toe_brush
            sig = add_reverb(sig, delays_ms=(13, 27), decays=(0.12, 0.05), sr=sr)
            sig = lowpass(sig, 2800, order=2, sr=sr)

        fi = int(0.003 * sr)
        fo = int(0.015 * sr)
        sig[:fi] *= np.linspace(0.0, 1.0, fi)
        sig[-fo:] *= np.linspace(1.0, 0.0, fo)
        return sig

    write_ogg("sfx_footstep_tile.ogg", make_footstep("tile", 0), gain=0.62, sr=BGM_SR)
    write_ogg("sfx_footstep_tile_2.ogg", make_footstep("tile", 1), gain=0.62, sr=BGM_SR)
    write_ogg("sfx_footstep_wood.ogg", make_footstep("wood", 0), gain=0.62, sr=BGM_SR)
    write_ogg("sfx_footstep_wood_2.ogg", make_footstep("wood", 1), gain=0.62, sr=BGM_SR)

    n = int(0.18 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    pop = np.sin(2.0 * np.pi * np.cumsum(95.0 + 165.0 * np.exp(-t * 36)) / SAMPLE_RATE) * np.exp(-t * 28) * 0.85
    puff = bandpass(rng_a.standard_normal(n), 1200, 4200) * np.clip((t - 0.02) / 0.02, 0, 1) * np.exp(-t * 16) * 0.45
    write_ogg("sfx_freezer_pop.ogg", pop + puff, gain=0.72)

    n = int(0.14 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    rust = bandpass(rng_a.standard_normal(n), 600, 2600) * np.exp(-t * 38) * 0.45
    ch1 = np.sin(2.0 * np.pi * 587.33 * t) * np.exp(-t * 26) * 0.45
    ch2 = np.sin(2.0 * np.pi * 880.0 * np.maximum(0.0, t - 0.04)) * (t >= 0.04) * np.exp(-(t - 0.04) * 28) * 0.45
    write_ogg("sfx_pickup.ogg", rust + ch1 + ch2, gain=0.60)

    # Upgraded 44.1 kHz STEREO Caribbean steel-drum/marimba pirate homage sting (~3.35s)
    sr_p = BGM_SR
    bpm_p = 124.0
    step_p = (60.0 / bpm_p) / 2.0
    dur_p = 3.35
    n_p = int(dur_p * sr_p)
    pirate = np.zeros((2, n_p), dtype=np.float64)
    rng_p = np.random.default_rng(1990)

    melody = [
        (62, 0, 1.0), (65, 1, 0.9), (69, 2, 1.4), (72, 4, 0.9),
        (71, 5, 0.9), (69, 6, 1.5), (67, 8, 1.0), (69, 9, 0.9),
        (65, 10, 1.2), (64, 11.5, 0.7), (62, 12.2, 2.2),
    ]
    for idx_m, (note, s_idx, s_len) in enumerate(melody):
        f0 = midi_to_freq(note)
        i0 = int(s_idx * step_p * sr_p)
        ln = min(int(s_len * step_p * sr_p * 1.22), n_p - i0)
        if ln <= 0:
            continue
        mt = np.arange(ln) / sr_p
        # Steel-drum pan lead (panned slightly left) + soft marimba 3rd harmony (right!)
        pan_tone = (
            np.sin(2.0 * np.pi * f0 * mt) * 0.72
            + np.sin(2.0 * np.pi * (f0 * 2.0) * mt) * 0.44 * np.exp(-mt * 6.0)
            + np.sin(2.0 * np.pi * (f0 * 3.01) * mt) * 0.24 * np.exp(-mt * 12.5)
        )
        mallet = bandpass(rng_p.standard_normal(ln), 1300, 4800, sr=sr_p) * np.exp(-mt * 95) * 0.22
        env_m = np.minimum(1.0, mt / 0.004) * np.exp(-mt * 4.8)
        pirate[:, i0:i0 + ln] += pan_mono((pan_tone + mallet) * env_m * 0.62, -0.18 if idx_m % 2 == 0 else 0.14)
        # Warm marimba harmony on longer chord tones
        if s_len >= 1.2:
            f_h = midi_to_freq(note + 4 if note in (65, 69) else note + 3)
            harm = np.sin(2.0 * np.pi * f_h * mt) * 0.45 + np.sin(2.0 * np.pi * f_h * 4.0 * mt) * 0.14 * np.exp(-mt * 34)
            pirate[:, i0:i0 + ln] += pan_mono(harm * env_m * 0.30, 0.32)

    bass_hits = [(38, 0), (45, 2.5), (38, 4), (43, 6), (41, 8), (45, 10.5), (38, 12)]
    for note, s_idx in bass_hits:
        f0 = midi_to_freq(note)
        i0 = int(s_idx * step_p * sr_p)
        ln = min(int(step_p * 1.9 * sr_p), n_p - i0)
        if ln <= 0:
            continue
        bt = np.arange(ln) / sr_p
        bw = lowpass(0.62 * np.sin(2.0 * np.pi * f0 * bt) + 0.38 * bl_saw(bt, f0, sr_p, 6), 400, sr=sr_p)
        pirate[:, i0:i0 + ln] += pan_mono(bw * np.minimum(1.0, bt / 0.006) * np.exp(-bt * 5.8) * 0.56, 0.0)

    for s_idx in (0, 1.5, 3, 5, 6, 8, 9.5, 11, 12):
        i0 = int(s_idx * step_p * sr_p)
        ln = min(int(0.055 * sr_p), n_p - i0)
        if ln <= 0:
            continue
        ct = np.arange(ln) / sr_p
        pirate[:, i0:i0 + ln] += pan_mono(np.sin(2.0 * np.pi * 2450.0 * ct) * np.exp(-ct * 95) * 0.18, -0.35)
    for s_idx in range(13):
        i0 = int(s_idx * step_p * sr_p)
        ln = min(int(0.045 * sr_p), n_p - i0)
        if ln <= 0:
            continue
        st_sh = highpass(rng_p.standard_normal(ln), 5800, sr=sr_p) * np.exp(-np.arange(ln) / (0.013 * sr_p))
        pirate[:, i0:i0 + ln] += pan_mono(st_sh * 0.12, 0.35)

    pirate = stereo_reverb(pirate, wet=0.25, decay=0.44, sr=sr_p)
    tail_n = int(0.32 * sr_p)
    pirate[:, -tail_n:] *= np.linspace(1.0, 0.0, tail_n)
    write_ogg_stereo("sfx_pirate_sting.ogg", pirate, sr=sr_p, target_rms=0.18, peak_limit=0.86, q=5)


def verify_audio():
    """Verify all 7 BGM tracks and 2 stereo musical stings for format, length, RMS & headroom."""
    errors = []
    for fname in BGM_FILES + STEREO_STING_FILES:
        path = os.path.join(OUT_DIR, fname)
        if not os.path.isfile(path):
            errors.append(f"Missing audio file: {path}")
            continue
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels,duration", "-of", "json", path],
            check=True, capture_output=True, text=True,
        )
        info = json.loads(probe.stdout)["streams"][0]
        sr = int(info["sample_rate"])
        ch = int(info["channels"])
        dur = float(info["duration"])
        is_bgm = fname in BGM_FILES
        if sr != BGM_SR:
            errors.append(f"{fname}: sample_rate={sr} (expected {BGM_SR})")
        if ch != 2:
            errors.append(f"{fname}: channels={ch} (expected 2)")
        if is_bgm and dur < 40.0:
            errors.append(f"{fname}: duration={dur:.2f}s (< 40.0s)")
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"],
            check=True, capture_output=True,
        ).stdout
        pcm = np.frombuffer(raw, dtype=np.float32)
        rms = float(np.sqrt(np.mean(pcm ** 2)))
        peak = float(np.max(np.abs(pcm)))
        if peak > 0.96:
            errors.append(f"{fname}: peak={peak:.3f} (> 0.96 clipping risk)")
        if is_bgm and not (0.08 <= rms <= 0.30):
            errors.append(f"{fname}: rms={rms:.3f} outside [0.08, 0.30]")
    footstep_files = [
        "sfx_footstep_tile.ogg",
        "sfx_footstep_tile_2.ogg",
        "sfx_footstep_wood.ogg",
        "sfx_footstep_wood_2.ogg",
    ]
    for fname in footstep_files:
        path = os.path.join(OUT_DIR, fname)
        if not os.path.isfile(path):
            errors.append(f"Missing footstep SFX: {path}")
            continue
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels,duration", "-of", "json", path],
            check=True, capture_output=True, text=True,
        )
        info = json.loads(probe.stdout)["streams"][0]
        sr = int(info["sample_rate"])
        dur = float(info["duration"])
        if sr != BGM_SR:
            errors.append(f"{fname}: sample_rate={sr} (expected {BGM_SR})")
        if dur > 0.25:
            errors.append(f"{fname}: duration={dur:.2f}s (> 0.25s)")
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"],
            check=True, capture_output=True,
        ).stdout
        pcm = np.frombuffer(raw, dtype=np.float32)
        peak = float(np.max(np.abs(pcm)))
        if peak > 0.90:
            errors.append(f"{fname}: peak={peak:.3f} (> 0.90)")
    if errors:
        print("[audio verify FAIL]", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        sys.exit(1)
    print(f"[audio verify OK] {len(BGM_FILES)} BGM tracks + {len(STEREO_STING_FILES)} stereo stings + {len(footstep_files)} footsteps verified (44.1 kHz, balanced RMS, headroom OK).")


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify_audio()
    elif "--sfx-only" in sys.argv:
        generate_sfx()
        verify_audio()
        print("All SFX assets regenerated successfully.")
    else:
        generate_bgm()
        generate_sfx()
        verify_audio()
        print("All audio assets generated successfully.")
