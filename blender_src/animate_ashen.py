"""
75-Second (1,800 frames @ 24fps) Cinema Choreography for EP09 Remake: 《灰烬王冠：终战》
- All 4 bendy expressive heroes (Steve, Alex, Jesse, Petra) with exact WAV lip-sync & facial acting
- 2x Giant Ashen King Boss (Phase 1 melee -> Phase 2 rotating magic sigil -> X-Cross shatter)
- Detachable bouncing glowing Ashen Crown + Alex's 3 glowing golden arrows + full VFX
- 12 Quaternion-stabilized cinema cameras with shallow DOF & impact micro-shake
"""
import math
import random
import bpy
from mathutils import Vector, Euler

FPS = 24
TOTAL_FRAMES = 1800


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


def yaw_toward(src, dst):
    """Return Z Euler yaw so character facing +Y looks smoothly at dst."""
    dx = dst[0] - src[0]
    dy = dst[1] - src[1]
    if dx * dx + dy * dy < 1e-6:
        return 0.0
    return math.atan2(-dx, dy)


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
    ph = (t + seed) % 3.25
    return math.sin(math.pi * (ph / 0.16)) ** 1.4 if ph < 0.16 else 0.0


def walk_vals(phase, amp=1.0):
    s = math.sin(phase)
    bob = abs(s) * 0.058 * amp - 0.024 * amp
    py = s * 0.11 * amp
    cy = -s * 0.15 * amp
    r_th = s * 0.58 * amp
    r_sh = -max(0.0, math.sin(phase - 0.65)) * 0.76 * amp - 0.08 * amp
    l_th = -s * 0.58 * amp
    l_sh = -max(0.0, math.sin(phase + math.pi - 0.65)) * 0.76 * amp - 0.08 * amp
    r_ar = -s * 0.44 * amp
    r_fo = 0.24 + max(0.0, -s) * 0.36 * amp
    l_ar = s * 0.44 * amp
    l_fo = 0.24 + max(0.0, s) * 0.36 * amp
    return bob, py, cy, l_th, l_sh, r_th, r_sh, l_ar, l_fo, r_ar, r_fo


def interp_waypoints(t, wps):
    """Piecewise smooth waypoint evaluator returning (Vector pos, float speed_amp)."""
    if t <= wps[0][0]:
        return Vector(wps[0][1]), 0.0
    if t >= wps[-1][0]:
        return Vector(wps[-1][1]), 0.0
    for i in range(len(wps) - 1):
        t0, p0 = wps[i]
        t1, p1 = wps[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-5, t1 - t0)
            pos = vlerp(p0, p1, smootherstep(u))
            dist = (Vector(p1) - Vector(p0)).length
            spd = clamp((dist / max(0.2, t1 - t0)) / 3.2, 0.0, 1.35) * math.sin(math.pi * u) ** 0.35
            return pos, spd
    return Vector(wps[-1][1]), 0.0


