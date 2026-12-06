#!/usr/bin/env python3
"""
Master 75-second Cinema Audio Engine for EP09 Remake: 《灰烬王冠：终战》.
Uses all 8 approved Qwen3-TTS hero WAV tracks (with cloned natural L01_jesse),
builds volcanic Boss Fight Foley + 75s Dark-Fantasy Orchestral Score + EBU R128 mix,
exports 24fps lip-sync JSON and 4-hero cinema ASS/SRT subtitles.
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
OUT_DIR = r"D:\我的世界素材\灰烬王冠重制版"
os.makedirs(OUT_DIR, exist_ok=True)

FFMPEG = r"C:\ffmpeg\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"

SR = 48000
FPS = 24
DURATION = 75.0
N_SAMPLES = int(SR * DURATION)

LINES = [
    {"id": "L01_jesse", "char": "jesse", "name": "杰西",   "start": 4.20,  "pan": -0.22, "gain": 1.06, "text": "这体型，比传闻里大了整整一倍！"},
    {"id": "L02_alex",  "char": "alex",  "name": "爱丽克丝", "start": 7.60,  "pan": +0.20, "gain": 1.06, "text": "别跟他硬拼，看它胸口的裂纹，那里是弱点！"},
    {"id": "L03_petra", "char": "petra", "name": "佩特拉", "start": 16.50, "pan": +0.24, "gain": 1.08, "text": "史蒂夫右边空出来了，压上去！"},
    {"id": "L04_alex",  "char": "alex",  "name": "爱丽克丝", "start": 27.20, "pan": -0.18, "gain": 1.08, "text": "脚下亮阵了，只有一秒时间，快往石柱后面撤！"},
    {"id": "L05_jesse", "char": "jesse", "name": "杰西",   "start": 32.00, "pan": -0.25, "gain": 1.08, "text": "我来引开它视线，你们趁机绕到背后！"},
    {"id": "L06_steve", "char": "steve", "name": "史蒂夫", "start": 50.80, "pan":  0.00, "gain": 1.12, "text": "就是现在，佩特拉，一起终结它！"},
    {"id": "L07_jesse", "char": "jesse", "name": "杰西",   "start": 66.20, "pan": -0.18, "gain": 1.06, "text": "总算拿下了，下次可别再接这么吓人的委托了。"},
    {"id": "L08_steve", "char": "steve", "name": "史蒂夫", "start": 70.60, "pan": +0.05, "gain": 1.10, "text": "走吧，回村子交任务。"},
]


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [max(20, lo) / (SR / 2), min(SR / 2 - 200, hi) / (SR / 2)], btype="band")
    return signal.lfilter(b, a, x).astype(np.float32)


def lp(x, fc, order=2):
    b, a = signal.butter(order, min(SR / 2 - 200, fc) / (SR / 2), btype="low")
    return signal.lfilter(b, a, x).astype(np.float32)


def hp(x, fc, order=2):
    b, a = signal.butter(order, max(20, fc) / (SR / 2), btype="high")
    return signal.lfilter(b, a, x).astype(np.float32)


def add_stereo(buf, sig, start_s, gain=1.0, pan=0.0):
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or i0 + len(sig) <= 0:
        return
    s0 = max(0, -i0)
    d0 = max(0, i0)
    length = min(len(sig) - s0, len(buf) - d0)
    if length <= 0:
        return
    if sig.ndim == 1:
        ang = (pan + 1.0) * math.pi * 0.25
        buf[d0:d0 + length, 0] += sig[s0:s0 + length] * (math.cos(ang) * gain)
        buf[d0:d0 + length, 1] += sig[s0:s0 + length] * (math.sin(ang) * gain)
    else:
        buf[d0:d0 + length] += sig[s0:s0 + length] * gain


def make_cavern_reverb(rt60=1.45):
    rng = np.random.default_rng(77)
    n = int(SR * rt60 * 1.4)
    t = np.arange(n) / SR
    ir_l = rng.standard_normal(n).astype(np.float32) * np.exp(-6.91 * t / rt60)
    ir_r = rng.standard_normal(n).astype(np.float32) * np.exp(-6.91 * t / rt60)
    for dt_ms, g, p in [(22, 0.42, -0.45), (39, 0.34, 0.50), (61, 0.26, -0.35), (88, 0.20, 0.35)]:
        k = int(dt_ms * 0.001 * SR)
        if k < n:
            ir_l[k] += g * (1.0 - p * 0.4)
            ir_r[k] += g * (1.0 + p * 0.4)
    ir_l = lp(ir_l, 2400)
    ir_r = lp(ir_r, 2400)
    norm = np.sqrt(np.sum(ir_l ** 2) + np.sum(ir_r ** 2)) + 1e-9
    return ir_l / norm, ir_r / norm


def sfx_boss_slam(rng, big=True):
    n = int((1.7 if big else 1.1) * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    sub = np.sin(2 * math.pi * (88 * np.exp(-6.5 * t) + 32) * t) * np.exp(-3.6 * t) * (1.25 if big else 0.85)
    crack = bp(noise, 180, 2400) * np.exp(-14 * t) * 0.90
    rubble = bp(noise, 700, 4600) * np.exp(-4.5 * np.maximum(0, t - 0.08)) * (t > 0.06) * 0.45
    return (sub + crack + rubble).astype(np.float32)


def sfx_sword_slash(rng, pitch_mul=1.0, enchanted=False):
    n = int(0.85 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    env = np.exp(-((t - 0.18) / 0.11) ** 2)
    whoosh = bp(noise, 500 * pitch_mul, 3600 * pitch_mul) * env * 0.85
    steel = np.zeros(n, dtype=np.float32)
    for i, f in enumerate([1180, 1920, 3100, 4650]):
        steel += np.sin(2 * math.pi * f * pitch_mul * t) * np.exp(-(7.0 + i * 2.0) * np.maximum(0, t - 0.12)) * (t > 0.10) * (0.35 / (i + 1))
    out = whoosh + steel * 0.7
    if enchanted:
        chime = (np.sin(2 * math.pi * 1046.5 * t) * 0.24 + np.sin(2 * math.pi * 1568.0 * t) * 0.18) * np.exp(-4.0 * t)
        out += chime.astype(np.float32)
    return out.astype(np.float32)


def sfx_arrow_hit(rng):
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    twang = np.sin(2 * math.pi * (165 * np.exp(-5 * t) + 100) * t) * np.exp(-26 * t) * 0.55
    zip_env = np.exp(-((t - 0.18) / 0.08) ** 2)
    whoosh = bp(noise, 1400, 6200) * zip_env * 0.65
    # Spark clang on Boss obsidian armor at t=0.32s
    th = np.maximum(0, t - 0.32)
    clang = (
        np.sin(2 * math.pi * 1680 * th) * 0.45
        + np.sin(2 * math.pi * 2840 * th) * 0.30
        + hp(noise, 4000) * 0.40
    ) * np.exp(-16 * th) * (t >= 0.32)
    return (twang + whoosh + clang).astype(np.float32)


def sfx_sigil_charge_and_blast(rng):
    """EP09 Phase 2 Signature: rising crystalline-volcanic sigil charge -> massive 1s Fire Pillar detonation!"""
    n = int(6.5 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    # 0.0 -> 3.8s rising resonant hum + pulsing heartbeat accelerating
    tc = np.clip(t / 3.8, 0.0, 1.0)
    f_rise = 110.0 + 420.0 * (tc ** 2.2)
    ph = 2 * math.pi * np.cumsum(f_rise) / SR
    charge = (np.sin(ph) * 0.45 + np.sin(2 * ph) * 0.25 + np.sin(3 * ph) * 0.12) * (tc ** 1.1) * (t < 3.85)
    # Accelerating warning pulse ticks
    pulse_mod = 0.6 + 0.4 * np.sin(2 * math.pi * (2.5 + 9.0 * tc) * t)
    charge = charge * pulse_mod
    # 3.80s: MASSIVE VOLCANIC ERUPTION!
    tb = np.maximum(0, t - 3.80)
    blast_sub = np.sin(2 * math.pi * (95 * np.exp(-3.5 * tb) + 30) * tb) * np.exp(-1.8 * tb) * 1.35 * (t >= 3.80)
    fire_roar = bp(noise, 140, 1800) * np.exp(-1.5 * tb) * (1.0 - np.exp(-45 * tb)) * 1.15 * (t >= 3.80)
    crackles = hp(noise, 2400) * np.exp(-2.8 * tb) * 0.55 * (t >= 3.80)
    return (charge * 0.85 + blast_sub + fire_roar + crackles).astype(np.float32)


def sfx_cross_finisher_and_death(rng):
    """Bullet-time X-Cross Finisher + Boss Shatter + Golden Crown clinking on Obsidian!"""
    n = int(7.5 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    # 0.0s: Dual cross-slash sweep + bullet-time bass drop
    drop = np.sin(2 * math.pi * (120 * np.exp(-2.6 * t) + 32) * t) * np.exp(-1.9 * t) * 1.25
    sweep = bp(noise, 450, 4200) * np.exp(-((t - 0.25) / 0.16) ** 2) * 0.95
    chime = (
        np.sin(2 * math.pi * 1174.7 * t) * 0.30
        + np.sin(2 * math.pi * 1760.0 * t) * 0.22
        + np.sin(2 * math.pi * 2349.3 * t) * 0.18
    ) * np.exp(-2.5 * t)
    # 2.4s: Boss armor shatter & soul release!
    ts = np.maximum(0, t - 2.40)
    shatter = (
        bp(noise, 400, 5200) * np.exp(-3.2 * ts) * 0.85
        + np.sin(2 * math.pi * (68 * np.exp(-4 * ts) + 28) * ts) * np.exp(-2.5 * ts) * 0.90
        + np.sin(2 * math.pi * 880 * ts) * np.exp(-2.2 * ts) * 0.22
    ) * (t >= 2.40)
    # 4.2s..5.6s: Ashen Crown metallic golden clinks rolling on obsidian floor!
    crown = np.zeros(n, dtype=np.float32)
    for dt, g in [(4.35, 0.70), (4.72, 0.50), (5.00, 0.35), (5.20, 0.22), (5.34, 0.14)]:
        i0 = int(dt * SR)
        m = int(0.35 * SR)
        tc = np.arange(m) / SR
        clink = (
            np.sin(2 * math.pi * 2420 * tc) * 0.50
            + np.sin(2 * math.pi * 3890 * tc) * 0.35
            + np.sin(2 * math.pi * 5410 * tc) * 0.20
        ) * np.exp(-18 * tc) * g
        if i0 + m < n:
            crown[i0:i0 + m] += clink
    return (drop + sweep + chime + shatter + crown).astype(np.float32)


def make_volcanic_ambience(rng):
    n = N_SAMPLES
    t = np.arange(n) / SR
    nl = rng.standard_normal(n).astype(np.float32)
    nr = rng.standard_normal(n).astype(np.float32)
    rumble_l = lp(nl, 110) * (0.09 + 0.03 * np.sin(2 * math.pi * 0.08 * t))
    rumble_r = lp(nr, 110) * (0.09 + 0.03 * np.cos(2 * math.pi * 0.07 * t))
    air_l = bp(nl, 140, 520) * 0.045
    air_r = bp(nr, 160, 560) * 0.045
    # Subtle lava pops
    for _ in range(280):
        pos = int(rng.integers(0, n - 500))
        m = int(rng.integers(120, 420))
        tt = np.arange(m) / SR
        pop = bp(rng.standard_normal(m).astype(np.float32), 600, 2800) * np.exp(-45 * tt) * rng.uniform(0.02, 0.07)
        rumble_l[pos:pos + m] += pop * 0.7
        rumble_r[pos:pos + m] += pop * 0.7
    return np.stack([rumble_l + air_l, rumble_r + air_r], axis=1)


def make_boss_score():
    """
    75s Epic Dark-Fantasy RPG Boss Fight Score (D minor -> heroic D major finale):
      0.0 - 10.5s: Ominous volcanic brass/cello awakening drone
     10.5 - 24.5s: Phase 1 driving RPG battle drums + energetic string ostinato
     24.5 - 48.0s: Phase 2 heightened danger crescendo + rapid war drums
     48.0 - 63.0s: Soaring heroic brass & strings climax (Team Finisher!)
     63.0 - 75.0s: Warm peaceful RPG quest-complete major chord resolve + harp/piano
    """
    sl = np.zeros(N_SAMPLES, dtype=np.float32)
    sr = np.zeros(N_SAMPLES, dtype=np.float32)

    def pad(freq, t0, t1, amp=0.14, atk=0.45, rel=0.9, pan=0.0, brass=False):
        i0, i1 = max(0, int(t0 * SR)), min(N_SAMPLES, int(t1 * SR))
        if i1 <= i0:
            return
        lt = np.arange(i1 - i0) / SR
        dur = lt[-1] + 1e-6
        env = np.minimum(1.0, lt / max(0.05, atk)) * np.minimum(1.0, (dur - lt) / max(0.05, rel))
        sig = np.zeros_like(lt, dtype=np.float32)
        for det in (-0.004, 0.0, 0.0045):
            f = freq * (1.0 + det)
            ph = 2 * math.pi * f * lt
            if brass:
                sig += (np.sin(ph) * 0.50 + np.sin(2 * ph) * 0.30 + np.sin(3 * ph) * 0.18 + np.sin(4 * ph) * 0.10) / 3.0
            else:
                sig += (np.sin(ph) * 0.65 + np.sin(2 * ph) * 0.24 + np.sin(3 * ph) * 0.10) / 3.0
        sig = lp(sig, min(3800, freq * (6.5 if brass else 4.5))) * env * amp
        ang = (pan + 1.0) * math.pi * 0.25
        sl[i0:i1] += sig * math.cos(ang)
        sr[i0:i1] += sig * math.sin(ang)

    def drum(t0, amp=0.22, freq=58.0):
        i0 = int(t0 * SR)
        m = min(int(0.55 * SR), N_SAMPLES - i0)
        if m <= 0 or i0 < 0:
            return
        lt = np.arange(m) / SR
        sig = np.sin(2 * math.pi * (freq * np.exp(-5.0 * lt) + 34) * lt) * np.exp(-6.0 * lt) * amp
        sl[i0:i0 + m] += sig * 0.72
        sr[i0:i0 + m] += sig * 0.72

    def pluck(freq, t0, amp=0.10, pan=0.0):
        i0 = int(t0 * SR)
        m = min(int(1.6 * SR), N_SAMPLES - i0)
        if m <= 0 or i0 < 0:
            return
        lt = np.arange(m) / SR
        sig = (np.sin(2 * math.pi * freq * lt) * 0.7 + np.sin(2 * math.pi * 2 * freq * lt) * 0.25 * np.exp(-3.5 * lt)) * np.exp(-2.4 * lt) * (1.0 - np.exp(-200 * lt)) * amp
        ang = (pan + 1.0) * math.pi * 0.25
        sl[i0:i0 + m] += sig * math.cos(ang)
        sr[i0:i0 + m] += sig * math.sin(ang)

    # Act 1 (0 - 10.5s): Ominous D minor awakening
    pad(73.42, 0.0, 11.2, amp=0.16, atk=1.0, rel=1.2, pan=-0.2, brass=True)
    pad(110.0, 1.5, 11.0, amp=0.11, atk=1.2, rel=1.0, pan=0.25)
    for bt in (2.2, 4.0, 6.2, 8.8):
        drum(bt, amp=0.22, freq=54.0)

    # Act 2 (10.5 - 24.5s): Phase 1 driving RPG combat (Dm -> Bb -> C -> Dm)
    chords_p1 = [(10.5, 14.0, 73.42, 293.66), (14.0, 17.5, 58.27, 233.08),
                 (17.5, 21.0, 65.41, 261.63), (21.0, 24.8, 73.42, 293.66)]
    for t0, t1, bass, hi in chords_p1:
        pad(bass, t0, t1 + 0.3, amp=0.17, atk=0.25, rel=0.4, pan=-0.15, brass=True)
        pad(hi, t0, t1 + 0.3, amp=0.10, atk=0.3, rel=0.4, pan=0.2)
    for bt in np.arange(10.6, 24.4, 0.44):
        drum(bt, amp=0.20 if int(round(bt * 10)) % 2 == 0 else 0.13, freq=62.0)
        pluck(293.66 if int(bt * 2) % 2 == 0 else 349.23, bt, amp=0.065, pan=-0.25)

    # Act 3-4 (24.5 - 48.0s): Phase 2 Lava Sigil danger & frantic counterattack!
    chords_p2 = [(24.5, 31.0, 65.41, 311.13), (31.0, 38.0, 58.27, 349.23),
                 (38.0, 43.0, 55.00, 329.63), (43.0, 48.2, 65.41, 392.00)]
    for t0, t1, bass, hi in chords_p2:
        pad(bass, t0, t1 + 0.3, amp=0.19, atk=0.25, rel=0.4, pan=-0.15, brass=True)
        pad(hi, t0, t1 + 0.3, amp=0.12, atk=0.3, rel=0.4, pan=0.22, brass=True)
    for bt in np.arange(24.6, 47.8, 0.36):
        drum(bt, amp=0.22, freq=66.0)

    # Act 5 (48.0 - 63.0s): Soaring Heroic Finisher Fanfare (Bb -> C -> D major triumph!)
    pad(116.54, 48.0, 53.2, amp=0.21, atk=0.3, rel=0.6, pan=-0.2, brass=True)
    pad(349.23, 48.2, 53.2, amp=0.14, atk=0.4, rel=0.6, pan=0.2, brass=True)
    pad(130.81, 53.0, 57.6, amp=0.22, atk=0.3, rel=0.6, pan=-0.2, brass=True)
    pad(392.00, 53.2, 57.6, amp=0.15, atk=0.4, rel=0.6, pan=0.2, brass=True)
    pad(146.83, 57.4, 63.5, amp=0.22, atk=0.25, rel=1.2, pan=-0.1, brass=True)
    pad(440.00, 57.5, 63.5, amp=0.15, atk=0.35, rel=1.2, pan=0.2, brass=True)
    pad(587.33, 57.8, 63.5, amp=0.11, atk=0.45, rel=1.2, pan=0.0)
    for bt in np.arange(48.2, 58.5, 0.40):
        drum(bt, amp=0.26, freq=58.0)

    # Act 6 (63.0 - 75.0s): Warm RPG Quest-Complete Resolve (D Major open fifths + gentle harp/piano)
    pad(73.42, 63.2, 74.8, amp=0.15, atk=0.8, rel=2.4, pan=-0.15)
    pad(146.83, 63.4, 74.8, amp=0.12, atk=0.9, rel=2.4, pan=0.2)
    pad(220.00, 63.8, 74.8, amp=0.10, atk=1.0, rel=2.4, pan=-0.25)
    pad(369.99, 64.5, 74.6, amp=0.08, atk=1.2, rel=2.6, pan=0.25)
    for nt, f, p in [
        (64.2, 587.33, -0.2), (65.4, 739.99, 0.2), (66.6, 880.00, -0.15),
        (69.5, 587.33, 0.2), (71.2, 659.25, -0.2), (72.6, 739.99, 0.15), (73.5, 587.33, 0.0),
    ]:
        pluck(f, nt, amp=0.11, pan=p)

    fade = np.ones(N_SAMPLES, dtype=np.float32)
    f0 = int(73.0 * SR)
    fade[f0:] = np.linspace(1.0, 0.0, N_SAMPLES - f0) ** 1.6
    return np.stack([sl * fade, sr * fade], axis=1)


def build_lipsync(meta):
    total_frames = int(round(DURATION * FPS))
    lips = {c: [0.0] * total_frames for c in ("steve", "alex", "jesse", "petra")}
    for line in meta:
        data, _ = sf.read(line["wav"], dtype="float32")
        ch = line["char"]
        win = int(SR / FPS)
        for f in range(total_frames):
            rel = (f / FPS) - line["start"]
            if 0.0 <= rel < line["duration"]:
                i0 = int(rel * SR)
                seg = data[i0:min(len(data), i0 + win * 2)]
                if len(seg) > 0:
                    rms = float(np.sqrt(np.mean(seg ** 2)))
                    lips[ch][f] = round(min(1.0, (rms / 0.16) ** 0.72), 3)
    for ch in lips:
        arr = lips[ch]
        lips[ch] = [round(0.25 * arr[max(0, i - 1)] + 0.5 * arr[i] + 0.25 * arr[min(len(arr) - 1, i + 1)], 3) for i in range(len(arr))]
    return lips


def write_subtitles(meta):
    srt_path = os.path.join(AUDIO_DIR, "subtitles.srt")
    ass_path = os.path.join(AUDIO_DIR, "subtitles.ass")

    def fmt_srt(sec):
        ms = int(round(sec * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    def fmt_ass(sec):
        cs = int(round(sec * 100))
        h, cs = divmod(cs, 360000)
        m, cs = divmod(cs, 6000)
        s, cs = divmod(cs, 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    with open(srt_path, "w", encoding="utf-8") as f:
        for i, line in enumerate(meta, 1):
            f.write(f"{i}\n{fmt_srt(line['start'])} --> {fmt_srt(line['end'] + 0.20)}\n{line['name']}：{line['text']}\n\n")

    colors = {
        "jesse": "&H00B5E8FF&",
        "alex":  "&H0098F5A8&",
        "petra": "&H0090A8FF&",
        "steve": "&H00FFE690&",
    }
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
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        for line in meta:
            col = colors.get(line["char"], "&H00FFFFFF&")
            txt = f"{{\\fad(100,160)\\c{col}}}{line['name']}：{{\\c&H00F8FAFC&}}{line['text']}"
            f.write(f"Dialogue: 0,{fmt_ass(line['start'])},{fmt_ass(line['end'] + 0.20)},Cinema,,0,0,0,,{txt}\n")


def main():
    rng = np.random.default_rng(202609)
    ir_l, ir_r = make_cavern_reverb(rt60=1.35)
    sfx_bus = np.zeros((N_SAMPLES, 2), dtype=np.float32)
    voice_bus = np.zeros((N_SAMPLES, 2), dtype=np.float32)

    # 1. Volcanic arena ambience
    sfx_bus += make_volcanic_ambience(rng) * 0.85

    # 2. Action Foley synced to exact Boss Battle Choreography!
    add_stereo(sfx_bus, sfx_boss_slam(rng, big=True), 2.15, gain=0.95, pan=0.0)              # Boss awakens & slams greatsword!
    add_stereo(sfx_bus, sfx_sword_slash(rng, 0.72), 11.10, gain=0.82, pan=0.0)               # Boss sweeping cleave!
    add_stereo(sfx_bus, sfx_arrow_hit(rng), 12.20, gain=0.80, pan=-0.25)                     # Alex arrow #1 hits Boss crown!
    add_stereo(sfx_bus, sfx_sword_slash(rng, 1.15), 14.95, gain=0.84, pan=0.28)              # Petra flank slash!
    add_stereo(sfx_bus, sfx_sword_slash(rng, 1.05, enchanted=True), 19.60, gain=0.88, pan=-0.10)  # Steve diamond combo 1!
    add_stereo(sfx_bus, sfx_sword_slash(rng, 1.18, enchanted=True), 21.10, gain=0.92, pan=0.05)   # Steve diamond combo 2 -> 50% HP!
    add_stereo(sfx_bus, sfx_boss_slam(rng, big=True), 24.10, gain=1.00, pan=0.0)             # Boss Phase 2 sword plant!
    add_stereo(sfx_bus, sfx_sigil_charge_and_blast(rng), 34.40, gain=0.96, pan=0.0)          # EP09 Phase 2 Sigil charge -> 38.2s BLAST!
    add_stereo(sfx_bus, sfx_arrow_hit(rng), 43.80, gain=0.82, pan=-0.22)                     # Alex twin arrow 1!
    add_stereo(sfx_bus, sfx_arrow_hit(rng), 44.55, gain=0.82, pan=0.22)                      # Alex twin arrow 2!
    add_stereo(sfx_bus, sfx_sword_slash(rng, 1.12), 51.40, gain=0.88, pan=0.25)              # Petra deflects Boss blade!
    add_stereo(sfx_bus, sfx_sword_slash(rng, 1.00, enchanted=True), 55.60, gain=0.92, pan=0.0)    # Steve leaps up glowing blade!
    add_stereo(sfx_bus, sfx_cross_finisher_and_death(rng), 57.80, gain=0.98, pan=0.0)        # X-Cross Finisher + Boss shatter + Crown clink!

    # Cavern reverb on SFX
    wl = signal.fftconvolve(sfx_bus[:, 0], ir_l, mode="full")[:N_SAMPLES]
    wr = signal.fftconvolve(sfx_bus[:, 1], ir_r, mode="full")[:N_SAMPLES]
    sfx_bus[:, 0] = sfx_bus[:, 0] * 0.84 + wl * 0.34
    sfx_bus[:, 1] = sfx_bus[:, 1] * 0.84 + wr * 0.34

    # 3. Mix all 8 Qwen3-TTS natural acting voices + smooth score ducking
    duck = np.ones(N_SAMPLES, dtype=np.float32)
    meta = []
    for line in LINES:
        p = os.path.join(QDIR, f"{line['id']}.wav")
        v, sr = sf.read(p, dtype="float32")
        assert sr == SR
        dur = len(v) / SR
        entry = dict(line)
        entry["duration"] = round(dur, 4)
        entry["end"] = round(line["start"] + dur, 4)
        entry["wav"] = p
        meta.append(entry)
        add_stereo(voice_bus, v, line["start"], gain=line["gain"], pan=line["pan"])
        i0 = max(0, int((entry["start"] - 0.16) * SR))
        i1 = min(N_SAMPLES, int((entry["end"] + 0.22) * SR))
        duck[i0:i1] = 0.25

    bd, ad = signal.butter(2, 3.0 / (SR / 2), btype="low")
    duck = signal.filtfilt(bd, ad, duck).clip(0.24, 1.0).astype(np.float32)

    vwl = signal.fftconvolve(voice_bus[:, 0], ir_l, mode="full")[:N_SAMPLES]
    vwr = signal.fftconvolve(voice_bus[:, 1], ir_r, mode="full")[:N_SAMPLES]
    voice_bus[:, 0] += vwl * 0.14
    voice_bus[:, 1] += vwr * 0.14

    # 4. Orchestral score
    score = make_boss_score()
    score[:, 0] *= duck
    score[:, 1] *= duck

    mix = voice_bus * 1.18 + sfx_bus * 0.78 + score * 0.72
    mix = np.tanh(mix * 1.12) / 1.12
    mix = (mix / (np.max(np.abs(mix)) + 1e-9) * 0.90).astype(np.float32)

    raw_wav = os.path.join(AUDIO_DIR, "mix_raw.wav")
    final_wav = os.path.join(AUDIO_DIR, "mix.wav")
    final_m4a = os.path.join(AUDIO_DIR, "mix.m4a")
    sf.write(raw_wav, mix, SR, subtype="PCM_24")

    subprocess.run(
        [FFMPEG, "-y", "-i", raw_wav, "-af", "loudnorm=I=-14.5:TP=-1.0:LRA=10", "-ar", str(SR), "-ac", "2", final_wav],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [FFMPEG, "-y", "-i", final_wav, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", final_m4a],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    os.remove(raw_wav)

    # Also copy updated L01_jesse.wav to MP3 in deliverable dir for optional quick listen
    l01_mp3 = os.path.join(OUT_DIR, "L01_杰西重配试听.mp3")
    subprocess.run(
        [FFMPEG, "-y", "-i", os.path.join(QDIR, "L01_jesse.wav"), "-c:a", "libmp3lame", "-b:a", "192k", l01_mp3],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    lips = build_lipsync(meta)
    with open(os.path.join(AUDIO_DIR, "lipsync.json"), "w", encoding="utf-8") as f:
        json.dump({"fps": FPS, "duration": DURATION, "dialogue": meta, "lips": lips}, f, ensure_ascii=False, indent=2)
    write_subtitles(meta)
    print(f"[MASTER] Ready: {final_m4a} ({os.path.getsize(final_m4a) / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
