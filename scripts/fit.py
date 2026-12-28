"""The floor is lava: does every piece stand where it should, at its real size? Plain Python, takes well under a second."""

import json
import math
from pathlib import Path

WALLS = ("south", "north", "west", "east")
TOUCH = 0.005      # pieces may overlap by this much before it counts: measuring is not better than this
BODY = 0.30        # half the width a person needs to walk past
FLAT = 0.03        # anything lower than this can be walked and stood on: rugs, mats


def load(path):
    path = Path(path)
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        raise SystemExit(f"There is no room file at {path}")
    except json.JSONDecodeError as e:
        raise SystemExit(f"{path} is not valid JSON: {e}")
    wrong = shape_errors(data)
    if wrong:
        raise SystemExit("\n".join([f"{path} needs fixing:"] + [f"- {w}" for w in wrong]))
    return data


def numbers(value, count):
    return isinstance(value, list) and len(value) == count and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)


def shape_errors(data):
    if not isinstance(data, dict) or not isinstance(data.get("room"), dict):
        return ['"room" is missing']
    wrong, room = [], data["room"]
    if not numbers(room.get("size"), 3) or min(room["size"]) <= 0:
        return ["room.size must be [width, depth, height] in metres"]
    for i, o in enumerate(room.get("openings", [])):
        if o.get("wall") not in WALLS or o.get("kind") not in ("window", "door"):
            wrong.append(f"opening {i + 1}: wall must be one of {', '.join(WALLS)} and kind must be window or door")
        elif not numbers([o.get("from"), o.get("to"), o.get("head")], 3):
            wrong.append(f"opening {i + 1}: from, to and head are needed, in metres")
        else:
            length = room["size"][0 if o["wall"] in ("south", "north") else 1]
            if not (0 <= o["from"] < o["to"] <= length and o.get("sill", 0) < o["head"] <= room["size"][2]):
                wrong.append(f"opening {i + 1}: does not fit in the {o['wall']} wall")
    seen = set()
    for i, p in enumerate(data.get("pieces", [])):
        name = p.get("id")
        if not isinstance(name, str) or not name or name in seen:
            wrong.append(f"piece {i + 1}: needs its own id")
            continue
        seen.add(name)
        if not numbers(p.get("size"), 3) or min(p["size"]) <= 0:
            wrong.append(f"{name}: size must be [width, depth, height] in metres")
        if not numbers(p.get("at"), 2):
            wrong.append(f"{name}: at must be [x, y], the middle of its footprint")
        if p.get("measured") not in ("exact", "estimated"):
            wrong.append(f'{name}: say whether its size is "exact" or "estimated" in "measured"')
    for p in data.get("pieces", []):
        if p.get("on", "floor") not in seen | {"floor", "wall"} or p.get("on") == p.get("id"):
            wrong.append(f"{p.get('id')}: stands on {p.get('on')!r}, which is not a piece")
    return wrong


