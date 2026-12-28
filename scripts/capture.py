"""The Blender half of `scan` and `look`: what a phone recorded, turned into a few numbers and one or two pictures to read."""

import argparse
import json
import math
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ORIENT = {2: lambda a: a[:, ::-1], 3: lambda a: a[::-1, ::-1], 4: lambda a: a[::-1], 5: lambda a: a.transpose(1, 0, 2)[::-1, ::-1],
          6: lambda a: np.rot90(a, 1), 7: lambda a: a.transpose(1, 0, 2), 8: lambda a: np.rot90(a, -1)}       # rows run upwards in Blender


WIDE = 1600      # pixels across a sheet: about the most an agent sees at full detail


def say(*words):
    print("LAVA:", *words, flush=True)


# --- scans --------------------------------------------------------------------------------------------------------------

def bring_in(path):
    kind = path.suffix.lower()
    if kind in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif kind == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif kind == ".ply":
        bpy.ops.wm.ply_import(filepath=str(path))
    elif kind in (".usdz", ".usd", ".usdc", ".usda"):
        bpy.ops.wm.usd_import(filepath=str(path))
    else:
        raise SystemExit(f"{path.name}: export the scan as .glb, .obj, .ply or .usdz")
    bpy.context.view_layer.update()
    found = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.data.polygons]
    if not found:
        raise SystemExit(f"{path.name} holds no surfaces. Export the scan as a mesh, not as points or a splat")
    return found


def surfaces(obs):
    """Middle, normal and area of every triangle, in metres, z up."""
    mids, normals, areas = [], [], []
    for ob in obs:
        data = ob.data
        data.calc_loop_triangles()
        v = np.empty(len(data.vertices) * 3, np.float32)
        data.vertices.foreach_get("co", v)
        t = np.empty(len(data.loop_triangles) * 3, np.int32)
        data.loop_triangles.foreach_get("vertices", t)
        m = np.array(ob.matrix_world, np.float64)
        v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        a, b, c = (v[t.reshape(-1, 3)[:, i]] for i in range(3))
        n = np.cross(b - a, c - a)
        size = np.linalg.norm(n, axis=1)
        keep = size > 1e-10
        mids.append(((a + b + c) / 3)[keep])
        normals.append(n[keep] / size[keep, None])
        areas.append(size[keep] / 2)
    return np.concatenate(mids), np.concatenate(normals), np.concatenate(areas)


def layers(where, area, least, step=0.02):
    """Where flat surfaces gather along one line: [(place, area)], in order. `least` is the share of the largest that still counts."""
    if not len(where):
        return []
    low = where.min()
    count = np.bincount(((where - low) / step).astype(int), area)
    near = np.convolve(np.pad(count, 2), np.ones(5), "valid")       # walls in a scan are a few centimetres thick
    found = []
    for i in np.argsort(-near):
        if near[i] < least * near.max():
            break
        at = low + (i + 0.5) * step
        if all(abs(at - f) > 0.1 for f, _ in found):
            close = abs(where - at) < 0.05
            found.append((float(np.average(where[close], weights=area[close])), float(near[i])))
    return sorted(found)


