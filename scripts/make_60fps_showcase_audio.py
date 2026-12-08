#!/usr/bin/env python3
"""
15.0-second Native 60fps High-Climax Cinema Audio Master for 《灰烬王冠 · 60fps 丝滑流畅版》.
Reuses the user-approved Qwen3-TTS acting lines (L06_steve & L07_jesse),
builds tightly choreographed 60Hz-synced Foley + Heroic Boss Climax Score,
and exports exact 60fps lip-sync JSON (900 frames) + ASS/SRT subtitles.
"""
import json
import math
import os
import subprocess

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "audio")
QDIR = os.path.join(AUDIO_DIR, "qwen_lines")

FFMPEG = r"C:\ffmpeg\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"

SR = 48000
FPS = 60
DURATION = 15.0
N_SAMPLES = int(SR * DURATION)

LINES = [
    {"id": "L06_steve", "char": "steve", "name": "史蒂夫", "start": 3.50,  "pan": -0.08, "gain": 1.12, "text": "就是现在，佩特拉，一起终结它！"},
    {"id": "L07_jesse", "char": "jesse", "name": "杰西",   "start": 11.45, "pan": -0.15, "gain": 1.08, "text": "总算拿下了，下次可别再接这么吓人的委托了。"},
]


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [max(20, lo) / (SR / 2), min(SR / 2 - 200, hi) / (SR / 2)], btype="band")
    return signal.lfilter(b, a, x).astype(np.float32)


def lp(x, fc, order=2):
    b, a = signal.butter(order, min(SR / 2 - 200, fc) / (SR / 2), btype="low")
    return signal.lfilter(b, a, x).astype(np.float32)


def add_stereo(buf, sig, start_s, gain=1.0, pan=0.0):
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or i0 + len(sig) <= 0:
        return
    s0, d0 = max(0, -i0), max(0, i0)
    length = min(len(sig) - s0, len(buf) - d0)
    if length <= 0:
        return
    if sig.ndim == 1:
        ang = (pan + 1.0) * math.pi * 0.25
        buf[d0:d0 + length, 0] += sig[s0:s0 + length] * (math.cos(ang) * gain)
        buf[d0:d0 + length, 1] += sig[s0:s0 + length] * (math.sin(ang) * gain)
    else:
        buf[d0:d0 + length] += sig[s0:s0 + length] * gain


def make_reverb(rt60=1.25):
    rng = np.random.default_rng(60)
    n = int(SR * rt60 * 1.4)
    t = np.arange(n) / SR
    il = lp(rng.standard_normal(n).astype(np.float32) * np.exp(-6.91 * t / rt60), 2500)
    ir = lp(rng.standard_normal(n).astype(np.float32) * np.exp(-6.91 * t / rt60), 2500)
    norm = np.sqrt(np.sum(il ** 2) + np.sum(ir ** 2)) + 1e-9
    return il / norm, ir / norm


