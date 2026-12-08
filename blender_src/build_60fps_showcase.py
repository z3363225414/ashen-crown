"""
Master Blender 4.2 Scene Builder for 《灰烬王冠 · 15秒原生 60fps 丝滑高潮版》
(900 frames @ 60fps, step=1 every frame, Cycles + OIDN + 180-deg Motion Blur + AgX).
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
    build_mc_hero, build_ashen_king, build_voxel_sword,
    build_voxel_torch, build_enchanted_bow, build_light_arrow, build_ashen_crown,
)
from world_altar import build_ashen_altar
from animate_60fps_fluid import (
    FPS, TOTAL_FRAMES, animate_boss_60fps, animate_heroes_60fps,
    animate_vfx_60fps, build_fluid_steadicam,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["preview", "range"], default="preview")
    p.add_argument("--device", choices=["CPU", "CUDA", "OPTIX"], default="CPU")
    p.add_argument("--samples", type=int, default=14)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=TOTAL_FRAMES)
    p.add_argument("--outdir", type=str, default=os.path.join(ROOT_DIR, "renders_60fps"))
    p.add_argument("--frames", type=str, default="60,240,485,780")
    return p.parse_args(argv)


def configure_cycles(scene, device_pref="CPU", samples=14):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES

    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.45

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.22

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
        except Exception:
            pass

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
    fog.inputs[2].default_value = (0.09, 0.04, 0.03, 1.0)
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


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    tex_paths = generate_all_textures(os.path.join(ROOT_DIR, "textures"))

    col_w = bpy.data.collections.new("AltarWorld")
    col_c = bpy.data.collections.new("Characters")
    col_cam = bpy.data.collections.new("Cameras")
    for col in (col_w, col_c, col_cam):
        scene.collection.children.link(col)

    vfx = build_ashen_altar(tex_paths, col_w)
    heroes = {
        "steve": build_mc_hero("Steve", "steve", tex_paths, col_c, has_cape=True),
        "alex":  build_mc_hero("Alex",  "alex",  tex_paths, col_c, has_cape=False),
        "jesse": build_mc_hero("Jesse", "jesse", tex_paths, col_c, has_cape=False),
        "petra": build_mc_hero("Petra", "petra", tex_paths, col_c, has_cape=False),
    }
    boss = build_ashen_king(tex_paths, col_c)
    crown = build_ashen_crown("AshenCrown", col_c, scale=1.55)

    steve_sw = build_voxel_sword("SteveDiamondSword", col_c, blade_col=(0.14, 0.84, 0.95),
                                 edge_col=(0.45, 0.96, 1.0), hilt_col=(0.24, 0.18, 0.34), enchanted=True, glow_energy=24.0)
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

    lips_p = os.path.join(ROOT_DIR, "audio", "lipsync_60fps.json")
    lips = json.load(open(lips_p, encoding="utf-8"))["lips"] if os.path.exists(lips_p) else {
        c: [0.0] * TOTAL_FRAMES for c in ("steve", "alex", "jesse", "petra")
    }

    animate_boss_60fps(boss, crown)
    animate_heroes_60fps(heroes, torch_parts, lips)
    animate_vfx_60fps(vfx, arrows)
    build_fluid_steadicam(scene, col_cam)
    return scene


def main():
    args = parse_args()
    scene = build_scene()
    configure_cycles(scene, device_pref=args.device, samples=args.samples)
    os.makedirs(args.outdir, exist_ok=True)
    if args.mode == "preview":
        for fr in [int(x.strip()) for x in args.frames.split(",") if x.strip()]:
            scene.frame_set(fr)
            out_p = os.path.join(args.outdir, f"fluid_f{fr:04d}.png")
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            print(f"[FLUID PREVIEW] f{fr:04d} -> {out_p}")
    else:
        s_fr, e_fr = max(1, args.start), min(TOTAL_FRAMES, args.end)
        idx = 0
        for fr in range(s_fr, e_fr + 1):
            scene.frame_set(fr)
            scene.render.filepath = os.path.join(args.outdir, f"frame_{idx:04d}.png")
            bpy.ops.render.render(write_still=True)
            idx += 1
        print(f"[FLUID RANGE] Rendered {idx} frames ({s_fr}..{e_fr}) -> {args.outdir}")


if __name__ == "__main__":
    main()
