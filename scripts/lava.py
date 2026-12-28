#!/usr/bin/env python3
"""One command for every step. It says little on purpose: whatever it prints, an AI agent pays to read.

    lava.py new     my-room --size 5.2 4.4 2.6     start a room: width, depth and height in metres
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
    if folder.exists() and any(folder.iterdir()):
        raise SystemExit(f"{folder} is not empty, so nothing was changed")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("new", "plan", "check", "models", "preview", "stills", "walk", "view"))
    parser.add_argument("room", type=Path)
    parser.add_argument("--size", type=float, nargs=3, metavar=("WIDTH", "DEPTH", "HEIGHT"), help="for new, in metres")
    parser.add_argument("--only", help="one camera (stills) or one piece (models)")
    parser.add_argument("--samples", type=int, help="light rays per pixel; default 32 for a preview, 256 for stills, 128 for walk")
    parser.add_argument("--width", type=int, help="picture width; default 480 for a preview, 1600 for stills")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.step == "new":
        return start(args.room, args.size)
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
    log = out / f"{args.step}.log"
    extra = [v for name in ("only", "samples", "width") if getattr(args, name) is not None for v in (f"--{name}", str(getattr(args, name)))]
    with log.open("w") as f:
        code = subprocess.run([blender(), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(HERE / "studio.py"),
                               "--", args.step, str(args.room.resolve()), *extra], stdout=f, stderr=subprocess.STDOUT).returncode
    lines = log.read_text(errors="replace").splitlines()
    print(*(l[6:] for l in lines if l.startswith("LAVA: ")), sep="\n")
    if code:
        wrong = [l for l in lines if re.match(r"(\w+\.)*\w*(Error|Exception)\b", l)][-2:]      # Python's own last word, not the many warnings
        print("FAILED:", *(wrong or lines[-3:]), f"Full log: {log}", sep="\n")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
