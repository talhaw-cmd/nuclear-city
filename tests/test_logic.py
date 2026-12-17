"""Logic tests. No window needed:  python -m unittest"""
import tempfile
import unittest
from pathlib import Path

from game.core.storage import SaveGame, Settings
from game.player.motion import WALK, step
from game.world import layout as L
from game.world.collision import CollisionWorld


class Collision(unittest.TestCase):
    def setUp(self):
        self.w = CollisionWorld()
        self.w.add(5, 0, -10, 6, 4, 10)

    def test_wall_stops_player(self):
        x, _ = self.w.move(0, 0, 20, 0)
        self.assertLess(x, 5)

    def test_slides_along_wall(self):
        x, z = self.w.move(4, 0, 3, 3)
        self.assertLess(x, 5)
        self.assertAlmostEqual(z, 3, places=3)

    def test_overhead_does_not_block(self):
        w = CollisionWorld()
        w.add(5, 3, -10, 6, 6, 10)
        self.assertFalse(w.blocked(5.5, 0))

    def test_camera_shortens(self):
        self.assertLess(self.w.clear_distance((3, 2, 0), (1, 0, 0), 5.5), 2.1)


class Motion(unittest.TestCase):
    def test_frame_rate_independent(self):
        for fps in (30, 60, 144):
            x = z = 0
            for _ in range(fps):
                x, z = step(CollisionWorld(), x, z, 0, 1, 0, False, 1 / fps)
            self.assertAlmostEqual(z, WALK, places=3)

    def test_diagonal_not_faster(self):
        x, z = step(CollisionWorld(), 0, 0, 0, 1, 1, False, 1)
        self.assertAlmostEqual((x*x + z*z) ** .5, WALK, places=3)


class Layout(unittest.TestCase):
    def test_twelve_unique_districts(self):
        self.assertEqual(len({d["id"] for d in L.DISTRICTS}), 12)
        self.assertEqual(len({tuple(d["cell"]) for d in L.DISTRICTS}), 12)
        self.assertEqual(len({d["style"] for d in L.DISTRICTS}), 12)

    def test_arrival_is_inside_district(self):
        for d in L.DISTRICTS:
            self.assertEqual(L.district_at(*L.arrival_point(d))["id"], d["id"])


class Storage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)

    def test_save_roundtrip(self):
        s = SaveGame(self.p / "s.json")
        self.assertTrue(s.save(1.5, -2, 90, {"power", "admin"}))
        self.assertEqual(s.load(), {"x": 1.5, "z": -2, "yaw": 90, "visited": ["admin", "power"]})

    def test_missing_or_corrupt_save(self):
        s = SaveGame(self.p / "s.json")
        self.assertIsNone(s.load())
        s.path.write_text("{broken")
        with self.assertLogs(level="WARNING"):
            self.assertIsNone(s.load())

    def test_rebind_swaps_and_persists(self):
        s = Settings(self.p / "c.json")
        s.rebind("map", "v")
        again = Settings(self.p / "c.json")
        self.assertEqual(again.controls["map"], "v")
        self.assertEqual(again.controls["camera"], "m")


if __name__ == "__main__":
    unittest.main()
