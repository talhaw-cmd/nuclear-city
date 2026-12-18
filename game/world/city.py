"""Procedural city: terrain, roads, and twelve districts with distinct architecture."""
import logging
import math
import random

from panda3d.core import Vec4

from ursina import Entity, Text, Vec3, color, destroy, scene

from ..core.paths import ASSETS
from ..core.storage import read_json
from . import layout as L
from . import meshkit as M
from .collision import CollisionWorld
from .shader import city_shader

log = logging.getLogger(__name__)
SUN = tuple(Vec3(0.55, 0.78, -0.42).normalized())


class Builder:
    """Draws into a district's mesh and registers matching collision."""
    def __init__(self, kit, shade, col):
        self.k, self.s, self.c = kit, shade, col

    def box(self, x, y, z, w, h, d, rgb, mat=M.PLAIN, solid=True, shadow=True):
        self.k.box(x, y, z, w, h, d, rgb, mat)
        if solid:
            self.c.add(x-w/2, y, z-d/2, x+w/2, y+h, z+d/2)
        if shadow and y < 1 and h > 1:
            self.s.shadow(x, z, w, h, d, SUN)

    def tank(self, x, z, r, h, rgb, mat=M.METAL, dome=False):
        self.k.cylinder(x, 0, z, r, h, rgb, mat)
        if dome:
            self.k.dome(x, h, z, r, rgb, mat)
        q = r * .88
        self.c.add(x-q, 0, z-q, x+q, h, z+q)
        self.s.shadow(x, z, r*1.6, h, r*1.6, SUN)


