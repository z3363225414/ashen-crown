"""
Master Blender 4.2 Scene Builder & Renderer for EP09 Remake: 《灰烬王冠：终战》
(75s @ 24fps = 1,800 frames, 1920x1080, Cycles + OIDN + 180-deg Motion Blur + AgX).
"""
import argparse
import json
import os
import sys

import bpy

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(THIS_DIR)
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from textures import generate_all_textures
from rig_ashen import (
    build_mc_hero,
    build_ashen_king,
    build_voxel_sword,
    build_voxel_torch,
    build_enchanted_bow,
    build_light_arrow,
    build_ashen_crown,
)
from world_altar import build_ashen_altar
from animate_ashen import (
    FPS,
    TOTAL_FRAMES,
    animate_ashen_king,
    animate_heroes,
    animate_vfx,
    build_and_animate_cameras,
    smooth_all_fcurves,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["preview", "range"], default="preview")
    p.add_argument("--device", choices=["CPU", "CUDA", "OPTIX"], default="CPU")
    p.add_argument("--samples", type=int, default=14)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=TOTAL_FRAMES)
    p.add_argument("--outdir", type=str, default=os.path.join(ROOT_DIR, "renders"))
    p.add_argument("--frames", type=str, default="56,125,205,360,615,922,1388,1620")
    return p.parse_args(argv)