def corners(p):
    w, d, _ = p["size"]
    a = math.radians(p.get("turn", 0))
    return [(p["at"][0] + x * math.cos(a) - y * math.sin(a), p["at"][1] + x * math.sin(a) + y * math.cos(a))
            for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def base(p, pieces, above=()):
    """Height of a piece's underside."""
    if p.get("on", "floor") == "wall":
        return p.get("hang", 0)
    if p.get("on", "floor") == "floor":
        return 0.0
    if p["id"] in above:
        raise SystemExit(f"{p['id']}: these pieces stand on each other in a circle")
    under = next(q for q in pieces if q["id"] == p["on"])
    return base(under, pieces, (*above, p["id"])) + under["size"][2]


def depth(a, b):
    """How far two footprints overlap, in metres; 0 or less when they are apart."""
    least = math.inf
    for shape in (a, b):
        for i in range(2):
            ex, ey = shape[i + 1][0] - shape[i][0], shape[i + 1][1] - shape[i][1]
            n = math.hypot(ex, ey)
            pa, pb = ([(x * -ey + y * ex) / n for x, y in s] for s in (a, b))
            least = min(least, min(max(pa), max(pb)) - max(min(pa), min(pb)))
    return least


def distance(x, y, p):
    a = math.radians(-p.get("turn", 0))
    dx, dy = x - p["at"][0], y - p["at"][1]
    lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
    return math.hypot(max(abs(lx) - p["size"][0] / 2, 0), max(abs(ly) - p["size"][1] / 2, 0))


def in_front(o, size, gap):
    mid = (o["from"] + o["to"]) / 2
    return {"south": (mid, gap), "north": (mid, size[1] - gap), "west": (gap, mid), "east": (size[0] - gap, mid)}[o["wall"]]


def reached(room, blocks, step=0.05):
    """Every spot a person can walk to from the first door."""
    doors = [o for o in room.get("openings", []) if o["kind"] == "door"]
    if not doors:
        return None, []
    nx, ny = int(room["size"][0] / step) + 1, int(room["size"][1] / step) + 1
    near = BODY - 1e-6
    free = {(i, j) for i in range(nx) for j in range(ny)
            if near <= i * step <= room["size"][0] - near and near <= j * step <= room["size"][1] - near
            and all(distance(i * step, j * step, p) >= near for p in blocks)}
    spots = []
    for o in doors:
        x, y = in_front(o, room["size"], BODY + step)
        spots.append(min(free, key=lambda c: math.hypot(c[0] * step - x, c[1] * step - y), default=None))
        if spots[-1] is None or math.hypot(spots[-1][0] * step - x, spots[-1][1] * step - y) > 0.25:
            spots[-1] = None
    seen, queue = set(), [spots[0]] if spots[0] else []
    seen.update(queue)
    while queue:
        i, j = queue.pop()
        for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if c in free and c not in seen:
                seen.add(c)
                queue.append(c)
    return {(i * step, j * step) for i, j in seen}, [s is not None and s in seen for s in spots]


def check(data):
    """(problems, warnings), each a list of sentences."""
    room, pieces = data["room"], data.get("pieces", [])
    w, d, h = room["size"]
    problems, warnings = [], []
    shapes = {p["id"]: corners(p) for p in pieces}
    low = {p["id"]: base(p, pieces) for p in pieces}
    for p in pieces:
        name, shape, z = p["id"], shapes[p["id"]], low[p["id"]]
        out = max(max(-x, x - w, -y, y - d) for x, y in shape)
        if out > TOUCH:
            problems.append(f"{name} goes {out * 100:.0f} cm through a wall")
        if z + p["size"][2] > h + TOUCH:
            problems.append(f"{name} is {(z + p['size'][2] - h) * 100:.0f} cm too tall for the ceiling")
        on = p.get("on", "floor")
        if on == "wall":
            gap = min(min(x, w - x, y, d - y) for x, y in shape)
            if gap > 0.03:
                problems.append(f"{name} should hang on a wall but is {gap * 100:.0f} cm away from it")
            for o in room.get("openings", []):
                along = [x if o["wall"] in ("south", "north") else y for x, y in shape]
                near = {"south": min(y for _, y in shape), "north": d - max(y for _, y in shape),
                        "west": min(x for x, _ in shape), "east": w - max(x for x, _ in shape)}[o["wall"]]
                if near < 0.03 and min(max(along), o["to"]) - max(min(along), o["from"]) > TOUCH and min(z + p["size"][2], o["head"]) - max(z, o.get("sill", 0)) > TOUCH:
                    problems.append(f"{name} hangs over the {o['kind']} in the {o['wall']} wall")
        elif on != "floor":
            under = next(q for q in pieces if q["id"] == on)
            over = max(distance(x, y, under) for x, y in shape)
            if under["size"][2] > FLAT and over > 0.02:
                problems.append(f"{name} sticks out {over * 100:.0f} cm beyond {on}, which it stands on")
        if p["measured"] == "estimated":
            warnings.append(f"{name}: its size is estimated")
    solid = [p for p in pieces if p["size"][2] > FLAT]
    for i, a in enumerate(solid):
        for b in solid[i + 1:]:
            tall = min(low[a["id"]] + a["size"][2], low[b["id"]] + b["size"][2]) - max(low[a["id"]], low[b["id"]])
            over = depth(shapes[a["id"]], shapes[b["id"]])
            if tall > TOUCH and over > TOUCH and b["id"] not in a.get("under", []) and a["id"] not in b.get("under", []):
                problems.append(f"{a['id']} and {b['id']} overlap by {over * 100:.0f} cm")
    blocks = [p for p in solid if low[p["id"]] < 1.9 and p.get("on") != "wall"]
    spots, doors = reached(room, blocks)
    if spots is None:
        warnings.append("no door is listed, so the walking routes were not checked")
    else:
        names = [f"the door in the {o['wall']} wall" for o in room["openings"] if o["kind"] == "door"]
        for name, ok in zip(names, doors):
            if not ok:
                problems.append(f"{name} is blocked or cannot be reached: a person needs {BODY * 200:.0f} cm")
        if doors and doors[0]:
            for p in blocks:
                if p.get("on", "floor") == "floor" and p.get("reach", True) and not any(distance(x, y, p) <= BODY + 0.1 for x, y in spots):
                    problems.append(f"{p['id']} cannot be walked up to")
    return problems, warnings
