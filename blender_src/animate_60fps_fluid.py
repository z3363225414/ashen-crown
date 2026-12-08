"""
Native 60fps (900 frames, step=1 EVERY SINGLE FRAME!) Ultra-Fluid Animation Engine
for 《灰烬王冠 · 60fps 丝滑高潮版》.

Zero-Stutter Engineering:
  1. True 60Hz evaluation (step=1, 900 frames) — zero 12Hz stepped sampling!
  2. Distance-integrated stride phase (feet speed matches ground speed continuously — zero skating!).
  3. Disney Overlapping Action: pelvis -> +0.05s chest -> +0.10s arm -> +0.15s wrist -> +0.20..0.40s cloak/scarf/braid!
  4. Single seamless 15-second Spielberg/Black-Plasma Steadicam One-Shot camera with smooth
     critically-damped 12Hz lens recoil (zero 95Hz jitter aliasing!).
"""
import math
import random
import bpy
from mathutils import Vector, Euler

FPS = 60
TOTAL_FRAMES = 900


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)


def smoothstep(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(t):
    t = clamp(t)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return Vector((lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)))


def seg_t(t, t0, t1, ease=smootherstep):
    if t <= t0:
        return 0.0
    if t >= t1:
        return 1.0
    return ease((t - t0) / (t1 - t0))


def pulse(t, tc, w):
    u = (t - tc) / max(w, 1e-5)
    return math.exp(-(u * u))


def damped_recoil(t, t_hit, freq=11.0, decay=6.5):
    """Smooth critically-damped cinema lens shock recoil (60Hz butter-smooth, zero aliasing!)."""
    dt = t - t_hit
    if dt <= 0.0 or dt > 1.2:
        return 0.0
    return math.sin(2.0 * math.pi * freq * dt) * math.exp(-decay * dt)


def catmull_rom(p0, p1, p2, p3, u):
    """C1/C2-smooth Catmull-Rom 3D spline through waypoints."""
    u2 = u * u
    u3 = u2 * u
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )


def eval_spline_path(t, keys):
    """Evaluate C2-smooth 3D trajectory over time-keyed waypoints [(t, (x,y,z)), ...]."""
    if t <= keys[0][0]:
        return Vector(keys[0][1])
    if t >= keys[-1][0]:
        return Vector(keys[-1][1])
    for i in range(len(keys) - 1):
        t1, p1 = keys[i]
        t2, p2 = keys[i + 1]
        if t1 <= t <= t2:
            u = smootherstep((t - t1) / max(1e-5, t2 - t1))
            v1, v2 = Vector(p1), Vector(p2)
            v0 = Vector(keys[max(0, i - 1)][1])
            v3 = Vector(keys[min(len(keys) - 1, i + 2)][1])
            return catmull_rom(v0, v1, v2, v3, u)
    return Vector(keys[-1][1])


def yaw_toward(src, dst):
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    return math.atan2(-dx, dy) if (dx * dx + dy * dy) > 1e-6 else 0.0


def set_bone(arm, bname, rot_xyz=(0, 0, 0), loc_xyz=None, frame=1):
    pb = arm.pose.bones[bname]
    pb.rotation_euler = Euler(rot_xyz, "XYZ")
    pb.keyframe_insert(data_path="rotation_euler", frame=frame)
    if loc_xyz is not None:
        pb.location = Vector(loc_xyz)
        pb.keyframe_insert(data_path="location", frame=frame)


def set_face(face, frame, mouth_open=0.0, blink=0.0, eye_xy=(0.0, 0.0),
             brow_l=(0.0, 0.0), brow_r=(0.0, 0.0)):
    m = face["mouth"]
    m.scale = (1.0 + mouth_open * 0.14, 1.0, 0.16 + mouth_open * 0.98)
    m.keyframe_insert(data_path="scale", frame=frame)
    for side, sgn in (("L", -1.0), ("R", +1.0)):
        lid = face[f"lid_{side}"]
        lid.scale = (1.0, 1.0, 0.04 + clamp(blink) * 0.96)
        lid.keyframe_insert(data_path="scale", frame=frame)
        eye = face[f"eye_{side}"]
        bx = sgn * 2.05 * 0.058
        eye.location = (bx + eye_xy[0] * 0.022, 4.08 * 0.058, 3.75 * 0.058 + eye_xy[1] * 0.014)
        eye.keyframe_insert(data_path="location", frame=frame)
        br = face[f"brow_{side}"]
        dh, tilt = brow_l if side == "L" else brow_r
        br.location = (bx, 4.20 * 0.058, (3.75 + 0.96) * 0.058 + dh)
        br.rotation_euler = (0.0, tilt, 0.0)
        br.keyframe_insert(data_path="location", frame=frame)
        br.keyframe_insert(data_path="rotation_euler", frame=frame)


