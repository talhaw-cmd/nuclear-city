from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
ASSETS = ROOT / "assets"
USER_DATA = ROOT / "user_data"
USER_DATA.mkdir(exist_ok=True)
