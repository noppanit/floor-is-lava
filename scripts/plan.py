"""The floor plan as an SVG picture: free, instant, and enough to talk about a layout before anything is modelled."""

from html import escape

import fit

SCALE, EDGE, WALL = 110, 60, 10      # pixels per metre, margin, wall thickness
INK, LAVA = "#3a332c", "#e2572b"


def draw(data, problems=()):
    w, d, _ = data["room"]["size"]
    X, Y = (lambda x: round(EDGE + x * SCALE, 1)), (lambda y: round(EDGE + (d - y) * SCALE, 1))      # north is up
    wide, high = w * SCALE + 2 * EDGE, d * SCALE + 2 * EDGE
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide:.0f} {high:.0f}" font-family="system-ui, sans-serif" font-size="13" fill="{INK}">',
           f'<title>Floor plan, {w:g} by {d:g} m</title><rect width="100%" height="100%" fill="#faf7f1"/>',
           f'<rect x="{EDGE - WALL / 2}" y="{EDGE - WALL / 2}" width="{w * SCALE + WALL:.1f}" height="{d * SCALE + WALL:.1f}" fill="#efe5d3" stroke="{INK}" stroke-width="{WALL}"/>']
    for o in data["room"].get("openings", []):
        a, b = o["from"], o["to"]
        half = WALL / 2 / SCALE
        ends = {"south": (a, -half, b, -half), "north": (a, d + half, b, d + half), "west": (-half, a, -half, b), "east": (w + half, a, w + half, b)}[o["wall"]]
        line = f'x1="{X(ends[0])}" y1="{Y(ends[1])}" x2="{X(ends[2])}" y2="{Y(ends[3])}"'
        stuck = o["kind"] == "door" and any(f"the door in the {o['wall']} wall" in words and "blocked" in words for words in problems)
        out.append(f'<line {line} stroke="{LAVA if stuck else "#9cc4dc" if o["kind"] == "window" else "#faf7f1"}" stroke-width="{WALL - 3}"/>')
    pieces = data.get("pieces", [])
    for p in sorted(pieces, key=lambda p: fit.base(p, pieces) + p["size"][2]):
        bad = any(p["id"] in words.replace(":", " ").split() for words in problems)
        flat = p["size"][2] <= fit.FLAT
        points = " ".join(f"{X(x)},{Y(y)}" for x, y in fit.corners(p))
        out.append(f'<polygon points="{points}" fill="{LAVA if bad else "#e3d6bf" if flat else "#fffdf8"}" fill-opacity="{0.55 if bad else 1}" stroke="{LAVA if bad else INK}" stroke-width="{1 if flat else 1.6}"/>')
        front = fit.corners(p)[:2]
        if not flat and p.get("on") != "wall":
            out.append(f'<line x1="{X(front[0][0])}" y1="{Y(front[0][1])}" x2="{X(front[1][0])}" y2="{Y(front[1][1])}" stroke="{LAVA if bad else INK}" stroke-width="4"/>')
    for p in pieces:
        x, y = p["at"]
        if p["size"][2] <= fit.FLAT:      # its middle is usually under a table
            y = min(c[1] for c in fit.corners(p)) + 0.12
        if p.get("on") == "wall":      # named outside the wall it hangs on, clear of what stands below it
            gap, dx, dy = min((x, -1, 0), (w - x, 1, 0), (y, 0, -1), (d - y, 0, 1))
            x, y = x + dx * 0.3, y + dy * 0.22
        mark = "" if p["measured"] == "exact" else " (est.)"
        side = min(p["size"][:2]) * SCALE < 24 and p.get("on") != "wall" and x < 0.6
        anchor = f'text-anchor="{"start" if side else "middle"}"'
        out.append(f'<text x="{X(x + (0.3 if side else 0))}" y="{Y(y) + 4}" {anchor} stroke="#faf7f1" stroke-width="3" paint-order="stroke">{escape(p["id"])}{mark}</text>')
    out.append(f'<text x="{X(w / 2)}" y="{high - 22:.0f}" text-anchor="middle">{w:g} m</text>'
               f'<text x="22" y="{Y(d / 2)}" text-anchor="middle" transform="rotate(-90 22 {Y(d / 2)})">{d:g} m</text></svg>')
    return "\n".join(out) + "\n"
