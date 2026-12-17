"""Batched procedural geometry. One MeshKit becomes one draw call."""
import math

from ursina import Entity, Mesh, Vec2, Vec3, Vec4

# material ids, read by the shader
PLAIN, ASPHALT, CONCRETE, FACADE, GRASS, BRICK, GLASS, GLOW, METAL, PAVING = range(10)


def col(rgb, a=1.0):
    return Vec4(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, a)


class MeshKit:
    def __init__(self):
        self.v, self.t, self.c, self.n, self.uv = [], [], [], [], []

    def quad(self, pts, normal, color, mat):
        i = len(self.v)
        for p in pts:
            self.v.append(Vec3(*p))
            self.n.append(Vec3(*normal))
            self.c.append(color)
            self.uv.append(Vec2(mat, 0))
        self.t += [(i, i + 1, i + 2), (i, i + 2, i + 3)]

    def flat(self, x0, z0, x1, z1, y, rgb, mat=PLAIN):
        self.quad([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, 1, 0), col(rgb), mat)

    def box(self, x, y, z, w, h, d, rgb, mat=PLAIN):
        """x,z = centre; y = bottom."""
        a, b, e, f, g, k = x - w/2, x + w/2, y, y + h, z - d/2, z + d/2
        c = col(rgb)
        q = self.quad
        q([(a,e,g),(b,e,g),(b,f,g),(a,f,g)], (0,0,-1), c, mat)
        q([(b,e,k),(a,e,k),(a,f,k),(b,f,k)], (0,0,1), c, mat)
        q([(a,e,k),(a,e,g),(a,f,g),(a,f,k)], (-1,0,0), c, mat)
        q([(b,e,g),(b,e,k),(b,f,k),(b,f,g)], (1,0,0), c, mat)
        q([(a,f,g),(b,f,g),(b,f,k),(a,f,k)], (0,1,0), c, PLAIN if mat == FACADE else mat)
        q([(a,e,k),(b,e,k),(b,e,g),(a,e,g)], (0,-1,0), c, PLAIN)

    def lathe(self, x, z, profile, rgb, mat=PLAIN, sides=28):
        """Surface of revolution. profile = [(radius, height), ...] bottom to top."""
        c = col(rgb)
        for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
            slope = math.atan2(r0 - r1, max(y1 - y0, 1e-6))
            for s in range(sides):
                i = len(self.v)
                for a_i, r, y in ((s, r0, y0), (s+1, r0, y0), (s+1, r1, y1), (s, r1, y1)):
                    a = a_i / sides * math.tau
                    self.v.append(Vec3(x + math.cos(a)*r, y, z + math.sin(a)*r))
                    self.n.append(Vec3(math.cos(a)*math.cos(slope), math.sin(slope), math.sin(a)*math.cos(slope)))
                    self.c.append(c)
                    self.uv.append(Vec2(mat, 0))
                self.t += [(i, i+1, i+2), (i, i+2, i+3)]

    def cylinder(self, x, y, z, r, h, rgb, mat=PLAIN, sides=20):
        self.lathe(x, z, [(r, y), (r, y+h), (0.001, y+h)], rgb, mat, sides)

    def dome(self, x, y, z, r, rgb, mat=PLAIN):
        self.lathe(x, z, [(max(.001, r*math.cos(i/8*math.pi/2)), y + r*math.sin(i/8*math.pi/2)) for i in range(9)], rgb, mat)

    def shadow(self, x, z, w, h, d, sun):
        """Baked ground shadow: the footprint swept away from the sun."""
        ox, oz = -sun[0] / sun[1] * h, -sun[2] / sun[1] * h
        pts = []
        for px, pz in ((x-w/2, z-d/2), (x+w/2, z-d/2), (x+w/2, z+d/2), (x-w/2, z+d/2)):
            pts += [(px, pz), (px+ox, pz+oz)]
        pts = sorted(set(pts))
        def half(seq):
            out = []
            for p in seq:
                while len(out) >= 2 and ((out[-1][0]-out[-2][0])*(p[1]-out[-2][1]) - (out[-1][1]-out[-2][1])*(p[0]-out[-2][0])) <= 0:
                    out.pop()
                out.append(p)
            return out[:-1]
        hull = half(pts) + half(pts[::-1])
        i = len(self.v)
        for px, pz in hull:
            self.v.append(Vec3(px, 0.26, pz))
            self.n.append(Vec3(0, 1, 0))
            self.c.append(Vec4(.03, .04, .07, .30))
            self.uv.append(Vec2(GLOW, 0))
        self.t += [(i, i+j, i+j+1) for j in range(1, len(hull)-1)]

    def build(self, shader, **kw):
        if not self.v:
            return Entity(**kw)
        mesh = Mesh(vertices=self.v, triangles=self.t, colors=self.c, normals=self.n, uvs=self.uv, static=True)
        return Entity(model=mesh, shader=shader, double_sided=True, **kw)