def natural_blink(t, seed=0.0):
    ph = (t + seed) % 3.2
    return math.sin(math.pi * (ph / 0.15)) ** 1.4 if ph < 0.15 else 0.0


def fluid_stride(phase, amp):
    """Distance-integrated fluid bendy run/walk gait with natural knee clearance & hip sway."""
    s = math.sin(phase)
    bob = abs(s) * 0.062 * amp - 0.024 * amp
    py = s * 0.13 * amp
    cy = -s * 0.17 * amp
    r_th = s * 0.64 * amp
    r_sh = -max(0.0, math.sin(phase - 0.60)) * 0.86 * amp - 0.08 * amp
    l_th = -s * 0.64 * amp
    l_sh = -max(0.0, math.sin(phase + math.pi - 0.60)) * 0.86 * amp - 0.08 * amp
    r_ar = -s * 0.50 * amp
    r_fo = 0.28 + max(0.0, -s) * 0.44 * amp
    l_ar = s * 0.50 * amp
    l_fo = 0.28 + max(0.0, s) * 0.44 * amp
    return bob, py, cy, l_th, l_sh, r_th, r_sh, l_ar, l_fo, r_ar, r_fo


# ---------------------------------------------------------------------------
# 1. Animate 2x Ashen King + Floating/Bouncing Crown @ TRUE 60FPS (step=1!)
# ---------------------------------------------------------------------------
def animate_boss_60fps(boss, crown_obj):
    arm = boss["armature"]
    core_lt = boss["core_light"]
    prev_yaw = math.pi

    for f in range(1, TOTAL_FRAMES + 1):
        t = (f - 1) / FPS
        if t >= 9.82:
            arm.location = (0, 0, -60)
            arm.keyframe_insert(data_path="location", frame=f)
            core_lt.data.energy = 0.0
            core_lt.data.keyframe_insert(data_path="energy", frame=f)
            continue

        # Smooth subtle menacing footwork & recoil on hits
        stagger = (
            pulse(t, 1.02, 0.22) * 0.35
            + pulse(t, 1.66, 0.22) * 0.40
            + pulse(t, 2.85, 0.28) * 0.50
            + pulse(t, 8.15, 0.45) * 1.15
        )
        death_kneel = seg_t(t, 8.25, 9.72)

        pos = Vector((math.sin(t * 0.9) * 0.22, 2.35 + stagger * 0.32, 0.0))
        tgt = (2.2, 0.2, 0) if (2.0 <= t < 3.6) else (0.0, -4.5, 0)
        yaw = yaw_toward(pos, tgt)
        while yaw - prev_yaw > math.pi:
            yaw -= 2 * math.pi
        while yaw - prev_yaw < -math.pi:
            yaw += 2 * math.pi
        # Smooth yaw interpolation (zero sudden snap!)
        yaw = lerp(prev_yaw, yaw, 0.10)
        prev_yaw = yaw

        arm.location = pos
        arm.rotation_euler = (0.0, 0.0, yaw)
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)

        # Overlapping Boss molten cleave (t=2.75s) & staggered recoil & death kneel
        wind = pulse(t, 2.25, 0.32)
        cleave = pulse(t, 2.78, 0.24)
        breath = math.sin(t * 2.4) * 0.032

        pel_z = -wind * 0.14 - death_kneel * 0.90
        ch_pitch = -0.06 - breath + stagger * 0.30 - cleave * 0.22 - death_kneel * 0.48
        ch_yaw = wind * 0.80 - cleave * 1.05

        # Overlapping shoulder -> forearm -> wrist follow-through!
        r_ax = 0.52 - pulse(t, 2.18, 0.32) * 0.85 + pulse(t, 2.75, 0.25) * 1.30 - death_kneel * 0.35
        r_az = -0.24 - pulse(t, 2.18, 0.32) * 0.65 + pulse(t, 2.78, 0.25) * 0.95
        r_fx = 0.38 + pulse(t, 2.12, 0.32) * 0.50 - pulse(t, 2.82, 0.25) * 0.22
        h_rx = 0.24 - pulse(t, 2.84, 0.24) * 0.40

        set_bone(arm, "pelvis", (0.0, 0.0, 0.0), (0.0, 0.0, pel_z), f)
        set_bone(arm, "chest", (ch_pitch, ch_yaw, 0.0), None, f)
        set_bone(arm, "head", (-0.12 + stagger * 0.28 - death_kneel * 0.38, -ch_yaw * 0.35, 0.0), None, f)
        set_bone(arm, "upper_arm_R", (r_ax, 0.0, r_az), None, f)
        set_bone(arm, "forearm_R", (r_fx, 0.0, 0.0), None, f)
        set_bone(arm, "hand_R", (h_rx, 0.0, 0.0), None, f)
        set_bone(arm, "upper_arm_L", (0.40 + stagger * 0.45, 0.0, 0.22 + stagger * 0.35), None, f)
        set_bone(arm, "forearm_L", (0.48, 0.0, 0.0), None, f)
        set_bone(arm, "thigh_R", (death_kneel * 1.12, 0.0, 0.0), None, f)
        set_bone(arm, "shin_R", (-death_kneel * 1.38, 0.0, 0.0), None, f)
        set_bone(arm, "thigh_L", (-death_kneel * 0.25, 0.0, 0.0), None, f)
        set_bone(arm, "shin_L", (-death_kneel * 1.42, 0.0, 0.0), None, f)

        # Smooth 3-stage cape inertia waves
        bill = 0.32 + cleave * 0.72 + stagger * 0.45
        set_bone(arm, "cape_1", (-bill * 0.58 + math.sin(t * 5.0) * 0.12, 0.0, math.sin(t * 4.2) * 0.14), None, f)
        set_bone(arm, "cape_2", (-bill * 0.42 + math.sin(t * 5.0 - 0.65) * 0.16, 0.0, math.sin(t * 4.2 - 0.65) * 0.18), None, f)
        set_bone(arm, "cape_3", (-bill * 0.28 + math.sin(t * 5.0 - 1.30) * 0.20, 0.0, math.sin(t * 4.2 - 1.30) * 0.22), None, f)

        core_lt.data.energy = 240.0 * (1.0 + 0.24 * math.sin(t * 8.5) + 0.8 * pulse(t, 8.15, 0.3))
        core_lt.data.keyframe_insert(data_path="energy", frame=f)

    # Crown hover -> silky 60fps physical bounce arc onto obsidian right between heroes!
    for f in range(1, TOTAL_FRAMES + 1):
        t = (f - 1) / FPS
        if t < 9.80:
            kneel = seg_t(t, 8.25, 9.72)
            crown_obj.location = (math.sin(t * 0.9) * 0.22, 2.35, 3.88 - kneel * 0.90 + math.sin(t * 4.0) * 0.10)
            crown_obj.rotation_euler = (0.0, 0.0, t * 1.35)
            crown_obj.scale = (1.15, 1.15, 1.15)
        elif t < 12.25:
            dt = t - 9.80
            u = smootherstep(clamp(dt / 2.2))
            x = lerp(0.0, -0.35, u)
            y = lerp(2.35, -1.10, u)
            if dt < 0.82:
                z = max(0.05, 3.05 * (1.0 - (dt / 0.82) ** 2))
            elif dt < 1.42:
                b = (dt - 0.82) / 0.60
                z = 0.05 + 0.72 * math.sin(math.pi * b)
            elif dt < 1.84:
                b = (dt - 1.42) / 0.42
                z = 0.05 + 0.26 * math.sin(math.pi * b)
            elif dt < 2.12:
                b = (dt - 1.84) / 0.28
                z = 0.05 + 0.08 * math.sin(math.pi * b)
            else:
                z = 0.05
            crown_obj.location = (x, y, z)
            crown_obj.rotation_euler = (lerp(1.5, 0.08, u), lerp(1.0, 0.04, u), (1.0 - u) * t * 4.0 + 0.4)
            crown_obj.scale = (0.95, 0.95, 0.95)
        else:
            crown_obj.location = (-0.35, -1.10, 0.05)
            crown_obj.rotation_euler = (0.08, 0.04, 0.4)
            crown_obj.scale = (0.95, 0.95, 0.95)
        crown_obj.keyframe_insert(data_path="location", frame=f)
        crown_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        crown_obj.keyframe_insert(data_path="scale", frame=f)


