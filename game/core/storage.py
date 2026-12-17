"""Settings and save files. No rendering code here."""
import copy
import json
import logging
import math
import os
from pathlib import Path

from .paths import CONFIG, USER_DATA

log = logging.getLogger(__name__)


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as e:
        log.warning("Could not read %s: %s", path, e)
        return default


def write_json(path, data):
    """Atomic: a crash mid-write leaves the previous file intact."""
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
        return True
    except OSError as e:
        log.error("Could not write %s: %s", path, e)
        return False


class Settings:
    def __init__(self, path=None):
        self.path = path or USER_DATA / "settings.json"
        self.defaults = read_json(CONFIG / "defaults.json", None)
        if not self.defaults:
            raise RuntimeError("config/defaults.json is missing or invalid")
        self.presets = self.defaults["presets"]
        saved = read_json(self.path, {})
        saved = saved if isinstance(saved, dict) else {}
        self.graphics = saved.get("graphics", self.defaults["graphics"])
        if self.graphics not in self.presets:
            self.graphics = self.defaults["graphics"]
        try:
            self.sensitivity = min(3.0, max(0.3, float(saved.get("sensitivity", 1))))
        except (TypeError, ValueError):
            self.sensitivity = 1.0
        self.controls = copy.deepcopy(self.defaults["controls"])
        for k, v in (saved.get("controls") or {}).items():
            if k in self.controls and isinstance(v, str):
                self.controls[k] = v

    @property
    def preset(self):
        return self.presets[self.graphics]

    def rebind(self, action, key):
        """Bind key to action. If another action used it, the two swap."""
        old = self.controls[action]
        for other, bound in self.controls.items():
            if bound == key and other != action:
                self.controls[other] = old
        self.controls[action] = key
        self.save()

    def reset_controls(self):
        self.controls = copy.deepcopy(self.defaults["controls"])
        self.save()

    def save(self):
        return write_json(self.path, {"graphics": self.graphics,
                                      "sensitivity": self.sensitivity,
                                      "controls": self.controls})


class SaveGame:
    VERSION = 1

    def __init__(self, path=None):
        self.path = path or USER_DATA / "save.json"

    def load(self):
        d = read_json(self.path, None)
        try:
            out = {k: float(d[k]) for k in ("x", "z", "yaw")}
            if not all(math.isfinite(v) for v in out.values()):
                return None
            out["visited"] = [str(v) for v in d.get("visited", [])]
            return out
        except (TypeError, KeyError, ValueError):
            return None

    def save(self, x, z, yaw, visited):
        return write_json(self.path, {"version": self.VERSION, "x": x, "z": z,
                                      "yaw": yaw, "visited": sorted(visited)})
