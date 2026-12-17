"""Pure-Python collision against axis-aligned boxes. Independent of rendering."""
import math

CELL = 25.0


class CollisionWorld:
    def __init__(self):
        self.boxes = []
        self.grid = {}

    def add(self, x0, y0, z0, x1, y1, z1):
        b = (x0, y0, z0, x1, y1, z1)
        self.boxes.append(b)
        for i in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
            for j in range(math.floor(z0 / CELL), math.floor(z1 / CELL) + 1):
                self.grid.setdefault((i, j), []).append(b)

    def near(self, x, z):
        i, j = math.floor(x / CELL), math.floor(z / CELL)
        for a in (i - 1, i, i + 1):
            for b in (j - 1, j, j + 1):
                yield from self.grid.get((a, b), ())

    def blocked(self, x, z, r=0.35, y0=0.3, y1=1.8):
        for bx0, by0, bz0, bx1, by1, bz1 in self.near(x, z):
            if by1 > y0 and by0 < y1 and bx0 - r < x < bx1 + r and bz0 - r < z < bz1 + r:
                return True
        return False

    def move(self, x, z, dx, dz, r=0.35):
        """Move with wall sliding. Sub-stepped so fast frames can't tunnel."""
        steps = max(1, math.ceil(max(abs(dx), abs(dz)) / 0.15))
        dx, dz = dx / steps, dz / steps
        for _ in range(steps):
            if not self.blocked(x + dx, z, r):
                x += dx
            if not self.blocked(x, z + dz, r):
                z += dz
        return x, z

    def clear_distance(self, origin, direction, max_dist, step=0.15):
        """How far a camera can travel from origin before entering geometry."""
        d = step
        while d <= max_dist:
            x, y, z = (origin[k] + direction[k] * d for k in range(3))
            if y < 0.2 or self.blocked(x, z, 0.15, y - 0.15, y + 0.15):
                return max(0.0, d - step)
            d += step
        return max_dist
