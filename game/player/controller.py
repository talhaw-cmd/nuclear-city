"""Player avatar and the five camera modes."""
import math

from panda3d.core import Vec4
from ursina import Entity, camera, destroy, held_keys, mouse, scene

from ..world import layout as L
from ..world import meshkit as M
from ..world.shader import city_shader
from .motion import step

MODES = ["First person", "Third person", "Orbit", "Free inspection", "Cinematic"]
EYE = 1.7


class Avatar:
    def __init__(self, uniform=(251, 146, 60)):
        sleeve = tuple(int(v * .88) for v in uniform)
        k = M.MeshKit()
        k.box(0, .82, 0, .46, .68, .26, uniform)
        k.box(0, 1.5, 0, .26, .28, .26, (205, 160, 130))
        k.box(0, 1.75, 0, .34, .14, .38, (245, 247, 250))
        self.root = k.build(city_shader)
        self.limbs = []
        for x, y, w, h, c, sign in ((-.13, .84, .19, .84, (45, 52, 66), 1), (.13, .84, .19, .84, (45, 52, 66), -1),
                                    (-.32, 1.46, .15, .66, sleeve, -1), (.32, 1.46, .15, .66, sleeve, 1)):
            lk = M.MeshKit()
            lk.box(0, -h, 0, w, h, .2, c)
            self.limbs.append((lk.build(city_shader, parent=self.root, position=(x, y, 0)), sign))
        self.phase = 0

    def animate(self, speed, dt):
        self.phase += speed * dt * 1.6
        swing = math.sin(self.phase) * min(speed * 6, 42)
        for e, sign in self.limbs:
            e.rotation_x = swing * sign


class Player:
    def __init__(self, settings, city):
        self.s, self.city = settings, city
        self.avatar = Avatar()
        self.mode = 0
        self.t = 0
        self.reset()

    def set_uniform(self, rgb):
        destroy(self.avatar.root)
        self.avatar = Avatar(tuple(rgb))

    def reset(self, x=None, z=None, yaw=0):
        if x is None or self.city.col.blocked(x, z):
            x, z = L.arrival_point(L.DISTRICTS[0])
            yaw = 0
        self.x, self.z, self.yaw, self.pitch = x, z, yaw, 5
        self.face = yaw
        self.enter_mode(self.mode)

    def cycle(self):
        self.enter_mode((self.mode + 1) % len(MODES))

    def enter_mode(self, mode):
        self.mode = mode
        self.t = 0
        self.free = [self.x, 6.0, self.z]
        if MODES[mode] == "Orbit":
            d = L.district_at(self.x, self.z) or min(
                L.DISTRICTS, key=lambda d: math.dist(L.center(d), (self.x, self.z)))
            self.target = L.center(d)
            self.orbit_dist, self.pitch = 190.0, 28

    def scroll(self, direction):
        if MODES[self.mode] == "Orbit":
            self.orbit_dist = min(360, max(70, self.orbit_dist * (0.9 if direction > 0 else 1.11)))

    def update(self, dt):
        name = MODES[self.mode]
        c = self.s.controls
        if mouse.locked and name != "Cinematic":
            k = 40 * self.s.sensitivity
            self.yaw += mouse.velocity[0] * k
            self.pitch = max(-80, min(80, self.pitch - mouse.velocity[1] * k))
        fwd = held_keys[c["forward"]] - held_keys[c["back"]]
        right = held_keys[c["right"]] - held_keys[c["left"]]
        sprint = bool(held_keys[c["sprint"]])
        speed = 0
        yr, pr = math.radians(self.yaw), math.radians(self.pitch)
        look = (math.sin(yr) * math.cos(pr), -math.sin(pr), math.cos(yr) * math.cos(pr))

        if name in ("First person", "Third person"):
            ox, oz = self.x, self.z
            self.x, self.z = step(self.city.col, self.x, self.z, self.yaw, fwd, right, sprint, dt)
            speed = math.hypot(self.x - ox, self.z - oz) / max(dt, 1e-6)
            if speed > .1:
                self.face = self.yaw if name == "First person" else math.degrees(math.atan2(self.x - ox, self.z - oz))
            if name == "First person":
                camera.position = (self.x, EYE, self.z)
            else:
                head = (self.x, 2.0, self.z)
                back = tuple(-v for v in look)
                dist = self.city.col.clear_distance(head, back, 5.5)
                camera.position = tuple(head[i] + back[i] * dist for i in range(3))
            camera.rotation = (self.pitch, self.yaw, 0)
        elif name == "Orbit":
            self.pitch = max(8, self.pitch)
            self.yaw += fwd * 0 + right * 45 * dt
            self.orbit_dist = min(360, max(70, self.orbit_dist - fwd * 90 * dt))
            yr, pr = math.radians(self.yaw), math.radians(self.pitch)
            tx, tz = self.target
            h = math.cos(pr) * self.orbit_dist
            camera.position = (tx - math.sin(yr) * h, 15 + math.sin(pr) * self.orbit_dist, tz - math.cos(yr) * h)
            camera.rotation = (self.pitch, self.yaw, 0)
        elif name == "Free inspection":
            v = (60 if sprint else 25) * dt
            f = self.free
            f[0] += (look[0] * fwd + math.cos(yr) * right) * v
            f[1] = min(250, max(1, f[1] + look[1] * fwd * v))
            f[2] += (look[2] * fwd - math.sin(yr) * right) * v
            f[0] = min(L.W, max(-L.W, f[0]))
            f[2] = min(L.D, max(-L.D, f[2]))
            camera.position = tuple(f)
            camera.rotation = (self.pitch, self.yaw, 0)
        else:
            self.t += dt
            a = self.t * .07
            x, y, z = math.sin(a) * 570, 175 + math.sin(a * 1.7) * 55, -math.cos(a) * 470
            camera.position = (x, y, z)
            camera.rotation = (math.degrees(math.atan2(y - 20, math.hypot(x, z))), math.degrees(math.atan2(-x, -z)), 0)

        a = self.avatar.root
        a.enabled = name != "First person"
        a.position = (self.x, .2, self.z)
        a.rotation_y = self.face
        self.avatar.animate(speed, dt)
        eye = camera.world_position
        scene.set_shader_input("eye", Vec4(eye[0], eye[1], eye[2], 0))
        cine = name in ("Cinematic", "Orbit", "Free inspection")
        if cine:
            self.city.update(self.city_time, 0, 0, eye)
        else:
            self.city.update(self.city_time, self.x, self.z, eye)

    city_time = 0
