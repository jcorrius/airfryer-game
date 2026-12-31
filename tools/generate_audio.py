#!/usr/bin/env python3
"""Generate 80s/90s FM/analog synth BGM tracks and Foley SFX as .ogg files for AIRFRYER."""

import os
import subprocess
import wave
import numpy as np
from scipy.signal import butter, lfilter

SAMPLE_RATE = 22050
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ags-project", "Audio")
TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audio", "src")


def midi_to_freq(midi_note):
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def lowpass(signal, cutoff, order=3):
    nyq = 0.5 * SAMPLE_RATE
    b, a = butter(order, min(cutoff / nyq, 0.99), btype="low")
    return lfilter(b, a, signal)


def highpass(signal, cutoff, order=2):
    nyq = 0.5 * SAMPLE_RATE
    b, a = butter(order, max(min(cutoff / nyq, 0.99), 0.001), btype="high")
    return lfilter(b, a, signal)


def bandpass(signal, low, high, order=2):
    nyq = 0.5 * SAMPLE_RATE
    b, a = butter(order, [max(low / nyq, 0.001), min(high / nyq, 0.99)], btype="band")
    return lfilter(b, a, signal)


def saw(t, freq):
    phase = (t * freq) % 1.0
    return 2.0 * phase - 1.0


def pulse(t, freq, duty=0.5):
    phase = (t * freq) % 1.0
    return np.where(phase < duty, 1.0, -1.0)


def env_ad(n, attack_s=0.005, decay_s=0.2):
    t = np.arange(n) / SAMPLE_RATE
    a = np.clip(t / max(attack_s, 1e-4), 0.0, 1.0)
    d = np.exp(-t / max(decay_s, 1e-4))
    return a * d


def env_adsr(n, attack_s=0.01, decay_s=0.1, sustain=0.6, release_s=0.1):
    t = np.arange(n) / SAMPLE_RATE
    dur = n / SAMPLE_RATE
    env = np.full(n, sustain, dtype=np.float64)
    a_end = attack_s
    d_end = attack_s + decay_s
    r_start = max(dur - release_s, d_end)
    mask_a = t < a_end
    mask_d = (t >= a_end) & (t < d_end)
    mask_r = t >= r_start
    if a_end > 0:
        env[mask_a] = t[mask_a] / a_end
    if decay_s > 0:
        env[mask_d] = 1.0 - (1.0 - sustain) * ((t[mask_d] - a_end) / decay_s)
    if release_s > 0:
        env[mask_r] = sustain * np.clip(1.0 - (t[mask_r] - r_start) / release_s, 0.0, 1.0)
    return env


def add_reverb(sig, delays_ms=(37, 73, 127), decays=(0.35, 0.25, 0.18)):
    out = sig.copy()
    for d_ms, dec in zip(delays_ms, decays):
        d = int(SAMPLE_RATE * d_ms / 1000.0)
        if d < len(sig):
            buf = np.zeros_like(sig)
            buf[d:] = sig[:-d] * dec
            out += buf
    return out


def write_ogg(name, audio, gain=0.85):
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
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-c:a", "libvorbis", "-q:a", "4", ogg_path],
        check=True,
    )
    size_kb = os.path.getsize(ogg_path) / 1024.0
    print(f"  [audio] {name:24s} {len(audio)/SAMPLE_RATE:5.2f}s  ({size_kb:5.1f} KB)")


