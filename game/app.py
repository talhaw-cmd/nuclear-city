"""Game state machine. Owns the single Ursina application."""
import logging
import math
import time as systime

from panda3d.core import Vec4
from ursina import Entity, Ursina, application, camera, color, mouse, scene, time, window

from .core.paths import USER_DATA
from .core.storage import SaveGame, Settings


def run():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.FileHandler(USER_DATA / "game.log", encoding="utf-8"),
                                  logging.StreamHandler()])
    app = Ursina(title="Nuclear City", development_mode=False, borderless=False, vsync=True)
    window.color = color.Color(.70, .79, .87, 1)
    for name in ("exit_button", "fps_counter", "entity_counter", "collider_counter", "cog_button"):
        w = getattr(window, name, None)
        if w:
            w.enabled = False
    Game()
    app.run()


class Game(Entity):
    def __init__(self):
        super().__init__()
        from .player.controller import MODES, Player
        from .ui.hud import HUD
        from .ui.screens import Screens
        from .ui.career import CareerUI
        from .ui.plant import PlantUI
        from .careers.progress import Profile, load_careers
        from .world.city import City, SUN
        self.modes = MODES
        self.settings, self.saves = Settings(), SaveGame()
        t0 = systime.perf_counter()
        self.city = City(self.settings.preset)
        logging.getLogger(__name__).info("City generated in %.2fs", systime.perf_counter() - t0)
        scene.set_shader_input("sun", Vec4(*SUN, 0))
        scene.set_shader_input("eye", Vec4(0, 100, 0, 0))
        camera.clip_plane_near = .15
        camera.clip_plane_far = 4000
        camera.fov = 75
        self.player = Player(self.settings, self.city)
        self.profile = Profile(load_careers())
        self.apply_character()
        self.careers = CareerUI(self)
        self.plant = PlantUI(self)
        self.visited = set()
        self.playing = False
        self.hud = HUD(self)
        self.screens = Screens(self)
        self.to_menu()

    def apply_character(self):
        a = self.profile.active
        self.player.set_uniform(self.profile.careers[a]["uniform"] if a else (251, 146, 60))

    # ---- state changes -------------------------------------------------------
    def to_menu(self):
        self.playing = False
        self.hud.close_map()
        self.hud.root.enabled = False
        mouse.locked = False
        self.player.enter_mode(self.modes.index("Cinematic"))
        self.screens.main()

    def new_game(self):
        self.visited = set()
        self.player.mode = 0
        self.player.reset()
        self.resume()
        self.hud.notify("Welcome to Nuclear City")

    def continue_game(self):
        d = self.saves.load()
        if not d:
            return self.screens.message("Save file", "The save file could not be read. Start a new game.")
        self.visited = set(d["visited"])
        self.player.mode = 0
        self.player.reset(d["x"], d["z"], d["yaw"])
        self.resume()

    def resume(self):
        self.plant.close()
        self.careers.close()
        self.screens.close()
        self.screens.back_to = "main"
        self.hud.close_map()
        self.playing = True
        self.hud.root.enabled = True
        mouse.locked = True

    def pause(self):
        self.playing = False
        mouse.locked = False
        self.screens.pause()

    def save(self):
        p = self.player
        ok = self.saves.save(p.x, p.z, p.yaw, self.visited)
        if self.screens.name == "pause":
            self.screens.message("Save game", "Game saved." if ok else "Saving failed. See user_data/game.log")
        else:
            self.hud.notify("Game saved" if ok else "Saving failed")

    def quit(self):
        if self.screens.name == "pause":
            self.saves.save(self.player.x, self.player.z, self.player.yaw, self.visited)
        application.quit()

    def travel(self, d):
        from .world.layout import arrival_point
        x, z = arrival_point(d)
        self.player.mode = 0
        self.player.reset(x, z, 0)
        self.resume()
        self.hud.notify(f"Arrived: {d['name']}")

    def kiosk(self):
        p = self.player
        if p.mode > 1:
            return None
        for x, z, d in self.city.kiosks:
            if math.hypot(x - p.x, z - p.z) < 2.6:
                return d
        return None

    def station(self):
        p = self.player
        if p.mode > 1:
            return None
        for x, z, sid in self.city.stations:
            if math.hypot(x - p.x, z - p.z) < 2.6:
                return sid
        return None

    # ---- engine callbacks ----------------------------------------------------
    def input(self, key):
        if self.plant.view:
            if key == "escape":
                self.plant.leave()
            elif key == "r":
                self.plant.reset()
            return
        if self.careers.view:
            if key == "escape":
                self.careers.escape()
            return
        if self.screens.key(key):
            return
        c = self.settings.controls
        key = {"left shift": "shift", "right shift": "shift"}.get(key, key)
        if key == "escape":
            if self.hud.map:
                self.resume()
            elif self.playing:
                self.pause()
            elif self.screens.name == "pause":
                self.resume()
            elif self.screens.name in ("settings", "message"):
                self.screens.back()
            return
        if self.hud.map:
            if key == c["map"]:
                self.resume()
            return
        if not self.playing:
            return
        if key in ("scroll up", "scroll down"):
            self.player.scroll(1 if key == "scroll up" else -1)
        elif key == c["camera"]:
            self.player.cycle()
        elif key == c["map"]:
            self.playing = False
            mouse.locked = False
            self.hud.toggle_map()
        elif key == c["save"]:
            self.save()
        elif key == c["missions"]:
            self.hud.notify("Missions arrive in Milestone 5")
        elif key == c["interact"]:
            d = self.kiosk()
            sid = self.station()
            if sid:
                mouse.locked = False
                self.plant.open(sid)
            elif d and d["id"] == "admin":
                mouse.locked = False
                self.careers.open("game")
            elif d:
                self.playing = False
                mouse.locked = False
                self.screens.back_to = "game"
                self.screens.message(d["name"], d["info"])

    def update(self):
        dt = min(time.dt, 1 / 20)
        p = self.player
        p.city_time += dt
        if self.playing or self.screens.name == "main" or (self.careers.view and self.careers.origin == "main"):
            p.update(dt)
        if self.playing:
            from .world.layout import district_at
            d = district_at(p.x, p.z)
            if d and p.mode < 2:
                self.visited.add(d["id"])
            self.hud.update(p, self.modes[p.mode], self.kiosk(), dt, self.station())
        self.plant.update()
