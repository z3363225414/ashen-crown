#!/usr/bin/env python3
"""
Cloud Qwen3-TTS-12Hz-1.7B-VoiceDesign 4-Hero Cinematic Voice Actor for 《灰烬王冠：终战》.
Replaces robotic Edge-TTS with genuine LLM generative voice acting:
  - Natural human breathing, micro-inflections, zero vocoder buzz, zero staccato clipping.
  - Runs across 4 parallel GitHub Actions runners (one per hero) in ~6-10 min at 0% local CPU.
"""
import argparse
import json
import os
import subprocess

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "audio")
LINES_DIR = os.path.join(AUDIO_DIR, "qwen_lines")
os.makedirs(LINES_DIR, exist_ok=True)

SR = 48000

# Rich cinematic acting personas for the 4 Minecraft heroes (no robotic reading tone!)
PERSONAS = {
    "jesse": {
        "name": "杰西",
        "seed": 17,
        "base_instruct": (
            "二十岁出头的年轻男声，声线清亮阳光有少年感，像国产高质量动画电影里的热血冒险男主角；"
            "自然流畅的日常口语对话，语速轻快连贯、呼吸自然，完全没有播音腔和机械顿挫感"
        ),
    },
    "alex": {
        "name": "爱丽克丝",
        "seed": 23,
        "base_instruct": (
            "二十多岁的年轻女声，嗓音清脆利落、冷静敏锐，像动画电影里的女游侠弓箭手；"
            "说话干脆顺畅、口语感真实自然、气息连贯，没有任何朗读腔或一字一顿的停顿"
        ),
    },
    "petra": {
        "name": "佩特拉",
        "seed": 31,
        "base_instruct": (
            "二十多岁的飒爽女战士声音，中音区有力干练、带一点热血果断的江湖气，像精品国漫里的女剑士；"
            "语速紧凑流畅、咬字自然有冲劲，绝对不机械不卡顿"
        ),
    },
    "steve": {
        "name": "史蒂夫",
        "seed": 41,
        "base_instruct": (
            "三十岁左右的沉稳青年男声，低沉温暖略带磁性，像冒险电影里值得信赖的队长；"
            "说话从容自然、气口流畅连贯、像面对面跟队友交流，完全不要央视播音腔或刻意拉慢停顿"
        ),
    },
}

SCRIPT = [
    {
        "id": "L01_jesse",
        "char": "jesse",
        "name": "杰西",
        "start": 4.20,
        "pan": -0.22,
        "text": "好家伙，这体型比传闻里大了整整一倍啊！",
        "emotion": "刚看到巨型Boss时又惊又带点少年吐槽感，语速轻快连贯，一口气说完。",
    },
    {
        "id": "L02_alex",
        "char": "alex",
        "name": "爱丽克丝",
        "start": 7.60,
        "pan": 0.20,
        "text": "别跟他硬拼，看它胸口的裂纹，那里是弱点！",
        "emotion": "战场中冷静迅速地提醒队友，语气清晰果断、连贯紧凑。",
    },
    {
        "id": "L03_petra",
        "char": "petra",
        "name": "佩特拉",
        "start": 16.50,
        "pan": 0.24,
        "text": "史蒂夫右边空出来了，压上去！",
        "emotion": "战斗中兴奋果断地给队友报点，声音饱满利落、充满冲劲。",
    },
    {
        "id": "L04_alex",
        "char": "alex",
        "name": "爱丽克丝",
        "start": 27.20,
        "pan": -0.18,
        "text": "脚下亮阵了，只有一秒时间，快往石柱后面撤！",
        "emotion": "察觉地面法阵爆发前的急迫警告，语速稍快但清晰自然，一气呵成。",
    },
    {
        "id": "L05_jesse",
        "char": "jesse",
        "name": "杰西",
        "start": 32.00,
        "pan": -0.25,
        "text": "我来引开它视线，你们趁机绕到背后！",
        "emotion": "临危不乱主动掩护队友，声音爽朗急促、真挚自然。",
    },
    {
        "id": "L06_steve",
        "char": "steve",
        "name": "史蒂夫",
        "start": 50.80,
        "pan": 0.0,
        "text": "就是现在，佩特拉，一起终结它！",
        "emotion": "抓住绝杀时机发起合击，沉稳有力、热血昂扬但不嘶吼，流畅干脆。",
    },
    {
        "id": "L07_jesse",
        "char": "jesse",
        "name": "杰西",
        "start": 66.20,
        "pan": -0.18,
        "text": "总算拿下了，下次可别再接这么吓人的委托了。",
        "emotion": "大战结束后长舒一口气，轻松幽默带笑意，像和好朋友闲聊。",
    },
    {
        "id": "L08_steve",
        "char": "steve",
        "name": "史蒂夫",
        "start": 70.60,
        "pan": 0.05,
        "text": "走吧，回村子交任务。",
        "emotion": "战后放松而温和的笑意，自然随意，轻快收尾。",
    },
]