def sfx_arrow_hit(rng):
    n = int(0.65 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    tw = np.sin(2 * math.pi * (165 * np.exp(-5 * t) + 100) * t) * np.exp(-26 * t) * 0.55
    wh = bp(noise, 1400, 6200) * np.exp(-((t - 0.16) / 0.08) ** 2) * 0.65
    th = np.maximum(0, t - 0.28)
    cl = (np.sin(2 * math.pi * 1720 * th) * 0.45 + np.sin(2 * math.pi * 2920 * th) * 0.30) * np.exp(-16 * th) * (t >= 0.28)
    return (tw + wh + cl).astype(np.float32)


def sfx_parry(rng):
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    imp = lp(noise, 480) * np.exp(-42 * t) * 0.85
    ring = sum(np.sin(2 * math.pi * f * t) * np.exp(-(6.0 + i * 2.0) * t) * (0.45 / (i + 1))
               for i, f in enumerate([1200, 1980, 2950, 4400]))
    return (imp + ring).astype(np.float32)


def sfx_cross_finisher_and_crown(rng):
    """Synced to exact 60fps climax: 0.0s leap whoosh -> 1.1s X-Cross bullet-time impact -> 2.8s shatter -> 4.1s Crown clinks."""
    n = int(6.5 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    # Leap wind rush
    whoosh = bp(noise, 350, 2600) * np.exp(-((t - 0.55) / 0.32) ** 2) * 0.72
    # 1.05s: X-Cross Bullet-Time Sub Drop + Diamond Crystal Chime!
    td = np.maximum(0, t - 1.05)
    drop = np.sin(2 * math.pi * (125 * np.exp(-2.8 * td) + 32) * td) * np.exp(-1.9 * td) * 1.25 * (t >= 1.05)
    slash = bp(noise, 600, 4800) * np.exp(-((t - 1.18) / 0.14) ** 2) * 0.95
    chime = (
        np.sin(2 * math.pi * 1174.7 * td) * 0.30
        + np.sin(2 * math.pi * 1760.0 * td) * 0.22
        + np.sin(2 * math.pi * 2349.3 * td) * 0.16
    ) * np.exp(-2.6 * td) * (t >= 1.05)
    # 2.80s: Boss obsidian armor shatter + soul burst
    ts = np.maximum(0, t - 2.80)
    shatter = (
        bp(noise, 400, 5200) * np.exp(-3.4 * ts) * 0.85
        + np.sin(2 * math.pi * (68 * np.exp(-4 * ts) + 28) * ts) * np.exp(-2.5 * ts) * 0.92
    ) * (t >= 2.80)
    # 4.05s..5.1s: Golden Ashen Crown clinking to rest on obsidian!
    crown = np.zeros(n, dtype=np.float32)
    for dt, g in [(4.05, 0.72), (4.42, 0.52), (4.70, 0.36), (4.92, 0.22), (5.08, 0.14)]:
        i0 = int(dt * SR)
        m = int(0.32 * SR)
        tc = np.arange(m) / SR
        clink = (np.sin(2 * math.pi * 2420 * tc) * 0.50 + np.sin(2 * math.pi * 3890 * tc) * 0.34) * np.exp(-18 * tc) * g
        if i0 + m < n:
            crown[i0:i0 + m] += clink
    return (whoosh + drop + slash + chime + shatter + crown).astype(np.float32)


def make_climax_score():
    sl = np.zeros(N_SAMPLES, dtype=np.float32)
    sr = np.zeros(N_SAMPLES, dtype=np.float32)

    def pad(freq, t0, t1, amp=0.16, atk=0.35, rel=0.8, pan=0.0, brass=True):
        i0, i1 = max(0, int(t0 * SR)), min(N_SAMPLES, int(t1 * SR))
        if i1 <= i0:
            return
        lt = np.arange(i1 - i0) / SR
        dur = lt[-1] + 1e-6
        env = np.minimum(1.0, lt / max(0.05, atk)) * np.minimum(1.0, (dur - lt) / max(0.05, rel))
        sig = np.zeros_like(lt, dtype=np.float32)
        for det in (-0.004, 0.0, 0.0045):
            ph = 2 * math.pi * freq * (1.0 + det) * lt
            sig += (np.sin(ph) * 0.52 + np.sin(2 * ph) * 0.28 + np.sin(3 * ph) * 0.16 + (np.sin(4 * ph) * 0.08 if brass else 0.0)) / 3.0
        sig = lp(sig, min(3800, freq * 6.0)) * env * amp
        ang = (pan + 1.0) * math.pi * 0.25
        sl[i0:i1] += sig * math.cos(ang)
        sr[i0:i1] += sig * math.sin(ang)

    def drum(t0, amp=0.26, freq=58.0):
        i0 = int(t0 * SR)
        m = min(int(0.50 * SR), N_SAMPLES - i0)
        if m <= 0 or i0 < 0:
            return
        lt = np.arange(m) / SR
        sig = np.sin(2 * math.pi * (freq * np.exp(-5 * lt) + 34) * lt) * np.exp(-6.0 * lt) * amp
        sl[i0:i0 + m] += sig * 0.72
        sr[i0:i0 + m] += sig * 0.72

    # 0.0 - 4.0s: Driving heroic buildup (Bb -> C)
    pad(116.54, 0.0, 4.2, amp=0.20, pan=-0.2)
    pad(349.23, 0.0, 4.2, amp=0.13, pan=0.2)
    pad(130.81, 4.0, 7.8, amp=0.22, pan=-0.2)
    pad(392.00, 4.0, 7.8, amp=0.14, pan=0.2)
    for bt in np.arange(0.2, 8.2, 0.38):
        drum(bt, amp=0.22, freq=62.0)

    # 7.6 - 11.2s: Soaring Heroic D-Major Triumph!
    pad(146.83, 7.6, 14.8, amp=0.20, atk=0.25, rel=1.8, pan=-0.15)
    pad(293.66, 7.6, 14.8, amp=0.14, atk=0.35, rel=1.8, pan=0.20)
    pad(440.00, 7.8, 14.8, amp=0.12, atk=0.45, rel=1.8, pan=-0.20, brass=False)
    pad(587.33, 8.2, 14.6, amp=0.09, atk=0.55, rel=2.0, pan=0.15, brass=False)
    pad(739.99, 10.6, 14.6, amp=0.07, atk=0.75, rel=2.0, pan=0.0, brass=False)

    fade = np.ones(N_SAMPLES, dtype=np.float32)
    f0 = int(13.5 * SR)
    fade[f0:] = np.linspace(1.0, 0.0, N_SAMPLES - f0) ** 1.6
    return np.stack([sl * fade, sr * fade], axis=1)


def main():
    rng = np.random.default_rng(6060)
    il, ir = make_reverb()
    sfx = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    vox = np.zeros((N_SAMPLES, 2), dtype=np.float32)

    # Volcanic low air bed
    nl = rng.standard_normal(N_SAMPLES).astype(np.float32)
    nr = rng.standard_normal(N_SAMPLES).astype(np.float32)
    sfx[:, 0] += lp(nl, 110) * 0.08 + bp(nl, 150, 520) * 0.04
    sfx[:, 1] += lp(nr, 110) * 0.08 + bp(nr, 150, 520) * 0.04

    # Exact 60fps climax Foley timestamps
    add_stereo(sfx, sfx_arrow_hit(rng), 0.70, gain=0.82, pan=-0.25)                 # Alex twin arrow 1!
    add_stereo(sfx, sfx_arrow_hit(rng), 1.35, gain=0.82, pan=+0.25)                 # Alex twin arrow 2!
    add_stereo(sfx, sfx_parry(rng), 2.75, gain=0.90, pan=+0.22)                     # Petra parries Boss cleave!
    add_stereo(sfx, sfx_cross_finisher_and_crown(rng), 7.00, gain=0.98, pan=0.0)    # 7.0 leap -> 8.05 X-Cross -> 9.8 shatter -> 11.05 Crown!

    wl = signal.fftconvolve(sfx[:, 0], il, mode="full")[:N_SAMPLES]
    wr = signal.fftconvolve(sfx[:, 1], ir, mode="full")[:N_SAMPLES]
    sfx[:, 0] = sfx[:, 0] * 0.85 + wl * 0.30
    sfx[:, 1] = sfx[:, 1] * 0.85 + wr * 0.30

    duck = np.ones(N_SAMPLES, dtype=np.float32)
    meta = []
    for line in LINES:
        p = os.path.join(QDIR, f"{line['id']}.wav")
        v, sr = sf.read(p, dtype="float32")
        assert sr == SR
        dur = len(v) / SR
        e = dict(line)
        e["duration"] = round(dur, 4)
        e["end"] = round(line["start"] + dur, 4)
        e["wav"] = p
        meta.append(e)
        add_stereo(vox, v, line["start"], gain=line["gain"], pan=line["pan"])
        i0, i1 = max(0, int((e["start"] - 0.14) * SR)), min(N_SAMPLES, int((e["end"] + 0.20) * SR))
        duck[i0:i1] = 0.26

    bd, ad = signal.butter(2, 3.0 / (SR / 2), btype="low")
    duck = signal.filtfilt(bd, ad, duck).clip(0.24, 1.0).astype(np.float32)

    score = make_climax_score()
    score[:, 0] *= duck
    score[:, 1] *= duck

    mix = vox * 1.18 + sfx * 0.80 + score * 0.72
    mix = np.tanh(mix * 1.12) / 1.12
    mix = (mix / (np.max(np.abs(mix)) + 1e-9) * 0.90).astype(np.float32)

    raw_w = os.path.join(AUDIO_DIR, "mix_60fps_raw.wav")
    fin_w = os.path.join(AUDIO_DIR, "mix_60fps.wav")
    fin_m = os.path.join(AUDIO_DIR, "mix_60fps.m4a")
    sf.write(raw_w, mix, SR, subtype="PCM_24")
    subprocess.run([FFMPEG, "-y", "-i", raw_w, "-af", "loudnorm=I=-14.5:TP=-1.0:LRA=9", "-ar", str(SR), "-ac", "2", fin_w],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([FFMPEG, "-y", "-i", fin_w, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", fin_m],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(raw_w)
    os.remove(fin_w)

    # 60fps lip-sync JSON (900 frames)
    total_f = int(round(DURATION * FPS))
    lips = {c: [0.0] * total_f for c in ("steve", "alex", "jesse", "petra")}
    for e in meta:
        v, _ = sf.read(e["wav"], dtype="float32")
        win = int(SR / FPS)
        for f in range(total_f):
            rel = (f / FPS) - e["start"]
            if 0.0 <= rel < e["duration"]:
                seg = v[int(rel * SR):min(len(v), int(rel * SR) + win * 2)]
                if len(seg) > 0:
                    lips[e["char"]][f] = round(min(1.0, (float(np.sqrt(np.mean(seg ** 2))) / 0.16) ** 0.72), 3)
    with open(os.path.join(AUDIO_DIR, "lipsync_60fps.json"), "w", encoding="utf-8") as f:
        json.dump({"fps": FPS, "duration": DURATION, "dialogue": meta, "lips": lips}, f, ensure_ascii=False, indent=2)

    # Subtitles
    def fmt_ass(sec):
        cs = int(round(sec * 100))
        h, cs = divmod(cs, 360000)
        m, cs = divmod(cs, 6000)
        s, cs = divmod(cs, 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    colors = {"jesse": "&H00B5E8FF&", "steve": "&H00FFE690&"}
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cinema,Noto Sans CJK SC,44,&H00F8FAFC&,&H000000FF&,&H0012141C&,&H80000000&,1,0,0,0,100,100,1.2,0,1,2.6,1.8,2,80,80,54,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(os.path.join(AUDIO_DIR, "subtitles_60fps.ass"), "w", encoding="utf-8") as f:
        f.write(header)
        for e in meta:
            col = colors.get(e["char"], "&H00FFFFFF&")
            f.write(f"Dialogue: 0,{fmt_ass(e['start'])},{fmt_ass(min(DURATION, e['end'] + 0.18))},Cinema,,0,0,0,,{{\\fad(90,140)\\c{col}}}{e['name']}：{{\\c&H00F8FAFC&}}{e['text']}\n")
    print(f"[60FPS AUDIO] Ready: {fin_m} ({os.path.getsize(fin_m) / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
