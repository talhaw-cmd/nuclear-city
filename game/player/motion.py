"""Player movement maths. No rendering code, so it can be unit tested."""
import math

WALK, SPRINT = 6.0, 13.0


def step(world, x, z, yaw_deg, forward, right, sprinting, dt):
    """Return the new (x, z) after dt seconds of input."""
    length = math.hypot(forward, right)
    if length == 0:
        return x, z
    speed = (SPRINT if sprinting else WALK) * dt / max(length, 1.0)
    a = math.radians(yaw_deg)
    dx = (math.sin(a) * forward + math.cos(a) * right) * speed
    dz = (math.cos(a) * forward - math.sin(a) * right) * speed
    return world.move(x, z, dx, dz)
