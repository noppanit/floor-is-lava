#!/usr/bin/env python3
"""One command for every step. It says little on purpose: whatever it prints, an AI agent pays to read.

    lava.py new     my-room --size 5.2 4.4 2.6     start a room: width, depth and height in metres
    lava.py scan    my-room --from scan.glb        reads a phone's 3D scan: size, plan and walls (add --tape-width 5.21 to correct it)
    lava.py look    my-room --from photos/ a.mov   puts photos and moments from videos on one sheet
    lava.py plan    room.json     draws the floor plan, with anything wrong in orange (no Blender)
    lava.py check   room.json     does everything fit? (under a second, no Blender)
    lava.py models  room.json     are the 3D models the size you wrote down, and do they touch the floor?
    lava.py preview room.json     one rough sheet with every camera
    lava.py stills  room.json     the finished pictures; carries on where it stopped
    lava.py walk    room.json     bakes the light and writes a page you can walk around in
    lava.py view    room.json     serves that page on this computer
"""

import argparse
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit
import plan


def blender():
    for found in (os.environ.get("BLENDER"), shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender"):
        if found and Path(found).exists():
            return found
    raise SystemExit("Blender was not found. Install it from blender.org, or put its path in the BLENDER variable.")


def start(folder, size):
    taken = [name for name in ("room.json", "status.md", "models") if (folder / name).exists()]
    if taken or (folder.exists() and not folder.is_dir()):
        raise SystemExit(f"{folder} already has {', '.join(taken) or 'a file by that name'}, so nothing was changed")
    if not size:
        raise SystemExit("Give the room's size: --size width depth height, in metres")
    w, d, h = size
    room = {"room": {"size": size, "floor": "oak", "walls": "#ece7de", "openings": []}, "sun": {"azimuth": 135, "height": 30}, "pieces": [],
            "cameras": [{"name": "room", "from": [round(w * 0.15, 2), round(d * 0.1, 2), 1.4], "to": [round(w * 0.6, 2), round(d * 0.85, 2), 0.9], "lens": 24}]}
    wrong = fit.shape_errors(room)
    if wrong:
        raise SystemExit("\n".join(wrong))
    (folder / "models").mkdir(parents=True)
    (folder / "room.json").write_text(json.dumps(room, indent=2) + "\n")
    (folder / "status.md").write_text("# Status\n\n- Done: room size entered.\n- Decided: nothing yet.\n- Next: add doors, windows and pieces to room.json, then run check.\n")
    print(f"Started {folder / 'room.json'}. Next: add its doors, windows and pieces.")


PHOTOS, VIDEOS, CONVERT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}, {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm"}, {".heic", ".heif"}
MOST = 24      # pictures on a sheet: more are too small to read


def run(script, log, *args):
    """Run Blender quietly. Prints only what matters; the rest goes to the log."""
    with log.open("w") as f:
        code = subprocess.run([blender(), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(HERE / script),
                               "--", *map(str, args)], stdout=f, stderr=subprocess.STDOUT).returncode
    lines = log.read_text(errors="replace").splitlines()
    said = [l[6:] for l in lines if l.startswith("LAVA: ")]
    if said:
        print(*said, sep="\n")
    if code:
        wrong = [l for l in lines if re.match(r"(\w+\.)*\w*(Error|Exception)\b", l)][-2:]      # Python's own last word, not the many warnings
        print("FAILED:", *(wrong or lines[-1:]), f"Full log: {log}", sep="\n")
        raise SystemExit(1)


def private(out):
    """A folder for pictures of someone's home, which git will not pick up."""
    out.mkdir(parents=True, exist_ok=True)
    if not (out / ".gitignore").exists():
        (out / ".gitignore").write_text("*\n")


def scan(args, out):
    if not args.source or len(args.source) != 1 or not args.source[0].is_file():
        raise SystemExit("Name one scan file: --from scan.glb")
    if (args.turn or 0) % 90:
        raise SystemExit("--turn must be 90, 180 or 270")
    private(out)
    more = ["--part", *args.part] if args.part else []
    more += [v for name in ("tape_width", "tape_depth", "turn") if getattr(args, name) is not None for v in (f"--{name.replace('_', '-')}", getattr(args, name))]
    with tempfile.TemporaryDirectory(dir=out) as held:
        run("capture.py", out / "scan.log", "scan", out, held, args.source[0].resolve(), *more)


def look(args, out):
    files = sorted(f for s in args.source or [] for f in (s.rglob("*") if s.is_dir() else [s]) if not f.name.startswith(".") and out not in f.resolve().parents)      # not its own earlier sheet
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        raise SystemExit(f"Not found: {', '.join(missing)}")
    films = [f for f in files if f.suffix.lower() in VIDEOS]
    stills = [f for f in files if f.suffix.lower() in PHOTOS | CONVERT]
    if not films and not stills:
        raise SystemExit("Name some photos, videos or a folder of them: --from photos/")
    films_shown = films[:MOST // 2 if stills else MOST]
    room = MOST - min(len(films_shown) * 6, MOST // 2 if stills else MOST)
    n = min(room, len(stills))
    kept = [stills[i * len(stills) // n] for i in range(n)]      # spread evenly over the visit
    each = min((MOST - n) // len(films_shown), 12) if films_shown else 0
    private(out)
    with tempfile.TemporaryDirectory(dir=out) as held:
        held, shown = Path(held), []
        for i, f in enumerate(kept):
            if f.suffix.lower() in CONVERT:
                if not shutil.which("sips"):
                    raise SystemExit(f"{f.name}: save .heic photos as .jpg first")
                made = held / f"{f.stem}-{i}.jpg"
                subprocess.run(["sips", "-s", "format", "jpeg", str(f), "--out", str(made)], capture_output=True)
                f = made if made.exists() else f
            shown.append(f.resolve())
        run("capture.py", out / "look.log", "look", out, held, *shown, *(f.resolve() for f in films_shown), "--each", each)
    print(f"{len(kept)} of {len(stills)} photos and {len(films_shown) * each} moments from {len(films_shown)} of {len(films)} videos on one sheet: {out / 'look.jpg'}")
    if len(kept) < len(stills) or len(films_shown) < len(films):
        print(f"At most {MOST} pictures fit. For the rest, name fewer files at a time.")
    print("These may show someone's home: keep them out of anything published.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("new", "scan", "look", "plan", "check", "models", "preview", "stills", "walk", "view"))
    parser.add_argument("room", type=Path)
    parser.add_argument("--size", type=float, nargs=3, metavar=("WIDTH", "DEPTH", "HEIGHT"), help="for new, in metres")
    parser.add_argument("--from", dest="source", type=Path, nargs="+", help="for scan and look: the files")
    parser.add_argument("--tape-width", type=float, help="for scan: the same width by tape measure, in metres")
    parser.add_argument("--tape-depth", type=float, help="for scan: the same depth by tape measure, in metres")
    parser.add_argument("--part", type=float, nargs=4, metavar=("LEFT", "RIGHT", "BOTTOM", "TOP"), help="for scan: one room of an open floor, read off scan-plan.png")
    parser.add_argument("--turn", type=int, default=None, help="for scan: 90, 180 or 270 to choose which wall is north")
    parser.add_argument("--only", help="one camera (stills) or one piece (models)")
    parser.add_argument("--samples", type=int, help="light rays per pixel; default 32 for a preview, 256 for stills, 128 for walk")
    parser.add_argument("--width", type=int, help="picture width; default 480 for a preview, 1600 for stills")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.step == "new":
        return start(args.room, args.size)
    if args.step in ("scan", "look"):
        folder = args.room.parent if args.room.suffix == ".json" else args.room
        return {"scan": scan, "look": look}[args.step](args, folder.resolve() / "out")
    data = fit.load(args.room)
    out = args.room.resolve().parent / "out"
    if args.step == "view":
        if not (out / "walk" / "index.html").exists():
            raise SystemExit("Nothing to show yet: run the walk step first")
        serve = functools.partial(http.server.SimpleHTTPRequestHandler, directory=out / "walk")
        print(f"http://localhost:{args.port}  (Ctrl+C stops it)", flush=True)
        try:
            http.server.ThreadingHTTPServer(("127.0.0.1", args.port), serve).serve_forever()
        except KeyboardInterrupt:
            return
    problems, warnings = fit.check(data)
    if args.step == "plan":
        out.mkdir(exist_ok=True)
        (out / "plan.svg").write_text(plan.draw(data, problems))
        print(f"{'LAVA! ' + str(len(problems)) + ' to fix, in orange: ' if problems else 'SAFE. '}{out / 'plan.svg'}", *(f"- {p}" for p in problems), sep="\n")
        return
    if problems:
        print("LAVA! Fix the room file before rendering:", *(f"- {p}" for p in problems), sep="\n")
        raise SystemExit(1)
    if args.step == "check":
        print(f"SAFE: {len(data.get('pieces', []))} pieces fit.", *(f"- {w}" for w in warnings), sep="\n")
        return
    out.mkdir(exist_ok=True)
    extra = [v for name in ("only", "samples", "width") if getattr(args, name) is not None for v in (f"--{name}", str(getattr(args, name)))]
    run("studio.py", out / f"{args.step}.log", args.step, args.room.resolve(), *extra)


if __name__ == "__main__":
    main()
