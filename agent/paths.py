"""Keeps file names inside one working folder."""

from pathlib import Path


class OutsideFolder(Exception):
    """The path leads out of the working folder."""


def inside(folder, name):
    """The full path of name in folder. Raises OutsideFolder if it leads out."""
    folder = Path(folder).resolve()
    path = (folder / name).resolve()
    if not path.is_relative_to(folder):
        raise OutsideFolder(f"{name} is outside the working folder. Use a path inside it, such as notes.txt.")
    return path