def configure_cycles(scene, device_pref="CPU", samples=14):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES

    # True Cinema 24fps 180-degree Motion Blur
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.45

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.22

    # Fast Cycles CPU sweet spot (OIDN RGB+Albedo+Normal produces crisp cinema frames even at 12-14 samples!)
    c = scene.cycles
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.04
    c.use_denoising = True
    try:
        c.denoiser = "OPENIMAGEDENOISE"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    c.max_bounces = 3
    c.diffuse_bounces = 2
    c.glossy_bounces = 1
    c.transmission_bounces = 1
    c.volume_bounces = 0
    c.transparent_max_bounces = 3
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 6.0

    c.device = "CPU"
    if device_pref in ("CUDA", "OPTIX"):
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = device_pref
            prefs.get_devices()
            if any(d.type == device_pref for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == device_pref)
                c.device = "GPU"
                print(f"[CYCLES] GPU acceleration active ({device_pref})")
        except Exception as e:
            print(f"[CYCLES] GPU fallback to CPU: {e}")

    # Subtle Volcanic Atmospheric Mist + Cinema Bloom
    scene.view_layers[0].use_pass_mist = True
    scene.world.mist_settings.start = 6.0
    scene.world.mist_settings.depth = 38.0
    scene.world.mist_settings.falloff = "QUADRATIC"

    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    mm = nt.nodes.new("CompositorNodeMath")
    mm.operation = "MULTIPLY"
    mm.inputs[1].default_value = 0.14
    nt.links.new(rl.outputs["Mist"], mm.inputs[0])

    fog = nt.nodes.new("CompositorNodeMixRGB")
    fog.blend_type = "MIX"
    fog.inputs[2].default_value = (0.09, 0.04, 0.03, 1.0)  # warm volcanic ember haze!
    nt.links.new(mm.outputs["Value"], fog.inputs["Fac"])
    nt.links.new(rl.outputs["Image"], fog.inputs[1])

    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 1.45
    glare.size = 7
    glare.mix = -0.32
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(fog.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15


def build_entire_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    tex_paths = generate_all_textures(os.path.join(ROOT_DIR, "textures"))

    col_w = bpy.data.collections.new("AltarWorld")
    col_c = bpy.data.collections.new("Characters")
    col_cam = bpy.data.collections.new("Cameras")
    for col in (col_w, col_c, col_cam):
        scene.collection.children.link(col)

    vfx = build_ashen_altar(tex_paths, col_w)

    # All 4 Heroes + 2x Giant Ashen King Boss + Detachable Glowing Ashen Crown!
    heroes = {
        "steve": build_mc_hero("Steve", "steve", tex_paths, col_c, has_cape=True),
        "alex":  build_mc_hero("Alex",  "alex",  tex_paths, col_c, has_cape=False),
        "jesse": build_mc_hero("Jesse", "jesse", tex_paths, col_c, has_cape=False),
        "petra": build_mc_hero("Petra", "petra", tex_paths, col_c, has_cape=False),
    }
    boss = build_ashen_king(tex_paths, col_c)
    crown = build_ashen_crown("AshenCrown", col_c, scale=1.55)

    # Equip Weapons
    steve_sw = build_voxel_sword("SteveDiamondSword", col_c, blade_col=(0.14, 0.84, 0.95),
                                 edge_col=(0.45, 0.96, 1.0), hilt_col=(0.24, 0.18, 0.34),
                                 enchanted=True, glow_energy=24.0)
    steve_sw.parent = heroes["steve"]["sockets"]["R"]
    steve_sw.location = (0.0, 0.06, 0.0)

    petra_sw = build_voxel_sword("PetraGoldSword", col_c, blade_col=(0.86, 0.88, 0.92),
                                 edge_col=(1.0, 0.94, 0.72), hilt_col=(0.92, 0.72, 0.22), enchanted=False)
    petra_sw.parent = heroes["petra"]["sockets"]["R"]
    petra_sw.location = (0.0, 0.06, 0.0)

    alex_bow = build_enchanted_bow("AlexBow", col_c)
    alex_bow.parent = heroes["alex"]["sockets"]["L"]
    alex_bow.location = (0.0, 0.06, 0.0)

    torch_parts = build_voxel_torch("JesseTorch", col_c)
    torch_parts[0].parent = heroes["jesse"]["sockets"]["R"]
    torch_parts[0].location = (0.0, 0.05, 0.0)
    torch_parts[0].rotation_euler = (-0.18, 0.0, 0.0)

    arrows = [
        build_light_arrow("AlexArrow1", col_w),
        build_light_arrow("AlexArrow2", col_w),
        build_light_arrow("AlexArrow3", col_w),
    ]

    lips_path = os.path.join(ROOT_DIR, "audio", "lipsync.json")
    if os.path.exists(lips_path):
        lips = json.load(open(lips_path, encoding="utf-8"))["lips"]
    else:
        lips = {c: [0.0] * TOTAL_FRAMES for c in ("steve", "alex", "jesse", "petra")}

    animate_ashen_king(boss, crown, step=2)
    animate_heroes(heroes, torch_parts, lips, step=2)
    animate_vfx(vfx, arrows, step=2)
    build_and_animate_cameras(scene, col_cam, step=2)
    smooth_all_fcurves()
    return scene


def main():
    args = parse_args()
    scene = build_entire_scene()
    configure_cycles(scene, device_pref=args.device, samples=args.samples)
    os.makedirs(args.outdir, exist_ok=True)

    def apply_cam(fr):
        scene.frame_set(fr)
        active = scene.camera
        for m in sorted(scene.timeline_markers, key=lambda mk: mk.frame):
            if m.frame <= fr and m.camera is not None:
                active = m.camera
        scene.camera = active
        return active

    if args.mode == "preview":
        for fr in [int(x.strip()) for x in args.frames.split(",") if x.strip()]:
            cam = apply_cam(fr)
            out_p = os.path.join(args.outdir, f"preview_f{fr:04d}.png")
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"[PREVIEW] f{fr:04d} ({cam.name}) -> {out_p}")
    else:
        s_fr, e_fr = max(1, args.start), min(TOTAL_FRAMES, args.end)
        idx = 0
        for fr in range(s_fr, e_fr + 1):
            apply_cam(fr)
            scene.render.filepath = os.path.join(args.outdir, f"frame_{idx:04d}.png")
            bpy.ops.render.render(write_still=True)
            idx += 1
        print(f"[RANGE] Rendered {idx} frames ({s_fr}..{e_fr}) -> {args.outdir}")


if __name__ == "__main__":
    main()
