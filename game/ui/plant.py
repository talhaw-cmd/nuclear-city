"""Station panels for the Plant Education Hall: sliders, live readings, bars and a flow diagram."""
from ursina import Button, Entity, camera, destroy, held_keys, mouse

from ..plant.stations import PARAMS, STATIONS, Lab
from . import theme as T

COLORS = {"cyan": T.CYAN, "orange": T.ORANGE, "blue": T.rgb(96, 140, 230),
          "muted": T.rgb(120, 132, 150), "green": T.rgb(74, 222, 128)}
STATUS = {"ok": T.rgb(74, 222, 128), "warn": T.rgb(251, 191, 36), "alarm": T.rgb(248, 90, 90)}
X0, X1 = .02, .72
TRACK_BG = T.rgb(40, 47, 60)


def quad(parent, x, y, w, h, col, origin=(0, 0), z=-.01):
    return Entity(parent=parent, model="quad", color=col, position=(x, y, z), scale=(w, h), origin=origin)


def put(t, s):
    """Update a Text only when it changed, because rebuilding text is the slow part."""
    if getattr(t, "_last", None) != s:
        t.text = s
        t._last = s


class PlantUI:
    def __init__(self, game):
        self.g = game
        self.lab = Lab()
        self.root = None
        self.view = None
        self.sid = None
        self.drag = None

    # ---- open / close ---------------------------------------------------------
    def open(self, sid):
        self.close()
        self.g.playing = False
        self.g.hud.root.enabled = False
        self.sid = sid
        self.view = "station"
        self.build()
        self.refresh()

    def close(self):
        if self.root:
            destroy(self.root)
        self.root = self.view = self.sid = self.drag = None

    def leave(self):
        self.close()
        self.g.resume()

    def reset(self):
        if self.view:
            self.lab.reset()
            self.refresh()

    # ---- layout ---------------------------------------------------------------
    def build(self):
        st = STATIONS[self.sid]
        r = self.root = Entity(parent=camera.ui, z=-6)
        T.panel(r, (0, 0), (1.56, .98), T.rgb(14, 17, 23, 252))
        T.text(r, st.title.upper(), (0, .445), 1.2, T.ORANGE)
        T.text(r, st.tag, (0, .405), .7, T.CYAN)
        T.button(r, "Reset", (.5, .445), self.reset, size=(.16, .044))
        T.button(r, "Close", (.68, .445), self.leave, size=(.16, .044))
        T.text(r, st.concept, (-.74, .345), .72, T.WHITE, origin=(-.5, .5), wrap=56)
        T.text(r, "ASSUMPTIONS AND LIMITS", (-.74, -.03), .65, T.CYAN, origin=(-.5, .5))
        T.text(r, st.limits, (-.74, -.065), .62, T.MUTED, origin=(-.5, .5), wrap=62)

        self.sliders = {}
        for i, key in enumerate(st.params):
            p, y = PARAMS[key], .34 - i * .092
            T.text(r, p.label, (X0, y), .72, T.WHITE, origin=(-.5, 0))
            value = T.text(r, "", (X1, y), .72, T.CYAN, origin=(.5, 0))
            track = Button(parent=r, position=((X0 + X1) / 2, y - .034, -.01), scale=(X1 - X0, .022), radius=.5,
                           color=TRACK_BG, highlight_color=TRACK_BG, pressed_color=TRACK_BG)
            track.on_click = lambda key=key: self.grab(key)
            fill = quad(r, X0, y - .034, 0.001, .022, T.rgb(34, 150, 175), origin=(-.5, 0), z=-.02)
            knob = quad(r, X0, y - .034, .014, .042, T.ORANGE, z=-.03)
            self.sliders[key] = {"value": value, "track": track, "fill": fill, "knob": knob}

        y0 = .34 - len(st.params) * .092 - .02
        res = self.lab.result(self.sid)
        self.rows = []
        for i, (label, _, _) in enumerate(res["readings"]):
            y = y0 - i * .043
            T.text(r, label, (X0, y), .7, T.MUTED, origin=(-.5, 0))
            self.rows.append((T.text(r, "", (X1, y), .75, T.WHITE, origin=(.5, 0)),
                              quad(r, X1 + .028, y, .014, .014, TRACK_BG)))

        self.segs, self.legend = [], []
        if res["bars"]:
            by = y0 - len(res["readings"]) * .043 - .035
            T.text(r, st.bar_title.upper(), (X0, by), .65, T.CYAN, origin=(-.5, 0))
            quad(r, (X0 + X1) / 2, by - .04, X1 - X0, .04, TRACK_BG)
            for i, (_, _, col, _) in enumerate(res["bars"]):
                self.segs.append(quad(r, X0, by - .04, .001, .04, COLORS[col], origin=(-.5, 0), z=-.02))
                ly = by - .09 - i * .03
                quad(r, X0 + .008, ly, .012, .012, COLORS[col])
                self.legend.append(T.text(r, "", (X0 + .026, ly), .62, T.WHITE, origin=(-.5, 0)))

        self.boxes = []
        n = len(res["flow"])
        for i in range(n):
            x = -.58 + i * .29
            quad(r, x, -.40, .24, .095, T.rgb(42, 50, 64))
            self.boxes.append((T.text(r, res["flow"][i][0], (x, -.368), .62, T.CYAN),
                               T.text(r, "", (x, -.415), .68, T.WHITE)))
            if i < n - 1:
                T.text(r, ">", (x + .145, -.40), 1.0, T.ORANGE)

    # ---- sliders --------------------------------------------------------------
    def grab(self, key):
        self.drag = key
        self.set_from_x(key, mouse.x)

    def set_from_x(self, key, mx):
        tr = self.sliders[key]["track"]
        self.lab.set_fraction(key, (mx - (tr.x - tr.scale_x / 2)) / tr.scale_x)
        self.refresh()

    def update(self):
        if self.view and self.drag:
            if held_keys["left mouse"]:
                self.set_from_x(self.drag, mouse.x)
            else:
                self.drag = None

    # ---- live values ----------------------------------------------------------
    def refresh(self):
        if not self.view:
            return
        for key, s in self.sliders.items():
            p, f = PARAMS[key], self.lab.fraction(key)
            put(s["value"], p.text(self.lab.values[key]))
            s["fill"].scale_x = max(.001, f * (X1 - X0))
            s["knob"].x = X0 + f * (X1 - X0)
        res = self.lab.result(self.sid)
        for (txt, dot), (_, value, status) in zip(self.rows, res["readings"]):
            put(txt, value)
            txt.color = STATUS[status] if status in ("warn", "alarm") else T.WHITE
            dot.color = STATUS[status] if status else TRACK_BG
        if self.segs:
            total = sum(b[1] for b in res["bars"]) or 1
            x = X0
            for seg, text, (_, v, _, legend) in zip(self.segs, self.legend, res["bars"]):
                w = v / total * (X1 - X0)
                seg.x, seg.scale_x = x, max(.001, w)
                x += w
                put(text, legend)
        for (_, val), (_, text) in zip(self.boxes, res["flow"]):
            put(val, text)
