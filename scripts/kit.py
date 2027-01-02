"""Shapes and materials for furniture. A model file imports what it needs: from kit import box, wood

Local axes: the middle of the footprint is (0, 0), the floor is z = 0 and the FRONT faces -y. Sizes are in metres.
"""

import math

import bpy


def finish(ob, mat, bevel, segments=3):
    ob.data.materials.append(mat)
    if bevel:
        mod = ob.modifiers.new("Edge", "BEVEL")      # nothing real has a perfectly sharp edge: this is what catches light
        mod.width, mod.segments, mod.limit_method, mod.angle_limit = bevel, segments, "ANGLE", math.radians(40)
        mod.harden_normals = True
    for face in ob.data.polygons:
        face.use_smooth = True
    return ob


def mesh(name, verts, faces, mat, bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.validate()
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return finish(ob, mat, bevel)


def box(name, size, at, mat, bevel=0.003):
    """`at` is the middle of the UNDERSIDE."""
    (w, d, h), (x, y, z) = size, at
    verts = [(x + sx * w / 2, y + sy * d / 2, z + sz * h) for sz in (0, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ob = mesh(name, verts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, min(bevel, min(size) * 0.45))
    if not bevel:
        for face in ob.data.polygons:
            face.use_smooth = False      # smooth shading on a plain box bends the light across its flat sides
    return ob


def lathe(name, profile, at, mat, around=64):
    """A turned shape. `profile` is [(radius, height), ...] from bottom to top."""
    verts = [(at[0] + r * math.cos(i * math.tau / around), at[1] + r * math.sin(i * math.tau / around), at[2] + z) for r, z in profile for i in range(around)]
    faces = [(k * around + i, k * around + (i + 1) % around, (k + 1) * around + (i + 1) % around, (k + 1) * around + i) for k in range(len(profile) - 1) for i in range(around)]
    faces += [tuple(reversed(range(around))), tuple(range((len(profile) - 1) * around, len(profile) * around))]
    ob = mesh(name, verts, faces, mat)
    ob.data.set_sharp_from_angle(angle=math.radians(35))
    return ob


def cylinder(name, radius, height, at, mat, edge=0.003):
    e = min(edge, radius * 0.4, height * 0.4)
    ring = [(e * (1 - math.cos(t * math.pi / 8)), e * (1 - math.sin(t * math.pi / 8))) for t in range(5)]     # (inwards, down)
    return lathe(name, [(radius - e + e * math.sin(t * math.pi / 8), e * (1 - math.cos(t * math.pi / 8))) for t in range(5)]
                 + [(radius - i, height - d) for i, d in ring], at, mat)


def cushion(name, size, at, mat, puff=0.035, cells=28):
    """An upholstered block: rounded edges and a crown, exactly `size` over all."""
    w, d, h = (s / 2 for s in size)
    r = min(0.055, w * 0.9, d * 0.9, h * 0.9)
    verts, faces, index = [], [], {}
    lines = [-1 + 2 * i / cells for i in range(cells + 1)]

    def vertex(p):
        key = tuple(round(v, 6) for v in p)
        if key not in index:
            x, y, z = p[0] * w, p[1] * d, p[2] * h
            inner = [max(-(s - r), min(s - r, v)) for s, v in ((w, x), (d, y), (h, z))]
            out = [x - inner[0], y - inner[1], z - inner[2]]
            n = math.sqrt(sum(v * v for v in out)) or 1
            q = [i + o / n * r for i, o in zip(inner, out)]
            sag = puff * (1 - (1 - p[0] ** 2) * (1 - p[1] ** 2))      # highest in the middle, lower at the seams
            if q[2] > 0:
                q[2] -= sag * q[2] / h
            index[key] = len(verts)
            verts.append((at[0] + q[0], at[1] + q[1], at[2] + h + q[2]))
        return index[key]

    for axis in range(3):
        for side in (-1, 1):
            for i in range(cells):
                for j in range(cells):
                    quad = []
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        p = [0, 0, 0]
                        p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3] = side, lines[a], lines[b]
                        quad.append(vertex(p))
                    faces.append(tuple(quad if side > 0 else reversed(quad)))
    return mesh(name, verts, faces, mat)


def rgb(colour):
    if not isinstance(colour, str):
        return (*colour[:3], 1)
    c = [int(colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return (*(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c), 1)


def material(kind, colour, roughness, **more):
    """One shader per look, shared by everything that uses it. `more` sets other Principled inputs by name."""
    name = f"{kind} {colour} {roughness} {sorted(more.items())}"
    found = bpy.data.materials.get(name[:60])
    if found:
        return found
    mat = bpy.data.materials.new(name[:60])
    mat.use_nodes = True
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = rgb(colour), roughness
    for key, value in more.items():
        shader.inputs[key].default_value = value
    return mat


def textured(mat, colour, scale, stretch=(1, 1, 1), contrast=0.35, bump=0.0, detail=6, kind="ShaderNodeTexNoise", fine=0.5):
    """Vary colour, roughness and height together, in metres, so that scale is right whatever the object's size."""
    t = mat.node_tree
    if any(n.name == "Pattern" for n in t.nodes):
        return mat
    shader = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    where, move = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapping")
    move.inputs["Scale"].default_value = stretch
    pattern = t.nodes.new(kind)
    pattern.name = "Pattern"
    pattern.inputs["Scale"].default_value = scale
    if "Detail" in pattern.inputs:
        pattern.inputs["Detail"].default_value, pattern.inputs["Roughness"].default_value = detail, fine      # `fine`: how strong the smallest marks are
    ramp, base = t.nodes.new("ShaderNodeValToRGB"), rgb(colour)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.7
    ramp.color_ramp.elements[0].color = (*(v * (1 - contrast) for v in base[:3]), 1)
    ramp.color_ramp.elements[1].color = (*(min(1, v * (1 + contrast * 0.6)) for v in base[:3]), 1)
    value = pattern.outputs["Fac"] if "Fac" in pattern.outputs else pattern.outputs["Distance"]
    t.links.new(where.outputs["Object"], move.inputs["Vector"])
    t.links.new(move.outputs["Vector"], pattern.inputs["Vector"])
    t.links.new(value, ramp.inputs["Fac"])
    t.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    if bump:
        height = t.nodes.new("ShaderNodeBump")
        height.inputs["Distance"].default_value = bump
        t.links.new(value, height.inputs["Height"])
        t.links.new(height.outputs["Normal"], shader.inputs["Normal"])
    return mat


def wood(colour="#7a4e2c", along="x", roughness=0.42):
    stretch = {"x": (0.06, 1, 1), "y": (1, 0.06, 1), "z": (1, 1, 0.06)}[along]
    return textured(material("Wood " + along, colour, roughness), colour, 38, stretch, 0.42, 0.0004, detail=9, fine=0.68)       # pores as well as broad streaks, or close up it looks smeared


def fabric(colour="#8c7a66", weave=0.0022):
    return textured(material("Fabric", colour, 0.95, **{"Sheen Weight": 0.25, "Sheen Roughness": 0.5}), colour, 1 / weave, contrast=0.22, bump=0.0006, detail=2)


def stone(colour="#d9d3c7", roughness=0.25):
    return textured(material("Stone", colour, roughness), colour, 5, contrast=0.16, detail=10)


def metal(colour="#b08d57", roughness=0.3):
    return material("Metal", colour, roughness, Metallic=1.0)


def paint(colour="#ffffff", roughness=0.6):
    return textured(material("Paint", colour, roughness), colour, 260, contrast=0.02, bump=0.0002)


def glow(colour="#ffe2b8", strength=3.0):
    mat = material("Glow", colour, 0.8, **{"Emission Strength": strength})
    next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"].default_value = rgb(colour)
    return mat
