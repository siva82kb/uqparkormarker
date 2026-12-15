"""Keep the cycles' folder on this computer and its twin on the RDM in step.

The two folders have the same layout (cycle_paths.py). `sync` looks at both
and carries what is new in either direction:

  - A file that is on one side only is copied to the other.
  - A file that is on both sides and differs: the one changed more recently
    is copied over the other. This arises only for the few files that are
    rewritten (a running check's status and log); everything else is written
    once and never changed.
  - Nothing is ever deleted by a sync. A cycle's files leave only by being
    archived (cycle_history.py), which is recorded in the history so that
    another computer does not carry them back.

Left out of the sync: clips (they are shared as one zip per participant, and
can be cut again), half-written files, the history (cycle_history.py adds to
it under its own rules) and the admin lock (admin_lock.py; it is only ever on
the RDM).

Every copy is written under a temporary name and renamed, so a file with its
final name is always whole, and it keeps the time its original was changed,
so the two sides agree afterwards. A failure raises OSError; callers treat
it as "the RDM cannot be reached", change nothing further, and try later.
"""

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

PARTIAL = ".part"
SKIP_ENDINGS = (".mp4", PARTIAL)
SKIP_NAMES = ("cycles.csv", "_admin.lock", "_synced.txt")
CLOSE_ENOUGH = 2.0          # seconds: drives keep times to different precisions


@dataclass
class Carried:
    up: int = 0             # files copied to the RDM
    down: int = 0           # files copied to this computer

    def __add__(self, other: "Carried") -> "Carried":
        return Carried(self.up + other.up, self.down + other.down)


def copy(source: Path, target: Path) -> None:
    """Copy one file whole, keeping the time it was last changed."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + PARTIAL)
    shutil.copyfile(source, partial)
    changed = source.stat()
    os.utime(partial, (changed.st_atime, changed.st_mtime))
    os.replace(partial, target)


def sync(here: Path, there: Path) -> Carried:
    """Carry what is new between a folder on this computer (`here`) and its
    twin on the RDM (`there`), in both directions."""
    here, there = Path(here), Path(there)
    ours, theirs = _files(here), _files(there)
    carried = Carried()
    for name in sorted(ours.keys() | theirs.keys()):
        mine, yours = ours.get(name), theirs.get(name)
        if yours is None or (mine and _newer(mine, yours)):
            copy(here / name, there / name)
            carried.up += 1
        elif mine is None or _newer(yours, mine):
            copy(there / name, here / name)
            carried.down += 1
    return carried


def _files(root: Path) -> dict[str, tuple[int, float]]:
    """Every file under a folder that takes part in the sync: its path within
    the folder, with its size and the time it was last changed."""
    found = {}
    if not root.is_dir():
        return found
    for folder, _, names in os.walk(root):
        for name in names:
            if name in SKIP_NAMES or name.lower().endswith(SKIP_ENDINGS):
                continue
            file = Path(folder) / name
            about = file.stat()
            found[file.relative_to(root).as_posix()] = (about.st_size, about.st_mtime)
    return found


def _newer(one: tuple[int, float], other: tuple[int, float]) -> bool:
    """Do the two differ, with `one` the more recently changed?"""
    differ = one[0] != other[0] or abs(one[1] - other[1]) > CLOSE_ENOUGH
    return differ and one[1] > other[1]
