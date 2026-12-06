"""
Grand Volcanic Obsidian Arena: 《灰烬祭坛》 (Ashen Altar) for EP09 Remake.
Features:
- Octagonal scorched blackstone & glossy reflective obsidian floor suspended over a molten lava chasm
- 8 monumental rune-inlaid cover pillars (heroes physically take cover behind them during Phase 2!)
- Elevated Obsidian Boss Throne Dais (Y = +5.2m) + grand lava-lit cavern arches + cool moonlight rim
- EP09 Signature Phase 2 Rotating Glowing Magic Sigil Circle (outer & inner counter-rotating rings,
  1-second incandescent charge, towering Fire Pillar eruption & lava shockwave!)
- Full combat VFX pools (cyan/gold/molten slash arcs, glowing arrows, sparks, embers, shattering armor)
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector

from rig_ashen import make_pbr_mat, _set_input


def _make_block_mat(name, albedo_path, bump_path=None, rough_path=None, emi_path=None,
                    bump_strength=0.40, rough_mult=1.0, emi_strength=6.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    ia = nt.nodes.new("ShaderNodeTexImage")
    ia.image = bpy.data.images.load(albedo_path, check_existing=True)
    ia.interpolation = "Closest"
    nt.links.new(ia.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_path:
        ir = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(rough_path, check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        ir.image = img
        ir.interpolation = "Closest"
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = rough_mult
        nt.links.new(ir.outputs["Color"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], bsdf.inputs["Roughness"])
    else:
        _set_input(bsdf, "Roughness", 0.65 * rough_mult)

    if bump_path:
        ib = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(bump_path, check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        ib.image = img
        ib.interpolation = "Cubic"
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(ib.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if emi_path:
        ie = nt.nodes.new("ShaderNodeTexImage")
        ie.image = bpy.data.images.load(emi_path, check_existing=True)
        ie.interpolation = "Closest"
        nt.links.new(ie.outputs["Color"], bsdf.inputs["Emission Color"])
        _set_input(bsdf, "Emission Strength", emi_strength)

    return mat


def _merge_blocks(block_list, mats, collection):
    grouped = {}
    for mk, pos, scl, rz in block_list:
        grouped.setdefault(mk, []).append((pos, scl, rz))
    for mk, items in grouped.items():
        bm = bmesh.new()
        for (x, y, z), (sx, sy, sz), rz in items:
            ret = bmesh.ops.create_cube(bm, size=1.0)
            cr, sr = math.cos(rz), math.sin(rz)
            for v in ret["verts"]:
                vx, vy, vz = v.co.x * sx, v.co.y * sy, v.co.z * sz
                v.co.x = vx * cr - vy * sr + x
                v.co.y = vx * sr + vy * cr + y
                v.co.z = vz + z
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.014, segments=1, affect="EDGES", clamp_overlap=True)
        mesh = bpy.data.meshes.new(f"Altar_{mk}_mesh")
        bm.to_mesh(mesh)
        bm.free()
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            n = poly.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for li in poly.loop_indices:
                co = mesh.vertices[mesh.loops[li].vertex_index].co
                u, v = (co.y, co.z) if ax == 0 else ((co.x, co.z) if ax == 1 else (co.x, co.y))
                uv_layer.data[li].uv = (u, v)
        obj = bpy.data.objects.new(f"Altar_{mk}", mesh)
        collection.objects.link(obj)
        obj.data.materials.append(mats[mk])


def _make_emissive_trans_mat(name, color, strength, fac=0.75):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1.0)
    em.inputs["Strength"].default_value = strength
    mix.inputs["Fac"].default_value = fac
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat, em.inputs["Strength"], mix.inputs["Fac"], em.inputs["Color"]


def _make_slash_mesh(name, r_in, r_out, span_deg=210.0):
    sm = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    segs = 28
    prev = None
    for i in range(segs + 1):
        u = i / segs
        ang = math.radians(-span_deg * 0.5 + span_deg * u)
        taper = math.sin(math.pi * u) ** 0.55
        ri = r_out - (r_out - r_in) * taper
        v_in = bm.verts.new((math.sin(ang) * ri, math.cos(ang) * ri, 0.0))
        v_out = bm.verts.new((math.sin(ang) * r_out, math.cos(ang) * r_out, 0.07 * taper))
        if prev is not None:
            bm.faces.new((prev[0], prev[1], v_out, v_in))
        prev = (v_in, v_out)
    bm.to_mesh(sm)
    bm.free()
    return sm


def _build_magic_sigil(name, radius, thickness, spokes, collection, mat):
    """Build a dramatic geometric voxel-runic circular magic array (EP09 Phase 2 signature!)."""
    bm = bmesh.new()
    segs = 48
    # Outer ring band
    prev = None
    for i in range(segs + 1):
        a = 2.0 * math.pi * (i / segs)
        v1 = bm.verts.new((math.cos(a) * (radius - thickness), math.sin(a) * (radius - thickness), 0.0))
        v2 = bm.verts.new((math.cos(a) * radius, math.sin(a) * radius, 0.0))
        if prev is not None:
            bm.faces.new((prev[0], prev[1], v2, v1))
        prev = (v1, v2)
    # Inscribed geometric rune polygon / star beams
    for k in range(spokes):
        a0 = 2.0 * math.pi * (k / spokes)
        a1 = 2.0 * math.pi * (((k + 2) % spokes) / spokes)
        p0 = Vector((math.cos(a0) * (radius - thickness * 0.6), math.sin(a0) * (radius - thickness * 0.6), 0.01))
        p1 = Vector((math.cos(a1) * (radius - thickness * 0.6), math.sin(a1) * (radius - thickness * 0.6), 0.01))
        d = (p1 - p0).normalized()
        n = Vector((-d.y, d.x, 0.0)) * (thickness * 0.42)
        v0 = bm.verts.new(p0 - n)
        v1 = bm.verts.new(p0 + n)
        v2 = bm.verts.new(p1 + n)
        v3 = bm.verts.new(p1 - n)
        bm.faces.new((v0, v1, v2, v3))
        # Voxel rune pillar markers at each vertex
        ret = bmesh.ops.create_cube(bm, size=thickness * 1.4)
        for v in ret["verts"]:
            v.co.x += math.cos(a0) * (radius + thickness * 0.2)
            v.co.y += math.sin(a0) * (radius + thickness * 0.2)
            v.co.z = v.co.z * 0.25 + 0.04
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (0, 0, -50)
    collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_ashen_altar(tex_paths, collection):
    rng = random.Random(202609)

    mats = {
        "basalt": _make_block_mat("M_Basalt", tex_paths["basalt_albedo"], tex_paths["basalt_bump"],
                                  tex_paths["basalt_rough"], bump_strength=0.45, rough_mult=0.82),
        "cracked": _make_block_mat("M_CrackedBasalt", tex_paths["cracked_basalt_albedo"],
                                   tex_paths["cracked_basalt_bump"], tex_paths["cracked_basalt_rough"],
                                   bump_strength=0.50, rough_mult=0.85),
        "gilded": _make_block_mat("M_GildedBasalt", tex_paths["gilded_basalt_albedo"],
                                  tex_paths["gilded_basalt_bump"], tex_paths["gilded_basalt_rough"],
                                  bump_strength=0.40, rough_mult=0.65),
        "magma": _make_block_mat("M_MagmaBasalt", tex_paths["magma_basalt_albedo"],
                                 tex_paths["magma_basalt_bump"], tex_paths["magma_basalt_rough"],
                                 emi_path=tex_paths["magma_basalt_emi"], bump_strength=0.42, emi_strength=6.5),
        "obsidian": _make_block_mat("M_Obsidian", tex_paths["obsidian_albedo"], tex_paths["obsidian_bump"],
                                    tex_paths["obsidian_rough"], bump_strength=0.24, rough_mult=0.32),
        "rune": _make_block_mat("M_GoldRune", tex_paths["gold_rune_albedo"], tex_paths["gold_rune_bump"],
                                tex_paths["gold_rune_rough"], emi_path=tex_paths["gold_rune_emi"],
                                bump_strength=0.36, emi_strength=7.5),
    }

    blocks = []

    def pick_basalt():
        u = rng.random()
        if u < 0.14:
            return "gilded"
        if u < 0.24:
            return "magma"
        if u < 0.52:
            return "cracked"
        return "basalt"

    # 1. Octagonal Altar Platform (radius ~11.5m centered at (0,0,0)) + Approach Bridge (Y = -12..-18)
    for y in range(-18, 13):
        for x in range(-12, 13):
            r = math.hypot(x, y)
            on_bridge = (y <= -10 and abs(x) <= 2)
            if r <= 11.4 or on_bridge:
                dz = rng.uniform(-0.015, 0.015)
                if (abs(r - 4.2) < 0.55) or (abs(r - 9.8) < 0.55):
                    mk = "obsidian"
                elif abs(r - 7.0) < 0.45 and (x == 0 or y == 0 or abs(x) == abs(y)):
                    mk = "rune"
                elif r > 10.6 and not on_bridge:
                    mk = "magma" if rng.random() < 0.5 else "gilded"
                else:
                    mk = pick_basalt()
                blocks.append((mk, (x, y, -0.5 + dz), (1.0, 1.0, 1.0), 0.0))
                # Thick rocky underside rim facing lava pit
                if r > 9.5 and not on_bridge:
                    blocks.append(("basalt", (x, y, -1.5), (1.0, 1.0, 1.0), 0.0))

    # 2. Elevated Obsidian Boss Throne Dais at Y = +4.5 .. +9.5 (Z = 0.0 -> 0.55 -> 1.1)
    for y in range(4, 10):
        for x in range(-4, 5):
            if math.hypot(x, y) <= 10.8:
                mk = "obsidian" if abs(x) <= 2 else "gilded"
                blocks.append((mk, (x, y, 0.22), (1.0, 1.0, 0.45), 0.0))
    # Back Obsidian Throne Monument behind Boss (Y = +8.5)
    for tx in (-2, -1, 0, 1, 2):
        h = 6 if abs(tx) == 2 else (5 if tx == 0 else 4)
        for z in range(1, h + 1):
            mk = "rune" if (tx == 0 and z == 4) else ("gilded" if z == h else "obsidian")
            blocks.append((mk, (tx, 8.6, z - 0.1), (1.0, 1.0, 1.0), 0.0))

    # 3. 8 Monumental Blackstone Cover Pillars around the Altar (R = 8.0m)
    # Heroes physically hide behind Pillar #5 (-5.6, -5.6) & Pillar #7 (+5.6, -5.6) during Phase 2!
    pillar_angles = [k * math.pi * 0.25 + math.pi * 0.125 for k in range(8)]
    pillar_coords = []
    for pi, ang in enumerate(pillar_angles):
        px, py = round(math.cos(ang) * 8.2, 2), round(math.sin(ang) * 8.2, 2)
        pillar_coords.append((px, py))
        # Plinth
        blocks.append(("obsidian", (px, py, 0.55), (1.65, 1.65, 1.1), 0.0))
        h = 8 if pi % 2 == 0 else 6  # dramatic jagged ruined heights
        for z in range(1, h):
            mk = "rune" if z == 3 else ("gilded" if z == h - 1 else pick_basalt())
            blocks.append((mk, (px, py, z + 0.55), (1.28, 1.28, 1.0), 0.0))

    # 4. Distant Volcanic Basalt Cavern Rim Walls enclosing the horizon (R ~ 21m, dramatic silhouette!)
    for k in range(36):
        ang = 2.0 * math.pi * (k / 36.0)
        wx, wy = math.cos(ang) * 21.5, math.sin(ang) * 21.5
        wh = 11 + int(3 * math.sin(k * 1.7))
        blocks.append(("basalt", (wx, wy, wh * 0.5 - 3.5), (4.2, 3.0, wh), ang))
        if k % 3 == 0:
            blocks.append(("magma", (wx * 0.96, wy * 0.96, -1.2), (2.2, 1.6, 4.5), ang))

    # Fallen combat rubble chunks on outer edge
    for rx, ry, rs in [(-4.2, -1.8, 0.45), (4.6, 0.8, 0.52), (-3.8, 5.2, 0.42), (4.1, -4.8, 0.38)]:
        blocks.append(("cracked", (rx, ry, rs * 0.45), (rs, rs * 1.15, rs), rng.uniform(0, 1.4)))

    _merge_blocks(blocks, mats, collection)

    # 5. Molten Lava Chasm Lake beneath the Altar (Z = -3.4m) casting fiery upward underglow!
    lm = bpy.data.meshes.new("LavaAbyss_mesh")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=24.0)
    for v in bm.verts:
        v.co.z = -3.4
    bm.to_mesh(lm)
    bm.free()
    uv = lm.uv_layers.new(name="UVMap")
    for poly in lm.polygons:
        for li in poly.loop_indices:
            co = lm.vertices[lm.loops[li].vertex_index].co
            uv.data[li].uv = (co.x * 0.35, co.y * 0.35)
    lava_obj = bpy.data.objects.new("LavaAbyss", lm)
    collection.objects.link(lava_obj)
    m_lava = _make_block_mat("M_LavaAbyss", tex_paths["lava_albedo"], emi_path=tex_paths["lava_emi"],
                             bump_strength=0.0, rough_mult=0.5, emi_strength=3.6)
    lava_obj.data.materials.append(m_lava)

    # 6. Optimized Cinema Lighting (4 high-impact lights -> fast Cycles CPU + dramatic Fire vs Moonlight contrast!)
    # 6a. Overhead Cool Moonlight Key/Rim Spot (sculpts heroes & Boss silhouette!)
    l_moon = bpy.data.lights.new("Key_Moonlight", type="SPOT")
    l_moon.color = (0.48, 0.72, 1.0)
    l_moon.energy = 16000.0
    l_moon.spot_size = math.radians(64.0)
    l_moon.spot_blend = 0.45
    l_moon.shadow_soft_size = 0.85
    o_moon = bpy.data.objects.new("Key_Moonlight", l_moon)
    o_moon.location = Vector((-6.5, -9.5, 16.5))
    o_moon.rotation_euler = (Vector((0.0, 2.0, 1.2)) - o_moon.location).to_track_quat("-Z", "Y").to_euler()
    collection.objects.link(o_moon)

    # 6b. Fiery Volcanic Rim/Back Area Light from behind the Boss Throne (dramatic orange backlight!)
    l_fire = bpy.data.lights.new("Back_LavaGlow", type="AREA")
    l_fire.color = (1.0, 0.40, 0.12)
    l_fire.energy = 4200.0
    l_fire.size = 9.0
    o_fire = bpy.data.objects.new("Back_LavaGlow", l_fire)
    o_fire.location = Vector((0.0, 13.5, 4.5))
    o_fire.rotation_euler = (Vector((0.0, 0.0, 1.0)) - o_fire.location).to_track_quat("-Z", "Y").to_euler()
    collection.objects.link(o_fire)

    # 6c. Soft Front-Left Warm Torch/Arena Fill so hero faces stay readable during combat
    l_fill = bpy.data.lights.new("Arena_SoftFill", type="AREA")
    l_fill.color = (1.0, 0.68, 0.42)
    l_fill.energy = 950.0
    l_fill.size = 6.0
    o_fill = bpy.data.objects.new("Arena_SoftFill", l_fill)
    o_fill.location = Vector((5.5, -10.0, 5.2))
    o_fill.rotation_euler = (Vector((0.0, 1.5, 1.5)) - o_fill.location).to_track_quat("-Z", "Y").to_euler()
    collection.objects.link(o_fill)

    # 6d. Phase 2 Magic Sigil Dynamic Floor Light (ramps up from 0W to 9000W during eruption!)
    l_sig = bpy.data.lights.new("Phase2_SigilLight", type="POINT")
    l_sig.color = (1.0, 0.42, 0.08)
    l_sig.energy = 0.0
    l_sig.shadow_soft_size = 1.4
    o_sig = bpy.data.objects.new("Phase2_SigilLight", l_sig)
    o_sig.location = (0.0, 1.0, 1.5)
    collection.objects.link(o_sig)

    # Dark volcanic night sky ambient fill
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("AshenWorld")
        bpy.context.scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.032, 0.022, 0.036, 1.0)
    wbg.inputs["Strength"].default_value = 0.65
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # 7. EP09 SIGNATURE PHASE 2 VFX: Counter-Rotating Glowing Magic Sigil Circle + Fire Pillar!
    m_sig_out, sig_out_str, sig_out_fac, sig_out_col = _make_emissive_trans_mat(
        "M_SigilOuter", (1.0, 0.46, 0.08), 8.5, 0.85
    )
    m_sig_in, sig_in_str, sig_in_fac, sig_in_col = _make_emissive_trans_mat(
        "M_SigilInner", (1.0, 0.72, 0.18), 11.0, 0.88
    )
    sigil_outer = _build_magic_sigil("Phase2_SigilOuter", radius=7.4, thickness=0.32, spokes=8, collection=collection, mat=m_sig_out)
    sigil_inner = _build_magic_sigil("Phase2_SigilInner", radius=4.6, thickness=0.26, spokes=6, collection=collection, mat=m_sig_in)

    # Eruption Fire Pillar Cylinder + Expanding Lava Shockwave Ring
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=28, radius1=5.2, radius2=7.0, depth=14.0)
    pm = bpy.data.meshes.new("FirePillar_mesh")
    bm.to_mesh(pm)
    bm.free()
    for p in pm.polygons:
        p.use_smooth = True
    pillar_obj = bpy.data.objects.new("Phase2_FirePillar", pm)
    pillar_obj.location = (0, 0, -50)
    pillar_obj.visible_shadow = False
    collection.objects.link(pillar_obj)
    m_pil, pil_str, pil_fac, _ = _make_emissive_trans_mat("M_FirePillar", (1.0, 0.36, 0.05), 10.0, 0.55)
    pillar_obj.data.materials.append(m_pil)

    bm = bmesh.new()
    prev = None
    for i in range(37):
        a = 2.0 * math.pi * (i / 36.0)
        v1 = bm.verts.new((math.cos(a) * 0.72, math.sin(a) * 0.72, 0.08))
        v2 = bm.verts.new((math.cos(a) * 1.00, math.sin(a) * 1.00, 0.25))
        if prev is not None:
            bm.faces.new((prev[0], prev[1], v2, v1))
        prev = (v1, v2)
    rm = bpy.data.meshes.new("LavaWave_mesh")
    bm.to_mesh(rm)
    bm.free()
    wave_obj = bpy.data.objects.new("Phase2_Shockwave", rm)
    wave_obj.location = (0, 0, -50)
    collection.objects.link(wave_obj)
    m_wav, _, wav_fac, _ = _make_emissive_trans_mat("M_LavaWave", (1.0, 0.48, 0.10), 8.0, 0.70)
    wave_obj.data.materials.append(m_wav)

    # 8. Hero & Boss Slash Arcs (Steve Cyan + Petra Gold + Boss Molten Cleave!)
    m_s_cyan, _, cyan_fac, _ = _make_emissive_trans_mat("M_SteveSlash", (0.14, 0.78, 1.0), 8.5, 0.72)
    m_s_gold, _, gold_fac, _ = _make_emissive_trans_mat("M_PetraSlash", (1.0, 0.78, 0.22), 8.5, 0.72)
    m_s_boss, _, boss_fac, _ = _make_emissive_trans_mat("M_BossSlash", (1.0, 0.32, 0.06), 9.0, 0.72)

    steve_slash = bpy.data.objects.new("SteveSlashArc", _make_slash_mesh("SteveSlash", 0.9, 2.25))
    petra_slash = bpy.data.objects.new("PetraSlashArc", _make_slash_mesh("PetraSlash", 0.85, 2.05))
    boss_slash = bpy.data.objects.new("BossSlashArc", _make_slash_mesh("BossSlash", 1.8, 4.4))
    for o, m in ((steve_slash, m_s_cyan), (petra_slash, m_s_gold), (boss_slash, m_s_boss)):
        o.location = (0, 0, -50)
        o.visible_shadow = False
        collection.objects.link(o)
        o.data.materials.append(m)

    # 9. Floating Volcanic Embers + Combat Sparks + Boss Shatter Armor & Soul Particles
    m_ember = make_pbr_mat("M_Ember", (1.0, 0.56, 0.14), roughness=0.2, emission=(1.0, 0.48, 0.10), emission_strength=10.0)
    m_soul = make_pbr_mat("M_SoulGold", (0.32, 0.92, 1.0), roughness=0.1, emission=(0.25, 0.88, 1.0), emission_strength=14.0)
    m_deb = mats["obsidian"]

    def make_pool(prefix, count, size, mat, spread=None):
        pool = []
        for i in range(count):
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=size * rng.uniform(0.65, 1.4))
            m = bpy.data.meshes.new(f"{prefix}_{i}_mesh")
            bm.to_mesh(m)
            bm.free()
            o = bpy.data.objects.new(f"{prefix}_{i}", m)
            if spread:
                o.location = (rng.uniform(-spread[0], spread[0]), rng.uniform(-spread[1], spread[1]), rng.uniform(0.3, spread[2]))
            else:
                o.location = (0, 0, -50)
            o.visible_shadow = False
            collection.objects.link(o)
            o.data.materials.append(mat)
            pool.append(o)
        return pool

    vfx = {
        "pillars": pillar_coords,
        "embers": make_pool("Ember", 36, 0.032, m_ember, spread=(9.5, 9.5, 6.5)),
        "hit_sparks": make_pool("HitSpark", 20, 0.055, m_ember),
        "boss_debris": make_pool("BossDebris", 24, 0.22, m_deb),
        "soul_burst": make_pool("SoulBurst", 24, 0.075, m_soul),
        "sigil_outer": sigil_outer,
        "sigil_inner": sigil_inner,
        "sigil_out_str": sig_out_str,
        "sigil_out_fac": sig_out_fac,
        "sigil_out_col": sig_out_col,
        "sigil_in_str": sig_in_str,
        "sigil_in_fac": sig_in_fac,
        "sigil_light": o_sig,
        "fire_pillar": pillar_obj,
        "pillar_fac": pil_fac,
        "shockwave": wave_obj,
        "wave_fac": wav_fac,
        "steve_slash": steve_slash,
        "cyan_fac": cyan_fac,
        "petra_slash": petra_slash,
        "gold_fac": gold_fac,
        "boss_slash": boss_slash,
        "boss_fac": boss_fac,
    }
    return vfx
