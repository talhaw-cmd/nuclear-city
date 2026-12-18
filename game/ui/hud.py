"""In-game HUD, minimap and full city map with click-to-travel."""
from ursina import Entity, Mesh, Vec3, camera, destroy, window

from ..plant.stations import STATIONS
from ..world import layout as L
from . import theme as T


def _map(parent, width, visited=None, on_pick=None):
    s = width / L.W
    T.panel(parent, (0, 0), (width + L.ROAD * s * 2, L.D * s + L.ROAD * s * 2), T.rgb(58, 61, 66, 235), z=.02)
    for d in L.DISTRICTS:
        x, z = L.center(d)
        c = T.rgb(*(int(v * .55) for v in d["accent"]), 240)
        size = (L.LOT * s, L.LOT * s)
        if on_pick:
            label = d["name"].replace(" & ", " &\n", 1) if len(d["name"]) > 22 else d["name"]
            if "\n" not in label and len(label) > 19:
                label = "\n".join(label.rsplit(" ", 1))
            if visited is not None and d["id"] in visited:
                label += "\n(visited)"
            b = T.button(parent, label, (x * s, z * s), lambda d=d: on_pick(d), size=size, col=c)
            b.text_entity.world_scale = (15, 15)
        else:
            T.panel(parent, (x * s, z * s), size, c)
    return s


class HUD:
    def __init__(self, game):
        self.g = game
        self.root = Entity(parent=camera.ui)
        a = window.aspect_ratio / 2
        T.panel(self.root, (-a + .34, .448), (.65, .082))
        self.place = T.text(self.root, "", (-a + .033, .466), .8, T.WHITE, origin=(-.5, 0))
        self.sub = T.text(self.root, "", (-a + .033, .43), .65, T.CYAN, origin=(-.5, 0))
        self.help = T.text(self.root, "", (0, -.477), .6, T.MUTED)
        self.prompt = T.text(self.root, "", (0, -.33), .95, T.ORANGE)
        self.note = T.text(self.root, "", (0, .39), .9, T.ORANGE)
        self.dot = T.panel(self.root, (0, 0), (.005, .005), T.WHITE)
        self.mini = Entity(parent=self.root, position=(a - .2, .355))
        self.scale = _map(self.mini, .34)
        self.arrow = Entity(parent=self.mini, z=-.05, scale=.02, color=T.WHITE, double_sided=True,
                            model=Mesh(vertices=[Vec3(0, .65, 0), Vec3(.48, -.5, 0), Vec3(-.48, -.5, 0)], triangles=[(0, 1, 2)]))
        self.note_t = 0
        self.map = None

    def notify(self, msg):
        self.note.text = msg
        self.note_t = 2.5

    def toggle_map(self):
        if self.map:
            return self.close_map()
        self.map = Entity(parent=camera.ui, z=-4)
        T.panel(self.map, (0, 0), (4, 2), T.rgb(8, 10, 14, 205), z=.1)
        _map(self.map, 1.08, self.g.visited, self.g.travel)
        T.text(self.map, "CITY MAP", (0, .463), 1.2, T.ORANGE)
        T.text(self.map, "Click a district to travel there   |   M or Esc to close", (0, -.463), .7, T.MUTED)

    def close_map(self):
        if self.map:
            destroy(self.map)
        self.map = None

    def update(self, player, mode, kiosk, dt, station=None):
        d = L.district_at(player.x, player.z)
        self.place.text = d["name"] if d else "City roads"
        self.sub.text = f"{self.g.profile.title()}   |   {self.g.profile.access(d['id']) if d else 'In transit'}   |   {mode}   |   {len(self.g.visited)}/12 visited"
        c = self.g.settings.controls
        self.help.text = (f"{c['forward']}{c['left']}{c['back']}{c['right']}".upper() +
                          f" move   {c['sprint'].upper()} sprint   {c['camera'].upper()} camera   "
                          f"{c['map'].upper()} map   {c['save'].upper()} save   ESC pause")
        if station:
            self.prompt.text = f"[{c['interact'].upper()}]  Open station: {STATIONS[station].title}"
        else:
            self.prompt.text = (f"[{c['interact'].upper()}]  " + ("Open recruitment terminal" if kiosk["id"] == "admin" else "Read district briefing")) if kiosk else ""
        self.dot.enabled = mode == "First person"
        self.arrow.position = (player.x * self.scale, player.z * self.scale, -.05)
        self.arrow.rotation_z = player.face
        if self.note_t > 0:
            self.note_t -= dt
            if self.note_t <= 0:
                self.note.text = ""