class City:
    def __init__(self, preset):
        self.col = CollisionWorld()
        self.roots = []          # (entity, cx, cz)
        self.kiosks = []         # (x, z, district)
        self.stations = []       # (x, z, station id)
        self.puffs = []
        self.root = Entity()
        self.shadow_root = Entity(parent=self.root)
        self.tree_roots = []
        self.preset = preset
        self._ground()
        for d in L.DISTRICTS:
            self._district(d)
        self._boundary()
        self._sky()
        self._imported_models()
        self.apply(preset)

    def _ground(self):
        k = M.MeshKit()
        k.flat(-2500, -2500, 2500, 2500, -0.05, (105, 128, 78), M.GRASS)
        hw, hd = L.W/2, L.D/2
        for i in range(L.COLS + 1):
            x = i*L.PITCH - hw
            k.flat(x-L.ROAD/2, -hd-L.ROAD/2, x+L.ROAD/2, hd+L.ROAD/2, 0.03, (58, 61, 66), M.ASPHALT)
            for z in range(int(-hd)+12, int(hd), 9):
                if abs(((z + hd) % L.PITCH) - L.PITCH/2) < L.PITCH/2 - L.ROAD:
                    k.flat(x-.12, z, x+.12, z+4, 0.07, (235, 190, 70))
        for j in range(L.ROWS + 1):
            z = j*L.PITCH - hd
            k.flat(-hw-L.ROAD/2, z-L.ROAD/2, hw+L.ROAD/2, z+L.ROAD/2, 0.045, (58, 61, 66), M.ASPHALT)
            for x in range(int(-hw)+12, int(hw), 9):
                if abs(((x + hw) % L.PITCH) - L.PITCH/2) < L.PITCH/2 - L.ROAD:
                    k.flat(x, z-.12, x+4, z+.12, 0.08, (235, 190, 70))
        rng = random.Random(3)
        for n in range(48):   # hills on the horizon
            a = n / 48 * math.tau
            r = 800 + rng.random()*300
            h = 55 + rng.random()*130
            k.lathe(math.cos(a)*r, math.sin(a)*r, [(130+h, 0), (70, h*.7), (.1, h)], (91, 112, 90), M.GRASS, 12)
        k.build(city_shader, parent=self.root)

    def _boundary(self):
        hw, hd, t = L.W/2 + 25, L.D/2 + 25, 2
        for b in ((-hw-t, -hd-t, -hw, hd+t), (hw, -hd-t, hw+t, hd+t), (-hw, -hd-t, hw, -hd), (-hw, hd, hw, hd+t)):
            self.col.add(b[0], 0, b[1], b[2], 40, b[3])
        k = M.MeshKit()
        for x in (-hw, hw):
            k.box(x, 0, 0, .4, 2.6, hd*2, (120, 128, 134), M.CONCRETE)
        for z in (-hd, hd):
            k.box(0, 0, z, hw*2, 2.6, .4, (120, 128, 134), M.CONCRETE)
        k.build(city_shader, parent=self.root)

    def _sky(self):
        k = M.MeshKit()
        bands = [(-.15, (178, 201, 222)), (.04, (178, 201, 222)), (.2, (138, 177, 216)), (.55, (96, 146, 201)), (1, (72, 122, 188))]
        for (h0, c0), (h1, _) in zip(bands, bands[1:]):
            a0, a1 = math.asin(h0), math.asin(h1)
            k.lathe(0, 0, [(max(.01, math.cos(a0)), h0), (max(.01, math.cos(a1)), h1)], c0, M.GLOW, 36)
        self.sky = k.build(city_shader)
        self.sky.scale = 1500
        self.sky.set_shader_input("fog", Vec4(1e7, 0, 0, 0))
        self.sky.set_bin("background", 0)
        self.sky.set_depth_write(False)

    def _imported_models(self):
        items = read_json(ASSETS / "models" / "models.json", [])
        for it in items if isinstance(items, list) else []:
            try:
                path = ASSETS / "models" / it["file"]
                if not path.is_file():
                    raise FileNotFoundError(path)
                Entity(parent=self.root, model="assets/models/" + it["file"],
                       position=it.get("position", (0, 0, 0)),
                       rotation_y=it.get("rotation_y", 0), scale=it.get("scale", 1))
            except Exception as e:
                log.error("Skipping imported model %r: %s", it, e)

    def _district(self, d):
        cx, cz = L.center(d)
        k, s, trees = M.MeshKit(), M.MeshKit(), M.MeshKit()
        b = Builder(k, s, self.col)
        rng = random.Random(d["id"])
        half = L.LOT/2
        k.flat(cx-half, cz-half, cx+half, cz+half, 0.10, (168, 168, 164), M.PAVING)
        inner = half - L.SIDEWALK
        yard = {"mining": (170, 143, 104), "power": (150, 152, 150), "substation": (160, 158, 148)}.get(d["style"])
        k.flat(cx-inner, cz-inner, cx+inner, cz+inner, 0.14, yard or (103, 137, 76), M.CONCRETE if yard else M.GRASS)
        k.flat(cx-5, cz-half, cx+5, cz-5, 0.17, (178, 176, 170), M.PAVING)
        wall, acc = d["wall"], d["accent"]

        getattr(self, "_style_" + d["style"])(b, cx, cz, wall, acc, rng)
        if d["id"] == "power":
            self._plant_hall(b, cx, cz, acc)
        self._lobby(b, d, cx-40, cz-48, wall, acc)
        self._gate(b, cx, cz-half+4, acc)
        self._sign(d['name'], (cx, 5.8, cz-half+3.4))
        self._parking(b, cx+43, cz-51, rng)

        for i in range(8):     # street lights
            t = -half + 12 + i*(L.LOT-24)/7
            if abs(t) < 9:
                continue
            b.box(cx+t, 0, cz-half+1, .18, 6, .18, (70, 75, 80), shadow=False)
            k.box(cx+t, 6, cz-half+.4, .5, .25, 1.6, (255, 240, 190), M.GLOW)
        for i in range(28):
            side = i % 3
            u = rng.uniform(-inner+3, inner-3)
            x, z = [(cx-inner+3, cz+u), (cx+inner-3, cz+u), (cx+u, cz+inner-3)][side]
            h = rng.uniform(4, 7)
            trees.cylinder(x, 0, z, .18, h*.4, (98, 72, 48), sides=6)
            g = rng.randint(85, 130)
            trees.lathe(x, z, [(.01, h*.28), (h*.3, h*.35), (.01, h*.78)], (52, g, 48), sides=7)
            trees.lathe(x, z, [(.01, h*.5), (h*.23, h*.57), (.01, h)], (60, g+15, 52), sides=7)
            self.col.add(x-.25, 0, z-.25, x+.25, h, z+.25)

        ent = k.build(city_shader, parent=self.root)
        s.build(city_shader, parent=ent).name = "shadows"
        self.tree_roots.append((trees, ent))
        self.roots.append((ent, cx, cz))

    def _sign(self, text, pos):
        t = Text(parent=self.root, text=text.upper(), origin=(0, 0), position=pos, color=color.white)
        t.scale = min(30, 13.8 / max(t.width, .01))

    def _lobby(self, b, d, x, z, wall, acc):
        """A walk-in reception building with a door on the south side."""
        w, dp, h, t = 30, 22, 5.5, .4
        b.k.flat(x-w/2, z-dp/2, x+w/2, z+dp/2, 0.2, (206, 204, 198), M.PAVING)
        b.box(x, 0, z+dp/2, w, h, t, wall, M.CONCRETE)
        b.box(x-w/2, 0, z, t, h, dp, wall, M.CONCRETE, shadow=False)
        b.box(x+w/2, 0, z, t, h, dp, wall, M.CONCRETE, shadow=False)
        side = (w-5)/2
        b.box(x-2.5-side/2, 0, z-dp/2, side, h, t, wall, M.CONCRETE, shadow=False)
        b.box(x+2.5+side/2, 0, z-dp/2, side, h, t, wall, M.CONCRETE, shadow=False)
        b.box(x, 3.2, z-dp/2, 5, h-3.2, t, acc, shadow=False)
        b.box(x, h, z, w+2, .5, dp+2, (80, 86, 94), shadow=False)
        for lx in (-8, 0, 8):
            b.k.box(x+lx, h-.12, z, 4, .1, 1, (255, 250, 225), M.GLOW)
        b.box(x, 0, z+5.5, 9, 1.1, 1.4, (64, 70, 80), shadow=False)       # reception desk
        b.box(x, 1.1, z+5.5, 9.3, .12, 1.7, acc, solid=False, shadow=False)
        for sx in (-12, 12):
            b.box(x+sx, 0, z-1, 1.6, .5, 8, (55, 65, 81), shadow=False)    # benches
            b.box(x+sx, 0, z+8.7, 1.4, 1, 1.4, (120, 90, 70), shadow=False)
            b.k.dome(x+sx, 1, z+8.7, 1.1, (55, 125, 60))
        kx, kz = x, z-1
        b.box(kx, 0, kz, 1.2, 1.15, .7, (36, 41, 50), shadow=False)
        b.k.box(kx, 1.15, kz, 1.05, .08, .6, acc, M.GLOW)
        self.kiosks.append((kx, kz, d))

    def _gate(self, b, x, z, acc):
        for sx in (-7, 7):
            b.box(x+sx, 0, z, 1, 6.4, 1, (58, 64, 74))
        b.box(x, 5.2, z, 15, 1.2, 1, acc, solid=False, shadow=False)
        b.box(x+11, 0, z+1, 4, 3, 4, (214, 218, 222), M.FACADE)     # guard booth
        b.box(x+11, 3, z+1, 5, .3, 5, (58, 64, 74), solid=False, shadow=False)
        for i in range(5):                                           # raised barrier
            b.k.box(x+6.2, 1.1+i*.8, z+1.2, .22, .8, .22, (230, 60, 50) if i % 2 else (245, 245, 245))

    def _parking(self, b, x, z, rng):
        b.k.flat(x-24, z-15, x+24, z+15, 0.18, (72, 75, 80), M.ASPHALT)
        for row in (-9, 9):
            for i in range(9):
                px = x - 20 + i*5
                b.k.flat(px-2.45, z+row-3, px-2.3, z+row+3, 0.21, (235, 235, 235))
                if rng.random() < .55:
                    c = rng.choice([(190, 45, 40), (230, 232, 235), (40, 70, 130), (50, 54, 60), (160, 165, 172)])
                    b.box(px, .35, z+row, 1.9, .8, 4.3, c, shadow=False)
                    b.box(px, 1.15, z+row-.2, 1.7, .65, 2.3, (95, 130, 150), M.GLASS, shadow=False)
                    b.c.add(px-.95, 0, z+row-2.15, px+.95, 1.8, z+row+2.15)
                    for wx in (-.95, .95):
                        for wz in (-1.4, 1.4):
                            b.k.box(px+wx, .1, z+row+wz, .28, .65, .65, (25, 25, 28))

    def _plant_hall(self, b, cx, cz, acc):
        """Walk-in Plant Education Hall with one pedestal per station."""
        from ..plant.stations import STATIONS
        x, z, w, dp, h, t = cx, cz - 25, 44.0, 14.0, 5.0, .4
        shell = (226, 229, 232)
        b.k.flat(x-w/2, z-dp/2, x+w/2, z+dp/2, 0.2, (214, 216, 214), M.PAVING)
        b.box(x, 0, z+dp/2, w, h, t, shell, M.CONCRETE)
        b.box(x-w/2, 0, z, t, h, dp, shell, M.CONCRETE, shadow=False)
        b.box(x+w/2, 0, z, t, h, dp, shell, M.CONCRETE, shadow=False)
        side = (w-5)/2
        b.box(x-2.5-side/2, 0, z-dp/2, side, h, t, shell, M.CONCRETE, shadow=False)
        b.box(x+2.5+side/2, 0, z-dp/2, side, h, t, shell, M.CONCRETE, shadow=False)
        b.box(x, 3.2, z-dp/2, 5, h-3.2, t, acc, shadow=False)
        b.box(x, h, z, w+1.2, .4, dp+1.2, (80, 86, 94), solid=False, shadow=False)
        for lx in range(-18, 19, 9):
            b.k.box(x+lx, h-.12, z, 5, .1, 1.2, (255, 250, 225), M.GLOW)
        for gx in (-12, 12):
            b.k.box(x+gx, 1.8, z-dp/2-.22, 14, 1.5, .06, (110, 165, 185), M.GLASS)
        t1 = Text(parent=self.root, text="PLANT EDUCATION HALL", origin=(0, 0),
                  position=(x, 4.1, z-dp/2-.35), color=color.Color(.1, .12, .16, 1))
        t1.scale = min(40, 17.0 / max(t1.width, .01))
        for i, (sid, st) in enumerate(STATIONS.items()):
            sx, sz = x + (i - 2.5) * 7.0, z + dp/2 - 1.0
            b.box(sx, 0, sz, 1.8, 1.0, .8, (36, 41, 50), shadow=False)
            b.k.box(sx, 1.0, sz, 1.6, .08, .7, acc, M.GLOW)
            b.box(sx, 1.4, z+dp/2-.3, 4.8, 2.2, .1, (30, 35, 44), solid=False, shadow=False)
            b.k.box(sx, 3.55, z+dp/2-.34, 4.8, .08, .04, acc, M.GLOW)
            tx = Text(parent=self.root, text=st.short, origin=(0, 0), position=(sx, 2.6, z+dp/2-.42),
                      color=color.white)
            tx.scale = min(40, 4.3 / max(tx.width, .01))
            self.stations.append((sx, sz, sid))

    # ---- one method per architectural identity -------------------------------
    def _style_office(self, b, x, z, wall, acc, rng):
        b.box(x, 0, z+35, 55, 46, 28, wall, M.FACADE)
        b.box(x-43, 0, z+27, 28, 25, 34, wall, M.FACADE)
        b.box(x+43, 0, z+27, 28, 25, 34, wall, M.FACADE)
        b.box(x, 0, z+17, 30, 8, 9, (110, 165, 185), M.GLASS)
        b.box(x, 46, z+35, 57, 1.5, 30, acc, shadow=False)
        for fx in (-14, 0, 14):
            b.box(x+fx, 0, z-12, .2, 11, .2, (200, 200, 205), shadow=False)
            b.k.box(x+fx+1.4, 9.3, z-12, 2.6, 1.6, .08, acc)

    def _style_research(self, b, x, z, wall, acc, rng):
        b.box(x-35, 0, z+38, 58, 15, 32, wall, M.FACADE)
        b.box(x-35, 15, z+38, 40, 9, 22, (130, 195, 215), M.GLASS, shadow=False)
        b.tank(x+38, z+35, 25, 9, wall, M.CONCRETE, dome=True)
        b.box(x+5, 0, z+28, 30, 5, 7, (130, 195, 215), M.GLASS)
        b.box(x-5, 0, z-5, 34, 11, 18, wall, M.FACADE)
        b.box(x-5, 11, z-5, 35, .7, 19, acc, shadow=False)

    def _style_qa(self, b, x, z, wall, acc, rng):
        for i in range(3):
            b.box(x-45+i*45, 0, z+35, 37, 13+i*4, 36, wall, M.FACADE)
            b.box(x-45+i*45, 13+i*4, z+35, 38, 1, 37, acc, shadow=False)
        b.box(x, 0, z+8, 127, 4, 6, (140, 200, 165), M.GLASS)

    def _style_emergency(self, b, x, z, wall, acc, rng):
        b.box(x-15, 0, z+38, 95, 12, 32, wall, M.BRICK)
        for i in range(5):
            b.k.box(x-51+i*18, .2, z+21.8, 12, 7.5, .3, (224, 226, 230), M.METAL)
            b.box(x-51+i*18, .5, z+9, 3, 2.6, 7.5, (215, 35, 30))
            b.k.box(x-51+i*18, 3.1, z+7, 1.6, .35, .5, (70, 150, 255), M.GLOW)
        b.box(x+53, 0, z+43, 12, 31, 12, wall, M.BRICK)
        b.box(x+53, 31, z+43, 15, 4, 15, (120, 180, 200), M.GLASS, shadow=False)
        b.k.cylinder(x+44, .19, z-8, 15, .08, (65, 68, 74), M.ASPHALT, 32)
        b.k.box(x+44, .32, z-8, 14, .06, 2.2, acc)
        for hx in (-6, 6):
            b.k.box(x+44+hx, .32, z-8, 2.2, .06, 17, acc)

    def _style_workshop(self, b, x, z, wall, acc, rng):
        for i in range(2):
            zz = z + 8 + i*47
            b.box(x, 0, zz, 125, 14, 33, wall, M.METAL)
            for j in range(6):
                b.box(x-52+j*21, 14, zz, 15, 4.5, 33, (158, 190, 205), M.GLASS, shadow=False)
            b.k.box(x, 11, zz-16.6, 125, 1.2, .2, acc)
        b.box(x+10, 0, z-20, 9, 2.5, 5, (60, 110, 160), M.METAL)
        b.tank(x+27, z-20, 3, 7, (190, 195, 200), dome=True)

    def _style_substation(self, b, x, z, wall, acc, rng):
        b.box(x-48, 0, z+42, 43, 13, 30, wall, M.CONCRETE)
        b.k.box(x-48, 10, z+26.8, 40, 1, .2, acc)
        for i in range(3):
            for j in range(2):
                tx, tz = x+5+i*25, z+5+j*35
                b.box(tx, 0, tz, 9, 6, 6, (132, 145, 138), M.METAL)
                for p in (-2.5, 0, 2.5):
                    b.k.cylinder(tx+p, 6, tz, .45, 3.2, (170, 105, 70), sides=8)
        for tz in (-10, 60):
            for tx in (-8, 72):
                b.box(x+tx, 0, z+tz, 1, 22, 1, (150, 155, 160), M.METAL)
            b.k.box(x+32, 20, z+tz, 81, .6, .6, (150, 155, 160), M.METAL)
        for wx in (5, 30, 55):
            b.k.box(x+wx, 19.5, z+25, .12, .12, 70, (35, 35, 38))

    def _style_control(self, b, x, z, wall, acc, rng):
        b.box(x-10, 0, z+32, 100, 18, 48, wall, M.CONCRETE)
        for y in (5, 10.5):
            b.k.box(x-10, y, z+7.8, 98, 1.6, .2, acc, M.GLOW)
        b.box(x-10, 18, z+32, 55, 8, 28, (70, 140, 165), M.GLASS, shadow=False)
        b.box(x+61, 0, z+53, 3, 52, 3, (195, 200, 205), M.METAL)
        for y in (30, 39, 47):
            b.k.lathe(x+61, z+53, [(.5, y), (4, y+1.4), (.5, y+2)], (235, 238, 240), sides=14)
        b.k.box(x+61, 52, z+53, 1, 1, 1, (255, 50, 40), M.GLOW)

    def _style_civil(self, b, x, z, wall, acc, rng):
        b.box(x-37, 0, z+43, 66, 18, 28, wall, M.CONCRETE)
        for lvl in range(5):
            b.k.box(x+42, 6+lvl*6, z+33, 48, .6, 42, (188, 186, 180), M.CONCRETE)
        for px in (-22, 0, 22):
            for pz in (-19, 0, 19):
                b.box(x+42+px, 0, z+33+pz, 1.2, 30, 1.2, (170, 168, 162), M.CONCRETE, shadow=False)
        b.s.shadow(x+42, z+33, 48, 30, 42, SUN)
        b.box(x+3, 0, z+4, 2.4, 55, 2.4, acc, M.METAL)
        b.k.box(x+25, 53, z+4, 66, 2, 2, acc, M.METAL)
        b.k.box(x-6, 50, z+4, 6, 4, 4, (90, 95, 100), M.CONCRETE)
        b.k.box(x+48, 35, z+4, .15, 18, .15, (40, 40, 40))
        for i in range(4):
            b.box(x-55+i*11, 0, z-8, 8, 2+i*.8, 6, (150, 148, 142), M.CONCRETE)

    def _style_mining(self, b, x, z, wall, acc, rng):
        b.box(x-48, 0, z+48, 42, 12, 24, wall, M.METAL)
        for lx, lz in ((-6, -6), (6, -6), (-6, 6), (6, 6)):
            b.box(x+10+lx, 0, z+38+lz, 1.3, 34, 1.3, (75, 80, 88), M.METAL, shadow=False)
        b.s.shadow(x+10, z+38, 13, 34, 13, SUN)
        for y in (11, 22, 33):
            b.k.box(x+10, y, z+38, 14, 1, 14, (75, 80, 88), M.METAL)
        b.k.lathe(x+10, z+38, [(4.5, 35), (4.5, 36.5), (.1, 36.5)], acc, sides=18)
        for px, pz, r in ((50, 40, 22), (58, -2, 15), (-4, -2, 12)):
            h = r*.62
            b.k.lathe(x+px, z+pz, [(r, 0), (r*.55, h*.55), (.1, h)], (142, 112, 78), M.GRASS, 14)
            b.c.add(x+px-r*.65, 0, z+pz-r*.65, x+px+r*.65, h, z+pz+r*.65)
        for _ in range(16):
            px, pz, q = x+rng.uniform(-65, -12), z+rng.uniform(-18, 27), rng.uniform(1, 3.2)
            b.box(px, 0, pz, q*1.5, q, q*1.2, (128+rng.randint(-20, 25),)*3, shadow=False)

    def _style_foundry(self, b, x, z, wall, acc, rng):
        b.box(x-10, 0, z+35, 115, 21, 48, wall, M.BRICK)
        for j in range(5):
            b.box(x-55+j*23, 21, z+35, 16, 5, 48, (80, 84, 90), M.METAL, shadow=False)
        for i, sx in enumerate((-35, 5, 40)):
            b.tank(x+sx, z+68, 3, 48+i*5, (168, 98, 76), M.BRICK)
        b.k.box(x-10, 2, z+10.8, 22, 9, .2, acc, M.GLOW)
        for i in range(3):
            b.box(x+15+i*15, 0, z-12, 11, 2.5, 4, (145, 155, 165), M.METAL)

    def _style_power(self, b, x, z, wall, acc, rng):
        for sx in (-43, 0):
            prof = [(19.5, 0), (15.5, 20), (12.8, 40), (12, 50), (13, 58), (14.5, 64)]
            b.k.lathe(x+sx-3, z+50, prof, wall, M.CONCRETE, 40)
            self.col.add(x+sx-19, 0, z+34, x+sx+13, 64, z+66)
            b.s.shadow(x+sx-3, z+50, 30, 64, 30, SUN)
            self.puffs.append((x+sx-3, 64, z+50))
        b.tank(x+52, z+48, 19, 34, (218, 216, 208), M.CONCRETE, dome=True)
        b.box(x+22, 0, z+3, 92, 23, 28, (176, 190, 200), M.METAL)
        b.k.box(x+22, 19, z-11.2, 92, 1.4, .2, acc, M.GLOW)
        for i in range(3):
            b.tank(x-58+i*13, z-5, 5, 12, (200, 205, 210), dome=True)
        b.k.box(x+45, 9, z+23, 3, 3, 16, (215, 130, 50), M.METAL)

    def _style_radiation(self, b, x, z, wall, acc, rng):
        b.box(x-5, 0, z+40, 112, 16, 34, wall, M.FACADE)
        b.box(x-5, 16, z+40, 114, 1.4, 36, acc, shadow=False)
        b.box(x-5, 0, z+7, 46, 8, 22, (180, 184, 186), M.CONCRETE)
        for i in range(4):
            mx = x+30+i*12
            b.box(mx, 0, z-9, .35, 9, .35, (210, 215, 220), M.METAL, shadow=False)
            b.k.box(mx, 9, z-9, 2, 1.3, 2, (245, 246, 248))
            b.k.box(mx, 10.3, z-9, .5, .5, .5, (80, 240, 120), M.GLOW)
        for px in (-58, -48):
            b.tank(x+px, z-2, 4, 9, acc, M.METAL, dome=True)

    # ---- runtime -------------------------------------------------------------
    def apply(self, preset):
        self.preset = preset
        for trees, ent in self.tree_roots:
            for c in [c for c in ent.children if c.name == "trees"]:
                destroy(c)
            keep = M.MeshKit()
            per = len(trees.v) // 28
            n = int(28 * preset["trees"])
            cut = n * per
            keep.v, keep.n, keep.c, keep.uv = trees.v[:cut], trees.n[:cut], trees.c[:cut], trees.uv[:cut]
            keep.t = [t for t in trees.t if max(t) < cut]
            keep.build(city_shader, parent=ent).name = "trees"
            for c in ent.children:
                if c.name == "shadows":
                    c.enabled = preset["shadows"]
        scene.set_shader_input("fog", Vec4(preset["view_distance"] * 1.6, 0, 0, 0))
        for _, e in getattr(self, "steam", []):
            destroy(e)
        self.steam = []
        for i in range(preset["steam"] * len(self.puffs)):
            e = Entity(parent=self.root, model="sphere", unlit=True, color=color.Color(1, 1, 1, .2))
            e.set_depth_write(False)
            self.steam.append((i, e))

    def update(self, t, x, z, eye):
        far = self.preset["view_distance"] + L.PITCH * .75
        for ent, cx, cz in self.roots:
            on = (cx-x)**2 + (cz-z)**2 < far*far
            if ent.enabled != on:
                ent.enabled = on
        self.sky.position = eye
        for i, e in self.steam:
            px, py, pz = self.puffs[i % len(self.puffs)]
            life = (t*.045 + i / max(len(self.steam), 1) * 1.618) % 1
            e.position = (px + life*42 + math.sin(i*3)*4, py + life*62, pz + math.cos(i*5)*5)
            e.scale = 16 + life*42
            e.color = color.Color(1, 1, 1, .24 * math.sin(life*math.pi))