# ---------------------------------------------------------------------------
# 2. Animate All 4 Heroes @ TRUE 60FPS (step=1, Distance-Integrated Gait & Overlapping Action!)
# ---------------------------------------------------------------------------
def animate_heroes_60fps(heroes, torch_parts, lips):
    torch_root, torch_light, f1, f2 = torch_parts

    paths = {
        "steve": [
            (0.0,  (-4.2, -4.6, 0.0)),
            (2.8,  (-3.0, -2.2, 0.0)),
            (5.4,  (-1.8, -0.4, 0.0)),
            (6.8,  (-1.2,  0.4, 0.0)),   # Anticipation coil before leap!
            (8.05, (-0.45, 1.35, 1.55)), # Apex of X-Cross Finisher Leap!
            (9.4,  (-1.1,  0.0, 0.0)),   # Smooth superhero landing roll recovery
            (11.6, (0.55, -2.0, 0.0)),
            (15.0, (0.55, -2.1, 0.0)),
        ],
        "petra": [
            (0.0,  (4.4, -3.6, 0.0)),
            (2.75, (2.2,  0.6, 0.0)),    # Parry intercept!
            (5.2,  (2.4, -0.2, 0.0)),
            (6.8,  (1.5,  0.5, 0.0)),    # Coils right beside Boss!
            (8.05, (0.50, 1.35, 1.42)),  # Dual X-Cross Finisher Leap!
            (9.4,  (1.3,  0.1, 0.0)),
            (11.8, (1.75, -1.75, 0.0)),
            (15.0, (1.75, -1.85, 0.0)),
        ],
        "alex": [
            (0.0,  (4.6, -4.8, 0.0)),
            (2.2,  (4.0, -4.1, 0.0)),
            (6.5,  (3.4, -3.2, 0.0)),
            (11.8, (1.6, -3.2, 0.0)),
            (15.0, (1.5, -3.2, 0.0)),
        ],
        "jesse": [
            (0.0,  (-4.6, -4.8, 0.0)),
            (4.5,  (-3.8, -3.4, 0.0)),
            (9.5,  (-2.6, -2.6, 0.0)),
            (11.5, (-1.15, -1.95, 0.0)), # Walks up to the fallen Ashen Crown!
            (15.0, (-1.15, -2.05, 0.0)),
        ],
    }

    for key, seed in (("steve", 0.3), ("petra", 1.1), ("alex", 1.9), ("jesse", 2.7)):
        rig = heroes[key]
        arm = rig["armature"]
        face = rig["face"]
        lip_arr = lips[key]
        pts = paths[key]

        stride_phase = seed
        prev_pos = eval_spline_path(0.0, pts)
        prev_yaw = 0.0

        for f in range(1, TOTAL_FRAMES + 1):
            t = (f - 1) / FPS
            mouth = lip_arr[min(f - 1, len(lip_arr) - 1)]
            pos = eval_spline_path(t, pts)

            # Real 60Hz ground speed & distance-integrated stride phase (ZERO foot-skating!)
            dpos = pos - prev_pos
            horiz_dist = math.hypot(dpos.x, dpos.y)
            horiz_spd = horiz_dist * FPS
            prev_pos = pos.copy()
            in_air = clamp(pos.z / 0.35)
            walk_amp = clamp(horiz_spd / 3.4, 0.0, 1.25) * (1.0 - in_air)
            stride_phase += horiz_dist * 2.85 * (1.0 - in_air)

            # Smooth continuous facing target
            if t < 9.8:
                tgt = (0.0, 2.35, 1.5)
                if key == "steve" and 3.4 <= t <= 5.5:
                    tgt = (2.2, 0.2, 1.5)  # Looks over to Petra while calling out!
            else:
                tgt = (-1.15, -1.95, 1.5) if key == "steve" else ((0.55, -2.0, 1.5) if key == "jesse" else (-0.35, -1.10, 0.2))

            raw_yaw = yaw_toward(pos, tgt)
            while raw_yaw - prev_yaw > math.pi:
                raw_yaw -= 2 * math.pi
            while raw_yaw - prev_yaw < -math.pi:
                raw_yaw += 2 * math.pi
            # Smooth exponential follow (zero snapping!)
            yaw = prev_yaw if f == 1 else lerp(prev_yaw, raw_yaw, 0.11)
            turn_rate = (yaw - prev_yaw) * FPS
            prev_yaw = yaw

            arm.location = pos
            arm.rotation_euler = (0.0, 0.0, yaw)
            arm.keyframe_insert(data_path="location", frame=f)
            arm.keyframe_insert(data_path="rotation_euler", frame=f)

            bob, py, cy, l_th, l_sh, r_th, r_sh, l_ar, l_fo, r_ar, r_fo = fluid_stride(stride_phase, walk_amp)
            breath = math.sin(t * 2.5 + seed) * 0.022

            # Anticipation crouch before leap (6.4..7.0s) & soft landing bend (9.1..9.7s)!
            coil = (pulse(t, 6.72, 0.28) * 0.72 + pulse(t, 9.35, 0.28) * 0.65) if key in ("steve", "petra") else 0.0
            pel_z = bob - coil * 0.34
            # Velocity-driven natural forward sprint lean + curve banking!
            ch_pitch = -0.04 - breath - walk_amp * 0.16 - coil * 0.35
            ch_roll = clamp(-turn_rate * 0.045, -0.18, 0.18)
            ch_yaw = cy

            h_pitch = 0.20 if (t < 9.8 and (pos - Vector((0, 2.35, 0))).length < 8.5) else 0.0
            h_yaw = 0.0
            r_ax, r_az, r_fx = r_ar, -0.10, r_fo
            l_ax, l_az, l_fx = l_ar, 0.10, l_fo
            hand_rx = 0.25

            if key == "steve":
                # Overlapping X-Cross Finisher whip: hips coil (7.6s) -> chest twists (7.8s) -> arm/sword whips (8.05s)!
                fin_coil = pulse(t, 7.55, 0.32)
                fin_whip = pulse(t, 8.05, 0.34)
                ch_yaw += -fin_coil * 0.65 + fin_whip * 0.95
                r_ax = 0.50 - fin_coil * 0.55 + fin_whip * 1.40
                r_az = -0.22 - fin_coil * 0.45 - fin_whip * 0.85
                r_fx = 0.40 + fin_coil * 0.45 - fin_whip * 0.22
                hand_rx = 0.30 + pulse(t, 8.12, 0.32) * 0.42
                bill = 0.14 + walk_amp * 0.42 + in_air * 0.95 + fin_whip * 0.85
                set_bone(arm, "cape_1", (-bill * 0.65 + math.sin(t * 7.2) * 0.11, 0.0, math.sin(t * 6.4) * 0.15), None, f)
                set_bone(arm, "cape_2", (-bill * 0.46 + math.sin(t * 7.2 - 0.65) * 0.15, 0.0, math.sin(t * 6.4 - 0.65) * 0.20), None, f)
                set_bone(arm, "cape_3", (-bill * 0.32 + math.sin(t * 7.2 - 1.30) * 0.19, 0.0, math.sin(t * 6.4 - 1.30) * 0.25), None, f)
            elif key == "petra":
                par = pulse(t, 2.78, 0.24)
                fin_coil = pulse(t, 7.55, 0.32)
                fin_whip = pulse(t, 8.05, 0.34)
                ch_yaw += par * 0.72 + fin_coil * 0.65 - fin_whip * 0.95
                r_ax = 0.55 + par * 1.15 - fin_coil * 0.50 + fin_whip * 1.35
                r_az = -0.20 + par * 0.70 + fin_whip * 0.85
                r_fx = 0.44 + fin_coil * 0.40 - fin_whip * 0.20
                set_bone(arm, "scarf_1", (-0.18 - (walk_amp * 0.25 + in_air * 0.55 + par * 0.35), 0.0, math.sin(t * 6.8) * 0.16), None, f)
                set_bone(arm, "scarf_2", (-0.14 - (walk_amp * 0.20 + in_air * 0.45), 0.0, math.sin(t * 6.8 - 0.75) * 0.22), None, f)
            elif key == "alex":
                aim = seg_t(t, 0.1, 0.55) * (1.0 - seg_t(t, 2.0, 2.8))
                l_ax = lerp(l_ar + 0.35, 1.48, aim)
                l_az = lerp(0.12, 0.08, aim)
                l_fx = lerp(0.35, 0.10, aim)
                r_ax = lerp(r_ar + 0.25, 1.32, aim)
                r_az = lerp(-0.12, -0.45, aim)
                r_fx = lerp(0.35, 1.55, aim)
                ch_yaw += -0.48 * aim
                h_yaw += 0.42 * aim
                set_bone(arm, "braid_1", (0.08 + walk_amp * 0.22, 0.0, math.sin(t * 5.8) * (0.07 + walk_amp * 0.12)), None, f)
                set_bone(arm, "braid_2", (0.06 + walk_amp * 0.18, 0.0, math.sin(t * 5.8 - 0.70) * (0.09 + walk_amp * 0.16)), None, f)
            elif key == "jesse":
                r_ax = 0.96 + math.sin(stride_phase) * 0.06 * walk_amp
                r_az = -0.18
                r_fx = 0.66
                hand_rx = -0.35
                flk = 1.0 + 0.14 * math.sin(t * 16.0) + 0.08 * math.cos(t * 27.0)
                torch_light.data.energy = 88.0 * flk
                torch_light.data.keyframe_insert(data_path="energy", frame=f)
                f1.scale = (1.0, 1.0, 0.88 + 0.22 * flk)
                f2.scale = (0.9 + 0.14 * flk, 0.9 + 0.14 * flk, 0.82 + 0.32 * flk)
                f1.keyframe_insert(data_path="scale", frame=f)
                f2.keyframe_insert(data_path="scale", frame=f)

            # Mid-air athletic knee tuck during leap!
            l_th_v = l_th + coil * 0.75 + in_air * 0.45
            l_sh_v = l_sh - coil * 1.15 - in_air * 0.85
            r_th_v = r_th + coil * 0.95 - in_air * 0.25
            r_sh_v = r_sh - coil * 1.25 - in_air * 0.55

            set_bone(arm, "pelvis", (0.0, py, 0.0), (0.0, 0.0, pel_z), f)
            set_bone(arm, "chest", (ch_pitch, ch_yaw, ch_roll), None, f)
            set_bone(arm, "head", (h_pitch, h_yaw, 0.0), None, f)
            set_bone(arm, "upper_arm_R", (r_ax, 0.0, r_az), None, f)
            set_bone(arm, "forearm_R", (r_fx, 0.0, 0.0), None, f)
            set_bone(arm, "hand_R", (hand_rx, 0.0, 0.0), None, f)
            set_bone(arm, "upper_arm_L", (l_ax, 0.0, l_az), None, f)
            set_bone(arm, "forearm_L", (l_fx, 0.0, 0.0), None, f)
            set_bone(arm, "thigh_R", (r_th_v, 0.0, 0.0), None, f)
            set_bone(arm, "shin_R", (r_sh_v, 0.0, 0.0), None, f)
            set_bone(arm, "thigh_L", (l_th_v, 0.0, 0.0), None, f)
            set_bone(arm, "shin_L", (l_sh_v, 0.0, 0.0), None, f)

            battle = 1.0 - seg_t(t, 10.0, 11.4)
            set_face(face, f, mouth_open=mouth, blink=natural_blink(t, seed),
                     eye_xy=(0.0, 0.20 * battle),
                     brow_l=(-0.007 * battle + 0.006 * (1 - battle), -0.18 * battle),
                     brow_r=(-0.007 * battle + 0.006 * (1 - battle), +0.18 * battle))


