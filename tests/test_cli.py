"""The command itself, and the promises the documents make. No Blender needed."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fit
import plan

DEMO = ROOT / "examples/demo/room.json"


def lava(*args):
    done = subprocess.run([sys.executable, str(ROOT / "scripts/lava.py"), *map(str, args)], capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


class Command(unittest.TestCase):
    def setUp(self):
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.dir = Path(held.name)

    def room(self, change):
        data = json.loads(DEMO.read_text())
        change(data)
        path = self.dir / "room.json"
        path.write_text(json.dumps(data))
        return path

    def test_a_new_room_is_ready_to_check(self):
        folder = self.dir / "my room"
        self.assertEqual(lava("new", folder, "--size", 4, 3, 2.5)[0], 0)
        code, said = lava("check", folder / "room.json")
        self.assertEqual(code, 0, said)
        self.assertIn("SAFE", said)

    def test_new_never_overwrites(self):
        (self.dir / "room.json").write_text("keep")
        code, said = lava("new", self.dir, "--size", 4, 3, 2.5)
        self.assertNotEqual(code, 0)
        self.assertIn("nothing was changed", said)
        self.assertEqual([(p.name, p.read_text()) for p in self.dir.iterdir()], [("room.json", "keep")])

    def test_new_refuses_a_size_that_cannot_be(self):
        folder = self.dir / "x"
        self.assertNotEqual(lava("new", folder, "--size", 4, 0, 2.5)[0], 0)
        self.assertFalse(folder.exists())

    def test_lava_stops_before_blender(self):
        path = self.room(lambda r: r["pieces"][1].update(at=[2.6, 2.9]))
        for step in ("check", "preview", "stills", "walk"):
            code, said = lava(step, path)
            self.assertEqual(code, 1)
            self.assertIn("sofa and coffee-table overlap", said)
            self.assertNotIn("Traceback", said)

    def test_mistakes_in_the_file_are_explained(self):
        (self.dir / "room.json").write_text("{oops")
        for path in (self.dir / "room.json", self.dir / "none.json"):
            code, said = lava("check", path)
            self.assertNotEqual(code, 0)
            self.assertNotIn("Traceback", said)

    def test_plan_marks_only_what_is_wrong(self):
        good = plan.draw(fit.load(DEMO))
        ET.fromstring(good)
        self.assertNotIn(plan.LAVA, good)
        path = self.room(lambda r: r["pieces"][1].update(at=[2.6, 2.9], id="a<b"))
        code, said = lava("plan", path)
        self.assertEqual(code, 0, said)
        bad = (self.dir / "out/plan.svg").read_text()
        ET.fromstring(bad)      # a strange name must not break the picture
        self.assertEqual(bad.count(f'<polygon') - len(re.findall(r'<polygon[^>]*fill-opacity="1"', bad)), 2)


class Documents(unittest.TestCase):
    def test_links_and_steps_exist(self):
        steps = re.search(r'choices=\((.*?)\)', (ROOT / "scripts/lava.py").read_text()).group(1)
        for name in ("README.md", "SKILL.md", *(f"references/{p.name}" for p in (ROOT / "references").glob("*.md"))):
            text = (ROOT / name).read_text()
            for link in re.findall(r"\]\((?!http|#)([^)]+)\)", text) + re.findall(r'(?:src|href)="(?!http|#)([^"]+)"', text):
                self.assertTrue(((ROOT / name).parent / link).exists(), f"{name}: {link}")
            for step in re.findall(r"lava\.py (\w+)", text):
                self.assertIn(f'"{step}"', steps, name)

    def test_the_instructions_stay_short(self):
        text = (ROOT / "SKILL.md").read_text()
        head = re.match(r"---\nname: ([a-z-]+)\ndescription: (.+)\n(?:.+\n)*---\n", text)
        self.assertEqual(head.group(1), "floor-is-lava")
        self.assertLessEqual(len(head.group(2)), 1024)
        self.assertLess(len(text) / 4, 1500, "the badge promises under 1,500 tokens, at about 4 characters each")

    def test_the_example_in_the_room_file_guide_is_complete(self):
        guide = (ROOT / "references/room-file.md").read_text()
        for piece in json.loads(DEMO.read_text())["pieces"]:
            for field in piece:
                self.assertIn(f"`{field}`", guide)


if __name__ == "__main__":
    unittest.main()
