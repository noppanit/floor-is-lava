"""Reading scans, photos and videos, with files made on the spot. Skipped where there is no Blender."""

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOUND = next((f for f in (os.environ.get("BLENDER"), shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender") if f and Path(f).exists()), None)
HEAD = "import bpy, math, sys\nimport numpy as np\nfrom mathutils import Matrix\nfor o in list(bpy.data.objects): bpy.data.objects.remove(o)\nout = sys.argv[-1]\n"
# A 4 by 3 by 2.5 m room with a table, recorded 2% too small, turned by 23 degrees and away from the middle, as a phone would.
SCAN = HEAD + """
for size, at in (((4, 3, 2.5), (0, 0, 1.25)), ((1.2, 0.7, 0.75), (0.5, 0.2, 0.375))):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.matrix_world = Matrix.Rotation(math.radians(23), 4, 'Z') @ Matrix.Translation((7, -2, 0.4)) @ Matrix.Scale(0.98, 4) @ Matrix.Translation(at) @ Matrix.Diagonal((*size, 1))
bpy.ops.export_scene.gltf(filepath=out + '/scan.glb')
"""
# A picture whose left half is red, and a video that turns from green to blue.
FILMS = HEAD + """
def image(name, w, h, left, right):
    p = np.ones((h, w, 4), np.float32)
    p[:, :w // 2, :3], p[:, w // 2:, :3] = left, right
    i = bpy.data.images.new(name, w, h)
    i.pixels.foreach_set(p.ravel())
    i.filepath_raw, i.file_format = f'{out}/{name}', 'JPEG' if name.endswith('jpg') else 'PNG'
    i.save()
image('flat.jpg', 160, 80, (1, 0, 0), (0, 0, 1))
image('a.png', 160, 80, (0, 1, 0), (0, 1, 0))
image('b.png', 160, 80, (0, 0, 1), (0, 0, 1))
s = bpy.context.scene
strips = s.sequence_editor_create().strips
for i, n in enumerate(('a.png', 'b.png')):
    strips.new_image(name=n, filepath=f'{out}/{n}', channel=1, frame_start=1 + i * 12).frame_final_duration = 12
s.frame_start, s.frame_end = 1, 24
r = s.render
r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_sequencer = 160, 80, 100, True
s.view_settings.view_transform = 'Standard'
if hasattr(r.image_settings, 'media_type'): r.image_settings.media_type = 'VIDEO'
r.image_settings.file_format = 'FFMPEG'
r.ffmpeg.format, r.ffmpeg.codec, r.use_file_extension, r.filepath = 'MPEG4', 'H264', False, out + '/tour.mp4'
bpy.ops.render.render(animation=True)
"""
COLOURS = HEAD + """
i = bpy.data.images.load(out)
w, h = i.size
p = np.empty(w * h * 4, np.float32)
i.pixels.foreach_get(p)
p = p.reshape(h, w, 4)[::-1]
print('SIZE', w, h)
def name(c): return 'rgb'[int(np.argmax(c[:3]))] if c[:3].min() < 0.5 else '-'
print('PHOTO', name(p[80, 60]) + name(p[250, 60]))
print('MAP', ' '.join(''.join(name(p[int((y + .5) * h / 8), int((x + .5) * w / 24)]) for x in range(24)) for y in range(8)))
"""


def blend(script, where):
    with tempfile.TemporaryDirectory() as held:
        path = Path(held) / "make.py"
        path.write_text(script)
        done = subprocess.run([FOUND, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(path), "--", str(where)], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stdout[-1500:] + done.stderr[-1500:])
    return done.stdout


def lava(*args):
    done = subprocess.run([sys.executable, str(ROOT / "scripts/lava.py"), *map(str, args)], capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


@unittest.skipUnless(FOUND, "Blender is not installed")
class Scan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        held = tempfile.TemporaryDirectory()
        cls.addClassCleanup(held.cleanup)
        cls.dir = Path(held.name)
        blend(SCAN, cls.dir)

    def scan(self, *extra):
        code, said = lava("scan", self.dir / "home", "--from", self.dir / "scan.glb", *extra)
        return code, said, json.loads((self.dir / "home/out/scan.json").read_text()) if code == 0 else None

    def near(self, size, wanted):
        for a, b in zip(size, wanted):
            self.assertAlmostEqual(a, b, delta=0.02)

    def test_a_turned_room_is_measured_and_corrected_by_tape(self):
        code, said, found = self.scan()
        self.assertEqual(code, 0, said)
        self.near(found["size"], (3.92, 2.94, 2.45))
        self.assertIn("Not checked with a tape", said)
        for name in ("scan-plan.png", "scan-walls.png"):
            self.assertTrue((self.dir / "home/out" / name).exists())
        self.assertEqual((self.dir / "home/out/.gitignore").read_text(), "*\n")
        code, said, found = self.scan("--tape-width", 4)
        self.near(found["size"], (4, 3, 2.5))
        self.assertEqual(found["tape_checked"], ["width"])
        self.assertEqual(lava("new", self.dir / "home", "--size", *found["size"])[0], 0)       # a scan may come before `new`

    def test_another_wall_can_be_north_and_a_part_can_be_chosen(self):
        self.scan()
        self.near(self.scan("--part", 0.1, 2, 0, 3)[2]["size"], (2, 2.94, 2.45))
        self.near(self.scan("--turn", 90)[2]["size"], (2.94, 3.92, 2.45))

    def test_part_keeps_the_turn_of_the_plan_it_was_read_off(self):
        self.scan("--turn", 90)
        code, said, found = self.scan("--part", 0, 3, 0, 4)
        self.assertEqual((code, found["plan"]["turn"]), (0, 90), said)
        self.near(found["size"][:2], self.scan("--part", 0, 3, 0, 4, "--turn", 90)[2]["size"][:2])
        self.assertIn("--turn 90", lava("scan", self.dir / "home", "--from", self.dir / "scan.glb", "--part", 0, 3, 0, 4, "--turn", 180)[1])

    def test_both_tapes_are_kept_exactly(self):
        found = self.scan("--tape-width", 4, "--tape-depth", 3.06)[2]
        self.assertEqual(found["size"][:2], [4, 3.06])

    def test_a_wardrobe_does_not_hide_the_wall_behind_it(self):
        blend(HEAD + """
for size, at in (((5, 4, .02), (2.5, 2, 0)), ((5, .02, 2.5), (2.5, 0, 1.25)), ((5, .02, 2.5), (2.5, 4, 1.25)), ((.02, 4, 2.5), (0, 2, 1.25)), ((.02, .9, 2.5), (5, .45, 1.25)), ((.02, 1.8, 2.2), (3.8, 3, 1.1))):
    bpy.ops.mesh.primitive_cube_add(size=1)
    bpy.context.object.matrix_world = Matrix.Translation(at) @ Matrix.Diagonal((*size, 1))
bpy.ops.export_scene.gltf(filepath=out + '/glass.glb')
bpy.ops.wm.ply_export(filepath=out + '/glass.ply')
""", self.dir)
        code, said = lava("scan", self.dir / "glass", "--from", self.dir / "glass.glb")
        self.assertEqual(code, 0, said)
        found = json.loads((self.dir / "glass/out/scan.json").read_text())
        if found["size"][0] < 4.9:
            self.assertIn("CHECK", said)
            self.assertAlmostEqual(found["fainter_beyond"]["x"][-1], 5, delta=0.03)
        code, said = lava("scan", self.dir / "ply", "--from", self.dir / "glass.ply", "--part", 0, 5.1, 0, 4)
        self.assertEqual(code, 0, said)
        self.near(json.loads((self.dir / "ply/out/scan.json").read_text())["size"][:2], (4.99, 3.99))
        self.assertTrue((self.dir / "ply/out/scan-part.png").exists())

    def test_a_scan_that_shows_one_side_poorly(self):
        blend(HEAD + """
for size, at in (((4, 3, .02), (2, 1.5, 0)), ((4, .02, 2.5), (2, 0, 1.25)), ((4, .02, .4), (2, 3, 1.2)), ((.02, 3, 2.5), (0, 1.5, 1.25)), ((.02, 3, 2.5), (4, 1.5, 1.25))):
    bpy.ops.mesh.primitive_cube_add(size=1)
    bpy.context.object.matrix_world = Matrix.Translation(at) @ Matrix.Diagonal((*size, 1))
bpy.ops.export_scene.gltf(filepath=out + '/poor.glb')
""", self.dir)
        code, said = lava("scan", self.dir / "poor", "--from", self.dir / "poor.glb")
        self.assertEqual(code, 0, said)
        self.near(json.loads((self.dir / "poor/out/scan.json").read_text())["size"][:2], (4, 3))

    def test_a_wrong_tape_and_a_wrong_file_are_refused(self):
        code, said, _ = self.scan("--tape-width", 5)
        self.assertEqual(code, 1)
        self.assertIn("do not agree", said)
        (self.dir / "scan.txt").write_text("no")
        code, said = lava("scan", self.dir / "other", "--from", self.dir / "scan.txt")
        self.assertEqual(code, 1)
        self.assertIn("export the scan as", said)


@unittest.skipUnless(FOUND, "Blender is not installed")
class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        held = tempfile.TemporaryDirectory()
        cls.addClassCleanup(held.cleanup)
        cls.dir = Path(held.name)
        blend(FILMS, cls.dir)

    def test_sideways_photos_and_videos_come_out_right(self):
        flat = (self.dir / "flat.jpg").read_bytes()
        note = b"Exif\0\0MM\0*" + struct.pack(">IHHHIHHI", 8, 1, 0x0112, 3, 1, 6, 0, 0)       # "turn me a quarter to the right"
        (self.dir / "photos").mkdir()
        (self.dir / "photos/turned.jpg").write_bytes(flat[:2] + b"\xff\xe1" + struct.pack(">H", len(note) + 2) + note + flat[2:])
        code, said = lava("look", self.dir / "home", "--from", self.dir / "photos", self.dir / "tour.mp4")
        self.assertEqual(code, 0, said)
        self.assertIn("1 of 1 photos and 12 moments from 1 of 1 videos", said)
        seen = blend(COLOURS, self.dir / "home/out/look.jpg")
        wide, tall = map(int, re.search(r"SIZE (\d+) (\d+)", seen).groups())
        rows = re.search(r"MAP (.*)", seen).group(1).split()
        self.assertLessEqual(wide, 1600)
        self.assertIn("PHOTO rb", seen)                            # what was left is now on top
        self.assertIn("g", "".join(rows))
        self.assertEqual(rows[-1].strip("-")[-1], "b", rows)       # and the video ends in blue

    def test_many_photos_are_spread_evenly_and_a_bad_one_is_left_out(self):
        many = self.dir / "many/day two"
        many.mkdir(parents=True)
        for i in range(25):
            shutil.copy(self.dir / "a.png", many / f"{i:02}.png")
        (many / "00.png").write_text("not a picture")
        (self.dir / "kept/out").mkdir(parents=True)
        (self.dir / "kept/out/moment.png").write_text("mine")
        code, said = lava("look", self.dir / "kept", "--from", self.dir / "many")
        self.assertEqual(code, 0, said)
        self.assertIn("24 of 25 photos", said)
        self.assertIn("00.png could not be read", said)
        self.assertEqual((self.dir / "kept/out/moment.png").read_text(), "mine")
        shutil.copy(self.dir / "a.png", self.dir / "kept/one.png")
        self.assertIn("1 of 1 photos", lava("look", self.dir / "kept", "--from", self.dir / "kept")[1], "its own sheet is not a photo")

    def test_nothing_to_look_at(self):
        (self.dir / "empty").mkdir(exist_ok=True)
        code, said = lava("look", self.dir / "x", "--from", self.dir / "empty")
        self.assertEqual(code, 1)
        self.assertIn("Name some photos", said)


if __name__ == "__main__":
    unittest.main()
