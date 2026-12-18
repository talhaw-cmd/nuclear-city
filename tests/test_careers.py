"""Exam and qualification tests. No window needed:  python -m unittest"""
import random
import tempfile
import unittest
from pathlib import Path

from game.careers.progress import Exam, Profile, load_careers
from game.world.layout import DISTRICTS


class Careers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.careers = load_careers()
        self.path = Path(self.tmp.name) / "career.json"
        self.p = Profile(self.careers, self.path)

    def take(self, career, correct):
        e = Exam(career, random.Random(1))
        for i, q in enumerate(e.items):
            e.answer(i, q["correct"] if i < correct else (q["correct"] + 1) % 4)
        self.p.record(e)

    def test_fourteen_valid_careers(self):
        ids = {d["id"] for d in DISTRICTS}
        self.assertEqual(len(self.careers), 14)
        for c in self.careers:
            self.assertTrue(set(c["districts"]) <= ids)

    def test_distribution(self):
        cats = [q["category"] for q in Exam(self.careers[0]).items]
        self.assertEqual(sorted(cats.count(c) for c in set(cats)), [2, 2, 3, 3])

    def test_randomized_but_answer_preserved(self):
        c = self.careers[0]
        answers = {q[0]: q[1] for q in c["questions"]}
        orders = set()
        for seed in range(20):
            e = Exam(c, random.Random(seed))
            orders.add(tuple(q["text"] for q in e.items))
            for q in e.items:
                self.assertEqual(q["options"][q["correct"]], answers[q["text"]])
        self.assertGreater(len(orders), 1)

    def test_seven_fails(self):
        self.take(self.careers[0], 7)
        self.assertNotIn("nuclear", self.p.qualified)

    def test_eight_passes_and_persists(self):
        self.take(self.careers[0], 8)
        again = Profile(self.careers, self.path)
        self.assertIn("nuclear", again.qualified)
        self.assertEqual(again.active, "nuclear")

    def test_failed_retake_keeps_qualification(self):
        self.take(self.careers[0], 10)
        self.take(self.careers[0], 0)
        self.assertIn("nuclear", self.p.qualified)
        self.assertEqual(len(self.p.history), 2)

    def test_cannot_select_unqualified(self):
        self.assertFalse(self.p.select("civil"))

    def test_incomplete_exam_rejected(self):
        with self.assertRaises(ValueError):
            self.p.record(Exam(self.careers[0]))

    def test_access(self):
        self.assertEqual(self.p.access("power"), "Visitor")
        self.take(self.careers[0], 10)
        self.assertEqual(self.p.access("power"), "Qualified")
        self.assertEqual(self.p.access("civil"), "Observer")

    def test_prerequisites(self):
        self.take(self.careers[0], 10)
        self.assertFalse(self.p.can_start("nuclear", prerequisites=["intro"]))
        self.assertTrue(self.p.can_start("nuclear", ["intro"], ["intro"]))


if __name__ == "__main__":
    unittest.main()
