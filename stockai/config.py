import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config.json")


def load_config(path=None):
    with open(path or CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("initial_cash", 100000)
    cfg.setdefault("watchlist", [])
    return cfg


def dirs():
    out = {
        "root": ROOT,
        "data": os.path.join(ROOT, "data"),
        "state": os.path.join(ROOT, "state"),
        "reports": os.path.join(ROOT, "reports"),
    }
    for p in out.values():
        os.makedirs(p, exist_ok=True)
    return out
