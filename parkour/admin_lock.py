"""One admin works in the cycles' folder at a time.

    <cycles' folder on the RDM>/_admin.lock

Anything an admin does that changes the cycles' folder (a data check,
archiving a cycle, returning to a cycle) first takes this lock, and gives it
back when done. The file says who holds it: the admin's name, the computer,
what they are doing, since when, and when the app last reported in. Another
admin's app sees it and does not start; it says who is at work.

A lock left behind (the app was closed, the computer lost power) would shut
everyone out. So while work runs, the app rewrites the "alive" time every
half minute, and a lock whose "alive" time is a few minutes old counts as
abandoned: it can be taken over, after the admin has confirmed.

Looking at pages needs no lock. The lock is only ever on the RDM.
"""

import json
import os
import socket
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

FILE = "_admin.lock"
BEAT_SECONDS = 30           # how often the holder reports in
ABANDONED_SECONDS = 180     # no report for this long: the lock was left behind


@dataclass
class Lock:
    admin: str
    computer: str
    doing: str
    since: str              # when it was taken
    alive: str              # when its holder last reported in

    @property
    def abandoned(self) -> bool:
        return (datetime.now() - datetime.fromisoformat(self.alive)).total_seconds() > ABANDONED_SECONDS

    def is_mine(self, admin: str) -> bool:
        return self.admin == admin and self.computer == socket.gethostname()


class Held(Exception):
    """Another admin holds the lock."""

    def __init__(self, lock: Lock):
        super().__init__(f"{lock.admin} on {lock.computer} is {lock.doing}")
        self.lock = lock


_held: Path | None = None           # the lock file this app holds, if any
_guard = threading.Lock()
_wake = threading.Event()


def path(rdm_home: Path) -> Path:
    return Path(rdm_home) / FILE


def read(rdm_home: Path) -> Lock | None:
    """Who holds the lock, or None if nobody does. Raises OSError if the RDM
    cannot be read."""
    file = path(rdm_home)
    if not file.exists():
        return None
    try:
        return Lock(**json.loads(file.read_text(encoding="utf-8")))
    except (ValueError, TypeError):
        return None                 # an unreadable lock holds nothing


def take(rdm_home: Path, admin: str, doing: str, take_over: bool = False) -> None:
    """Take the lock for this admin on this computer. Raises Held if another
    admin holds it, unless it has been abandoned and `take_over` is given.
    Raises OSError if the RDM cannot be written to."""
    global _held
    file = path(rdm_home)
    now = datetime.now().replace(microsecond=0).isoformat()
    mine = Lock(admin, socket.gethostname(), doing, now, now)
    file.parent.mkdir(parents=True, exist_ok=True)
    held = read(rdm_home)
    if held is not None and not held.is_mine(admin) and not (held.abandoned and take_over):
        raise Held(held)
    if held is None and not file.exists():
        try:
            with file.open("x", encoding="utf-8") as fh:        # fails if another app got there first
                json.dump(asdict(mine), fh)
        except FileExistsError:
            raise Held(read(rdm_home) or mine) from None
    else:
        _write(file, mine)
    with _guard:
        _held = file
    _wake.clear()
    threading.Thread(target=_report_in, args=(file, mine), daemon=True).start()


def give_back(rdm_home: Path) -> None:
    """Release the lock if this app holds it. Never raises: a lock that
    cannot be removed now is left to be seen as abandoned."""
    global _held
    file = path(rdm_home)
    with _guard:
        if _held != file:
            return
        _held = None
    _wake.set()
    try:
        file.unlink(missing_ok=True)
    except OSError:
        pass


def _report_in(file: Path, mine: Lock) -> None:
    """Rewrite the "alive" time while this app holds the lock."""
    while not _wake.wait(BEAT_SECONDS):
        with _guard:
            if _held != file:
                return
        mine.alive = datetime.now().replace(microsecond=0).isoformat()
        try:
            _write(file, mine)
        except OSError:
            pass                    # the RDM dropped out: try again at the next beat


def _write(file: Path, lock: Lock) -> None:
    partial = file.with_name(file.name + ".part")
    partial.write_text(json.dumps(asdict(lock)), encoding="utf-8")
    os.replace(partial, file)