def clean_trim(wav, sr):
    """Only trim outer leading/trailing dead air — NEVER slice internal natural human phrasing!"""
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


def run_char(char_key, model_dir, outdir):
    import torch
    from qwen_tts import Qwen3TTSModel

    torch.set_num_threads(int(os.environ.get("TTS_THREADS", "4")))
    os.makedirs(outdir, exist_ok=True)
    persona = PERSONAS[char_key]
    lines = [l for l in SCRIPT if l["char"] == char_key]
    print(f"[QWEN] Loading VoiceDesign model from {model_dir} for {char_key} ({len(lines)} lines)...")
    model = Qwen3TTSModel.from_pretrained(model_dir, device_map="cpu", dtype=torch.float32)

    for idx, line in enumerate(lines):
        instruct = f"{persona['base_instruct']}。本句表演情绪：{line['emotion']}"
        torch.manual_seed(persona["seed"] + idx * 3)
        wavs, sr = model.generate_voice_design(
            text=line["text"],
            language="Chinese",
            instruct=instruct,
        )
        x = clean_trim(wavs[0], sr)
        out_p = os.path.join(outdir, f"{line['id']}.wav")
        sf.write(out_p, x, SR, subtype="PCM_16")
        print(f"[QWEN] {line['id']} ({line['name']}): {len(x) / SR:.2f}s -> {out_p}")


def run_merge(lines_dir, out_mp3, meta_out):
    chunks = []
    gap = np.zeros(int(0.55 * SR), dtype=np.float32)
    meta = []
    for line in SCRIPT:
        p = os.path.join(lines_dir, f"{line['id']}.wav")
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing generated line: {p}")
        x, sr = sf.read(p, dtype="float32")
        assert sr == SR
        entry = dict(line)
        entry["duration"] = round(len(x) / SR, 4)
        entry["end"] = round(line["start"] + len(x) / SR, 4)
        entry["wav"] = p
        meta.append(entry)
        chunks.append(x)
        chunks.append(gap)
        print(f"[MERGE] {line['id']} ({line['name']}): {entry['duration']:.2f}s  \"{line['text']}\"")

    raw_wav = out_mp3.replace(".mp3", "_raw.wav")
    sf.write(raw_wav, np.concatenate(chunks), SR, subtype="PCM_16")
    subprocess.run(
        ["ffmpeg", "-y", "-i", raw_wav, "-af", "loudnorm=I=-15:TP=-1.0", "-c:a", "libmp3lame", "-b:a", "192k", out_mp3],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(raw_wav)
    with open(meta_out, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"[MERGE] Audition MP3 ready: {out_mp3} ({os.path.getsize(out_mp3) / 1024:.1f} KiB)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--char", choices=["jesse", "alex", "petra", "steve"], default="")
    ap.add_argument("--model-dir", default="models/Qwen3-TTS-12Hz-1.7B-VoiceDesign")
    ap.add_argument("--outdir", default=LINES_DIR)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--out-mp3", default=os.path.join(AUDIO_DIR, "qwen_audition.mp3"))
    ap.add_argument("--meta-out", default=os.path.join(AUDIO_DIR, "qwen_dialogue_meta.json"))
    args = ap.parse_args()

    if args.merge:
        run_merge(args.outdir, args.out_mp3, args.meta_out)
    elif args.char:
        run_char(args.char, args.model_dir, args.outdir)
    else:
        raise SystemExit("Specify --char or --merge")


if __name__ == "__main__":
    main()