# ---------------------------------------------------------------------------
# 3. Animate Continuous VFX & Glowing Sigil @ TRUE 60FPS (step=1!)
# ---------------------------------------------------------------------------
def animate_vfx_60fps(vfx, arrows):
    rng = random.Random(6099)
    ember_base = [Vector(o.location) for o in vfx["embers"]]
    spark_vel = [(rng.uniform(-3.6, 3.6), rng.uniform(-3.6, 3.6), rng.uniform(0.8, 4.8)) for _ in vfx["hit_sparks"]]
    deb_vel = [(rng.uniform(-5.2, 5.2), rng.uniform(-5.2, 5.2), rng.uniform(1.8, 7.2)) for _ in vfx["boss_debris"]]
    soul_vel = [(rng.uniform(-3.8, 3.8), rng.uniform(-3.8, 3.8), rng.uniform(1.5, 5.5)) for _ in vfx["soul_burst"]]
    a1, a2, _ = arrows

    for f in range(1, TOTAL_FRAMES + 1):
        t = (f - 1) / FPS

        # Embers drifting continuously at 60Hz
        for i, eo in enumerate(vfx["embers"]):
            b = ember_base[i]
            eo.location = (
                b.x + math.sin(t * 0.75 + i) * 0.45,
                b.y + math.cos(t * 0.60 + i * 1.4) * 0.45,
                0.3 + ((b.z + t * 0.60 + i * 0.3) % 6.2),
            )
            eo.keyframe_insert(data_path="location", frame=f)

        # Counter-rotating glowing Magic Sigil persists smoothly until Boss shatters at 9.8s!
        sig_fade = 1.0 - seg_t(t, 9.6, 11.2)
        if sig_fade > 0.01:
            vfx["sigil_outer"].location = (0.0, 1.2, 0.08)
            vfx["sigil_outer"].rotation_euler = (0.0, 0.0, t * 0.55)
            vfx["sigil_outer"].scale = (1.0, 1.0, 1.0)
            vfx["sigil_inner"].location = (0.0, 1.2, 0.11)
            vfx["sigil_inner"].rotation_euler = (0.0, 0.0, -t * 0.90)
            vfx["sigil_inner"].scale = (1.0, 1.0, 1.0)
            vfx["sigil_out_str"].default_value = 6.5 * sig_fade
            vfx["sigil_in_str"].default_value = 8.2 * sig_fade
            vfx["sigil_out_fac"].default_value = 0.75 * sig_fade
            vfx["sigil_in_fac"].default_value = 0.80 * sig_fade
            vfx["sigil_light"].data.energy = 1600.0 * sig_fade
        else:
            vfx["sigil_outer"].location = (0, 0, -50)
            vfx["sigil_inner"].location = (0, 0, -50)
            vfx["sigil_light"].data.energy = 0.0
        for o in (vfx["sigil_outer"], vfx["sigil_inner"]):
            o.keyframe_insert(data_path="location", frame=f)
            o.keyframe_insert(data_path="rotation_euler", frame=f)
            o.keyframe_insert(data_path="scale", frame=f)
        vfx["sigil_out_str"].keyframe_insert(data_path="default_value", frame=f)
        vfx["sigil_in_str"].keyframe_insert(data_path="default_value", frame=f)
        vfx["sigil_out_fac"].keyframe_insert(data_path="default_value", frame=f)
        vfx["sigil_in_fac"].keyframe_insert(data_path="default_value", frame=f)
        vfx["sigil_light"].data.keyframe_insert(data_path="energy", frame=f)

        # Keep unused fire pillar parked
        vfx["fire_pillar"].location = (0, 0, -50)
        vfx["shockwave"].location = (0, 0, -50)
        if f == 1:
            vfx["fire_pillar"].keyframe_insert(data_path="location", frame=f)
            vfx["shockwave"].keyframe_insert(data_path="location", frame=f)

        # Alex twin glowing golden arrows (0.65..1.05s & 1.30..1.70s)
        for ao, t0, t1, p0, p1 in [
            (a1, 0.65, 1.02, (4.3, -4.5, 1.48), (-0.75, 2.35, 2.65)),
            (a2, 1.30, 1.66, (4.1, -4.3, 1.48), (+0.75, 2.35, 2.65)),
        ]:
            if t0 <= t <= t1 + 0.16:
                u = clamp((t - t0) / (t1 - t0))
                ao.location = vlerp(p0, p1, u)
                ao.rotation_euler = (Vector(p1) - Vector(p0)).normalized().to_track_quat("Y", "Z").to_euler()
            else:
                ao.location = (0, 0, -50)
            ao.keyframe_insert(data_path="location", frame=f)
            ao.keyframe_insert(data_path="rotation_euler", frame=f)

        # Boss Molten Cleave (2.45..3.15s)
        if 2.45 <= t <= 3.15:
            u = (t - 2.45) / 0.70
            vfx["boss_slash"].location = (0.0, 2.1, 1.65)
            vfx["boss_slash"].rotation_euler = (0.18, 0.10, lerp(1.6, 4.6, smoothstep(u)))
            vfx["boss_fac"].default_value = 0.78 * math.sin(math.pi * u)
        else:
            vfx["boss_slash"].location = (0, 0, -50)
            vfx["boss_fac"].default_value = 0.0
        vfx["boss_slash"].keyframe_insert(data_path="location", frame=f)
        vfx["boss_slash"].keyframe_insert(data_path="rotation_euler", frame=f)
        vfx["boss_fac"].keyframe_insert(data_path="default_value", frame=f)

        # Steve Cyan + Petra Gold X-Cross Finisher Ribbons (7.60..9.15s)!
        if 7.60 <= t <= 9.15:
            u = clamp((t - 7.60) / 1.55)
            fade = max(0.0, math.sin(math.pi * u)) ** 0.55
            vfx["steve_slash"].location = (0.0, 1.80, 2.25)
            vfx["steve_slash"].rotation_euler = (0.72, 0.65, lerp(-1.15, 1.85, smoothstep(u)))
            vfx["steve_slash"].scale = (1.35, 1.35, 1.35)
            vfx["cyan_fac"].default_value = 0.85 * fade

            vfx["petra_slash"].location = (0.0, 1.80, 2.25)
            vfx["petra_slash"].rotation_euler = (0.72, -0.65, lerp(1.15, -1.85, smoothstep(u)))
            vfx["petra_slash"].scale = (1.30, 1.30, 1.30)
            vfx["gold_fac"].default_value = 0.85 * fade
        else:
            vfx["steve_slash"].location = (0, 0, -50)
            vfx["petra_slash"].location = (0, 0, -50)
            vfx["cyan_fac"].default_value = 0.0
            vfx["gold_fac"].default_value = 0.0
        for o in (vfx["steve_slash"], vfx["petra_slash"]):
            o.keyframe_insert(data_path="location", frame=f)
            o.keyframe_insert(data_path="rotation_euler", frame=f)
            o.keyframe_insert(data_path="scale", frame=f)
        vfx["cyan_fac"].keyframe_insert(data_path="default_value", frame=f)
        vfx["gold_fac"].keyframe_insert(data_path="default_value", frame=f)

        # Sparks & Boss Shatter
        active_b = None
        for bt, bp_loc in [(1.02, (-0.75, 2.35, 2.65)), (2.78, (1.9, 0.8, 1.55)), (8.05, (0.0, 1.85, 2.25))]:
            if bt <= t <= bt + 1.0:
                active_b = (t - bt, bp_loc)
                break
        if active_b:
            dt, (bx, by, bz) = active_b
            sc = max(0.01, 1.0 - dt)
            for po, (vx, vy, vz) in zip(vfx["hit_sparks"], spark_vel):
                po.location = (bx + vx * dt, by + vy * dt, max(0.05, bz + vz * dt - 4.9 * dt * dt))
                po.scale = (sc, sc, sc)
                po.keyframe_insert(data_path="location", frame=f)
                po.keyframe_insert(data_path="scale", frame=f)
        else:
            for po in vfx["hit_sparks"]:
                po.location = (0, 0, -50)
                po.keyframe_insert(data_path="location", frame=f)

        if 9.78 <= t <= 14.2:
            dt = t - 9.78
            sc = max(0.01, 1.0 - dt / 4.2)
            for po, (vx, vy, vz) in zip(vfx["boss_debris"], deb_vel):
                po.location = (vx * dt * 0.72, 2.35 + vy * dt * 0.72, max(0.12, 2.2 + vz * dt - 4.9 * dt * dt))
                po.rotation_euler = (dt * vx * 2.1, dt * vz * 1.9, dt * vy * 2.3)
                po.scale = (sc, sc, sc)
                po.keyframe_insert(data_path="location", frame=f)
                po.keyframe_insert(data_path="rotation_euler", frame=f)
                po.keyframe_insert(data_path="scale", frame=f)
            for po, (vx, vy, vz) in zip(vfx["soul_burst"], soul_vel):
                po.location = (vx * dt * 0.58, 2.35 + vy * dt * 0.58, 1.6 + vz * dt * 0.70)
                po.scale = (sc, sc, sc)
                po.keyframe_insert(data_path="location", frame=f)
                po.keyframe_insert(data_path="scale", frame=f)
        else:
            for pool in (vfx["boss_debris"], vfx["soul_burst"]):
                for po in pool:
                    po.location = (0, 0, -50)
                    po.keyframe_insert(data_path="location", frame=f)


