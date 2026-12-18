"""Career selection, qualification exams, results, review and training history."""
from ursina import Entity, camera, destroy

from ..careers.progress import PASS_MARK, Exam
from . import theme as T


class CareerUI:
    def __init__(self, game):
        self.g = game
        self.root = None
        self.view = None
        self.exam = None
        self.index = 0
        self.origin = "main"

    @property
    def profile(self):
        return self.g.profile

    def open(self, origin):
        self.origin = origin
        self.g.playing = False
        self.g.screens.close()
        self.g.hud.close_map()
        self.hub()

    def close(self):
        if self.root:
            destroy(self.root)
        self.root = self.view = self.exam = None

    def leave(self):
        origin = self.origin
        self.close()
        {"main": self.g.to_menu, "pause": self.g.pause, "game": self.g.resume}[origin]()

    def escape(self):
        if self.view == "hub":
            self.leave()
        elif self.view == "exam":
            self.confirm_quit()
        elif self.view == "confirm":
            self.question()
        else:
            self.hub()

    def _new(self, view, title, size=(1.32, .97)):
        if self.root:
            destroy(self.root)
        self.view = view
        self.root = Entity(parent=camera.ui, z=-6)
        T.panel(self.root, (0, 0), size)
        T.text(self.root, title, (0, size[1] / 2 - .045), 1.2, T.ORANGE)
        return self.root

    # ---- screens -------------------------------------------------------------
    def hub(self):
        self.exam = None
        r = self._new("hub", "RECRUITMENT & PROFESSIONAL ASSESSMENT")
        T.text(r, f"Current character: {self.profile.title()}", (0, .365), .85, T.CYAN)
        T.text(r, "Pass an exam (8/10) to unlock that character.", (0, .32), .7, T.MUTED)
        for i, c in enumerate(self.profile.careers.values()):
            cid = c["id"]
            label = c["name"]
            if cid == self.profile.active:
                label += "  [active]"
            elif cid in self.profile.qualified:
                label += "  [qualified]"
            col = T.rgb(36, 105, 66, 245) if cid in self.profile.qualified else T.PANEL
            T.button(r, label, ((-.32, .32)[i % 2], .245 - (i // 2) * .068),
                     lambda c=c: self.detail(c), size=(.61, .054), col=col)
        T.button(r, "Training history", (-.19, -.3), self.history, size=(.34, .052))
        T.button(r, "Back", (.19, -.3), self.leave, size=(.34, .052))
        T.text(r, "Game qualifications are educational only. They are not professional licenses.",
               (0, -.415), .62, T.MUTED)

    def detail(self, c):
        cid = c["id"]
        r = self._new("detail", c["name"].upper(), (1.0, .72))
        best = self.profile.best(cid)
        qualified = cid in self.profile.qualified
        T.text(r, "Status: " + ("Qualified" if qualified else "Not qualified"), (0, .2), .9,
               T.CYAN if qualified else T.MUTED)
        T.text(r, "Best score: " + ("no attempts yet" if best is None else f"{best}/10"), (0, .145), .8)
        T.text(r, "10 questions  |  pass mark 8/10  |  no time limit\n"
                  "3 fundamentals, 3 application, 2 troubleshooting, 2 safety", (0, .055), .72, T.MUTED)
        T.button(r, "Retake exam" if best is not None else "Start exam", (0, -.065),
                 lambda: self.start(c), size=(.4, .058), col=T.rgb(190, 100, 30))
        if qualified and cid != self.profile.active:
            T.button(r, "Play as this character", (0, -.145), lambda: self.choose(c), size=(.4, .058))
        T.button(r, "Back", (0, -.27), self.hub, size=(.28, .05))

    def choose(self, c):
        if self.profile.select(c["id"]):
            self.g.apply_character()
        self.hub()

    def start(self, c):
        self.exam, self.index = Exam(c), 0
        self.question()

    def question(self):
        e = self.exam
        q = e.items[self.index]
        r = self._new("exam", e.career["name"].upper())
        T.text(r, f"Question {self.index + 1} of 10   |   {q['category']}   |   "
                  f"{10 - e.unanswered} answered", (0, .365), .75, T.CYAN)
        T.text(r, q["text"], (0, .27), 1.0, wrap=58)
        for i, option in enumerate(q["options"]):
            b = T.button(r, option, (0, .105 - i * .094), lambda i=i: self.pick(i), size=(1.24, .077),
                         col=T.rgb(190, 100, 30) if q["choice"] == i else T.PANEL)
            b.text_entity.world_scale = (15, 15)
        if self.index > 0:
            T.button(r, "Previous", (-.48, -.345), lambda: self.go(-1), size=(.25, .052))
        if self.index < 9:
            T.button(r, "Next", (.48, -.345), lambda: self.go(1), size=(.25, .052))
        if e.unanswered == 0:
            T.button(r, "Submit exam", (0, -.345), self.submit, size=(.32, .058), col=T.rgb(36, 135, 76))
        else:
            T.text(r, f"{e.unanswered} left to answer", (0, -.345), .75, T.MUTED)
        T.button(r, "Quit exam", (0, -.43), self.confirm_quit, size=(.22, .04))

    def pick(self, choice):
        self.exam.answer(self.index, choice)
        self.question()

    def go(self, step):
        self.index = max(0, min(9, self.index + step))
        self.question()

    def confirm_quit(self):
        r = self._new("confirm", "QUIT THIS EXAM?", (.86, .42))
        T.text(r, "Your answers will be lost and no attempt will be recorded.", (0, .035), .78)
        T.button(r, "Keep going", (-.19, -.12), self.question, size=(.32, .052))
        T.button(r, "Quit exam", (.19, -.12), self.hub, size=(.32, .052))

    def submit(self):
        e = self.exam
        saved = self.profile.record(e)
        self.g.apply_character()
        self.results(saved)

    def results(self, saved=True):
        e = self.exam
        r = self._new("results", "EXAM RESULT", (.98, .75))
        T.text(r, f"{e.score} / 10", (0, .19), 3, T.CYAN if e.passed else T.ORANGE)
        T.text(r, "PASSED" if e.passed else "NOT PASSED", (0, .07), 1.3)
        msg = (f"You are qualified in {e.career['name']}." if e.passed
               else f"You need {PASS_MARK}/10. Review the explanations, then retake the exam.")
        if not saved:
            msg += "\nWarning: the result could not be saved."
        T.text(r, msg, (0, -.015), .75, T.MUTED)
        T.button(r, "Review answers", (0, -.12), lambda: self.review(0), size=(.38, .055))
        T.button(r, "Retake", (-.2, -.215), lambda: self.start(e.career), size=(.34, .052))
        T.button(r, "Careers", (.2, -.215), self.hub, size=(.34, .052))

    def review(self, i):
        e = self.exam
        q = e.items[i]
        ok = q["choice"] == q["correct"]
        r = self._new("review", f"REVIEW  {i + 1} / 10")
        T.text(r, f"{q['category']}   |   {'Correct' if ok else 'Incorrect'}", (0, .365), .8,
               T.CYAN if ok else T.ORANGE)
        T.text(r, q["text"], (0, .28), .9, wrap=62)
        for n, option in enumerate(q["options"]):
            col = T.PANEL
            if n == q["correct"]:
                col = T.rgb(36, 135, 76)
            elif n == q["choice"]:
                col = T.rgb(160, 50, 45)
            b = T.button(r, option, (0, .14 - n * .082), lambda: None, size=(1.24, .068), col=col)
            b.text_entity.world_scale = (15, 15)
            b.highlight_color = col
        T.text(r, q["why"], (0, -.245), .78, T.CYAN, wrap=78)
        if i > 0:
            T.button(r, "Previous", (-.48, -.405), lambda: self.review(i - 1), size=(.25, .048))
        if i < 9:
            T.button(r, "Next", (.48, -.405), lambda: self.review(i + 1), size=(.25, .048))
        T.button(r, "Back to result", (0, -.405), self.results, size=(.32, .048))

    def history(self):
        r = self._new("history", "TRAINING HISTORY", (1.14, .97))
        items = self.profile.history[-12:][::-1]
        if not items:
            T.text(r, "No exams taken yet.", (0, .1), .9, T.MUTED)
        for n, h in enumerate(items):
            y = .33 - n * .052
            ok = h["score"] >= PASS_MARK
            T.text(r, str(h.get("date", "")), (-.52, y), .7, T.MUTED, origin=(-.5, 0))
            T.text(r, self.profile.careers[h["career"]]["name"], (-.21, y), .7, origin=(-.5, 0))
            T.text(r, f"{h['score']}/10  {'passed' if ok else 'not passed'}", (.3, y), .7,
                   T.CYAN if ok else T.ORANGE, origin=(-.5, 0))
        T.button(r, "Back", (0, -.405), self.hub, size=(.28, .05))