def understand(mid, normal, area):
    """The floor, the ceiling, how far the room is turned, and its outer walls."""
    flat = abs(normal[:, 2]) > 0.95
    levels = layers(mid[flat, 2], area[flat], 0.25)
    if not levels:
        raise SystemExit("No floor was found in this scan")
    floor = levels[0][0]
    above = [z for z, _ in layers(mid[flat, 2], area[flat], 0.1) if 2.0 < z - floor < 5]
    upright = (abs(normal[:, 2]) < 0.2) & (mid[:, 2] > floor + 0.2)
    if area[upright].sum() < 1:
        raise SystemExit("No walls were found in this scan")
    angle = np.arctan2(normal[upright, 1], normal[upright, 0])
    turn = math.atan2(np.sum(area[upright] * np.sin(4 * angle)), np.sum(area[upright] * np.cos(4 * angle))) / 4      # walls meet at right angles
    c, s = math.cos(-turn), math.sin(-turn)
    spin = np.array([[c, -s], [s, c]])
    at, facing = mid[:, :2] @ spin.T, normal[:, :2] @ spin.T
    walls, faint = [], []
    for axis in (0, 1):
        this = upright & (abs(facing[:, axis]) > 0.96)
        for least in (0.3, 0.2, 0.12, 0.07):      # a scan often shows one side of a room far better than the other
            found = [w for w, _ in layers(at[this, axis], area[this], least)]
            if found and found[-1] - found[0] > 1.2:
                break
        else:
            raise SystemExit("Two opposite walls are needed to measure a room, and this scan shows only one side. Scan again, or use a tape")
        walls.append(found)
        sides = [this & (facing[:, axis] * way > 0) for way in (1, -1)]      # a thin wall may be scanned from both rooms
        faint.append([[w for w, _ in layers(at[side, axis], area[side], 0.07)] for side in sides])
    return floor, above[-1] - floor if above else None, turn, walls, faint


def ink(name, colour):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    glow, end = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
    glow.inputs["Color"].default_value = (*colour, 1)
    t.links.new(glow.outputs[0], end.inputs["Surface"])
    return mat


def as_recorded(ob):
    """Show the colours the phone saw. Lighting a scan again would wash them out."""
    if not any(m and m.node_tree and any(n.type in ("BSDF_PRINCIPLED", "TEX_IMAGE") for n in m.node_tree.nodes) for m in ob.data.materials):
        paint = ob.data.color_attributes.active_color or next(iter(ob.data.color_attributes), None)
        mat = ink("Recorded paint", (0.6, 0.6, 0.6))
        t = mat.node_tree
        glow = next(n for n in t.nodes if n.type == "EMISSION")
        glow.name = "Recorded"
        if paint:      # .ply and some .obj files keep a colour per point
            read = t.nodes.new("ShaderNodeVertexColor")
            read.layer_name = paint.name
            t.links.new(read.outputs["Color"], glow.inputs["Color"])
        else:      # no colours at all: grey, darker where it faces away, to show the shape
            facing = t.nodes.new("ShaderNodeLayerWeight")
            shade = t.nodes.new("ShaderNodeMapRange")
            shade.inputs["To Min"].default_value, shade.inputs["To Max"].default_value = 0.75, 0.15
            t.links.new(facing.outputs["Facing"], shade.inputs["Value"])
            t.links.new(shade.outputs[0], glow.inputs["Color"])
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        return
    for mat in ob.data.materials:
        if not mat or not mat.node_tree or "Recorded" in mat.node_tree.nodes:
            continue
        t = mat.node_tree
        end = next((n for n in t.nodes if n.type == "OUTPUT_MATERIAL"), None)
        shader = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
        colour = shader.inputs["Base Color"] if shader else None
        if colour and colour.links:
            source = colour.links[0].from_socket
        else:      # some apps save "unlit" colours, which arrive without an ordinary surface
            source = next((n.outputs["Color"] for n in t.nodes if n.type == "TEX_IMAGE" and n.image), None)
        if end and (source or colour):
            glow = t.nodes.new("ShaderNodeEmission")
            glow.name = "Recorded"
            if source:
                t.links.new(source, glow.inputs["Color"])
            else:
                glow.inputs["Color"].default_value = colour.default_value
            t.links.new(glow.outputs[0], end.inputs["Surface"])


