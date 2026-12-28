"""The Blender half of lava.py. It builds the room from its file, then measures, photographs or bakes it."""

import argparse
import hashlib
import importlib.util
import json
import math
import re
import shutil
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit
import kit

WALL = 0.12


def say(*words):
    print("LAVA:", *words, flush=True)


def kelvin(k):
    """Colour of a glowing body, linear, its brightest channel 1 (Tanner Helland's fit)."""
    t = k / 100
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else 0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04
    full = kit.rgb("#" + "".join(f"{int(max(0, min(255, v))):02x}" for v in (r, g, b)))[:3]
    return tuple(0.5 * v + 0.5 * w for v, w in zip(full, (1, 0.92, 0.7)))      # partly balanced, as a camera or the eye does; AgX turns full 2700 K salmon pink


# --- the room ---------------------------------------------------------------------------------------------------------

def planks(colour):
    mat = kit.wood(colour, "x", 0.38)
    t = mat.node_tree
    if "Boards" in t.nodes:
        return mat
    shader = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    source = shader.inputs["Base Color"].links[0].from_socket
    where, boards, mix = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeTexBrick"), t.nodes.new("ShaderNodeMix")
    boards.name = "Boards"
    for name, value in (("Scale", 1), ("Brick Width", 1.6), ("Row Height", 0.16), ("Mortar Size", 0.0012), ("Color1", (0.7, 0.7, 0.7, 1)), ("Color2", (1, 1, 1, 1)), ("Mortar", (0.12, 0.1, 0.08, 1))):
        boards.inputs[name].default_value = value
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1
    t.links.new(where.outputs["Object"], boards.inputs["Vector"])
    t.links.new(source, mix.inputs[6])
    t.links.new(boards.outputs["Color"], mix.inputs[7])
    t.links.new(mix.outputs[2], shader.inputs["Base Color"])
    return mat


FLOORS = {"oak": "#a88a66", "walnut": "#5b3a24", "pale": "#c9ab84"}


def shell(room):
    """Walls, floor and ceiling as [(name, [objects])]. Walls stand outside the measured size, which is wall to wall."""
    w, d, h = room["size"]
    walls, trim = kit.paint(room.get("walls", "#ece7de")), kit.paint("#f4f2ed", 0.35)
    floor = room.get("floor", "oak")
    ground = kit.stone(floor, 0.3) if floor.startswith("#") else planks(FLOORS.get(floor, FLOORS["oak"]))
    parts = [("Floor", [kit.box("floor", (w + 2 * WALL, d + 2 * WALL, 0.05), (w / 2, d / 2, -0.05), ground, 0)]),
             ("Ceiling", [kit.box("ceiling", (w + 2 * WALL, d + 2 * WALL, 0.05), (w / 2, d / 2, h), kit.paint("#f7f5f0"), 0)])]
    for wall in fit.WALLS:
        length = w if wall in ("south", "north") else d
        out = WALL if wall in ("south", "north") else 0        # two walls cover the corners

        def slab(a, b, low, high, mat=walls, inward=0.0, thick=WALL, bevel=0):
            if b - a < 1e-4 or high - low < 1e-4:
                return []
            mid, off = (a + b) / 2, thick / 2 - inward
            at = {"south": (mid, -off), "north": (mid, d + off), "west": (-off, mid), "east": (w + off, mid)}[wall]
            size = (b - a, thick) if wall in ("south", "north") else (thick, b - a)
            return [kit.box(wall, (*size, high - low), (*at, low), mat, bevel)]

        here = sorted((o for o in room.get("openings", []) if o["wall"] == wall), key=lambda o: o["from"])
        made, at, skirt = [], -out, 0
        for o in here:
            made += slab(at, o["from"], 0, h) + slab(o["from"], o["to"], 0, o.get("sill", 0)) + slab(o["from"], o["to"], o["head"], h)
            at, low = o["to"], o.get("sill", 0)
            f = 0.05
            made += slab(o["from"], o["from"] + f, low, o["head"], trim, -0.03, 0.05, 0.003) + slab(o["to"] - f, o["to"], low, o["head"], trim, -0.03, 0.05, 0.003)
            made += slab(o["from"] + f, o["to"] - f, o["head"] - f, o["head"], trim, -0.03, 0.05, 0.003)
            if o["kind"] == "window":
                made += slab(o["from"] + f, o["to"] - f, low, low + f, trim, -0.03, 0.05, 0.003)
                for i in range(1, max(1, round((o["to"] - o["from"]) / 1.2))):
                    x = o["from"] + (o["to"] - o["from"]) * i / round((o["to"] - o["from"]) / 1.2)
                    made += slab(x - f / 2, x + f / 2, low + f, o["head"] - f, trim, -0.03, 0.05, 0.003)
            else:
                made += slab(o["from"] + f, o["to"] - f, 0.005, o["head"] - f, trim, -0.045, 0.04, 0.002)      # a closed door
                made += slab(skirt, o["from"], 0, 0.1, trim, 0.012, 0.012, 0.003)
                skirt = o["to"]
        made += slab(at, length + out, 0, h) + slab(skirt, length, 0, 0.1, trim, 0.012, 0.012, 0.003)
        parts.append((wall.capitalize() + " wall", made))
    return parts


