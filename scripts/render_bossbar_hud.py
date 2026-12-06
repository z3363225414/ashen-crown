#!/usr/bin/env python3
"""
Render a sleek, dark-fantasy Cinema Boss HP Bar overlay (transparent RGBA video via FFmpeg pipe)
for EP09 Remake: 《灰烬王冠：终战》 (1920x1080 @ 24fps, 75s = 1800 frames).

Design:
  - Top center (never obscures hero faces or action!)
  - Appears gracefully at t=2.2s when the Ashen King awakens (`灰烬王  ·  300 / 300`)
  - Drops with crisp crimson-white impact flash on every hit (Alex arrows, Petra & Steve combos)
  - Crosses 150 HP at t=24.0s -> ignites into blazing Molten Gold/Crimson Phase 2 (`第二阶段 · 熔岩法阵`)!
  - Drops to 0 HP on the X-Cross Finisher (t=58.2s) -> flashes cyan-gold and shatters/fades out by 61.5s!
"""
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

FPS = 24
DURATION = 75.0
TOTAL_FRAMES = int(round(FPS * DURATION))
W, H = 1920, 1080

# Exact HP timeline keyframes (time_s, hp_value) synced to choreography & audio Foley!
HP_KEYS = [
    (0.0,  300.0),
    (12.2, 300.0),
    (12.7, 268.0),  # Alex arrow #1 hits crown!
    (14.9, 268.0),
    (15.4, 224.0),  # Petra flank slash!
    (19.6, 224.0),
    (20.1, 186.0),  # Steve diamond combo #1!
    (21.1, 186.0),
    (21.6, 146.0),  # Steve diamond combo #2 -> CROSSES 50% PHASE 2!
    (43.8, 146.0),
    (44.2, 126.0),  # Alex twin arrow #1!
    (44.6, 126.0),
    (45.0, 106.0),  # Alex twin arrow #2!
    (51.4, 106.0),
    (51.9,  72.0),  # Petra deflect + counter slash!
    (57.8,  72.0),
    (58.4,   0.0),  # Steve + Petra X-Cross Finisher -> ZERO HP!
    (75.0,   0.0),
]

HIT_TIMES = [12.35, 15.05, 19.75, 21.25, 43.95, 44.70, 51.55, 58.05]


def hp_at(t):
    for i in range(len(HP_KEYS) - 1):
        t0, h0 = HP_KEYS[i]
        t1, h1 = HP_KEYS[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-5, t1 - t0)
            u = u * u * (3.0 - 2.0 * u)
            return h0 + (h1 - h0) * u
    return HP_KEYS[-1][1]