class Sheet:
    """A straight-on picture with a metre grid, whose lines and numbers are part of the scene."""

    def __init__(self, place, wide, high, start=(0, 0)):
        self.place, self.wide, self.high, self.start = place, wide, high, start      # `place` maps (across, up, nearer) to the room; `start` is the grid's first number
        self.made = []
        self.dark, self.pale = (bpy.data.materials.get(n) or ink(n, c) for n, c in (("Grid ink", (0.9, 0.12, 0.02)), ("Grid paper", (1, 1, 1))))

    def add(self, ob, mat):
        ob.data.materials.append(mat)
        bpy.context.scene.collection.objects.link(ob)
        self.made.append(ob)

    def line(self, a, b, half):
        ends = [(a[0] - half, a[1] - half), (b[0] + half, a[1] - half), (b[0] + half, b[1] + half), (a[0] - half, b[1] + half)]
        data = bpy.data.meshes.new("Line")
        data.from_pydata([self.place @ v for v in (Vector((x, y, 0)) for x, y in ends)], [], [(0, 1, 2, 3)])
        self.add(bpy.data.objects.new("Line", data), self.dark)

    def words(self, text, x, y, size):
        for mat, puff, lift in ((self.pale, 0.012, 0.001), (self.dark, 0.0, 0.002)):
            data = bpy.data.curves.new("Words", "FONT")
            data.body, data.size, data.align_x, data.align_y, data.offset = text, size, "CENTER", "CENTER", puff
            ob = bpy.data.objects.new("Words", data)
            ob.matrix_world = self.place @ Matrix.Translation((x, y, lift))
            self.add(ob, mat)

    def grid(self, mirrored):
        thin = max(self.wide, self.high) / 1400
        for i in range(int(self.wide * 2 + 1e-6) + 1):
            x = self.wide - i / 2 if mirrored else i / 2
            self.line((x, 0), (x, self.high), thin * (1 if i % 2 else 2.2))
            if i % 2 == 0:
                self.words(str(i // 2 + self.start[0]), x, -0.14, 0.17)
        for i in range(int(self.high * 2 + 1e-6) + 1):
            self.line((0, i / 2), (self.wide, i / 2), thin * (1 if i % 2 else 2.2))
            if i % 2 == 0:
                self.words(str(i // 2 + self.start[1]), -0.14, i / 2, 0.17)

    def shoot(self, title, path, pixels, reach):
        self.words(title, self.wide / 2, self.high + 0.14, 0.17)
        scene = bpy.context.scene
        data = bpy.data.cameras.new("Straight on")
        w, h = self.wide + 0.6, self.high + 0.6
        data.type, data.ortho_scale, data.clip_start, data.clip_end = "ORTHO", max(w, h), 0.01, reach + 0.05
        ob = bpy.data.objects.new("Straight on", data)
        ob.matrix_world = self.place @ Matrix.Translation((self.wide / 2, self.high / 2, 0.05))
        scene.collection.objects.link(ob)
        self.made.append(ob)
        scene.camera = ob
        r = scene.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = round(pixels * w / max(w, h)), round(pixels * h / max(w, h)), 100
        r.filepath, r.image_settings.file_format = str(path), "PNG"
        bpy.ops.render.render(write_still=True)
        for ob in self.made:
            bpy.data.objects.remove(ob)


def read_scan(args, out, held):
    obs = bring_in(args.source[0])
    note, source = out / "scan.json", args.source[0]
    plan = json.loads(note.read_text()).get("plan", {}) if args.part and note.exists() else {}      # the plan that --part was read off
    if plan and plan["scan"] != source.name:
        raise SystemExit(f"scan-plan.png shows {plan['scan']}, not {source.name}. Run scan without --part first")
    if args.turn is None:
        args.turn = plan.get("turn", 0)
    elif plan and (args.turn - plan["turn"]) % 360:
        raise SystemExit(f"scan-plan.png was made with --turn {plan['turn']}. Use the same, or make a new plan without --part first")
    floor, height, turn, walls, faint = understand(*(found := surfaces(obs)))
    if args.turn:
        turn += math.radians(args.turn)
        for _ in range(round(args.turn / 90) % 4):
            walls = [walls[1], [-w for w in reversed(walls[0])]]
            faint = [faint[1], [[-w for w in side] for side in reversed(faint[0])]]
    x0, x1, y0, y1 = walls[0][0], walls[0][-1], walls[1][0], walls[1][-1]
    corner = x0, y0
    before = plan.get("scale", [1, 1])      # the plan's grid may have been corrected by a tape
    if args.part:      # one room of an open floor, read off the plan; a wall close to what was read is used exactly
        typed = []

        def near(v, sides, edge):      # the face that looks into the room, or else the other
            found = next((min(ws, key=lambda w: abs(w - v)) for ws in sides if any(abs(w - v) < 0.2 for w in ws)), None)
            if found is None:
                typed.append(edge)
            return v if found is None else found
        left, right, bottom, top = (v / before[i // 2] + corner[i // 2] for i, v in enumerate(args.part))
        x0, x1 = near(left, faint[0], "left"), near(right, faint[0][::-1], "right")
        y0, y1 = near(bottom, faint[1], "bottom"), near(top, faint[1][::-1], "top")
        if x1 - x0 < 0.5 or y1 - y0 < 0.5:
            raise SystemExit("--part needs four numbers from the plan: left, right, bottom, top")
    size = [x1 - x0, y1 - y0]
    fixes = [tape / found if tape else None for tape, found in zip((args.tape_width, args.tape_depth), size)]
    known = [f for f in fixes if f]
    if known and (max(abs(f - 1) for f in known) > 0.15 or max(known) - min(known) > 0.04):
        raise SystemExit(f"The tape and the scan do not agree: the scan shows {size[0]:.2f} by {size[1]:.2f} m between these walls. "
                         "Was the same distance measured? Look at scan-plan.png from a run without --tape")
    usual = sum(known) / len(known) if known else 1.0
    sx, sy = (f or usual for f in fixes)      # what was measured comes out exactly as measured
    move = Matrix.Diagonal((sx, sy, usual, 1)) @ Matrix.Translation((-x0, -y0, -floor)) @ Matrix.Rotation(-turn, 4, "Z")
    for ob in obs:
        as_recorded(ob)
        if ob.parent is None or ob.parent not in obs:
            ob.matrix_world = move @ ob.matrix_world
    bpy.context.view_layer.update()
    w, d = size[0] * sx, size[1] * sy
    h = height * usual if height else None
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces = "CYCLES", 8, False, 0
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("Paper")
    scene.world.color = (0.6, 0.6, 0.6)
    top = min(1.9, (h or 2.4) - 0.3)
    # Without --part the whole scan is shown, so that a wall that was missed can still be seen.
    ends = [(0, w), (0, d)]
    if not args.part:
        placed = np.array(move)
        reach = [np.quantile(found[0] @ placed[k, :3] + placed[k, 3], (0.001, 0.999)) for k in (0, 1)]      # without a few stray points
        ends = [(math.floor(min(0, max(a, -20)) + 0.15), max(e, min(b, 30))) for (a, b), (_, e) in zip(reach, ends)]
    plan_file = out / ("scan-part.png" if args.part else "scan-plan.png")
    over = Sheet(Matrix.Translation((ends[0][0], ends[1][0], top)), ends[0][1] - ends[0][0], ends[1][1] - ends[1][0], (ends[0][0], ends[1][0]))
    over.grid(False)
    over.shoot("from above, x to the right and y up, in metres", plan_file, 1100, top + 0.3)
    tall, parts = h or 2.6, []
    for name, wide, place, mirrored in (      # each seen from inside the room; numbers count as `from` and `to` do in the room file
            ("north wall", w, Matrix(((1, 0, 0, 0), (0, 0, -1, d - 0.5), (0, 1, 0, 0), (0, 0, 0, 1))), False),
            ("east wall", d, Matrix(((0, 0, -1, w - 0.5), (-1, 0, 0, d), (0, 1, 0, 0), (0, 0, 0, 1))), True),
            ("south wall", w, Matrix(((-1, 0, 0, w), (0, 0, 1, 0.5), (0, 1, 0, 0), (0, 0, 0, 1))), True),
            ("west wall", d, Matrix(((0, 0, 1, 0.5), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))), False)):
        view = Sheet(place, wide, tall)
        view.grid(mirrored)
        parts.append(held / f"{name}.png")
        view.shoot(name, parts[-1], min(WIDE, 420 * max(1, (wide + 0.6) / (tall + 0.6))), 1.0)      # drawn as large as it is shown
    collage([picture(f, 420) for f in parts], out / "scan-walls.png")
    shown = lambda v, k: round((v - (x0, y0)[k]) * (sx, sy)[k], 2)
    inner = [[shown(v, k) for v in walls[k] if a + 0.1 < v < b - 0.1] for k, a, b in ((0, x0, x1), (1, y0, y1))]
    outer = [[]] * 2 if args.part else [sorted({shown(v, k) for side in faint[k] for v in side if v < a - 0.1 or v > b + 0.1}) for k, a, b in ((0, x0, x1), (1, y0, y1))]
    note.write_text(json.dumps({"size": [round(w, 2), round(d, 2), round(h, 2) if h else None], "tape_checked": [n for n, v in (("width", args.tape_width), ("depth", args.tape_depth)) if v],
                                "scale": [round(v, 4) for v in (sx, sy, usual)], "plan": plan if args.part else {"scan": source.name, "turn": args.turn, "scale": [sx, sy]}, "turned": round(math.degrees(turn), 1),
                                "other_upright_surfaces": {"x": inner[0], "y": inner[1]}, "fainter_beyond": {"x": outer[0], "y": outer[1]}}, indent=1) + "\n")
    say(f"{w:.2f} by {d:.2f} m between the {'chosen' if args.part else 'outermost clear'} walls, {f'{h:.2f} m high' if h else 'ceiling not in the scan'}"
        + (f", corrected by {(usual - 1) * 100:+.1f}% from the tape." if known else ". Not checked with a tape yet: --tape-width or --tape-depth."))
    if len(known) == 2 and abs(known[0] - known[1]) > 0.01:
        say(f"The two tape sizes differ by {abs(known[0] - known[1]) * 100:.1f}% in scale. Measure again if that matters.")
    if args.part and typed:
        say("No wall was found near", ", ".join(typed) + ", so your number was used as it is.")
    if any(outer):
        say("CHECK: fainter surfaces lie further out and may be the real walls: x", outer[0] or "none", "y", outer[1] or "none")
    if any(inner):
        say("Other large upright surfaces, perhaps inner walls or furniture: x", inner[0] or "none", "y", inner[1] or "none")
    say("Look at", plan_file, "and scan-walls.png" + ("" if args.part else ". For one room of these, read --part off this plan"))


# --- photos -------------------------------------------------------------------------------------------------------------

def orientation(path):
    """How a photo must be turned. Phones store most of them sideways and say so in a note that Blender does not read."""
    data = path.read_bytes()[:262144]
    if data[:2] != b"\xff\xd8":
        return 1
    at = 2
    while at + 4 <= len(data) and data[at] == 0xFF:
        kind, size = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
        if kind == 0xE1 and data[at + 4:at + 10] == b"Exif\0\0":
            tiff = data[at + 10:at + 2 + size]
            end = "<" if tiff[:2] == b"II" else ">"
            try:
                first = struct.unpack(end + "I", tiff[4:8])[0]
                for i in range(struct.unpack(end + "H", tiff[first:first + 2])[0]):
                    row = tiff[first + 2 + i * 12:first + 14 + i * 12]
                    if struct.unpack(end + "H", row[:2])[0] == 0x0112:
                        return struct.unpack(end + "H", row[8:10])[0]
            except struct.error:
                return 1
        if kind == 0xDA:
            break
        at += 2 + size
    return 1


def picture(path, tall):
    """A picture the right way up, `tall` pixels high, as rows of red, green and blue."""
    image, way = bpy.data.images.load(str(path)), orientation(path)
    w, h = image.size
    if not w:
        raise SystemExit(f"{path.name} could not be read as a picture")
    k = min(tall / (w if way >= 5 else h), WIDE / (h if way >= 5 else w))
    image.scale(max(1, round(w * k)), max(1, round(h * k)))
    w, h = image.size
    data = np.empty(w * h * image.channels, np.float32)
    image.pixels.foreach_get(data)
    data = data.reshape(h, w, -1)
    bpy.data.images.remove(image)
    data = np.repeat(data[..., :1], 3, 2) if data.shape[2] < 3 else data[..., :3]
    return ORIENT.get(way, lambda a: a)(data)


def collage(pictures, path):
    """Rows of pictures, filled from the left like words on a page."""
    rows, gap = [[]], 6
    for p in pictures:
        if rows[-1] and sum(q.shape[1] + gap for q in rows[-1]) + p.shape[1] > WIDE:
            rows.append([])
        rows[-1].append(p)
    wide = max(sum(p.shape[1] + gap for p in r) - gap for r in rows)
    sheet, y = np.full((sum(max(p.shape[0] for p in r) + gap for r in rows) - gap, wide, 4), 1, np.float32), 0
    for r in reversed(rows):
        x, tall = 0, max(p.shape[0] for p in r)
        for p in r:
            sheet[y + tall - p.shape[0]:y + tall, x:x + p.shape[1], :3] = p
            x += p.shape[1] + gap
        y += tall + gap
    image = bpy.data.images.new("Sheet", sheet.shape[1], sheet.shape[0])
    image.pixels.foreach_set(sheet.ravel())
    image.filepath_raw, image.file_format = str(path), "JPEG" if path.suffix == ".jpg" else "PNG"
    image.save()


def moments(path, tall, count, held):
    """`count` pictures spread over a video. Of three frames around each moment the sharpest is kept: a hand-held phone blurs many."""
    scene = bpy.data.scenes.new(path.stem)
    strips = scene.sequence_editor_create().strips
    film = strips.new_movie(name="Film", filepath=str(path), channel=1, frame_start=1)
    if not film.elements or not film.elements[0].orig_width or film.frame_final_duration < 1:
        raise SystemExit(f"{path.name} could not be read as a video")
    w, h, length = film.elements[0].orig_width, film.elements[0].orig_height, film.frame_final_duration
    k = min(tall / h, WIDE / w)
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_sequencer = round(w * k), round(h * k), 100, True
    film.transform.scale_x = film.transform.scale_y = k
    scene.view_settings.view_transform, scene.render.engine = "Standard", "CYCLES"
    film.colorspace_settings.name = scene.sequencer_colorspace_settings.name = "sRGB"      # phones film in HDR, which clips to white if taken literally
    r.image_settings.file_format, r.filepath = "PNG", str(held / "moment.png")
    bpy.context.window.scene = scene
    kept = []
    for i in range(count):
        best, sharp = None, -1
        for nudge in (0, 0.12, 0.24):
            scene.frame_set(1 + min(length - 1, int(length * (i + 0.4 + nudge) / count)))
            bpy.ops.render.render(write_still=True)
            made = picture(held / "moment.png", tall)
            edges = float(np.abs(np.diff(made.mean(2), axis=1)).mean())
            if edges > sharp:
                best, sharp = made, edges
        kept.append(best)
    return kept


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step")
    parser.add_argument("out", type=Path)
    parser.add_argument("held", type=Path)      # an empty folder for working files
    parser.add_argument("source", type=Path, nargs="+")
    parser.add_argument("--tape-width", type=float)
    parser.add_argument("--tape-depth", type=float)
    parser.add_argument("--each", type=int, default=6)
    parser.add_argument("--part", type=float, nargs=4)
    parser.add_argument("--turn", type=int, default=None)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    if args.step == "scan":
        read_scan(args, args.out, args.held)
    else:
        films = [f for f in args.source if f.suffix.lower() in (".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm")]
        tall = 330 if len(args.source) + len(films) * (args.each - 1) > 9 else 480
        shown = []
        for f in args.source:
            if f not in films:
                try:
                    shown.append(picture(f, tall))
                except (SystemExit, RuntimeError):
                    say(f"{f.name} could not be read and was left out")
        for f in films:
            try:
                shown += moments(f, tall, args.each, args.held)
            except (SystemExit, RuntimeError):
                say(f"{f.name} could not be read and was left out")
        if not shown:
            raise SystemExit("None of these files could be read")
        collage(shown, args.out / "look.jpg")


main()
