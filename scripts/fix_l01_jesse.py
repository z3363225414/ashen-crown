#!/usr/bin/env python3
"""
Regenerate L01_jesse cleanly using Qwen3-TTS-12Hz-1.7B-Base cloning from the
user-approved L05_jesse.wav so Jesse's voice is 100% consistent, natural, and understated.
"""
import os
import numpy as np
import soundfile as sf
import torch
from scipy import signal
from qwen_tts import Qwen3TTSModel

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDIR = os.path.join(ROOT, "audio", "qwen_lines")


def clean_trim(wav, sr):
    wav = np.asarray(wav, dtype=np.float32).squeeze()
    if sr != SR:
        g = np.gcd(sr, SR)
        wav = signal.resample_poly(wav, SR // g, sr // g).astype(np.float32)
    env = np.abs(wav)
    idx = np.where(env > 0.008)[0]
    if len(idx) > 0:
        i0 = max(0, idx[0] - int(0.03 * SR))
        i1 = min(len(wav), idx[-1] + int(0.06 * SR))
        wav = wav[i0:i1]
    b, a = signal.butter(2, 80 / (SR / 2), btype="high")
    wav = signal.lfilter(b, a, wav).astype(np.float32)
    pk = np.max(np.abs(wav)) + 1e-9
    return (wav / pk * 0.88).astype(np.float32)


def main():
    torch.set_num_threads(int(os.environ.get("TTS_THREADS", "4")))
    model_dir = os.environ.get("MODEL_DIR", "models/Qwen3-TTS-12Hz-1.7B-Base")
    ref_wav = os.path.join(QDIR, "L05_jesse.wav")
    ref_text = "我来引开它视线，你们趁机绕到背后！"
    new_text = "这体型，比传闻里大了整整一倍！"

    print(f"[CLONE] Loading Base model from {model_dir}, cloning {ref_wav}...")
    model = Qwen3TTSModel.from_pretrained(model_dir, device_map="cpu", dtype=torch.float32)
    torch.manual_seed(29)
    wavs, sr = model.generate_voice_clone(
        text=new_text,
        language="Chinese",
        ref_audio=ref_wav,
        ref_text=ref_text,
    )
    x = clean_trim(wavs[0], sr)
    out_p = os.path.join(QDIR, "L01_jesse.wav")
    sf.write(out_p, x, SR, subtype="PCM_16")
    print(f"[CLONE] Regenerated L01_jesse: {len(x) / SR:.2f}s -> {out_p}")


if __name__ == "__main__":
    main()