def find_cjk_font(size):
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_hud_video(out_mov):
    font_title = find_cjk_font(26)
    font_sub = find_cjk_font(18)
    font_hp = find_cjk_font(20)

    # Encode as lossless RGBA PNG-in-MOV (fast, small because 96% transparent, 100% alpha-safe in FFmpeg!)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "qtrle", "-pix_fmt", "argb",
        out_mov,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    bar_w, bar_h = 680, 18
    bx = (W - bar_w) // 2
    by = 62

    # Pre-build blank transparent buffer for frames where HUD is hidden
    blank = bytes(W * H * 4)

    for f in range(TOTAL_FRAMES):
        t = f / FPS
        if t < 2.1 or t > 61.8:
            proc.stdin.write(blank)
            continue

        # Fade alpha in (2.1..3.0s) and shatter-fade out (59.2..61.6s)
        alpha = 1.0
        if t < 3.0:
            alpha = (t - 2.1) / 0.9
        elif t > 59.2:
            alpha = max(0.0, 1.0 - (t - 59.2) / 2.4)
        a_mul = max(0.0, min(1.0, alpha))

        hp = hp_at(t)
        hp_lag = hp_at(max(0.0, t - 0.38))  # classic RPG yellow/white delayed damage drain trail!
        is_p2 = (t >= 23.8)
        hit_flash = max((math.exp(-((t - ht) / 0.16) ** 2) for ht in HIT_TIMES), default=0.0)

        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        def col(r, g, b, a=255):
            return (int(r), int(g), int(b), int(a * a_mul))

        # Subtle top vignette strip behind bar for crisp readability
        draw.rounded_rectangle(
            (bx - 36, by - 44, bx + bar_w + 36, by + bar_h + 26),
            radius=12, fill=col(10, 10, 16, 148),
            outline=col(255, 130, 38, 170) if is_p2 else col(160, 130, 86, 120),
            width=2,
        )

        # Title + Phase 2 badge + live HP numeric readout
        title_txt = "灰烬王  ·  ASHEN KING"
        draw.text((bx, by - 36), title_txt, font=font_title, fill=col(252, 240, 218, 255))

        if is_p2 and hp > 0:
            pulse = 0.65 + 0.35 * math.sin(t * 7.5)
            badge = "第二阶段 · 熔岩法阵" if (24.0 <= t <= 40.5) else "第二阶段 · 狂暴"
            draw.text((bx + 295, by - 30), badge, font=font_sub, fill=col(255, int(130 + 70 * pulse), 48, 245))
        elif hp <= 0.5:
            draw.text((bx + 295, by - 30), "已讨伐 · 灰烬陨落", font=font_sub, fill=col(110, 232, 255, 255))

        hp_str = f"{int(round(hp))} / 300"
        tb = draw.textbbox((0, 0), hp_str, font=font_hp)
        tw = tb[2] - tb[0]
        draw.text((bx + bar_w - tw, by - 31), hp_str, font=font_hp, fill=col(238, 212, 178, 235))

        # Bar track background
        draw.rounded_rectangle((bx, by, bx + bar_w, by + bar_h), radius=5, fill=col(26, 18, 22, 225))

        # Delayed white-amber damage drain bar
        lag_w = int(bar_w * (hp_lag / 300.0))
        if lag_w > 2:
            draw.rounded_rectangle((bx + 2, by + 2, bx + lag_w - 2, by + bar_h - 2), radius=3, fill=col(255, 218, 132, 210))

        # Active HP fill (deep crimson in Phase 1, blazing molten orange-red in Phase 2, white flash on hit!)
        cur_w = int(bar_w * (hp / 300.0))
        if cur_w > 2:
            if is_p2:
                fr, fg, fb = 248, int(92 + 40 * math.sin(t * 9.0)), 22
            else:
                fr, fg, fb = 198, 38, 42
            fr = min(255, int(fr + 90 * hit_flash))
            fg = min(255, int(fg + 140 * hit_flash))
            fb = min(255, int(fb + 130 * hit_flash))
            draw.rounded_rectangle((bx + 2, by + 2, bx + cur_w - 2, by + bar_h - 2), radius=3, fill=col(fr, fg, fb, 255))
            # Subtle top specular highlight strip
            if cur_w > 10:
                draw.rectangle((bx + 4, by + 3, bx + cur_w - 4, by + 6), fill=col(255, 238, 210, 85))

        # 50% Phase 2 notch tick mark + 10-segment notches (faithful to EP09 bossbar!)
        for k in range(1, 10):
            nx = bx + int(bar_w * (k / 10.0))
            is_half = (k == 5)
            draw.line(
                [(nx, by + (0 if is_half else 4)), (nx, by + bar_h - (0 if is_half else 4))],
                fill=col(255, 210, 110, 220) if is_half else col(12, 10, 14, 150),
                width=2 if is_half else 1,
            )

        proc.stdin.write(img.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg HUD encode failed with code {rc}")
    print(f"[HUD] Rendered cinema Boss HP bar overlay -> {out_mov} ({os.path.getsize(out_mov) / (1024*1024):.2f} MiB)")


if __name__ == "__main__":
    out_p = sys.argv[1] if len(sys.argv) > 1 else "bossbar_hud.mov"
    render_hud_video(out_p)