# ---------------------------------------------------------------------------
# 1. Animate 2x Giant Ashen King Boss + Floating/Dropping Ashen Crown
# ---------------------------------------------------------------------------
def animate_ashen_king(boss, crown_obj, step=2):
    arm = boss["armature"]
    core_lt = boss["core_light"]
    prev_yaw = math.pi

    for f in range(1, TOTAL_FRAMES + 1, step):
        t = (f - 1) / FPS

        # Boss disintegrates completely at t = 60.4s!
        if t >= 60.45:
            arm.location = (0, 0, -60)
            arm.keyframe_insert(data_path="location", frame=f)
            core_lt.data.energy = 0.0
            core_lt.data.keyframe_insert(data_path="energy", frame=f)
            continue

        # Position on altar (rises on dais Y=5.2, steps down to Y=2.4 for combat, retreats slightly to Y=3.0)
        wps = [
            (0.0,  (0.0, 5.4, 0.45)),
            (2.8,  (0.0, 5.2, 0.45)),
            (9.8,  (0.0, 5.0, 0.45)),
            (11.4, (0.0, 2.8, 0.0)),
            (22.5, (0.0, 2.2, 0.0)),
            (24.5, (0.0, 2.6, 0.0)),
            (46.0, (0.0, 2.6, 0.0)),
            (53.0, (0.0, 2.2, 0.0)),
            (60.4, (0.0, 2.4, 0.0)),
        ]
        pos, spd = interp_waypoints(t, wps)

        # Facing target dynamically (faces heroes -Y, turns slightly toward Petra/Jesse/Steve!)
        if 14.0 <= t < 18.0:
            tgt = (3.4, 1.2, 0)
        elif 32.0 <= t < 41.0:
            tgt = (-3.6, -2.2, 0)  # Jesse draws his aggro!
        else:
            tgt = (0.0, -5.0, 0)
        yaw = yaw_toward(pos, tgt)
        # Keep yaw continuous around pi
        while yaw - prev_yaw > math.pi:
            yaw -= 2 * math.pi
        while yaw - prev_yaw < -math.pi:
            yaw += 2 * math.pi
        prev_yaw = yaw

        # Knockback & stagger on hits / death kneel!
        stagger = (
            pulse(t, 12.35, 0.25) * 0.4
            + pulse(t, 15.15, 0.28) * 0.55
            + pulse(t, 21.35, 0.35) * 0.75
            + pulse(t, 44.30, 0.45) * 0.65
            + pulse(t, 58.10, 0.55) * 1.15
        )
        death_kneel = seg_t(t, 58.3, 60.2)

        arm.location = (pos.x, pos.y + stagger * 0.35, pos.z)
        arm.rotation_euler = (0.0, 0.0, yaw)
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)

        # Action beats
        awaken_slam = pulse(t, 2.15, 0.32)
        cleave_wind = pulse(t, 10.65, 0.30)
        cleave_hit = pulse(t, 11.15, 0.22)
        p2_plant = seg_t(t, 23.6, 24.25) * (1.0 - seg_t(t, 38.6, 40.5))
        p2_roar = pulse(t, 38.25, 0.45)
        desp_swing = pulse(t, 51.35, 0.25)

        phase = t * 3.4
        bob, py, cy, l_th, l_sh, r_th, r_sh, l_ar, l_fo, r_ar, r_fo = walk_vals(phase, spd)
        breath = math.sin(t * 2.0) * 0.03

        pel_z = bob - awaken_slam * 0.28 - p2_plant * 0.25 - death_kneel * 0.85
        ch_pitch = -0.08 - breath - awaken_slam * 0.35 - p2_plant * 0.32 + stagger * 0.28 + p2_roar * 0.35 - death_kneel * 0.45
        ch_yaw = cy + cleave_wind * 0.75 - cleave_hit * 0.95 - desp_swing * 0.75

        # Right arm (Colossal Molten Greatsword!)
        if p2_plant > 0.1:
            # Plants greatsword straight down into altar floor channeling Phase 2 Sigil!
            r_ax = lerp(0.55, 1.05, p2_plant)
            r_az = lerp(-0.22, 0.35, p2_plant)
            r_fx = lerp(0.35, 0.25, p2_plant)
            h_rx = -0.75 * p2_plant
        else:
            r_ax = 0.55 + awaken_slam * 1.15 - cleave_wind * 0.85 + cleave_hit * 1.25 + desp_swing * 1.15 - death_kneel * 0.4
            r_az = -0.25 - cleave_wind * 0.65 + cleave_hit * 0.95 - p2_roar * 0.45
            r_fx = 0.35 + cleave_wind * 0.55 - cleave_hit * 0.15
            h_rx = 0.25 - awaken_slam * 0.85

        l_ax = l_ar + 0.35 + p2_plant * 0.75 + p2_roar * 1.15 - stagger * 0.4
        l_az = 0.18 + p2_roar * 0.55
        l_fx = 0.42 + p2_plant * 0.45

        set_bone(arm, "pelvis", (0.0, py, 0.0), (0.0, 0.0, pel_z), f)
        set_bone(arm, "chest", (ch_pitch, ch_yaw, 0.0), None, f)
        set_bone(arm, "head", (-0.12 + p2_roar * 0.45 + stagger * 0.25 - death_kneel * 0.35, 0.0, 0.0), None, f)
        set_bone(arm, "upper_arm_R", (r_ax, 0.0, r_az), None, f)
        set_bone(arm, "forearm_R", (r_fx, 0.0, 0.0), None, f)
        set_bone(arm, "hand_R", (h_rx, 0.0, 0.0), None, f)
        set_bone(arm, "upper_arm_L", (l_ax, 0.0, l_az), None, f)
        set_bone(arm, "forearm_L", (l_fx, 0.0, 0.0), None, f)
        set_bone(arm, "thigh_R", (r_th + death_kneel * 1.10 + p2_plant * 0.35, 0.0, 0.0), None, f)
        set_bone(arm, "shin_R", (r_sh - death_kneel * 1.35 - p2_plant * 0.40, 0.0, 0.0), None, f)
        set_bone(arm, "thigh_L", (l_th - death_kneel * 0.25, 0.0, 0.0), None, f)
        set_bone(arm, "shin_L", (l_sh - death_kneel * 1.40, 0.0, 0.0), None, f)

        # Boss tattered cape billowing in volcanic heat!
        bill = 0.25 + p2_plant * 0.55 + p2_roar * 0.95 + cleave_hit * 0.65
        set_bone(arm, "cape_1", (-bill * 0.6 + math.sin(t * 5.2) * 0.14, 0.0, math.sin(t * 4.5) * 0.15), None, f)
        set_bone(arm, "cape_2", (-bill * 0.4 + math.sin(t * 5.2 - 0.8) * 0.18, 0.0, math.sin(t * 4.5 - 0.8) * 0.20), None, f)
        set_bone(arm, "cape_3", (-bill * 0.3 + math.sin(t * 5.2 - 1.6) * 0.22, 0.0, math.sin(t * 4.5 - 1.6) * 0.25), None, f)

        # Chest magma weakpoint pulses brighter during Phase 2!
        p2_fac = seg_t(t, 23.5, 25.0)
        core_lt.data.energy = (110.0 + 180.0 * p2_fac) * (1.0 + 0.25 * math.sin(t * 8.0))
        core_lt.data.keyframe_insert(data_path="energy", frame=f)

    # Animate Floating / Dropping Ashen Crown (hovers above Boss helm -> tumbles & rolls onto obsidian floor at 60.4s!)
    for f in range(1, TOTAL_FRAMES + 1, step):
        t = (f - 1) / FPS
        if t < 60.4:
            # Hovers heroically above the Ashen King's horned helm!
            if t < 9.8:
                bx, by, bz = 0.0, 5.2, 4.35
            elif t < 11.4:
                u = seg_t(t, 9.8, 11.4)
                bx, by, bz = 0.0, lerp(5.2, 2.8, u), lerp(4.35, 3.88, u)
            else:
                kneel = seg_t(t, 58.3, 60.2)
                bx, by, bz = 0.0, 2.4, 3.88 - kneel * 0.85
            crown_obj.location = (bx, by, bz + math.sin(t * 3.8) * 0.12)
            crown_obj.rotation_euler = (0.0, 0.0, t * 1.1)
            crown_obj.scale = (1.15, 1.15, 1.15)
        elif t < 63.4:
            # Parabolic drop + bounce across obsidian altar right in front of Jesse (-0.2, -1.2, 0.08)!
            dt = t - 60.4
            u = clamp(dt / 2.2)
            x = lerp(0.0, -0.35, u)
            y = lerp(2.4, -1.15, u)
            # 3 realistic decreasing bounces
            if dt < 0.85:
                z = max(0.05, 3.1 * (1.0 - (dt / 0.85) ** 2))
            elif dt < 1.45:
                b = (dt - 0.85) / 0.60
                z = 0.05 + 0.72 * math.sin(math.pi * b)
            elif dt < 1.85:
                b = (dt - 1.45) / 0.40
                z = 0.05 + 0.25 * math.sin(math.pi * b)
            else:
                z = 0.05
            crown_obj.location = (x, y, z)
            crown_obj.rotation_euler = (lerp(1.4, 0.08, u), lerp(0.9, 0.05, u), t * 3.5 * (1.0 - u) + 0.4)
            crown_obj.scale = (0.95, 0.95, 0.95)
        else:
            crown_obj.location = (-0.35, -1.15, 0.05)
            crown_obj.rotation_euler = (0.08, 0.05, 0.4)
            crown_obj.scale = (0.95, 0.95, 0.95)
        crown_obj.keyframe_insert(data_path="location", frame=f)
        crown_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        crown_obj.keyframe_insert(data_path="scale", frame=f)