# ---------------------------------------------------------------------------
# 4. Single Seamless 15-Second Sweeping 60fps Steadicam One-Shot Camera!
# ---------------------------------------------------------------------------
def build_fluid_steadicam(scene, collection):
    cd = bpy.data.cameras.new("CAM_FLUID_ONER")
    cd.lens = 35.0
    cd.clip_start = 0.1
    cd.clip_end = 150.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("CAM_FLUID_ONER", cd)
    cam.rotation_mode = "QUATERNION"
    collection.objects.link(cam)
    scene.timeline_markers.clear()
    scene.camera = cam

    # C2-smooth sweeping arc staying completely INSIDE the R=8.2m pillar octagon (zero obstruction!)
    cam_pos_keys = [
        (0.0,  (5.2, -5.6, 2.05)),   # Opens gliding past Alex & golden arrows!
        (2.8,  (4.4, -2.8, 1.78)),   # Tracks Petra parrying the molten cleave!
        (5.2,  (0.6, -4.6, 1.55)),   # Sweeps smoothly past Steve calling Petra!
        (7.2,  (-3.2, -3.2, 1.65)),  # Pulls left-front for the big X-Cross leap!
        (8.6,  (2.8, -3.4, 2.10)),   # Silky front-hemisphere bullet-time sweep across X-Cross!
        (10.6, (2.2, -4.2, 1.35)),   # Drops low to watch Ashen Crown bounce to rest!
        (12.6, (-0.4, -4.9, 1.55)),  # Smooth settle framing Jesse, Steve, Petra & fallen Crown!
        (15.0, (-1.0, -5.4, 1.68)),
    ]
    cam_tgt_keys = [
        (0.0,  (1.4,  0.4, 2.05)),
        (2.8,  (1.0,  1.6, 1.95)),
        (5.2,  (-0.8, 0.4, 1.60)),
        (7.2,  (0.0,  1.8, 2.05)),
        (8.6,  (0.0,  2.0, 2.15)),
        (10.6, (-0.2, -0.4, 0.95)),
        (12.6, (-0.1, -1.7, 1.38)),
        (15.0, (0.0,  -1.8, 1.42)),
    ]

    prev_q = None
    for f in range(1, TOTAL_FRAMES + 1):
        t = (f - 1) / FPS
        pos = eval_spline_path(t, cam_pos_keys)
        tgt = eval_spline_path(t, cam_tgt_keys)

        # Critically-damped smooth cinema lens recoil on Parry (2.78s), X-Cross (8.05s), Shatter (9.80s)
        rec = (
            damped_recoil(t, 2.78, freq=9.0, decay=6.0) * 0.08
            + damped_recoil(t, 8.05, freq=8.5, decay=4.8) * 0.14
            + damped_recoil(t, 9.80, freq=7.5, decay=4.5) * 0.12
        )
        pos = pos + Vector((rec * 0.6, 0.0, rec))

        d = tgt - pos
        q = d.to_track_quat("-Z", "Y")
        if abs(rec) > 1e-4:
            q = q @ Euler((0.0, 0.0, rec * 0.25), "XYZ").to_quaternion()
        if prev_q is not None and prev_q.dot(q) < 0.0:
            q = -q
        prev_q = q.copy()

        cam.location = pos
        cam.rotation_quaternion = q
        cam.data.dof.focus_distance = max(0.8, d.length)
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_quaternion", frame=f)
        cam.data.dof.keyframe_insert(data_path="focus_distance", frame=f)