def ready_made(p, path):
    """A finished 3D file, such as one from the maker: stood on the floor, centred, and scaled evenly to the width written down."""
    old = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.context.scene.objects if o not in old]
    bpy.context.view_layer.update()
    spots = [o.matrix_world @ v.co for o in new if o.type == "MESH" for v in o.data.vertices]
    if not spots:
        raise SystemExit(f"{p['id']}: {path.name} holds no shapes")
    low, high = (Vector(f(v[i] for v in spots) for i in range(3)) for f in (min, max))
    k = p["size"][0] / max(high.x - low.x, 1e-6)      # evenly: stretching one side to fit would hide a wrong size
    move = Matrix.Scale(k, 4) @ Matrix.Translation((-(low.x + high.x) / 2, -(low.y + high.y) / 2, -low.z))
    for ob in new:
        if ob.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(ob)
        elif ob.parent is None:
            ob.matrix_world = move @ ob.matrix_world


def build_piece(p, folder, z):
    path = (folder / p["model"]).resolve() if p.get("model") else None
    before = set(bpy.context.scene.objects)
    if path is None:
        kit.box(p["id"], p["size"], (0, 0, 0), kit.paint("#9a958c"), 0.01)       # a plain block until there is a model
    elif not path.exists():
        raise SystemExit(f"{p['id']}: there is no model at {path}")
    elif path.suffix.lower() in (".glb", ".gltf"):
        ready_made(p, path)
    else:
        spec = importlib.util.spec_from_file_location("model_" + re.sub(r"\W", "_", p["id"]), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.build(tuple(p["size"]))
    made = [o for o in bpy.context.scene.objects if o not in before]
    bpy.context.view_layer.update()
    graph, spots, triangles = bpy.context.evaluated_depsgraph_get(), [], 0
    for ob in made:
        if ob.type == "MESH":
            real = ob.evaluated_get(graph)
            data = real.to_mesh()
            spots += [real.matrix_world @ v.co for v in data.vertices]
            data.calc_loop_triangles()
            triangles += len(data.loop_triangles)
            real.to_mesh_clear()
    if not spots:
        raise SystemExit(f"{p['id']}: its model makes nothing")
    low, high = (Vector(f(v[i] for v in spots) for i in range(3)) for f in (min, max))
    place = Matrix.Translation((*p["at"], z)) @ Matrix.Rotation(math.radians(p.get("turn", 0)), 4, "Z")
    lamp = p.get("light")
    if lamp:
        data = bpy.data.lights.new(p["id"] + " light", "POINT")
        data.energy, data.color, data.shadow_soft_size = lamp.get("watts", 8) * 6, kelvin(lamp.get("kelvin", 2700)), 0.04       # LED watts to Blender's
        ob = bpy.data.objects.new(p["id"] + " light", data)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = lamp["at"]
        made.append(ob)
    for ob in made:
        if ob.parent is None:
            ob.matrix_world = place @ ob.matrix_basis if ob.type == "LIGHT" else place @ ob.matrix_world
    return made, low, high, triangles


def measure(p, low, high):
    """What is wrong with a finished model: its size, or how it stands."""
    wrong = []
    for name, want, a, b in zip(("wide", "deep", "high"), p["size"], low, high):
        if abs(b - a - want) > max(0.01, want * 0.01) and want > fit.FLAT:
            wrong.append(f"{p['id']} is {b - a:.3f} m {name}, not {want:.3f} m")
    if abs(low.z) > 0.003:
        wrong.append(f"{p['id']} {'floats' if low.z > 0 else 'sinks'} by {abs(low.z) * 1000:.0f} mm")
    if max(abs(low.x + high.x), abs(low.y + high.y)) / 2 > 0.01:
        wrong.append(f"{p['id']} is not centred on its footprint")
    return wrong


# --- light and camera ---------------------------------------------------------------------------------------------------

def sunshine(data):
    scene, sun = bpy.context.scene, data.get("sun", {})
    height, azimuth = math.radians(sun.get("height", 35)), math.radians(sun.get("azimuth", 135))
    world = scene.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    t = world.node_tree
    sky, back = t.nodes.new("ShaderNodeTexSky"), next(n for n in t.nodes if n.type == "BACKGROUND")
    kinds = sky.bl_rna.properties["sky_type"].enum_items.keys()
    sky.sky_type = next(k for k in ("MULTIPLE_SCATTERING", "NISHITA", *kinds) if k in kinds)      # the name changed in Blender 5
    sky.sun_disc = False
    sky.sun_elevation, sky.sun_rotation = max(height, 0.02), azimuth
    back.inputs["Strength"].default_value = 1.0
    t.links.new(sky.outputs[0], back.inputs["Color"])
    ground = kit.box("Outside", (120, 120, 0.1), (0, 0, -0.5), kit.textured(kit.material("Ground", "#8a8a6c", 1.0), "#8a8a6c", 0.7), 0)      # throws light up at the ceiling
    ground.visible_shadow = False
    if height > 0:
        lamp = bpy.data.lights.new("Sun", "SUN")
        lamp.energy, lamp.angle = 6 * math.sin(height) ** 0.3, math.radians(0.53)       # strong beside the sky, as outdoors, but a film could still hold both
        lamp.color = kelvin(4300 + 1500 * min(1, math.degrees(height) / 45))
        ob = bpy.data.objects.new("Sun", lamp)
        scene.collection.objects.link(ob)
        towards = Vector((math.sin(azimuth) * math.cos(height), math.cos(azimuth) * math.cos(height), math.sin(height)))     # azimuth runs clockwise from +y
        ob.rotation_euler = towards.to_track_quat("Z", "Y").to_euler()


def set_up(samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            break
    c = scene.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, 0.015
    c.use_denoising, c.max_bounces, c.diffuse_bounces, c.sample_clamp_indirect = True, 10, 6, 8
    look(scene)


def look(scene, exposure=0.0):
    view = scene.view_settings
    view.view_transform, view.exposure = "AgX", exposure
    view.look = "AgX - Base Contrast"


def camera(shot):
    data = bpy.data.cameras.new(shot["name"])
    data.lens, data.clip_start = shot.get("lens", 28), 0.05
    ob = bpy.data.objects.new(shot["name"], data)
    bpy.context.scene.collection.objects.link(ob)
    a, b = Vector(shot["from"]), Vector(shot["to"])
    level = Vector((b.x - a.x, b.y - a.y, 0))
    ob.location, ob.rotation_euler = a, level.to_track_quat("-Z", "Y").to_euler()      # held level, so walls stay upright;
    data.shift_y = (b.z - a.z) / max(level.length, 0.1) * data.lens / data.sensor_width       # the lens shifts instead
    bpy.context.scene.camera = ob
    return ob


def shoot(path, width, height, form="PNG"):
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath = width, height, 100, str(path)
    r.image_settings.file_format, r.use_stamp = form, False
    if form == "OPEN_EXR":
        r.image_settings.color_mode = "RGB"
    bpy.ops.render.render(write_still=True)


def pixels(image):
    data = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(data)
    return data.reshape(image.size[1], image.size[0], -1)


def expose(data, out):
    """Meter the room as a camera would, from a tiny picture, so nobody has to try exposures by eye."""
    if "exposure" in data:
        return data["exposure"]
    scene, was = bpy.context.scene, bpy.context.scene.cycles.samples
    scene.cycles.samples, stops = 32, []
    for shot in data["cameras"]:
        camera(shot)
        path = out / "meter.exr"
        shoot(path, 96, 72, "OPEN_EXR")
        image = bpy.data.images.load(str(path))
        light = pixels(image)[..., :3] @ np.array([0.2126, 0.7152, 0.0722])
        bpy.data.images.remove(image)
        path.unlink()
        stops.append(math.log2(0.36 / max(float(np.median(light)), 1e-4)))      # the middle of the picture's tones, so a bright window does not darken the room
    scene.cycles.samples = was
    return round(max(-6, min(8, sum(stops) / len(stops))), 2)


# --- steps --------------------------------------------------------------------------------------------------------------

def fingerprint(path, data, *more):
    h = hashlib.sha256(repr(more).encode())
    models = {(path.parent / p["model"]).resolve() for p in data.get("pieces", []) if p.get("model")}
    for f in (path, HERE / "kit.py", HERE / "studio.py", *sorted(models)):
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def pictures(data, path, out, args):
    preview = args.step == "preview"
    shots = [s for s in data.get("cameras", []) if args.only in (None, s["name"])]
    if not shots:
        raise SystemExit("There is no such camera" if args.only else "The room file has no cameras")
    set_up(args.samples or (32 if preview else 256))
    width = args.width or (480 if preview else 1600)
    height = width * 3 // 4
    note = out / "stills.json"
    done = json.loads(note.read_text()) if note.exists() else {}
    stamp = fingerprint(path, data, args.samples, width)
    todo = shots if preview else [s for s in shots if done.get(s["name"]) != stamp or not (out / f"{s['name']}.png").exists()]
    if not todo:
        say("Every picture is up to date in", out)
        return
    exposure = expose(data, out)
    look(bpy.context.scene, exposure)
    files, clock = [], time.monotonic()
    for shot in todo:
        camera(shot)
        files.append(out / (f"part-{shot['name']}.png" if preview else f"{shot['name']}.png"))
        shoot(files[-1], width, height)
        if not preview:
            done[shot["name"]] = stamp
            note.write_text(json.dumps(done, indent=1))
    if preview:
        across = min(len(files), 3)
        down = math.ceil(len(files) / across)
        sheet = np.zeros((down * height, across * width, 4), np.float32)
        sheet[..., 3] = 1
        for i, f in enumerate(files):
            image = bpy.data.images.load(str(f))
            y = (down - 1 - i // across) * height
            sheet[y:y + height, i % across * width:(i % across + 1) * width] = pixels(image)
            bpy.data.images.remove(image)
            f.unlink()
        image = bpy.data.images.new("sheet", across * width, down * height)
        image.pixels.foreach_set(sheet.ravel())
        image.filepath_raw, image.file_format = str(out / "preview.png"), "PNG"
        image.save()
    say(f"{len(todo)} picture{'s' if len(todo) > 1 else ''} in {time.monotonic() - clock:.0f} s, exposure {exposure}:", out / "preview.png" if preview else out)


def denoise(image, path, exposure):
    """Clean a baked picture and give it the film curve, so the page shows it as it is."""
    scene, post = bpy.context.scene, bpy.data.scenes.new("Post")
    look(post, exposure)
    post.render.engine, post.cycles.samples, post.cycles.device = "CYCLES", 1, "CPU"       # nothing here may need a graphics card:
    post.render.compositor_device = post.render.compositor_denoise_device = "CPU"      # servers have none
    post.render.resolution_x, post.render.resolution_y = image.size
    post.render.image_settings.file_format, post.render.image_settings.quality = "JPEG", 90
    post.render.filepath, post.render.use_stamp = str(path), False
    post.camera = scene.camera
    t = bpy.data.node_groups.new("Clean", "CompositorNodeTree")
    t.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    source, clean, end = t.nodes.new("CompositorNodeImage"), t.nodes.new("CompositorNodeDenoise"), t.nodes.new("NodeGroupOutput")
    source.image = image
    t.links.new(source.outputs["Image"], clean.inputs["Image"])
    t.links.new(clean.outputs["Image"], end.inputs["Image"])
    post.compositing_node_group = t
    try:
        bpy.context.window.scene = post
        bpy.ops.render.render(write_still=True)
    finally:
        bpy.context.window.scene = scene
        bpy.data.scenes.remove(post)
        bpy.data.node_groups.remove(t)


def joined(name, obs):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target="MESH")
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    while ob.data.uv_layers:
        ob.data.uv_layers.remove(ob.data.uv_layers[0])
    ob.data.uv_layers.new(name="Bake")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def walk(data, path, out, args, parts):
    site = out / "walk"
    site.mkdir(exist_ok=True)
    for old in site.glob("part-*.jpg"):
        old.unlink()
    set_up(args.samples or 128)
    exposure = expose(data, out)
    scene, clock = bpy.context.scene, time.monotonic()
    for mat in bpy.data.materials:       # metal is all reflection, so without glossy light it would bake black
        for node in mat.node_tree.nodes if mat.node_tree else []:
            if node.type == "BSDF_PRINCIPLED":
                node.inputs["Metallic"].default_value = 0
    b = scene.render.bake
    b.use_pass_glossy, b.margin = False, 8       # a baked shine would stay put while you walk past it
    obs = [joined(f"part-{i}", [o for o in some if o.type == "MESH"]) for i, (_, some) in enumerate(parts)]       # plain names: ids may hold anything
    for ob in obs:
        area = sum(f.area for f in ob.data.polygons)
        size = 2048 if area > 12 else 1024 if area > 1 else 512
        image = bpy.data.images.new(ob.name, size, size, float_buffer=True)
        nodes = []
        for mat in ob.data.materials:
            node = mat.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = image
            mat.node_tree.nodes.active = node
            nodes.append((mat, node))
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="COMBINED", use_clear=True)
        for mat, node in nodes:
            mat.node_tree.nodes.remove(node)
        denoise(image, site / f"{ob.name}.jpg", exposure)
        bpy.data.images.remove(image)
    for ob in obs:      # only now: until the last bake every surface still lights the others
        mat = bpy.data.materials.new(ob.name)
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        for f in ob.data.polygons:
            f.material_index = 0
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(site / "room.glb"), export_format="GLB", use_selection=True, export_apply=True, export_yup=True)
    low = {p["id"]: fit.base(p, data["pieces"]) for p in data.get("pieces", [])}
    blocks = [[*p["at"], *p["size"][:2], p.get("turn", 0)] for p in data.get("pieces", [])
              if p["size"][2] > fit.FLAT and low[p["id"]] < 1.9 and p.get("on") != "wall"]
    start = data["cameras"][0]
    (site / "room.json").write_text(json.dumps({"size": data["room"]["size"], "blocks": blocks, "from": start["from"], "to": start["to"]}))
    shutil.copy(HERE / "viewer" / "index.html", site / "index.html")
    size = sum(f.stat().st_size for f in site.iterdir()) / 1e6
    say(f"{len(obs)} parts baked in {time.monotonic() - clock:.0f} s, {size:.1f} MB. Show it with: lava.py view {path.name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step")
    parser.add_argument("room", type=Path)
    parser.add_argument("--only")
    parser.add_argument("--samples", type=int)
    parser.add_argument("--width", type=int)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    data, out = fit.load(args.room), args.room.parent / "out"
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    parts, wrong, triangles = [], [], 0
    pieces = data.get("pieces", [])
    if args.step == "models" and args.only:
        if args.only not in {p["id"] for p in pieces}:
            raise SystemExit("There is no such piece")
        pieces = [p for p in pieces if p["id"] == args.only]
    for p in pieces:
        made, low, high, n = build_piece(p, args.room.parent, fit.base(p, data["pieces"]))
        parts.append((p["id"], made))
        wrong += measure(p, low, high)
        triangles += n
    if wrong:
        say("The models do not match the room file:", "; ".join(wrong))
        sys.exit(1)
    if args.step == "models":
        say(f"SAFE: {len(parts)} models have the right size and stand on the ground ({triangles:,} triangles).")
        return
    parts = shell(data["room"]) + parts
    sunshine(data)
    if args.step == "walk":
        if not data.get("cameras"):
            raise SystemExit("The first camera is where the walk starts: add one")
        walk(data, args.room, out, args, parts)
    else:
        pictures(data, args.room, out, args)


main()
