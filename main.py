"""NUCLEAR CITY - run with:  python main.py"""
import importlib.metadata
import os
import sys
import traceback
from pathlib import Path

# Ursina scans every installed package just to print its own version number.
# That can take a very long time on Windows, so answer it directly.
importlib.metadata.packages_distributions = lambda: {"ursina": ["ursina"]}

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

try:
    import ursina  # noqa: F401
except ImportError:
    sys.exit("Ursina is not installed. Run:  python -m pip install -r requirements.txt")

from ursina import application  # noqa: E402

application.asset_folder = ROOT

if __name__ == "__main__":
    try:
        from game.app import run
        run()
    except Exception:
        traceback.print_exc()
        (ROOT / "user_data").mkdir(exist_ok=True)
        (ROOT / "user_data" / "crash.log").write_text(traceback.format_exc(), encoding="utf-8")
        sys.exit(1)
