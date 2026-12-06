"""
Zero-dependency pure-Python crisp 16x16 -> 64x64 PBR pixel-art textures
for EP09 Remake: 《灰烬王冠：终战》 (Ashen Altar + 4 Heroes + 2x Ashen King Boss).
"""
import math
import os
import struct
import zlib
import numpy as np


def _rng(seed):
    return np.random.default_rng(seed)


def _write_png(arr_u8, path):
    if arr_u8.ndim == 2:
        h, w = arr_u8.shape
        ct = 0
        raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))
    elif arr_u8.shape[2] == 3:
        h, w, _ = arr_u8.shape
        ct = 2
        raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))
    else:
        h, w, _ = arr_u8.shape
        ct = 6
        raw = b"".join(b"\x00" + arr_u8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def _save_px(arr, path, scale=4):
    u8 = np.clip(arr, 0, 255).astype(np.uint8)
    if scale > 1:
        u8 = np.repeat(np.repeat(u8, scale, axis=0), scale, axis=1)
    _write_png(u8, path)
    return path


def _make_blackstone(seed=10, cracked=False, gilded=False, magma=False):
    r = _rng(seed)
    base = np.array([38, 36, 44], dtype=np.float32)
    alb = np.zeros((16, 16, 3), dtype=np.float32)
    hgt = np.full((16, 16), 192.0, dtype=np.float32)
    rgh = np.full((16, 16), 162.0, dtype=np.float32)
    emi = np.zeros((16, 16, 3), dtype=np.float32)

    for y in range(16):
        for x in range(16):
            row = y // 8
            col = ((x + (8 if row == 1 else 0)) % 16) // 8
            tint = ((row * 3 + col * 5) % 4 - 1.5) * 3.8
            c = base + r.uniform(-8, 8) + tint
            is_mortar = (y in (0, 8)) or (row == 0 and x == 0) or (row == 1 and x == 8)
            is_hi = (y in (1, 9)) or (row == 0 and x == 1) or (row == 1 and x == 9)
            if is_mortar:
                c *= 0.45
                hgt[y, x] = 52.0
                rgh[y, x] = 228.0
            elif is_hi:
                c += 11.0
                hgt[y, x] = 224.0
                rgh[y, x] = 132.0
            else:
                hgt[y, x] = 186.0 + r.uniform(-12, 12)
                rgh[y, x] = 155.0 + r.uniform(-16, 16)
            alb[y, x] = c

    if cracked:
        for x, y in [(3, 2), (4, 3), (5, 4), (6, 4), (6, 5), (7, 6), (11, 10), (12, 11), (12, 12), (13, 13)]:
            alb[y, x] *= 0.35
            hgt[y, x] = 24.0

    if gilded:
        # Gilded blackstone inlaid gold speckles
        for _ in range(28):
            gx, gy = int(r.integers(1, 15)), int(r.integers(1, 15))
            alb[gy, gx] = np.array([228, 178, 52]) + r.uniform(-14, 14, size=3)
            rgh[gy, gx] = 68.0
            hgt[gy, gx] = 212.0

    if magma:
        # Molten orange-red lava veins pulsing through dark basalt
        vein = [(2, 3), (3, 3), (4, 4), (5, 5), (5, 6), (6, 7), (7, 7), (8, 8),
                (9, 9), (10, 9), (11, 10), (12, 11), (12, 12), (13, 13), (10, 4), (11, 5)]
        for x, y in vein:
            alb[y, x] = np.array([255, 138, 28])
            emi[y, x] = np.array([255, 110, 18])
            hgt[y, x] = 70.0
            rgh[y, x] = 50.0
            for dx, dy in ((1, 0), (0, 1)):
                nx, ny = (x + dx) % 16, (y + dy) % 16
                if np.sum(emi[ny, nx]) == 0:
                    alb[ny, nx] = np.array([150, 52, 16])
                    emi[ny, nx] = np.array([140, 38, 8])

    return alb, hgt, rgh, emi


def _make_obsidian(seed=22):
    r = _rng(seed)
    alb = np.zeros((16, 16, 3), dtype=np.float32)
    hgt = np.full((16, 16), 190.0, dtype=np.float32)
    rgh = np.full((16, 16), 72.0, dtype=np.float32)  # glossy volcanic glass!
    for y in range(16):
        for x in range(16):
            c = np.array([24, 18, 36], dtype=np.float32) + r.uniform(-7, 9, size=3)
            if r.random() < 0.14:
                c = np.array([58, 36, 86], dtype=np.float32)
                rgh[y, x] = 48.0
            alb[y, x] = c
            hgt[y, x] = 180.0 + r.uniform(-16, 16)
    return alb, hgt, rgh


def _make_gold_rune(seed=33):
    r = _rng(seed)
    alb = np.zeros((16, 16, 3), dtype=np.float32)
    hgt = np.full((16, 16), 190.0, dtype=np.float32)
    rgh = np.full((16, 16), 150.0, dtype=np.float32)
    emi = np.zeros((16, 16, 3), dtype=np.float32)
    for y in range(16):
        for x in range(16):
            alb[y, x] = np.array([42, 36, 44], dtype=np.float32) + r.uniform(-7, 7)
            if x in (0, 15) or y in (0, 15):
                alb[y, x] = np.array([186, 142, 42])
                rgh[y, x] = 75.0
            in_ring = (4 <= x <= 11 and y in (4, 11)) or (4 <= y <= 11 and x in (4, 11))
            in_core = (6 <= x <= 9 and 6 <= y <= 9) and not (x in (6, 9) and y in (6, 9))
            if in_ring or in_core:
                alb[y, x] = np.array([255, 162, 36])
                emi[y, x] = np.array([255, 118, 16])
                rgh[y, x] = 55.0
                hgt[y, x] = 85.0
    return alb, hgt, rgh, emi


def _make_lava(seed=44):
    r = _rng(seed)
    alb = np.zeros((16, 16, 3), dtype=np.float32)
    emi = np.zeros((16, 16, 3), dtype=np.float32)
    for y in range(16):
        for x in range(16):
            w = 0.5 + 0.5 * math.sin(x * 0.7 + y * 0.5) * math.cos(y * 0.6 - x * 0.3)
            u = w + r.uniform(-0.18, 0.18)
            if u > 0.62:
                c = np.array([255, 210, 68])
            elif u > 0.32:
                c = np.array([242, 102, 18])
            else:
                c = np.array([122, 26, 12])
            alb[y, x] = c
            emi[y, x] = c
    return alb, emi


def _make_fabric(base_rgb, accent_rgb=None, pattern="plain", seed=77):
    r = _rng(seed)
    alb = np.zeros((16, 16, 3), dtype=np.float32)
    hgt = np.full((16, 16), 180.0, dtype=np.float32)
    emi = np.zeros((16, 16, 3), dtype=np.float32)
    base = np.array(base_rgb, dtype=np.float32)
    for y in range(16):
        for x in range(16):
            weave = ((x + y) % 2 - 0.5) * 6.0 + r.uniform(-5, 5)
            alb[y, x] = base + weave
            hgt[y, x] = 175.0 + weave * 2.5

    if pattern == "jesse_shirt" and accent_rgb is not None:
        acc = np.array(accent_rgb, dtype=np.float32)
        for y in range(16):
            for x in (3, 4, 11, 12):
                alb[y, x] = acc + r.uniform(-6, 6)
                hgt[y, x] = 230.0
        for x in range(6, 10):
            alb[0, x] = np.array([218, 174, 142])
            alb[1, x] = np.array([210, 164, 132])
        alb[14:16, :] = np.array([56, 48, 44])
    elif pattern == "petra_tunic" and accent_rgb is not None:
        acc = np.array(accent_rgb, dtype=np.float32)
        for y in range(16):
            x = int(y * 0.85)
            for dx in (0, 1, 2):
                if 0 <= x + dx < 16:
                    alb[y, x + dx] = acc + r.uniform(-5, 5)
                    hgt[y, x + dx] = 225.0
        alb[12:15, :] = np.array([172, 34, 38])
        alb[13, 7:9] = np.array([232, 188, 62])
    elif pattern == "steve_shirt":
        for x in range(6, 10):
            alb[0, x] = np.array([196, 148, 118])
            alb[1, x] = np.array([186, 138, 108])
        alb[14:16, :] = np.array([32, 112, 128])
    elif pattern == "alex_tunic":
        # Classic sage-emerald green tunic with lighter chest fold + brown belt & silver buckle
        for x in range(6, 10):
            alb[0, x] = np.array([228, 188, 158])
            alb[1, x] = np.array([220, 178, 148])
        for y in range(2, 11):
            alb[y, 6:10] += 14.0
        alb[11:14, :] = np.array([86, 54, 32])
        alb[12, 7:9] = np.array([210, 214, 222])
    elif pattern == "ashen_armor":
        # Charred obsidian plate with dramatic glowing magma core crack across chest!
        for y in range(16):
            for x in range(16):
                if y in (0, 15) or x in (0, 15):
                    alb[y, x] = np.array([196, 148, 46])  # gold trim
                    hgt[y, x] = 220.0
        # Glowing jagged magma fissure right in center of chest (weakpoint!)
        crack = [
            (7, 4), (8, 4), (6, 5), (7, 5), (8, 5), (9, 5),
            (5, 6), (6, 6), (7, 6), (8, 6), (9, 6), (10, 6),
            (6, 7), (7, 7), (8, 7), (9, 7),
            (7, 8), (8, 8), (7, 9), (8, 9), (6, 10), (9, 10),
        ]
        for cx, cy in crack:
            alb[cy, cx] = np.array([255, 165, 35])
            emi[cy, cx] = np.array([255, 115, 18])
            hgt[cy, cx] = 50.0
    elif pattern == "denim":
        for y in range(16):
            for x in range(16):
                alb[y, x] += (y - 8) * 1.1 + r.uniform(-6, 6)
    return alb, hgt, emi


def generate_all_textures(tex_dir):
    os.makedirs(tex_dir, exist_ok=True)
    paths = {}

    for name, kw in [
        ("basalt", dict(seed=10, cracked=False, gilded=False, magma=False)),
        ("cracked_basalt", dict(seed=11, cracked=True, gilded=False, magma=False)),
        ("gilded_basalt", dict(seed=12, cracked=False, gilded=True, magma=False)),
        ("magma_basalt", dict(seed=13, cracked=True, gilded=False, magma=True)),
    ]:
        alb, hgt, rgh, emi = _make_blackstone(**kw)
        paths[f"{name}_albedo"] = _save_px(alb, os.path.join(tex_dir, f"{name}_albedo.png"))
        paths[f"{name}_bump"] = _save_px(hgt, os.path.join(tex_dir, f"{name}_bump.png"))
        paths[f"{name}_rough"] = _save_px(rgh, os.path.join(tex_dir, f"{name}_rough.png"))
        if kw["magma"]:
            paths[f"{name}_emi"] = _save_px(emi, os.path.join(tex_dir, f"{name}_emi.png"))

    alb, hgt, rgh = _make_obsidian(22)
    paths["obsidian_albedo"] = _save_px(alb, os.path.join(tex_dir, "obsidian_albedo.png"))
    paths["obsidian_bump"] = _save_px(hgt, os.path.join(tex_dir, "obsidian_bump.png"))
    paths["obsidian_rough"] = _save_px(rgh, os.path.join(tex_dir, "obsidian_rough.png"))

    alb, hgt, rgh, emi = _make_gold_rune(33)
    paths["gold_rune_albedo"] = _save_px(alb, os.path.join(tex_dir, "gold_rune_albedo.png"))
    paths["gold_rune_bump"] = _save_px(hgt, os.path.join(tex_dir, "gold_rune_bump.png"))
    paths["gold_rune_rough"] = _save_px(rgh, os.path.join(tex_dir, "gold_rune_rough.png"))
    paths["gold_rune_emi"] = _save_px(emi, os.path.join(tex_dir, "gold_rune_emi.png"))

    alb, emi = _make_lava(44)
    paths["lava_albedo"] = _save_px(alb, os.path.join(tex_dir, "lava_albedo.png"))
    paths["lava_emi"] = _save_px(emi, os.path.join(tex_dir, "lava_emi.png"))

    for name, base, acc, pat, sd in [
        ("jesse_shirt", (222, 220, 214), (168, 42, 36), "jesse_shirt", 101),
        ("jesse_pants", (54, 68, 92), None, "denim", 102),
        ("petra_tunic", (44, 72, 82), (96, 62, 38), "petra_tunic", 103),
        ("petra_pants", (42, 40, 48), None, "denim", 104),
        ("steve_shirt", (34, 168, 184), None, "steve_shirt", 105),
        ("steve_pants", (52, 62, 134), None, "denim", 106),
        ("steve_cape", (28, 42, 84), None, "plain", 107),
        ("alex_tunic", (104, 152, 64), None, "alex_tunic", 108),
        ("alex_pants", (82, 66, 48), None, "denim", 109),
        ("ashen_armor", (32, 28, 36), None, "ashen_armor", 110),
        ("ashen_legs", (26, 24, 30), None, "denim", 111),
        ("ashen_cape", (62, 16, 14), None, "plain", 112),
    ]:
        alb, hgt, emi = _make_fabric(base, acc, pat, sd)
        paths[f"{name}_albedo"] = _save_px(alb, os.path.join(tex_dir, f"{name}_albedo.png"))
        paths[f"{name}_bump"] = _save_px(hgt, os.path.join(tex_dir, f"{name}_bump.png"))
        if pat == "ashen_armor":
            paths[f"{name}_emi"] = _save_px(emi, os.path.join(tex_dir, f"{name}_emi.png"))

    return paths
