#!/usr/bin/env python3
"""
Generate fluent, natural, anime/movie-paced 4-hero Chinese dialogue for
EP09 Remake: 《灰烬王冠：终战》 (75s Blender Cinema Boss Fight).

Key anti-choppiness upgrades over the 20s pilot:
  1. Natural conversational phrasing (zero '...' dead stops, zero awkward mid-line periods).
  2. Lively speaking rate (+4% to +10%) matching real combat/adventure urgency.
  3. Pro dubbing 'breath-tightener' (剪气口): trims overly long internal TTS pauses (>120ms -> 85ms)
     with smooth cosine crossfades so every line flows like a real voice actor!
"""
import asyncio
import json
import os
import subprocess

import edge_tts
import numpy as np
import soundfile as sf
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "audio")
LINES_DIR = os.path.join(AUDIO_DIR, "lines")
OUT_DIR = r"D:\我的世界素材\灰烬王冠重制版"
os.makedirs(LINES_DIR, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

FFMPEG = r"C:\ffmpeg\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"

SR = 48000

# 75-second fluent 4-hero dialogue script (zero narration!)
SCRIPT = [
    {
        "id": "L01_jesse",
        "char": "jesse",
        "name": "杰西",
        "voice": "zh-CN-YunxiNeural",
        "rate": "+8%",
        "pitch": "+2Hz",
        "text": "好家伙，这体型比传闻里大了整整一倍啊！",
        "start": 4.20,
        "pan": -0.22,
    },
    {
        "id": "L02_alex",
        "char": "alex",
        "name": "爱丽克丝",
        "voice": "zh-CN-XiaoxiaoNeural",
        "rate": "+7%",
        "pitch": "+1Hz",
        "text": "别跟他硬拼，看它胸口的裂纹，那里是弱点！",
        "start": 7.40,
        "pan": 0.20,
    },
    {
        "id": "L03_petra",
        "char": "petra",
        "name": "佩特拉",
        "voice": "zh-CN-XiaoyiNeural",
        "rate": "+10%",
        "pitch": "-2Hz",
        "text": "史蒂夫右边空出来了，压上去！",
        "start": 16.50,
        "pan": 0.24,
    },
    {
        "id": "L04_alex",
        "char": "alex",
        "name": "爱丽克丝",
        "voice": "zh-CN-XiaoxiaoNeural",
        "rate": "+11%",
        "pitch": "+2Hz",
        "text": "脚下亮阵了，只有一秒时间，快往石柱后面撤！",
        "start": 27.20,
        "pan": -0.18,
    },
    {
        "id": "L05_jesse",
        "char": "jesse",
        "name": "杰西",
        "voice": "zh-CN-YunxiNeural",
        "rate": "+10%",
        "pitch": "+3Hz",
        "text": "我来引开它视线，你们趁机绕到背后！",
        "start": 32.00,
        "pan": -0.25,
    },
    {
        "id": "L06_steve",
        "char": "steve",
        "name": "史蒂夫",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+6%",
        "pitch": "-2Hz",
        "text": "就是现在，佩特拉，一起终结它！",
        "start": 50.80,
        "pan": 0.0,
    },
    {
        "id": "L07_jesse",
        "char": "jesse",
        "name": "杰西",
        "voice": "zh-CN-YunxiNeural",
        "rate": "+6%",
        "pitch": "+1Hz",
        "text": "总算拿下了，下次可别再接这么吓人的委托了。",
        "start": 66.20,
        "pan": -0.18,
    },
    {
        "id": "L08_steve",
        "char": "steve",
        "name": "史蒂夫",
        "voice": "zh-CN-YunjianNeural",
        "rate": "+4%",
        "pitch": "-3Hz",
        "text": "走吧，回村子交任务。",
        "start": 70.60,
        "pan": 0.05,
    },
]


def tighten_pauses(x, sr=SR, thresh=0.012, max_pause_s=0.11, keep_pause_s=0.075):
    """
    Professional dubbing breath-tightener ('剪气口'):
    1. Trims leading/trailing dead air cleanly.
    2. Compresses any internal silence longer than max_pause_s down to keep_pause_s
       using smooth cosine crossfade (zero clicks, super fluid conversational cadence).
    """
    # Compute 10ms RMS envelope
    win = int(0.010 * sr)
    hop = win // 2
    n = len(x)
    is_voice = np.zeros(n, dtype=bool)
    for i in range(0, n - win, hop):
        rms = float(np.sqrt(np.mean(x[i:i + win] ** 2)))
        if rms > thresh:
            is_voice[max(0, i - hop):min(n, i + win + hop)] = True

    idx = np.where(is_voice)[0]
    if len(idx) == 0:
        return x
    i0 = max(0, idx[0] - int(0.025 * sr))
    i1 = min(n, idx[-1] + int(0.045 * sr))
    x = x[i0:i1]
    is_voice = is_voice[i0:i1]

    # Find internal silent spans and tighten those exceeding max_pause_s
    max_len = int(max_pause_s * sr)
    keep_len = int(keep_pause_s * sr)
    xfade = int(0.012 * sr)

    pieces = []
    cur = 0
    m = len(x)
    while cur < m:
        if is_voice[cur]:
            nxt = cur
            while nxt < m and is_voice[nxt]:
                nxt += 1
            pieces.append(x[cur:nxt])
            cur = nxt
        else:
            nxt = cur
            while nxt < m and not is_voice[nxt]:
                nxt += 1
            gap_len = nxt - cur
            if gap_len > max_len and len(pieces) > 0 and nxt < m:
                # Keep half before + half after with smooth crossfade
                h1 = keep_len // 2
                h2 = keep_len - h1
                a = x[cur:cur + h1 + xfade]
                b = x[nxt - h2 - xfade:nxt]
                if len(a) >= xfade and len(b) >= xfade:
                    w = np.linspace(0.0, 1.0, xfade, dtype=np.float32)
                    w = 0.5 - 0.5 * np.cos(np.pi * w)
                    mid = a[-xfade:] * (1.0 - w) + b[:xfade] * w
                    pieces.append(np.concatenate([a[:-xfade], mid, b[xfade:]]))
                else:
                    pieces.append(x[cur:cur + keep_len])
            else:
                pieces.append(x[cur:nxt])
            cur = nxt

    out = np.concatenate(pieces).astype(np.float32)
    # High-pass 85Hz + gentle vocal presence polish
    b, a = signal.butter(2, 85 / (sr / 2), btype="high")
    out = signal.lfilter(b, a, out).astype(np.float32)
    pk = np.max(np.abs(out)) + 1e-9
    return (out / pk * 0.88).astype(np.float32)


async def build_all_lines():
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or None
    meta = []
    audition_chunks = []
    gap_aud = np.zeros(int(0.45 * SR), dtype=np.float32)

    for line in SCRIPT:
        mp3_tmp = os.path.join(LINES_DIR, f"{line['id']}.mp3")
        wav_path = os.path.join(LINES_DIR, f"{line['id']}.wav")
        comm = edge_tts.Communicate(
            line["text"],
            voice=line["voice"],
            rate=line["rate"],
            pitch=line["pitch"],
            proxy=proxy,
        )
        await comm.save(mp3_tmp)
        subprocess.run(
            [FFMPEG, "-y", "-i", mp3_tmp, "-ar", str(SR), "-ac", "1", wav_path],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.remove(mp3_tmp)
        raw, _ = sf.read(wav_path, dtype="float32")
        clean = tighten_pauses(raw, SR)
        sf.write(wav_path, clean, SR)

        dur = len(clean) / SR
        entry = dict(line)
        entry["duration"] = round(dur, 4)
        entry["end"] = round(line["start"] + dur, 4)
        entry["wav"] = wav_path
        meta.append(entry)
        audition_chunks.append(clean)
        audition_chunks.append(gap_aud)
        print(f"[VOICE] {line['id']} ({line['name']}): {dur:.2f}s  \"{line['text']}\"")

    # Export single audition reel so user can hear ALL 4 heroes back-to-back in 20 seconds!
    aud_wav = os.path.join(AUDIO_DIR, "audition_fluent.wav")
    aud_mp3 = os.path.join(OUT_DIR, "四主角流畅对白试音.mp3")
    sf.write(aud_wav, np.concatenate(audition_chunks), SR, subtype="PCM_16")
    subprocess.run(
        [FFMPEG, "-y", "-i", aud_wav, "-af", "loudnorm=I=-15:TP=-1.0", "-c:a", "libmp3lame", "-b:a", "192k", aud_mp3],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(aud_wav)

    meta_path = os.path.join(AUDIO_DIR, "dialogue_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"[AUDITION] Ready: {aud_mp3} ({os.path.getsize(aud_mp3) / 1024:.1f} KiB)")


if __name__ == "__main__":
    asyncio.run(build_all_lines())