def crossfade_loop(audio, xf_ms=80):
    """Make an audio buffer loop seamlessly by crossfading its tail into its start."""
    xf = min(int(SAMPLE_RATE * xf_ms / 1000.0), len(audio) // 8)
    if xf <= 1:
        return audio
    out = audio.copy()
    fade = np.linspace(0.0, 1.0, xf)
    tail = out[-xf:].copy()
    out[:xf] = out[:xf] * fade + tail * (1.0 - fade)
    return out[:-xf]


def synth_loop(bpm, bars, bass_seq, arp_seq, lead_seq, cutoff_base=900, grit=0.0, drum_level=0.25, pad_chords=None):
    beat_s = 60.0 / bpm
    step_s = beat_s / 2.0  # 8th notes
    bar_s = beat_s * 4.0
    total_steps = bars * 8
    total_n = int(total_steps * step_s * SAMPLE_RATE)
    # Render a small overlap tail so pads/reverb crossfade seamlessly across the loop boundary
    pad_tail_n = int(0.12 * SAMPLE_RATE)
    mix = np.zeros(total_n + pad_tail_n, dtype=np.float64)
    rng = np.random.default_rng(42)

    # Warm detuned analog chord pad layer (changes per bar)
    if pad_chords:
        for bar in range(bars):
            chord = pad_chords[bar % len(pad_chords)]
            b0 = int(bar * bar_s * SAMPLE_RATE)
            b_len = min(int((bar_s + 0.10) * SAMPLE_RATE), len(mix) - b0)
            if b_len <= 0:
                continue
            bt = np.arange(b_len) / SAMPLE_RATE
            pad = np.zeros(b_len, dtype=np.float64)
            for note in chord:
                f = midi_to_freq(note)
                pad += 0.40 * saw(bt, f * 0.996) + 0.40 * saw(bt, f * 1.004) + 0.25 * np.sin(2.0 * np.pi * f * bt)
            pad /= max(len(chord), 1)
            # Slow bar-to-bar analog filter sweep
            sweep = 0.72 + 0.28 * np.sin(2.0 * np.pi * (bar / max(bars, 1)))
            pad = lowpass(pad, cutoff_base * 0.85 * sweep)
            mix[b0:b0 + b_len] += pad * env_adsr(b_len, 0.18, 0.22, 0.72, 0.24) * 0.24

    for step in range(total_steps):
        start = int(step * step_s * SAMPLE_RATE)
        length = int(step_s * SAMPLE_RATE)
        end = min(start + length, total_n)
        n = end - start
        t = np.arange(n) / SAMPLE_RATE
        # Subtle evolving filter movement across the loop
        bar_frac = (step / 8.0) / max(bars, 1)
        filt_mod = 0.82 + 0.30 * np.sin(2.0 * np.pi * bar_frac)

        # Driving analog bass (with subtle octave warmth)
        b_note = bass_seq[step % len(bass_seq)]
        if b_note is not None:
            f = midi_to_freq(b_note)
            w = 0.58 * saw(t, f) + 0.30 * pulse(t, f * 0.5, 0.5) + 0.18 * np.sin(2.0 * np.pi * f * 0.5 * t)
            w = lowpass(w, cutoff_base * 0.68 * filt_mod)
            mix[start:end] += w * env_ad(n, 0.006, step_s * 0.75) * 0.44

        # John Carpenter arpeggio (gentle stereo-like chorus detune)
        a_note = arp_seq[step % len(arp_seq)]
        if a_note is not None:
            f = midi_to_freq(a_note)
            w = 0.45 * pulse(t, f, 0.25) + 0.35 * saw(t, f * 1.003) + 0.20 * saw(t, f * 0.997)
            w = lowpass(w, cutoff_base * 1.9 * filt_mod)
            mix[start:end] += w * env_ad(n, 0.004, step_s * 0.54) * 0.24

        # Michael Land / Synthwave FM lead
        l_note = lead_seq[step % len(lead_seq)]
        if l_note is not None:
            f = midi_to_freq(l_note)
            l_len = min(int(step_s * 1.85 * SAMPLE_RATE), len(mix) - start)
            lt = np.arange(l_len) / SAMPLE_RATE
            lmod = np.sin(2.0 * np.pi * f * 2.0 * lt) * (1.25 + 0.25 * np.sin(2.0 * np.pi * 5.2 * lt))
            lfm = np.sin(2.0 * np.pi * f * lt + lmod) + 0.22 * np.sin(2.0 * np.pi * f * 2.0 * lt)
            mix[start:start + l_len] += lfm * env_adsr(l_len, 0.015, 0.12, 0.55, 0.14) * 0.24

        # Retro synth drums (punchier kick, gated-feel snare, swung hats)
        if drum_level > 0:
            if step % 4 == 0:  # kick
                k_n = min(int(0.18 * SAMPLE_RATE), len(mix) - start)
                kt = np.arange(k_n) / SAMPLE_RATE
                kf = 135.0 * np.exp(-kt * 24.0) + 40.0
                kick = np.sin(2.0 * np.pi * np.cumsum(kf) / SAMPLE_RATE) * np.exp(-kt * 15.0)
                mix[start:start + k_n] += kick * drum_level * 1.25
            elif step % 4 == 2:  # snare
                s_n = min(int(0.14 * SAMPLE_RATE), len(mix) - start)
                st = np.arange(s_n) / SAMPLE_RATE
                sn = bandpass(rng.standard_normal(s_n), 850, 4600) * np.exp(-st / 0.045)
                body = np.sin(2.0 * np.pi * 190.0 * st) * np.exp(-st * 34.0) * 0.35
                mix[start:start + s_n] += (sn + body) * drum_level * 0.85
            if step % 2 == 1:  # crisp hat
                h_n = min(int(0.038 * SAMPLE_RATE), len(mix) - start)
                hat = highpass(rng.standard_normal(h_n), 5200) * np.exp(-np.arange(h_n) / (0.013 * SAMPLE_RATE))
                mix[start:start + h_n] += hat * drum_level * 0.36

    if grit > 0:
        mix = np.tanh(mix * (1.0 + grit * 2.0)) / (1.0 + grit * 0.6)
    mix = add_reverb(mix, (55, 110, 185), (0.20, 0.12, 0.06))
    return crossfade_loop(mix, xf_ms=100)


def generate_bgm():
    print("Generating BGM tracks...")
    # 1. Palma Calm (96 BPM, sunny Mediterranean playful Michael Land vibe)
    write_ogg(
        "bgm_palma_calm.ogg",
        synth_loop(
            bpm=96, bars=8,
            bass_seq=[48, 48, 55, 48, 53, 53, 55, 52],
            arp_seq=[60, 64, 67, 72, 69, 65, 64, 67],
            lead_seq=[72, None, 74, 76, None, 79, 76, 74, 72, None, 69, 72, None, 67, None, None],
            cutoff_base=1150, drum_level=0.15,
            pad_chords=[[48, 52, 55, 60], [53, 57, 60, 65], [55, 59, 62, 67], [48, 52, 55, 64]],
        ),
        gain=0.70,
    )
    # 2. Suspense Low (110 BPM, eerie minor John Carpenter pulse)
    write_ogg(
        "bgm_suspense_low.ogg",
        synth_loop(
            bpm=110, bars=8,
            bass_seq=[38, 38, 38, 38, 41, 41, 40, 40],
            arp_seq=[62, 65, 69, 65, 62, 65, 70, 65],
            lead_seq=[None, None, 74, None, 73, None, None, None, 72, None, 70, None, 69, None, None, None],
            cutoff_base=800, grit=0.16, drum_level=0.22,
            pad_chords=[[38, 45, 50, 53], [41, 48, 53, 57], [40, 46, 52, 55], [38, 45, 49, 53]],
        ),
        gain=0.74,
    )
    # 3. Heat Rising (132 BPM, driving 03:14 sauna tension)
    write_ogg(
        "bgm_heat_rising.ogg",
        synth_loop(
            bpm=132, bars=8,
            bass_seq=[38, 38, 45, 38, 41, 41, 43, 40],
            arp_seq=[62, 69, 65, 74, 62, 69, 70, 67],
            lead_seq=[74, 74, None, 77, 76, None, 74, 73, 74, None, 81, None, 79, 77, 76, 73],
            cutoff_base=1250, grit=0.35, drum_level=0.33,
            pad_chords=[[50, 53, 57], [46, 50, 53], [48, 52, 55], [45, 49, 52]],
        ),
        gain=0.78,
    )
    # 4. Overdrive Sauna (158 BPM, frantic convection climax)
    write_ogg(
        "bgm_overdrive_sauna.ogg",
        synth_loop(
            bpm=158, bars=8,
            bass_seq=[38, 50, 38, 50, 41, 53, 40, 52],
            arp_seq=[62, 74, 65, 77, 68, 80, 67, 79],
            lead_seq=[86, 85, 81, 77, 86, 84, 82, 81, 86, 88, 89, 86, 85, None, 81, None],
            cutoff_base=1700, grit=0.55, drum_level=0.42,
            pad_chords=[[50, 53, 57, 62], [44, 50, 53, 56], [46, 50, 53, 58], [45, 49, 52, 55]],
        ),
        gain=0.82,
    )
    # 5. Credits Synth (118 BPM, nostalgic 80s synthwave)
    write_ogg(
        "bgm_credits_synth.ogg",
        synth_loop(
            bpm=118, bars=12,
            bass_seq=[45, 45, 45, 45, 41, 41, 41, 41, 48, 48, 48, 48, 43, 43, 43, 43],
            arp_seq=[57, 60, 64, 69, 60, 64, 69, 72],
            lead_seq=[76, None, 74, 72, None, 76, 79, None, 81, None, 79, 76, 74, None, 72, 71],
            cutoff_base=1400, grit=0.10, drum_level=0.30,
            pad_chords=[[45, 52, 57, 60], [41, 48, 53, 57], [48, 55, 60, 64], [43, 50, 55, 59]],
        ),
        gain=0.76,
    )


def generate_sfx():
    print("Generating Foley SFX...")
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
    write_ogg("sfx_pffft_xsss.ogg", whoosh * 0.9 + sizzle * 0.7, gain=0.88)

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
    write_ogg("sfx_crac_xsss.ogg", crac + steam * 0.95, gain=0.92)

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
    write_ogg("sfx_clang.ogg", add_reverb(clang + spark, (37, 89), (0.3, 0.16)), gain=0.92)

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
    # 60ms circular overlap crossfade for click-free looping
    xf = int(0.06 * SAMPLE_RATE)
    fade = np.linspace(0.0, 1.0, xf)
    tail = water[-xf:].copy()
    water[:xf] = water[:xf] * fade + tail * (1.0 - fade)
    water = water[:-xf]
    write_ogg("sfx_faucet_water.ogg", water, gain=0.78)

    # Crisp CRT channel switch + brief static burst (Living Room TV)
    rng_tv = np.random.default_rng(1989)
    n = int(0.35 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    cl = np.sin(2 * np.pi * 1600 * t) * np.exp(-t * 140) * 0.7
    st = bandpass(rng_tv.standard_normal(n), 900, 5200) * np.exp(-t * 7.5) * 0.85
    write_ogg("sfx_tv_static.ogg", cl + st, gain=0.60)

    # Warm 80s fuzzy bass + alternative-rock chord sting (Pixies VHS)
    n = int(1.8 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    # Classic E - C#m - G# - A progression feel (original brief sting)
    roots = [82.41, 138.59, 103.83, 110.0]
    riff = np.zeros(n)
    seg = int(0.42 * SAMPLE_RATE)
    for i, f0 in enumerate(roots):
        s0 = i * seg
        s1 = min(n, s0 + seg)
        lt = np.arange(s1 - s0) / SAMPLE_RATE
        env = np.minimum(1.0, lt / 0.015) * np.exp(-lt * 2.8)
        bass = np.tanh((np.sin(2 * np.pi * f0 * lt) + 0.5 * np.sin(4 * np.pi * f0 * lt)) * 2.2) * 0.55
        chord = (
            np.sin(2 * np.pi * (f0 * 4.0) * lt)
            + 0.65 * np.sin(2 * np.pi * (f0 * 5.0) * lt)
            + 0.55 * np.sin(2 * np.pi * (f0 * 6.0) * lt)
        )
        chord = np.tanh(chord * 1.6) * 0.28
        riff[s0:s1] += (bass + chord) * env
    riff = bandpass(riff, 65, 3800)
    tail_fade = np.minimum(1.0, (1.8 - t) / 0.12)
    write_ogg("sfx_pixies_riff.ogg", riff * tail_fade, gain=0.68)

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
    # Terrace Day: soft Mediterranean sea breeze + faint distant Palma sparrow chirps (4.0s)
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

    # Terrace Night: warm quiet Palma air + soft distant cicada/cricket shimmer (4.0s)
    n = int(4.25 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    night_air = bandpass(rng_a.standard_normal(n), 120, 620) * (0.45 + 0.25 * np.sin(2.0 * np.pi * 0.35 * t))
    # Gentle pulsing 4.2 kHz cricket bed
    pulse_env = (np.sin(2.0 * np.pi * 1.5 * t) > 0.15).astype(np.float64)
    pulse_env = lowpass(pulse_env, 14)
    crick = (np.sin(2.0 * np.pi * 4180 * t) + 0.35 * np.sin(2.0 * np.pi * 4320 * t)) * pulse_env * (0.5 + 0.5 * np.sin(2.0 * np.pi * 19.0 * t))
    write_ogg("sfx_amb_terrace_night.ogg", crossfade_loop(night_air * 0.70 + crick * 0.16, 250), gain=0.40)

    # Kitchen Fridge: very quiet domestic compressor hum (3.0s)
    n = int(3.2 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    hum = (
        np.sin(2.0 * np.pi * 50.0 * t) * 0.55
        + np.sin(2.0 * np.pi * 100.0 * t) * 0.32
        + np.sin(2.0 * np.pi * 150.0 * t) * 0.14
        + lowpass(rng_a.standard_normal(n), 220) * 0.16
    )
    write_ogg("sfx_amb_kitchen_fridge.ogg", crossfade_loop(hum, 200), gain=0.42)

    # Hallway Clock: quiet wall/digital relay tick-tock at 60 BPM (2.0s)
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

    # --- Micro-Foley SFX ---
    # Ceramic tile footstep (75 ms)
    n = int(0.075 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    ft = (
        bandpass(rng_a.standard_normal(n), 900, 2500) * np.exp(-t * 68) * 0.65
        + np.sin(2.0 * np.pi * 185.0 * t) * np.exp(-t * 72) * 0.55
    )
    write_ogg("sfx_footstep_tile.ogg", ft, gain=0.55)

    # Warm hollow wood/rug footstep (85 ms)
    n = int(0.085 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    fw = (
        bandpass(rng_a.standard_normal(n), 340, 1100) * np.exp(-t * 50) * 0.60
        + np.sin(2.0 * np.pi * 128.0 * t) * np.exp(-t * 48) * 0.70
    )
    write_ogg("sfx_footstep_wood.ogg", fw, gain=0.58)

    # Freezer rubber-gasket suction pop + subtle cold puff (180 ms)
    n = int(0.18 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    pop = np.sin(2.0 * np.pi * np.cumsum(95.0 + 165.0 * np.exp(-t * 36)) / SAMPLE_RATE) * np.exp(-t * 28) * 0.85
    puff = bandpass(rng_a.standard_normal(n), 1200, 4200) * np.clip((t - 0.02) / 0.02, 0, 1) * np.exp(-t * 16) * 0.45
    write_ogg("sfx_freezer_pop.ogg", pop + puff, gain=0.72)

    # Pleasant 90s adventure item-pickup cloth rustle + soft chime (140 ms)
    n = int(0.14 * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    rust = bandpass(rng_a.standard_normal(n), 600, 2600) * np.exp(-t * 38) * 0.45
    ch1 = np.sin(2.0 * np.pi * 587.33 * t) * np.exp(-t * 26) * 0.45
    ch2 = np.sin(2.0 * np.pi * 880.0 * np.maximum(0.0, t - 0.04)) * (t >= 0.04) * np.exp(-(t - 0.04) * 28) * 0.45
    write_ogg("sfx_pickup.ogg", rust + ch1 + ch2, gain=0.60)

    # 90s LucasArts Caribbean steel-drum/marimba pirate homage sting (~3.2s, original D-Dorian calypso riff)
    bpm_p = 124.0
    step_p = (60.0 / bpm_p) / 2.0  # 8th note (~0.242s)
    dur_p = 3.25
    n_p = int(dur_p * SAMPLE_RATE)
    pirate = np.zeros(n_p, dtype=np.float64)
    rng_p = np.random.default_rng(1990)

    # Syncopated steel-drum / marimba melody (MIDI note, start step, length in steps)
    melody = [
        (62, 0, 1.0), (65, 1, 0.9), (69, 2, 1.4), (72, 4, 0.9),
        (71, 5, 0.9), (69, 6, 1.5), (67, 8, 1.0), (69, 9, 0.9),
        (65, 10, 1.2), (64, 11.5, 0.7), (62, 12.2, 2.0),
    ]
    for note, s_idx, s_len in melody:
        f0 = midi_to_freq(note)
        i0 = int(s_idx * step_p * SAMPLE_RATE)
        ln = min(int(s_len * step_p * SAMPLE_RATE * 1.15), n_p - i0)
        if ln <= 0:
            continue
        mt = np.arange(ln) / SAMPLE_RATE
        # Bright hollow steel-drum pan overtones + crisp mallet click
        tone = (
            np.sin(2.0 * np.pi * f0 * mt) * 0.70
            + np.sin(2.0 * np.pi * (f0 * 2.0) * mt) * 0.42 * np.exp(-mt * 6.5)
            + np.sin(2.0 * np.pi * (f0 * 3.01) * mt) * 0.22 * np.exp(-mt * 14.0)
        )
        mallet = bandpass(rng_p.standard_normal(ln), 1200, 4500) * np.exp(-mt * 95) * 0.22
        env_m = np.minimum(1.0, mt / 0.005) * np.exp(-mt * 5.2)
        pirate[i0:i0 + ln] += (tone + mallet) * env_m * 0.58

    # Bouncy calypso bass (root/fifth syncopation)
    bass_hits = [(38, 0), (45, 2.5), (38, 4), (43, 6), (41, 8), (45, 10.5), (38, 12)]
    for note, s_idx in bass_hits:
        f0 = midi_to_freq(note)
        i0 = int(s_idx * step_p * SAMPLE_RATE)
        ln = min(int(step_p * 1.8 * SAMPLE_RATE), n_p - i0)
        if ln <= 0:
            continue
        bt = np.arange(ln) / SAMPLE_RATE
        bw = lowpass(0.65 * np.sin(2.0 * np.pi * f0 * bt) + 0.35 * pulse(bt, f0, 0.4), 380)
        pirate[i0:i0 + ln] += bw * np.minimum(1.0, bt / 0.008) * np.exp(-bt * 6.2) * 0.52

    # Tropical clave woodblock accents + light shaker
    for s_idx in (0, 1.5, 3, 5, 6, 8, 9.5, 11, 12):
        i0 = int(s_idx * step_p * SAMPLE_RATE)
        ln = min(int(0.055 * SAMPLE_RATE), n_p - i0)
        if ln <= 0:
            continue
        ct = np.arange(ln) / SAMPLE_RATE
        pirate[i0:i0 + ln] += np.sin(2.0 * np.pi * 2450.0 * ct) * np.exp(-ct * 95) * 0.16
    for s_idx in range(13):
        i0 = int(s_idx * step_p * SAMPLE_RATE)
        ln = min(int(0.045 * SAMPLE_RATE), n_p - i0)
        if ln <= 0:
            continue
        sh = highpass(rng_p.standard_normal(ln), 5600) * np.exp(-np.arange(ln) / (0.014 * SAMPLE_RATE))
        pirate[i0:i0 + ln] += sh * 0.10

    pirate = add_reverb(pirate, (43, 89, 149), (0.24, 0.16, 0.09))
    tail_n = int(0.32 * SAMPLE_RATE)
    pirate[-tail_n:] *= np.linspace(1.0, 0.0, tail_n)
    write_ogg("sfx_pirate_sting.ogg", pirate, gain=0.76)


if __name__ == "__main__":
    generate_bgm()
    generate_sfx()
    print("All audio assets generated successfully.")