# ---------------------------------------------------------------------------
# 2. Animate All 4 Heroes (Steve, Alex, Jesse, Petra) with exact WAV Lip-Sync!
# ---------------------------------------------------------------------------
def animate_heroes(heroes, torch_parts, lips, step=2):
    steve, alex, jesse, petra = heroes["steve"], heroes["alex"], heroes["jesse"], heroes["petra"]
    torch_root, torch_light, f1, f2 = torch_parts

    # Hero waypoints across the 75-second arena choreography:
    wp_steve = [
        (0.0,  (-0.5, -10.5, 0.0)), (3.6, (-0.4, -5.2, 0.0)),
        (10.5, (-0.4, -4.6, 0.0)),  (18.5, (-0.3, -1.2, 0.0)),
        (21.4, (0.2,  0.2,  0.0)),  (24.8, (-1.8, -3.5, 0.0)),
        (31.5, (-4.2, -5.8, 0.0)),  (37.2, (-5.8, -6.2, 0.0)),  # Cover behind Pillar #5!
        (41.5, (-5.4, -5.5, 0.0)),  (49.5, (-2.2, -1.4, 0.0)),
        (55.5, (-1.6,  0.4, 0.0)),  (57.8, (-0.4,  1.2, 1.35)),  # Mid-air X-Cross Finisher Leap!
        (59.4, (-1.2,  0.2, 0.0)),  (65.0, (0.4,  -2.2, 0.0)),
        (71.5, (0.4,  -2.4, 0.0)),  (75.0, (0.2,  -7.5, 0.0)),   # Walk back toward bridge!
    ]
    wp_petra = [
        (0.0,  (1.5, -11.2, 0.0)),  (3.8,  (1.8, -5.4, 0.0)),
        (10.5, (2.2, -4.4, 0.0)),   (14.8, (2.6,  0.8, 0.0)),    # Flank dash & slash!
        (17.5, (3.2, -0.5, 0.0)),   (24.5, (3.8, -3.2, 0.0)),
        (32.0, (5.2, -5.4, 0.0)),   (37.2, (5.8, -6.2, 0.0)),    # Cover behind Pillar #7!
        (42.0, (5.0, -4.5, 0.0)),   (51.2, (2.0,  0.8, 0.0)),    # Deflects Boss greatsword!
        (55.8, (1.8,  0.6, 0.0)),   (57.8, (0.5,  1.2, 1.20)),   # Dual X-Cross Finisher Leap!
        (59.4, (1.4,  0.2, 0.0)),   (65.0, (1.7, -1.9, 0.0)),
        (71.8, (1.7, -2.1, 0.0)),   (75.0, (1.4, -7.2, 0.0)),
    ]
    wp_alex = [
        (0.0,  (0.4, -12.0, 0.0)),  (4.0,  (3.2, -6.2, 0.0)),
        (11.8, (4.4, -4.8, 0.0)),   (24.5, (4.8, -4.5, 0.0)),
        (31.5, (5.8, -6.0, 0.0)),   (37.2, (6.2, -6.5, 0.0)),    # Cover behind Pillar #7!
        (43.2, (4.2, -4.4, 0.0)),   (46.0, (3.8, -4.2, 0.0)),    # Twin arrows locking Boss!
        (56.0, (3.2, -3.2, 0.0)),   (65.2, (1.4, -3.4, 0.0)),
        (72.0, (1.4, -3.5, 0.0)),   (75.0, (0.9, -8.2, 0.0)),
    ]
    wp_jesse = [
        (0.0,  (-1.8, -11.4, 0.0)), (3.8,  (-2.4, -5.8, 0.0)),
        (12.0, (-3.4, -5.2, 0.0)),  (24.8, (-3.8, -4.2, 0.0)),
        (32.0, (-3.2, -2.5, 0.0)),  (35.2, (-3.0, -2.2, 0.0)),   # Draws Boss aggro with torch!
        (37.4, (-5.4, -6.0, 0.0)),  (41.5, (-5.6, -6.2, 0.0)),   # Dives behind Pillar #5!
        (50.0, (-4.2, -3.6, 0.0)),  (65.0, (-1.2, -2.1, 0.0)),   # Approaches fallen Ashen Crown!
        (71.8, (-1.2, -2.2, 0.0)),  (75.0, (-1.0, -7.4, 0.0)),
    ]

    def run_hero(key, rig, wps, seed):
        arm = rig["armature"]
        face = rig["face"]
        lip_arr = lips[key]
        prev_yaw = 0.0

        for f in range(1, TOTAL_FRAMES + 1, step):
            t = (f - 1) / FPS
            mouth = lip_arr[min(f - 1, len(lip_arr) - 1)]
            pos, spd = interp_waypoints(t, wps)

            # Determine natural look/body target
            if t < 60.4:
                tgt = (0.0, 2.5, 1.5)  # Face the Ashen King!
                if key == "petra" and 16.2 <= t <= 18.8:
                    tgt = (-0.3, -1.2, 1.5)  # Calls over to Steve!
                elif key == "steve" and 50.5 <= t <= 53.5:
                    tgt = (2.0, 0.8, 1.5)  # Signals Petra!
            elif t < 71.5:
                # Victory huddle around the fallen Ashen Crown (-0.35, -1.15) & each other!
                if key == "steve":
                    tgt = (-1.2, -2.1, 1.5)
                elif key == "jesse":
                    tgt = (0.4, -2.2, 1.5)
                else:
                    tgt = (-0.35, -1.15, 0.2)
            else:
                tgt = (pos.x, -16.0, 1.5)  # Turn & walk back toward village bridge!

            yaw = yaw_toward(pos, tgt)
            while yaw - prev_yaw > math.pi:
                yaw -= 2 * math.pi
            while yaw - prev_yaw < -math.pi:
                yaw += 2 * math.pi
            prev_yaw = yaw

            arm.location = pos
            arm.rotation_euler = (0.0, 0.0, yaw)
            arm.keyframe_insert(data_path="location", frame=f)
            arm.keyframe_insert(data_path="rotation_euler", frame=f)

            phase = t * 6.2 + seed
            bob, py, cy, l_th, l_sh, r_th, r_sh, l_ar, l_fo, r_ar, r_fo = walk_vals(phase, spd)
            breath = math.sin(t * 2.5 + seed) * 0.024

            # Cover crouch during Phase 2 Fire Pillar blast (37.2 .. 41.2s)
            crouch = seg_t(t, 37.2, 37.9) * (1.0 - seg_t(t, 40.4, 41.4))
            pel_z = bob - crouch * 0.34
            ch_pitch = -0.05 - breath - crouch * 0.42
            ch_yaw = cy

            # Hero-specific weapon & combat choreography!
            h_pitch = 0.22 if (t < 60.4 and (pos - Vector((0, 2.5, 0))).length < 8.5) else 0.0
            h_yaw = 0.0
            r_ax, r_az, r_fx = r_ar, -0.10, r_fo
            l_ax, l_az, l_fx = l_ar, 0.10, l_fo
            hand_rx = 0.25

            if key == "steve":
                c1 = pulse(t, 19.65, 0.22)
                c2 = pulse(t, 21.15, 0.22)
                fin = pulse(t, 57.85, 0.38)
                r_ax = 0.52 + c1 * 1.15 + c2 * 1.20 + fin * 1.35
                r_az = -0.22 - c1 * 0.65 + c2 * 0.85 - fin * 0.95
                r_fx = 0.42 - fin * 0.20
                ch_yaw += (c1 - c2) * 0.65 + fin * 0.85
                hand_rx = 0.32 + fin * 0.35
                bill = 0.12 + spd * 0.35 + (c1 + c2) * 0.55 + fin * 1.15 + crouch * 0.4
                set_bone(arm, "cape_1", (-bill * 0.65 + math.sin(t * 7.2) * 0.14, 0.0, math.sin(t * 6.5) * 0.18), None, f)
                set_bone(arm, "cape_2", (-bill * 0.45 + math.sin(t * 7.2 - 0.9) * 0.18, 0.0, math.sin(t * 6.5 - 0.9) * 0.24), None, f)
                set_bone(arm, "cape_3", (-bill * 0.30 + math.sin(t * 7.2 - 1.8) * 0.22, 0.0, math.sin(t * 6.5 - 1.8) * 0.30), None, f)
            elif key == "petra":
                s1 = pulse(t, 15.00, 0.24)
                d1 = pulse(t, 51.45, 0.25)
                fin = pulse(t, 57.85, 0.38)
                r_ax = 0.58 + s1 * 1.15 + d1 * 1.05 + fin * 1.30
                r_az = -0.20 + s1 * 0.75 - d1 * 0.55 + fin * 0.90
                r_fx = 0.45 - fin * 0.18
                ch_yaw += s1 * 0.70 - fin * 0.85
                set_bone(arm, "scarf_1", (-0.18 - (s1 + fin) * 0.45, 0.0, math.sin(t * 6.5) * 0.18), None, f)
                set_bone(arm, "scarf_2", (-0.12 - (s1 + fin) * 0.35, 0.0, math.sin(t * 6.5 - 1.0) * 0.24), None, f)
            elif key == "alex":
                # Archer bow draw poses during shots (11.2..12.6s, 43.0..45.2s)!
                aim = (
                    seg_t(t, 8.2, 9.0) * (1.0 - seg_t(t, 12.6, 13.4))
                    + seg_t(t, 42.6, 43.3) * (1.0 - seg_t(t, 45.4, 46.2))
                )
                aim = clamp(aim)
                l_ax = lerp(l_ar + 0.35, 1.48, aim)
                l_az = lerp(0.12, 0.08, aim)
                l_fx = lerp(0.35, 0.10, aim)
                r_ax = lerp(r_ar + 0.25, 1.32, aim)
                r_az = lerp(-0.12, -0.45, aim)
                r_fx = lerp(0.35, 1.55, aim)
                ch_yaw += -0.48 * aim
                h_yaw += 0.42 * aim
                set_bone(arm, "braid_1", (0.08 + spd * 0.22, 0.0, math.sin(t * 5.8) * (0.08 + spd * 0.14)), None, f)
                set_bone(arm, "braid_2", (0.06 + spd * 0.18, 0.0, math.sin(t * 5.8 - 0.9) * (0.10 + spd * 0.18)), None, f)
            elif key == "jesse":
                # Holds blazing torch high; waves it vigorously at 32.0..35.5s to draw Boss aggro!
                wave = seg_t(t, 32.0, 32.6) * (1.0 - seg_t(t, 35.2, 35.8))
                r_ax = 0.95 + wave * (0.65 + 0.35 * math.sin(t * 14.0))
                r_az = -0.18 - wave * (0.30 + 0.25 * math.cos(t * 14.0))
                r_fx = 0.65 - wave * 0.28
                hand_rx = -0.35
                # Live torch flame flicker
                flk = 1.0 + 0.16 * math.sin(t * 18.0) + 0.10 * math.cos(t * 31.0)
                torch_light.data.energy = (85.0 + 55.0 * wave) * flk
                torch_light.data.keyframe_insert(data_path="energy", frame=f)
                f1.scale = (1.0, 1.0, 0.88 + 0.24 * flk)
                f2.scale = (0.9 + 0.15 * flk, 0.9 + 0.15 * flk, 0.8 + 0.35 * flk)
                f1.keyframe_insert(data_path="scale", frame=f)
                f2.keyframe_insert(data_path="scale", frame=f)

            set_bone(arm, "pelvis", (0.0, py, 0.0), (0.0, 0.0, pel_z), f)
            set_bone(arm, "chest", (ch_pitch, ch_yaw, 0.0), None, f)
            set_bone(arm, "head", (h_pitch, h_yaw, 0.0), None, f)
            set_bone(arm, "upper_arm_R", (r_ax, 0.0, r_az), None, f)
            set_bone(arm, "forearm_R", (r_fx, 0.0, 0.0), None, f)
            set_bone(arm, "hand_R", (hand_rx, 0.0, 0.0), None, f)
            set_bone(arm, "upper_arm_L", (l_ax, 0.0, l_az), None, f)
            set_bone(arm, "forearm_L", (l_fx, 0.0, 0.0), None, f)
            set_bone(arm, "thigh_R", (r_th + crouch * 0.95, 0.0, 0.0), None, f)
            set_bone(arm, "shin_R", (r_sh - crouch * 1.25, 0.0, 0.0), None, f)
            set_bone(arm, "thigh_L", (l_th + crouch * 0.45, 0.0, 0.0), None, f)
            set_bone(arm, "shin_L", (l_sh - crouch * 0.95, 0.0, 0.0), None, f)

            # Expressive brows (focused in battle, relieved/happy after 63s!)
            battle = 1.0 - seg_t(t, 61.5, 64.0)
            bl = (-0.007 * battle + 0.006 * (1 - battle), -0.18 * battle)
            br = (-0.007 * battle + 0.006 * (1 - battle), +0.18 * battle)
            set_face(face, f, mouth_open=mouth, blink=natural_blink(t, seed),
                     eye_xy=(0.0, 0.25 * battle), brow_l=bl, brow_r=br)

    run_hero("steve", steve, wp_steve, 0.3)
    run_hero("petra", petra, wp_petra, 1.1)
    run_hero("alex",  alex,  wp_alex,  1.9)
    run_hero("jesse", jesse, wp_jesse, 2.7)


