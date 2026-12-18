"""Exams, qualifications and access rules. No rendering code."""
import random
import time

from ..core.paths import CONFIG, USER_DATA
from ..core.storage import read_json, write_json

PASS_MARK = 8
CATEGORIES = ["Fundamentals"] * 3 + ["Industrial application"] * 3 + \
             ["Equipment & troubleshooting"] * 2 + ["Safety & judgment"] * 2


def load_careers():
    careers = read_json(CONFIG / "careers.json", None)
    if not careers:
        raise RuntimeError("config/careers.json is missing or invalid")
    for c in careers:
        qs = c["questions"]
        if len(qs) != 10 or any(len(q) != 6 or len(set(q[1:5])) != 4 for q in qs):
            raise RuntimeError(f"{c['name']}: needs 10 questions, each with 4 different options")
    return careers


class Exam:
    def __init__(self, career, rng=None):
        rng = rng or random.Random()
        self.career = career
        self.items = []
        for category, (text, right, *wrong, why) in zip(CATEGORIES, career["questions"]):
            options = [right] + wrong
            rng.shuffle(options)
            self.items.append({"category": category, "text": text, "options": options,
                               "correct": options.index(right), "why": why, "choice": None})
        rng.shuffle(self.items)

    def answer(self, index, choice):
        if choice not in range(4):
            raise ValueError("choice must be 0-3")
        self.items[index]["choice"] = choice

    @property
    def unanswered(self):
        return sum(q["choice"] is None for q in self.items)

    @property
    def score(self):
        return sum(q["choice"] == q["correct"] for q in self.items)

    @property
    def passed(self):
        return self.score >= PASS_MARK


class Profile:
    def __init__(self, careers, path=None):
        self.careers = {c["id"]: c for c in careers}
        self.path = path or USER_DATA / "career.json"
        d = read_json(self.path, {})
        d = d if isinstance(d, dict) else {}
        history = d.get("history", [])
        self.history = [h for h in history if isinstance(h, dict)
                        and h.get("career") in self.careers and isinstance(h.get("score"), int)
                        ] if isinstance(history, list) else []
        self.active = d.get("active")
        if self.active not in self.qualified:
            self.active = None

    @property
    def qualified(self):
        return {h["career"] for h in self.history if h["score"] >= PASS_MARK}

    def best(self, career_id):
        return max((h["score"] for h in self.history if h["career"] == career_id), default=None)

    def record(self, exam):
        if exam.unanswered:
            raise ValueError("All questions must be answered before submitting")
        cid = exam.career["id"]
        self.history.append({"career": cid, "score": exam.score,
                             "date": time.strftime("%Y-%m-%d %H:%M")})
        if exam.passed and self.active is None:
            self.active = cid
        return self.save()

    def select(self, career_id):
        if career_id not in self.qualified:
            return False
        self.active = career_id
        return self.save()

    def reset(self):
        self.history, self.active = [], None
        return self.save()

    def save(self):
        return write_json(self.path, {"active": self.active, "history": self.history})

    def title(self):
        return self.careers[self.active]["name"] if self.active else "Trainee (unassigned)"

    def access(self, district_id):
        if self.active is None:
            return "Visitor"
        if district_id in self.careers[self.active]["districts"]:
            return "Qualified"
        return "Observer"

    def can_start(self, career_id, completed=(), prerequisites=()):
        """Gate for restricted training tasks. Missions will use this in Milestone 5."""
        return self.active == career_id and set(prerequisites) <= set(completed)
