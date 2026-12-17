"""Menus: main, pause, settings, credits, info dialogs."""
from ursina import Entity, camera, destroy

from . import theme as T


class Screens:
    def __init__(self, game):
        self.g = game
        self.root = None
        self.name = None
        self.back_to = "main"
        self.waiting_for = None

    def close(self):
        if self.root:
            destroy(self.root)
        self.root = self.name = self.waiting_for = None

    def _new(self, name):
        self.close()
        self.name = name
        self.root = Entity(parent=camera.ui, z=-5)
        return self.root

    def main(self):
        r = self._new("main")
        self.back_to = "main"
        x = -.6
        T.panel(r, (x, 0), (.53, 1.02))
        T.text(r, "NUCLEAR", (x, .37), 2.6)
        T.text(r, "CITY", (x, .28), 2.6, T.ORANGE)
        T.text(r, "Nuclear Industrial Engineering\n& Training Simulator", (x, .185), .75, T.CYAN)
        items = [("New Game", self.g.new_game)]
        if self.g.saves.load():
            items.append(("Continue", self.g.continue_game))
        items += [("Career Selection", lambda: self.message("Career Selection",
                    "The recruitment centre, the 14 careers and their\nqualification exams arrive in Milestone 2.\n\nThey are not implemented in this build.")),
                  ("Settings", self.settings), ("Credits", self.credits), ("Exit", self.g.quit)]
        for i, (label, fn) in enumerate(items):
            T.button(r, label, (x, .07 - i * .067), fn)
        T.text(r, "Milestone 1  |  Foundation & city", (x, -.44), .6, T.MUTED)

    def pause(self):
        r = self._new("pause")
        self.back_to = "pause"
        T.panel(r, (0, 0), (.48, .58))
        T.text(r, "PAUSED", (0, .22), 1.6)
        items = [("Resume", self.g.resume), ("Save game", self.g.save), ("Settings", self.settings),
                 ("Main menu", self.g.to_menu), ("Save and exit", self.g.quit)]
        for i, (label, fn) in enumerate(items):
            T.button(r, label, (0, .11 - i * .067), fn)

    def message(self, title, body, back=None):
        r = self._new("message")
        T.panel(r, (0, 0), (.92, .55))
        T.text(r, title.upper(), (0, .19), 1.3, T.ORANGE)
        T.text(r, body, (0, .015), .8, wrap=48)
        T.button(r, "Close", (0, -.205), back or self.back, size=(.22, .05))

    def credits(self):
        self.message("Credits", "Nuclear City\nBuilt with Python, Ursina and Panda3D.\nAll buildings are generated in code.\n\nAn educational simulation. Nothing in it is a validated\nmodel, operating procedure or professional licence.")

    def back(self):
        {"main": self.main, "pause": self.pause, "game": self.g.resume}[self.back_to]()

    def settings(self):
        r = self._new("settings")
        s = self.g.settings
        T.panel(r, (0, 0), (1.04, .97))
        T.text(r, "SETTINGS", (0, .43), 1.3, T.ORANGE)
        T.text(r, "Graphics", (0, .355), .9, T.CYAN)
        for i, p in enumerate(s.presets):
            T.button(r, p, ((i - 1) * .24, .295), lambda p=p: self.set_graphics(p), size=(.22, .05),
                     col=T.ORANGE if p == s.graphics else T.PANEL)
        T.text(r, f"Mouse sensitivity   {s.sensitivity:.1f}", (0, .215), .9, T.CYAN)
        T.button(r, "-", (-.29, .215), lambda: self.set_sens(-.1), size=(.07, .045))
        T.button(r, "+", (.29, .215), lambda: self.set_sens(.1), size=(.07, .045))
        T.text(r, "Controls   (click one, then press the new key)", (0, .135), .9, T.CYAN)
        labels = {"forward": "Move forward", "back": "Move back", "left": "Move left", "right": "Move right",
                  "sprint": "Sprint", "interact": "Interact", "map": "City map", "camera": "Camera mode",
                  "missions": "Missions", "save": "Quick save"}
        for i, (a, key) in enumerate(s.controls.items()):
            y = .065 - i * .043
            T.text(r, labels[a], (-.23, y), .75, origin=(-.5, 0))
            T.button(r, key.upper(), (.2, y), lambda a=a: self.listen(a), size=(.22, .038))
        T.button(r, "Reset controls", (-.18, -.425), self.reset_controls, size=(.28, .048))
        T.button(r, "Back", (.18, -.425), self.back, size=(.28, .048))

    def set_graphics(self, p):
        self.g.settings.graphics = p
        self.g.settings.save()
        self.g.city.apply(self.g.settings.preset)
        self.settings()

    def set_sens(self, d):
        s = self.g.settings
        s.sensitivity = round(min(3, max(.3, s.sensitivity + d)), 1)
        s.save()
        self.settings()

    def reset_controls(self):
        self.g.settings.reset_controls()
        self.settings()

    def listen(self, action):
        self.settings()
        self.waiting_for = action
        T.text(self.root, "Press a key...  (Esc to cancel)", (0, -.37), .75, T.ORANGE)

    def key(self, key):
        """Returns True if the key was consumed by rebinding."""
        if not self.waiting_for:
            return False
        if key.endswith(" up") or "mouse" in key or "scroll" in key or key.endswith(" hold"):
            return True
        key = {"left shift": "shift", "right shift": "shift"}.get(key, key)
        if key != "escape":
            self.g.settings.rebind(self.waiting_for, key)
        self.settings()
        return True