# ---------------------------------------------------------------------------
# 3. Animate Phase 2 Rotating Magic Sigil, Arrows, Slashes & Boss Shatter!
# ---------------------------------------------------------------------------
def animate_vfx(vfx, arrows, step=2):
    rng = random.Random(202699)
    ember_base = [Vector(o.location) for o in vfx["embers"]]
    spark_vel = [(rng.uniform(-3.6, 3.6), rng.uniform(-3.6, 3.6), rng.uniform(0.8, 4.8)) for _ in vfx["hit_sparks"]]
    deb_vel = [(rng.uniform(-5.2, 5.2), rng.uniform(-5.2, 5.2), rng.uniform(1.8, 7.2)) for _ in vfx["boss_debris"]]
    soul_vel = [(rng.uniform(-3.8, 3.8), rng.uniform(-3.8, 3.8), rng.uniform(1.5, 5.5)) for _ in vfx["soul_burst"]]

    a1, a2, a3 = arrows

    for f in range(1, TOTAL_FRAMES + 1, step):
        t = (f - 1) / FPS

        # 1. Floating Volcanic Embers drifting upward across altar
        for i, eo in enumerate(vfx["embers"]):
            b = ember_base[i]
            eo.location = (
                b.x + math.sin(t * 0.7 + i) * 0.45,
                b.y + math.cos(t * 0.55 + i * 1.4) * 0.45,
                0.3 + ((b.z + t * 0.55 + i * 0.3) % 6.2),
            )
            eo.keyframe_insert(data_path="location", frame=f)

        # 2. EP09 PHASE 2 COUNTER-ROTATING MAGIC SIGIL CIRCLE (24.2s .. 40.5s)!
        if 24.15 <= t <= 40.5:
            appear = seg_t(t, 24.15, 25.4)
            fade = 1.0 - seg_t(t, 38.9, 40.4)
            charge = seg_t(t, 35.5, 38.2)  # Tense 1-2s acceleration & contraction before blast!
            # Outer & inner rings spin faster as charge approaches detonation!
            spin = (t - 24.2) * (0.85 + 2.4 * charge)
            sc = lerp(0.15, 1.0, appear) * (1.0 - 0.12 * charge)

            vfx["sigil_outer"].location = (0.0, 1.2, 0.08)
            vfx["sigil_outer"].rotation_euler = (0.0, 0.0, spin)
            vfx["sigil_outer"].scale = (sc, sc, 1.0)
            vfx["sigil_inner"].location = (0.0, 1.2, 0.11)
            vfx["sigil_inner"].rotation_euler = (0.0, 0.0, -spin * 1.65)
            vfx["sigil_inner"].scale = (sc, sc, 1.0)

            str_val = (6.0 + 16.0 * charge) * fade
            vfx["sigil_out_str"].default_value = str_val
            vfx["sigil_in_str"].default_value = str_val * 1.25
            vfx["sigil_out_fac"].default_value = 0.85 * appear * fade
            vfx["sigil_in_fac"].default_value = 0.90 * appear * fade
            vfx["sigil_light"].data.energy = (1800.0 + 6200.0 * charge) * appear * fade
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

        # 3. Phase 2 Fire Pillar & Lava Shockwave Eruption (38.15s .. 40.6s)!
        if 38.15 <= t <= 40.60:
            u = (t - 38.15) / 2.45
            vfx["fire_pillar"].location = (0.0, 1.2, 6.8)
            ps = lerp(0.25, 1.35, smoothstep(clamp(u / 0.35))) * (1.0 - 0.35 * u)
            vfx["fire_pillar"].scale = (ps, ps, 1.0)
            vfx["fire_pillar"].rotation_euler = (0.0, 0.0, u * 4.2)
            vfx["pillar_fac"].default_value = 0.72 * math.sin(math.pi * clamp(u)) ** 0.5

            vfx["shockwave"].location = (0.0, 1.2, 0.14)
            ws = lerp(1.0, 11.8, smoothstep(u))
            vfx["shockwave"].scale = (ws, ws, lerp(2.2, 0.2, u))
            vfx["wave_fac"].default_value = 0.85 * (1.0 - u)
        else:
            vfx["fire_pillar"].location = (0, 0, -50)
            vfx["shockwave"].location = (0, 0, -50)
            vfx["pillar_fac"].default_value = 0.0
            vfx["wave_fac"].default_value = 0.0
        for o in (vfx["fire_pillar"], vfx["shockwave"]):
            o.keyframe_insert(data_path="location", frame=f)
            o.keyframe_insert(data_path="scale", frame=f)
            o.keyframe_insert(data_path="rotation_euler", frame=f)
        vfx["pillar_fac"].keyframe_insert(data_path="default_value", frame=f)
        vfx["wave_fac"].keyframe_insert(data_path="default_value", frame=f)

        # 4. Alex's 3 Luminous Golden Arrows!
        arrow_specs = [
            (a1, 12.00, 12.42, (4.3, -4.6, 1.45), (0.35, 2.5, 3.25)),
            (a2, 43.60, 44.02, (4.1, -4.3, 1.45), (-0.75, 2.5, 2.65)),
            (a3, 44.35, 44.78, (4.0, -4.2, 1.48), (+0.75, 2.5, 2.65)),
        ]
        for ao, t0, t1, p0, p1 in arrow_specs:
            if t0 <= t <= t1 + 0.18:
                u = clamp((t - t0) / (t1 - t0))
                ao.location = vlerp(p0, p1, u)
                d = (Vector(p1) - Vector(p0)).normalized()
                ao.rotation_euler = d.to_track_quat("Y", "Z").to_euler()
            else:
                ao.location = (0, 0, -50)
            ao.keyframe_insert(data_path="location", frame=f)
            ao.keyframe_insert(data_path="rotation_euler", frame=f)

        # 5. Combat Slash Ribbons (Boss Molten Cleave + Steve Cyan + Petra Gold X-Cross Finisher!)
        # Boss cleave at 11.0..11.75s
        if 10.95 <= t <= 11.75:
            u = (t - 10.95) / 0.80
            vfx["boss_slash"].location = (0.0, 2.2, 1.6)
            vfx["boss_slash"].rotation_euler = (0.18, 0.10, lerp(1.6, 4.6, smoothstep(u)))
            vfx["boss_fac"].default_value = 0.80 * math.sin(math.pi * u)
        else:
            vfx["boss_slash"].location = (0, 0, -50)
            vfx["boss_fac"].default_value = 0.0
        vfx["boss_slash"].keyframe_insert(data_path="location", frame=f)
        vfx["boss_slash"].keyframe_insert(data_path="rotation_euler", frame=f)
        vfx["boss_fac"].keyframe_insert(data_path="default_value", frame=f)

        # Steve Cyan Diamond Slash (combo 19.6/21.1 + X-CROSS FINISHER 57.5..58.9s!)
        if 19.5 <= t <= 21.8:
            u = ((t - 19.5) % 1.2) / 1.2
            vfx["steve_slash"].location = (0.0, 0.8, 1.45)
            vfx["steve_slash"].rotation_euler = (0.35, -0.35, lerp(-1.2, 2.2, u))
            vfx["cyan_fac"].default_value = 0.78 * math.sin(math.pi * u)
        elif 57.45 <= t <= 59.0:
            # ICONIC DIAGONAL X-CROSS SLASH #1 (Cyan) across Boss chest weakpoint!
            u = (t - 57.45) / 1.55
            vfx["steve_slash"].location = (0.0, 1.85, 2.25)
            vfx["steve_slash"].rotation_euler = (0.72, 0.65, lerp(-1.1, 1.8, smoothstep(u)))
            vfx["steve_slash"].scale = (1.35, 1.35, 1.35)
            vfx["cyan_fac"].default_value = 0.88 * math.sin(math.pi * u) ** 0.55
        else:
            vfx["steve_slash"].location = (0, 0, -50)
            vfx["steve_slash"].scale = (1.0, 1.0, 1.0)
            vfx["cyan_fac"].default_value = 0.0
        vfx["steve_slash"].keyframe_insert(data_path="location", frame=f)
        vfx["steve_slash"].keyframe_insert(data_path="rotation_euler", frame=f)
        vfx["steve_slash"].keyframe_insert(data_path="scale", frame=f)
        vfx["cyan_fac"].keyframe_insert(data_path="default_value", frame=f)

        # Petra Gold Steel Slash (14.9s + X-CROSS FINISHER 57.5..59.0s opposite diagonal!)
        if 14.85 <= t <= 15.65:
            u = (t - 14.85) / 0.80
            vfx["petra_slash"].location = (1.8, 1.5, 1.45)
            vfx["petra_slash"].rotation_euler = (-0.30, 0.40, lerp(-1.8, 1.4, u))
            vfx["gold_fac"].default_value = 0.78 * math.sin(math.pi * u)
        elif 57.45 <= t <= 59.0:
            u = (t - 57.45) / 1.55
            vfx["petra_slash"].location = (0.0, 1.85, 2.25)
            vfx["petra_slash"].rotation_euler = (0.72, -0.65, lerp(1.1, -1.8, smoothstep(u)))
            vfx["petra_slash"].scale = (1.30, 1.30, 1.30)
            vfx["gold_fac"].default_value = 0.88 * math.sin(math.pi * u) ** 0.55
        else:
            vfx["petra_slash"].location = (0, 0, -50)
            vfx["petra_slash"].scale = (1.0, 1.0, 1.0)
            vfx["gold_fac"].default_value = 0.0
        vfx["petra_slash"].keyframe_insert(data_path="location", frame=f)
        vfx["petra_slash"].keyframe_insert(data_path="rotation_euler", frame=f)
        vfx["petra_slash"].keyframe_insert(data_path="scale", frame=f)
        vfx["gold_fac"].keyframe_insert(data_path="default_value", frame=f)

        # 6. Hit Spark Bursts on key strikes
        hit_bursts = [
            (12.38, (0.35, 2.5, 3.25)),
            (15.05, (1.2, 2.1, 1.65)),
            (21.20, (0.0, 1.9, 2.05)),
            (44.00, (0.0, 2.4, 2.65)),
            (57.85, (0.0, 1.9, 2.25)),
        ]
        active_burst = None
        for bt, bpos in hit_bursts:
            if bt <= t <= bt + 1.15:
                active_burst = (t - bt, bpos)
                break
        if active_burst:
            dt, (bx, by, bz) = active_burst
            sc = max(0.01, 1.0 - dt / 1.15)
            for po, (vx, vy, vz) in zip(vfx["hit_sparks"], spark_vel):
                po.location = (bx + vx * dt, by + vy * dt, max(0.05, bz + vz * dt - 4.9 * dt * dt))
                po.scale = (sc, sc, sc)
                po.keyframe_insert(data_path="location", frame=f)
                po.keyframe_insert(data_path="scale", frame=f)
        else:
            for po in vfx["hit_sparks"]:
                po.location = (0, 0, -50)
                po.keyframe_insert(data_path="location", frame=f)

        # 7. Boss Death Shatter (Obsidian Armor Shards + Rising Cyan-Gold Soul Burst at 60.4s!)
        if 60.35 <= t <= 64.5:
            dt = t - 60.35
            sc = max(0.01, 1.0 - dt / 4.0)
            for po, (vx, vy, vz) in zip(vfx["boss_debris"], deb_vel):
                po.location = (vx * dt * 0.75, 2.4 + vy * dt * 0.75, max(0.12, 2.2 + vz * dt - 4.9 * dt * dt))
                po.rotation_euler = (dt * vx * 2.2, dt * vz * 2.0, dt * vy * 2.4)
                po.scale = (sc, sc, sc)
                po.keyframe_insert(data_path="location", frame=f)
                po.keyframe_insert(data_path="rotation_euler", frame=f)
                po.keyframe_insert(data_path="scale", frame=f)
            for po, (vx, vy, vz) in zip(vfx["soul_burst"], soul_vel):
                po.location = (vx * dt * 0.6, 2.4 + vy * dt * 0.6, 1.6 + vz * dt * 0.72)
                po.scale = (sc, sc, sc)
                po.keyframe_insert(data_path="location", frame=f)
                po.keyframe_insert(data_path="scale", frame=f)
        else:
            for pool in (vfx["boss_debris"], vfx["soul_burst"]):
                for po in pool:
                    po.location = (0, 0, -50)
                    po.keyframe_insert(data_path="location", frame=f)


