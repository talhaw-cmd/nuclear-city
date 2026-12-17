"""City grid maths shared by the world builder, the map and the HUD."""
from ..core.paths import CONFIG
from ..core.storage import read_json

COLS, ROWS = 4, 3
PITCH = 165.0
ROAD = 15.0
SIDEWALK = 3.0
LOT = PITCH - ROAD
W, D = COLS * PITCH, ROWS * PITCH

DISTRICTS = read_json(CONFIG / "districts.json", [])
if len(DISTRICTS) != COLS * ROWS:
    raise RuntimeError("config/districts.json is missing or invalid")


def center(d):
    c, r = d["cell"]
    return (c + 0.5) * PITCH - W / 2, D / 2 - (r + 0.5) * PITCH


def district_at(x, z):
    for d in DISTRICTS:
        cx, cz = center(d)
        if abs(x - cx) <= LOT / 2 and abs(z - cz) <= LOT / 2:
            return d
    return None


def arrival_point(d):
    cx, cz = center(d)
    return cx, cz - LOT / 2 + 8
