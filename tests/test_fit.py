import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fit

DEMO = fit.load(ROOT / "examples/demo/room.json")


class FloorIsLava(unittest.TestCase):
    def problems(self, **changes):
        """The demo room with some pieces changed: {id: {field: value}}."""
        room = copy.deepcopy(DEMO)
        for p in room["pieces"]:
            p.update(changes.get(p["id"].replace("-", "_"), {}))
        self.assertEqual(fit.shape_errors(room), [])
        return " | ".join(fit.check(room)[0])

    def test_demo_is_safe(self):
        self.assertEqual(self.problems(), "")

    def test_finds_what_is_wrong(self):
        for change, words in (
            ({"sofa": {"at": [2.6, 4.225]}}, "sofa goes 30 cm through a wall"),
            ({"sofa": {"at": [2.6, 2.9]}}, "sofa and coffee-table overlap"),
            ({"sideboard": {"at": [0.85, 0.6], "turn": 0}}, "the door in the south wall is blocked"),
            ({"lamp": {"size": [0.4, 0.4, 2.7]}}, "lamp is 10 cm too tall"),
            ({"picture": {"at": [2.6, 4.0]}}, "picture should hang on a wall but is 38 cm away"),
            ({"picture": {"at": [5.18, 2.2], "turn": 90}}, "picture hangs over the window"),
            ({"lamp": {"on": "coffee-table", "at": [3.2, 2.4], "size": [0.4, 0.4, 0.5]}}, "lamp sticks out"),
        ):
            with self.subTest(words):
                self.assertIn(words, self.problems(**change))

    def test_stacked_pieces_do_not_overlap(self):
        self.assertEqual(self.problems(lamp={"on": "coffee-table", "at": [2.6, 2.4], "size": [0.3, 0.3, 0.5]}), "")

    def test_turned_pieces_use_their_real_outline(self):
        a, b = ({"id": n, "size": [2, 0.2, 1], "at": at, "turn": 45} for n, at in (("a", [1, 1]), ("b", [1.4, 0.6])))
        self.assertLess(fit.depth(fit.corners(a), fit.corners(b)), 0)

    def test_a_circle_of_pieces_stops(self):
        pieces = [{"id": "a", "on": "b", "size": [1, 1, 1]}, {"id": "b", "on": "a", "size": [1, 1, 1]}]
        with self.assertRaises(SystemExit):
            fit.base(pieces[0], pieces)

    def test_bad_files_are_explained(self):
        for change, words in (
            (lambda r: r["pieces"][0].pop("measured"), "exact"),
            (lambda r: r["pieces"][0].update(size=[1, 0, 1]), "size must be"),
            (lambda r: r["pieces"][0].update(size=[1, float("nan"), 1]), "size must be"),
            (lambda r: r["pieces"][1].update(id="rug"), "its own id"),
            (lambda r: r["pieces"][1].update(on="cloud"), "not a piece"),
            (lambda r: r["room"]["openings"][0].update(to=9), "does not fit"),
            (lambda r: r.pop("room"), "missing"),
        ):
            room = copy.deepcopy(DEMO)
            change(room)
            with self.subTest(words):
                self.assertIn(words, " ".join(fit.shape_errors(room)))


if __name__ == "__main__":
    unittest.main()