# ---------------------------------------------------------------------------
# 4. 12-Cut Quaternion Cinema Camera Direction
# ---------------------------------------------------------------------------
_CAM_PREV_Q = {}


def _make_cam(name, collection, lens=36.0, fstop=2.6):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.1
    cd.clip_end = 150.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd)
    co.rotation_mode = "QUATERNION"
    collection.objects.link(co)
    return co


def _aim(cam, pos, tgt, roll=0.0, frame=1):
    cam.location = Vector(pos)
    d = Vector(tgt) - Vector(pos)
    q = d.to_track_quat("-Z", "Y")
    if abs(roll) > 1e-5:
        q = q @ Euler((0.0, 0.0, roll), "XYZ").to_quaternion()
    prev = _CAM_PREV_Q.get(cam.name)
    if prev is not None and prev.dot(q) < 0.0:
        q = -q
    _CAM_PREV_Q[cam.name] = q.copy()
    cam.rotation_quaternion = q
    cam.data.dof.focus_distance = max(0.6, d.length)
    cam.keyframe_insert(data_path="location", frame=frame)
    cam.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    cam.data.dof.keyframe_insert(data_path="focus_distance", frame=frame)


def build_and_animate_cameras(scene, collection, step=2):
    _CAM_PREV_Q.clear()
    specs = [
        ("C01_ENTER",        1,    32.0, 3.2),
        ("C02_JESSE",        92,   52.0, 2.2),
        ("C03_ALEX",         173,  54.0, 2.0),
        ("C04_PHASE1",       260,  30.0, 3.2),
        ("C05_PETRA",        385,  54.0, 2.0),
        ("C06_STEVE_COMBO",  457,  34.0, 2.8),
        ("C07_SIGIL_WIDE",   567,  28.0, 3.5),
        ("C08_JESSE_COVER",  759,  44.0, 2.4),
        ("C09_ERUPTION",     901,  28.0, 3.5),
        ("C10_STEVE_SIGNAL", 1124, 48.0, 2.2),
        ("C11_FINISHER",     1285, 34.0, 2.8),
        ("C12_VICTORY",      1541, 38.0, 2.4),
    ]
    cams = {}
    scene.timeline_markers.clear()
    for name, cut_f, lens, fstop in specs:
        co = _make_cam(name, collection, lens=lens, fstop=fstop)
        cams[name] = co
        m = scene.timeline_markers.new(name, frame=cut_f)
        m.camera = co
    scene.camera = cams["C01_ENTER"]

    for f in range(1, TOTAL_FRAMES + 1, step):
        t = (f - 1) / FPS

        # C01 (0.0 - 3.8s): Elevated sweeping shot over all 4 heroes toward towering 2x Ashen King!
        if f <= 98:
            u = clamp(t / 3.8)
            thump = pulse(t, 2.18, 0.16)
            sh = Vector((math.sin(t * 90) * 0.15 * thump, 0, math.cos(t * 108) * 0.18 * thump))
            _aim(cams["C01_ENTER"], Vector((lerp(0.1, 0.5, u), lerp(-13.2, -9.2, u), lerp(3.1, 2.55, u))) + sh,
                 (0.0, 4.5, lerp(2.2, 2.75, u)), frame=f)

        # C02 (3.8 - 7.2s): Close-up on Jesse & torch looking up at towering Boss!
        if 86 <= f <= 178:
            u = clamp((t - 3.8) / 3.4)
            _aim(cams["C02_JESSE"], (lerp(-1.5, -1.2, u), lerp(-3.2, -3.5, u), 1.48),
                 (-2.5, -5.7, 1.56), frame=f)

        # C03 (7.2 - 10.8s): Clean unobstructed close-up on Alex drawing her Enchanted Bow!
        if 168 <= f <= 266:
            u = clamp((t - 7.2) / 3.6)
            _aim(cams["C03_ALEX"], (lerp(5.0, 5.2, u), lerp(-3.7, -4.0, u), 1.56),
                 (3.4, -5.8, 1.56), frame=f)

        # C04 (10.8 - 16.0s): Dynamic wide combat shot (Boss cleave -> Alex golden arrow -> Petra flank slash!)
        if 254 <= f <= 390:
            u = clamp((t - 10.8) / 5.2)
            sh = pulse(t, 11.15, 0.14) + pulse(t, 15.0, 0.14)
            sk = Vector((math.sin(t * 95) * 0.12 * sh, 0, math.cos(t * 110) * 0.10 * sh))
            _aim(cams["C04_PHASE1"], Vector((lerp(6.8, 5.4, u), lerp(-4.8, -2.5, u), lerp(2.6, 2.0, u))) + sk,
                 (lerp(0.2, 1.2, u), lerp(1.8, 1.6, u), 1.8), frame=f)

        # C05 (16.0 - 19.0s): Energetic close-up on Petra calling Steve!
        if 380 <= f <= 462:
            u = clamp((t - 16.0) / 3.0)
            _aim(cams["C05_PETRA"], (lerp(1.4, 1.7, u), lerp(-2.2, -1.9, u), 1.48),
                 (3.1, -0.4, 1.54), frame=f)

        # C06 (19.0 - 23.6s): Tracking Steve's glowing diamond sword 2-hit combo pushing Boss to 50% HP!
        if 452 <= f <= 572:
            u = clamp((t - 19.0) / 4.6)
            sh = pulse(t, 19.65, 0.14) + pulse(t, 21.15, 0.16)
            sk = Vector((math.sin(t * 92) * 0.12 * sh, 0, math.cos(t * 105) * 0.12 * sh))
            _aim(cams["C06_STEVE_COMBO"], Vector((lerp(-4.2, -3.0, u), lerp(-2.2, 0.5, u), lerp(1.5, 1.9, u))) + sk,
                 (0.0, 1.4, 1.8), frame=f)

        # C07 (23.6 - 31.6s): Unobstructed inside-ring crane-up revealing EP09's Giant Counter-Rotating Lava Sigil!
        if 562 <= f <= 764:
            thump = pulse(t, 24.15, 0.18)
            sk = Vector((0, 0, math.sin(t * 85) * 0.16 * thump))
            if t < 27.0:
                v = clamp((t - 23.6) / 3.4)
                _aim(cams["C07_SIGIL_WIDE"], Vector((lerp(-0.4, 0.4, v), lerp(-5.8, -6.6, v), lerp(5.2, 7.6, smootherstep(v)))) + sk,
                     (0.0, 1.2, 0.9), frame=f)
            else:
                v = clamp((t - 27.0) / 4.6)
                _aim(cams["C07_SIGIL_WIDE"], (lerp(2.8, 3.4, v), lerp(-2.8, -3.6, v), 1.60),
                     (5.2, -5.4, 1.52), frame=f)

        # C08 (31.6 - 37.5s): Jesse waving torch drawing Boss aggro then diving behind Pillar #5!
        if 754 <= f <= 906:
            u = clamp((t - 31.6) / 5.9)
            _aim(cams["C08_JESSE_COVER"], (lerp(-1.2, -2.8, u), lerp(0.4, -2.4, u), lerp(1.45, 1.65, u)),
                 (lerp(-3.2, -5.0, u), lerp(-2.4, -5.4, u), 1.45), frame=f)

        # C09 (37.5 - 46.8s): PHASE 2 MASSIVE FIRE PILLAR DETONATION + Alex twin arrow counter!
        if 896 <= f <= 1130:
            blast = pulse(t, 38.25, 0.35)
            sk = Vector((math.sin(t * 95) * 0.24 * blast, 0, math.cos(t * 112) * 0.24 * blast))
            if t < 42.6:
                u = clamp((t - 37.5) / 5.1)
                _aim(cams["C09_ERUPTION"], Vector((lerp(-8.2, -6.5, u), lerp(-9.5, -8.5, u), lerp(3.5, 4.8, u))) + sk,
                     (0.0, 1.5, 2.8), frame=f)
            else:
                u = clamp((t - 42.6) / 4.2)
                _aim(cams["C09_ERUPTION"], (lerp(6.4, 5.6, u), lerp(-6.6, -5.2, u), 1.72),
                     (lerp(2.2, 0.5, u), lerp(-1.5, 2.2, u), 2.1), frame=f)

        # C10 (46.8 - 53.5s): Low heroic track on Steve calling Petra for the final X-Cross combo!
        if 1118 <= f <= 1290:
            u = clamp((t - 46.8) / 6.7)
            _aim(cams["C10_STEVE_SIGNAL"], (lerp(-0.2, 0.4, u), lerp(-3.4, -2.6, u), 1.42),
                 (lerp(-2.2, -1.6, u), lerp(-1.2, 0.2, u), 1.54), frame=f)

        # C11 (53.5 - 64.2s): EPIC FRONT-HEMISPHERE BULLET-TIME ORBIT AROUND X-CROSS FINISHER + CROWN DROP!
        if 1280 <= f <= 1546:
            sh = pulse(t, 57.85, 0.22) + pulse(t, 60.45, 0.25)
            sk = Vector((math.sin(t * 92) * 0.16 * sh, 0, math.cos(t * 108) * 0.16 * sh))
            if t < 61.5:
                u = clamp((t - 53.5) / 8.0)
                ang = lerp(math.radians(130), math.radians(230), smootherstep(u))
                rad = lerp(5.8, 6.2, u)
                pos = Vector((math.sin(ang) * rad, 2.2 + math.cos(ang) * rad, lerp(1.45, 2.55, u))) + sk
                _aim(cams["C11_FINISHER"], pos, (0.0, 2.0, 2.05), roll=0.06 * sh, frame=f)
            else:
                # Close low shot tracking the glowing golden Ashen Crown bouncing to rest on obsidian!
                u = clamp((t - 61.5) / 2.7)
                _aim(cams["C11_FINISHER"], (lerp(1.4, 0.9, u), lerp(-2.4, -2.8, u), 0.72),
                     (-0.35, -1.15, 0.28), frame=f)

        # C12 (64.2 - 75.0s): Warm victorious group shot around the Crown -> majestic pull-up vista!
        if f >= 1535:
            if t < 70.4:
                u = clamp((t - 64.2) / 6.2)
                _aim(cams["C12_VICTORY"], (lerp(1.8, -1.6, smootherstep(u)), lerp(-5.0, -5.4, u), 1.52),
                     (lerp(-0.4, 0.2, u), -2.2, 1.48), frame=f)
            else:
                u = clamp((t - 70.4) / 4.6)
                eu = smootherstep(u)
                _aim(cams["C12_VICTORY"], (lerp(-1.6, 0.0, eu), lerp(-5.4, -1.2, eu), lerp(1.6, 4.4, eu)),
                     (0.0, lerp(-4.5, -11.0, eu), 1.4), frame=f)


def smooth_all_fcurves():
    for act in bpy.data.actions:
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
