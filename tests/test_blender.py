"""The whole way through with a very small room. Skipped where there is no Blender; takes a minute or two on a processor alone."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOUND = os.environ.get("BLENDER") or shutil.which("blender") or Path("/Applications/Blender.app/Contents/MacOS/Blender").exists()
STOOL = "from kit import box, metal, wood\ndef build(size):\n    w, d, h = size\n    box('seat', (w, d, 0.05), (0, 0, h - 0.05), wood())\n    box('post', (0.08, 0.08, h - 0.05), (0, 0, {lift}), metal())\n"


@unittest.skipUnless(FOUND, "Blender is not installed")
class SmallRoom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        held = tempfile.TemporaryDirectory()
        cls.addClassCleanup(held.cleanup)
        cls.dir = Path(held.name)
        (cls.dir / "stool.py").write_text(STOOL.format(lift=0))
        (cls.dir / "floating.py").write_text(STOOL.format(lift=0.02))

    def lava(self, step, *extra, **piece):
        room = {"room": {"size": [1.6, 1.6, 1.8], "openings": [{"wall": "east", "kind": "window", "from": 0.4, "to": 1.2, "sill": 0.5, "head": 1.4}]},
                "pieces": [{"id": "stool", "size": [0.4, 0.4, 0.45], "at": [0.8, 1.2], "measured": "exact", "model": "stool.py", **piece}],
                "cameras": [{"name": "one", "from": [0.4, 0.2, 1.2], "to": [0.8, 1.2, 0.5], "lens": 24}]}
        (self.dir / "room.json").write_text(json.dumps(room))
        done = subprocess.run([sys.executable, str(ROOT / "scripts/lava.py"), step, str(self.dir / "room.json"), *extra], capture_output=True, text=True)
        log = self.dir / f"out/{step}.log"
        tail = "\n".join(log.read_text(errors="replace").splitlines()[-25:]) if done.returncode and log.exists() else ""
        return done.returncode, done.stdout + done.stderr + tail

    def test_1_a_floating_model_is_caught(self):
        code, said = self.lava("models", model="floating.py")
        self.assertEqual(code, 1, said)
        self.assertIn("stool floats by 20 mm", said)

    def test_2_a_wrong_size_is_caught(self):
        (self.dir / "short.py").write_text(STOOL.format(lift=0).replace("w, d, h = size", "w, d, h = size[0], size[1], size[2] - 0.1"))
        self.assertIn("0.350 m high, not 0.450 m", self.lava("models", model="short.py")[1])

    def test_3_picture_is_made_once(self):
        size = ("--samples", "1", "--width", "64")
        code, said = self.lava("stills", *size)
        self.assertEqual(code, 0, said)
        self.assertTrue((self.dir / "out/one.png").exists())
        self.assertIn("up to date", self.lava("stills", *size)[1])

    def test_4_walk_and_ready_made_files(self):
        code, said = self.lava("walk", "--samples", "1")
        self.assertEqual(code, 0, said)
        site = self.dir / "out/walk"
        self.assertEqual([len(list(site.glob(f"part-*-{end}"))) for end in ("colour.jpg", "light.webp")], [7, 7])       # floor, ceiling, four walls and the stool
        self.assertTrue((site / "index.html").exists())
        shutil.copy(site / "room.glb", self.dir / "ready.glb")        # any 3D file will do: this one is a 1.84 m wide room
        code, said = self.lava("models", model="ready.glb", size=[0.92, 0.92, 0.95], at=[0.8, 0.8])
        self.assertEqual(code, 0, said)
        self.assertIn("stool is", self.lava("models", model="ready.glb", size=[0.92, 0.92, 0.5], at=[0.8, 0.8])[1])


if __name__ == "__main__":
    unittest.main()
