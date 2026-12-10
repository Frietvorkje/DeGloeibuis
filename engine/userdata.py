"""Small JSON files with things the user keeps: presets and the song log.

Windows: %LOCALAPPDATA%\\DeGloeibuis   Linux: ~/.local/share/gloeibuis
"""
from __future__ import annotations

import json
import os
import sys


def data_folder() -> str:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "DeGloeibuis")
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "gloeibuis")


def load_json(name: str, default):
    try:
        with open(os.path.join(data_folder(), name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(name: str, data) -> bool:
    """Write atomically, so a crash halfway never leaves a broken file behind."""
    path = os.path.join(data_folder(), name)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        return True
    except OSError:
        return False
