"""Where the shop's bookings are kept: one JSON file.

SHOP_DATA, an environment variable, can name another file. Tests and
evaluations use it, so that every run starts from its own fresh copy.
"""

import json
import os
from pathlib import Path

HERE = Path(__file__).parent
START = HERE / "start.json"


def data_path():
    return Path(os.environ.get("SHOP_DATA") or HERE / "bookings.json")


def load():
    path = data_path()
    if not path.exists():
        path = START
    return json.loads(path.read_text(encoding="utf-8"))


def save(data):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    data_path().write_text(text + "\n", encoding="utf-8")


def reset():
    """Puts the bookings back to how they are in start.json."""
    save(json.loads(START.read_text(encoding="utf-8")))
