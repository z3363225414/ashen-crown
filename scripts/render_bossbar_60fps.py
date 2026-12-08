#!/usr/bin/env python3
"""Native 60fps Cinema Boss HP Bar overlay (900 frames, 15.0s) for 《灰烬王冠 · 60fps 丝滑版》."""
import math
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

FPS = 60
DURATION = 15.0
TOTAL_FRAMES = int(round(FPS * DURATION))
W, H = 1920, 1080

HP_KEYS = [
    (0.0,  146.0),
    (0.95, 146.0),
    (1.25, 126.0),  # Alex arrow 1
    (1.60, 126.0),
    (1.90, 106.0),  # Alex arrow 2
    (2.75, 106.0),
    (3.25,  72.0),  # Petra counter parry
    (8.05,  72.0),
    (8.65,   0.0),  # Steve + Petra X-Cross Finisher -> ZERO!
    (15.0,   0.0),
]
HIT_TIMES = [1.00, 1.65, 2.85, 8.15]


def hp_at(t):
    for i in range(len(HP_KEYS) - 1):
        t0, h0 = HP_KEYS[i]
        t1, h1 = HP_KEYS[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-5, t1 - t0)
            u = u * u * (3.0 - 2.0 * u)
            return h0 + (h1 - h0) * u
    return HP_KEYS[-1][1]


def find_font(size):
    for p in (
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def render(out_mov):
    ft, fs, fh = find_font(26), find_font(18), find_font(20)
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", out_mov,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bar_w, bar_h = 680, 18
    bx, by = (W - bar_w) // 2, 62
    blank = bytes(W * H * 4)

    for f in range(TOTAL_FRAMES):
        t = f / FPS
        if t > 11.2:
            proc.stdin.write(blank)
            continue
        alpha = 1.0 if t < 9.4 else max(0.0, 1.0 - (t - 9.4) / 1.8)
        hp = hp_at(t)
        hp_lag = hp_at(max(0.0, t - 0.35))
        hit_flash = max((math.exp(-((t - ht) / 0.14) ** 2) for ht in HIT_TIMES), default=0.0)

        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        def col(r, g, b, a=255):
            return (int(r), int(g), int(b), int(a * alpha))

        d.rounded_rectangle((bx - 36, by - 44, bx + bar_w + 36, by + bar_h + 26),
                            radius=12, fill=col(10, 10, 16, 148), outline=col(255, 130, 38, 170), width=2)
        d.text((bx, by - 36), "灰烬王  ·  ASHEN KING", font=ft, fill=col(252, 240, 218, 255))
        if hp > 0.5:
            p = 0.65 + 0.35 * math.sin(t * 7.5)
            d.text((bx + 295, by - 30), "第二阶段 · 狂暴", font=fs, fill=col(255, int(130 + 70 * p), 48, 245))
        else:
            d.text((bx + 295, by - 30), "已讨伐 · 灰烬陨落", font=fs, fill=col(110, 232, 255, 255))

        hs = f"{int(round(hp))} / 300"
        tb = d.textbbox((0, 0), hs, font=fh)
        d.text((bx + bar_w - (tb[2] - tb[0]), by - 31), hs, font=fh, fill=col(238, 212, 178, 235))
        d.rounded_rectangle((bx, by, bx + bar_w, by + bar_h), radius=5, fill=col(26, 18, 22, 225))
        lw = int(bar_w * (hp_lag / 300.0))
        if lw > 4:
            d.rounded_rectangle((bx + 2, by + 2, bx + lw - 2, by + bar_h - 2), radius=3, fill=col(255, 218, 132, 210))
        cw = int(bar_w * (hp / 300.0))
        if cw > 4:
            fr = min(255, int(248 + 90 * hit_flash))
            fg = min(255, int(92 + 40 * math.sin(t * 9.0) + 140 * hit_flash))
            fb = min(255, int(22 + 130 * hit_flash))
            d.rounded_rectangle((bx + 2, by + 2, bx + cw - 2, by + bar_h - 2), radius=3, fill=col(fr, fg, fb, 255))
            if cw > 10:
                d.rectangle((bx + 4, by + 3, bx + cw - 4, by + 6), fill=col(255, 238, 210, 85))
        for k in range(1, 10):
            nx = bx + int(bar_w * (k / 10.0))
            d.line([(nx, by + (0 if k == 5 else 4)), (nx, by + bar_h - (0 if k == 5 else 4))],
                   fill=col(255, 210, 110, 220) if k == 5 else col(12, 10, 14, 150), width=2 if k == 5 else 1)
        proc.stdin.write(img.tobytes())

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg 60fps HUD encode failed")
    print(f"[HUD 60FPS] Ready -> {out_mov}")


if __name__ == "__main__":
    render(sys.argv[1] if len(sys.argv) > 1 else "bossbar_60fps.mov")
