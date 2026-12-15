"""The history of cycles: which cycle was current, since when, and what was
archived. Also the sync of the cycles' folder with the RDM, which has to
know that history.

    <cycles' folder>/cycles.csv         on the RDM, and its copy on this computer

(See cycle_paths.py for the cycles' folder.) The current cycle is `name`
under `[cycle]` in study.toml. When that setting is changed, the app notices
the next time the admin's pages are opened. Rows are only ever added. Each
row is one event, with the admin and the computer it happened on:

    started             a name not used before became the current cycle
    returned            a name used before became current again; it held nothing
    returned-archived   the same, and what it held was archived first
    archived            a cycle that was not current was archived on request
                        (the current cycle did not change)

A row for an archiving also names the zip.

The history is the study's, so the RDM's copy is the one that counts. The
RDM is slow, so the copy on this computer is enough to see that nothing has
changed; the RDM is asked only when the cycle in study.toml differs from the
copy, when something is archived, when the folders are synced, and when the
history page is opened.

Returning to a name used before ALWAYS starts that cycle afresh: whatever it
held is archived first. There is no choice to carry on from old results.
Because a slip in study.toml would otherwise archive a cycle at once, the
admin is asked to confirm first (`note` answers "confirm", `return_to` does
it).

Archiving. A cycle's folder, cycles/<name>/, is put into one zip in the
cycles' folder:

    cycle-archive/<name>_<YYYYMMDD-HHMMSS>.zip

The zip is made on this computer, checked, copied to the RDM, read back from
there and checked again. Only then is the cycle's folder removed, here and
on the RDM. If any step fails, nothing is removed. Clips are never put in
the zip: the list of clips is (segments.csv: for each clip its video, frame
numbers and timestamps, with the settings in design.toml), and the clips can
be cut again from it. An archive is never overwritten. Getting something
back is done by hand: unzip it into the cycles' folder.

Everything here that changes the cycles' folder takes the admin lock first
(admin_lock.py).
"""

import csv
import io
import shutil
import socket
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import admin_lock, mirror, share
from . import cycle_paths as paths

FIELDS = ("since", "name", "event", "admin", "computer", "archive")
STARTED, RETURNED, RETURNED_ARCHIVED, ARCHIVED = "started", "returned", "returned-archived", "archived"
ARCHIVINGS = (RETURNED_ARCHIVED, ARCHIVED)
STAMP = "%Y%m%d-%H%M%S"
NOT_ARCHIVED = (".mp4", mirror.PARTIAL)     # clips (they can be cut again) and half-written files
SYNCED_FILE = "_synced.txt"                 # when this computer last synced; not itself synced


@dataclass
class Entry:
    """One row of the history."""

    when: datetime
    name: str
    event: str
    admin: str
    computer: str
    archive: str = ""               # the zip the cycle's files went into, if any
    current: bool = False           # the row that made the present cycle current


@dataclass
class Holding:
    """What a cycle's folder holds on this computer."""

    name: str
    current: bool
    n_checks: int
    n_readings: int                 # participants whose videos have been read

    @property
    def empty(self) -> bool:
        return not (self.n_checks or self.n_readings)


# ---- Keeping the history in step with study.toml ----

def note(study: dict, source: Path, admin: str, now: datetime | None = None) -> str:
    """Make sure the history ends with the cycle now set in study.toml.

    Returns "current" when it does: nothing had changed, or a name not used
    before was started, or a name used before that holds nothing was
    returned to. Returns "confirm" when a name used before is returned to
    and its folder holds files: nothing is done until `return_to` is called.
    Raises share.Unreachable if the RDM had to be asked and cannot be
    reached, and admin_lock.Held if another admin is at work.
    """
    current = paths.name(study)
    if _current(_copy(study)) == current:
        return "current"                    # nothing has changed: the RDM is not asked
    rows = _fetch(study, source)
    if _current(rows) == current:
        return "current"
    used_before = any(row["name"] == current for row in _changes(rows))
    if used_before and _holds_files(study, source, current):
        return "confirm"
    with _locked(study, source, admin, f"changing the cycle to {current}"):
        _add(study, source, rows, current, RETURNED if used_before else STARTED, admin, now)
    return "current"


def return_to(study: dict, source: Path, admin: str, now: datetime | None = None) -> str:
    """Return to a cycle used before, the one now named in study.toml:
    archive what it holds, then record the return. Returns the zip's name."""
    current = paths.name(study)
    with _locked(study, source, admin, f"returning to the cycle {current}"):
        rows = _fetch(study, source)
        if _current(rows) == current:
            return ""                       # already done (the page was sent twice)
        made = _archive(study, source, current, now)
        _add(study, source, rows, current, RETURNED_ARCHIVED if made else RETURNED, admin, now, made)
    return made


def archive(study: dict, source: Path, admin: str, cycle_name: str, now: datetime | None = None) -> str:
    """Archive a cycle that is not the current one, and record it. Returns
    the zip's name; "" (and nothing done) if it is the current cycle or it
    holds nothing."""
    if cycle_name == paths.name(study):
        return ""
    with _locked(study, source, admin, f"archiving the cycle {cycle_name}"):
        rows = _fetch(study, source)
        made = _archive(study, source, cycle_name, now)
        if made:
            _add(study, source, rows, cycle_name, ARCHIVED, admin, now, made)
    return made


# ---- Reading it ----

def entries(study: dict, source: Path | None) -> list[Entry]:
    """The history, the most recent row first: as the RDM has it now, or,
    with no `source`, as the copy on this computer has it (for when the RDM
    does not answer). Raises share.Unreachable if the RDM is asked and
    cannot be reached."""
    rows = _copy(study) if source is None else _fetch(study, source)
    changes = _changes(rows)
    last = changes[-1] if changes else None
    return [_entry(row, row is last) for row in rows][::-1]


def holdings(study: dict) -> list[Holding]:
    """What this computer holds for every cycle in its copy of the history
    (and any cycle folder found beside them), the current cycle first."""
    names = _cycle_folders(paths.local_home(study)) | {row["name"] for row in _copy(study)} | {paths.name(study)}
    return sorted((holding(study, n) for n in names), key=lambda h: (not h.current, h.name))


def holding(study: dict, cycle_name: str) -> Holding:
    folder = paths.cycle_dir(paths.local_home(study), cycle_name)
    return Holding(cycle_name, cycle_name == paths.name(study),
                   _n_folders(folder / paths.CHECKS_DIR), _n_folders(folder / paths.READINGS_DIR))


# ---- Syncing the cycles' folder with the RDM ----

def sync(study: dict, source: Path, now: datetime | None = None) -> mirror.Carried:
    """Carry what is new, both ways, between the cycles' folder on this
    computer and on the RDM (mirror.py), and note when it was done.

    First the history is brought in. A cycle folder on this computer that
    was made before that cycle was last archived (on another computer) is
    out of date: it is zipped into the archive under this computer's name
    and removed, so that it is not carried back to the RDM. Raises
    share.Unreachable if the RDM cannot be reached.
    """
    rows = _fetch(study, source)
    local_home, rdm_home = paths.local_home(study), paths.rdm_home(source, study)
    try:
        for cycle_name in sorted(_cycle_folders(local_home)):
            _set_aside_if_out_of_date(study, cycle_name, rows, now)
        carried = mirror.sync(local_home, rdm_home)
    except OSError as problem:
        raise share.Unreachable(str(problem)) from problem
    (local_home / SYNCED_FILE).write_text(
        (now or datetime.now()).replace(microsecond=0).isoformat(), encoding="utf-8")
    return carried


def synced_at(study: dict) -> datetime | None:
    """When this computer last synced the cycles' folder with the RDM."""
    file = paths.local_home(study) / SYNCED_FILE
    try:
        return datetime.fromisoformat(file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _set_aside_if_out_of_date(study: dict, cycle_name: str, rows: list[dict], now: datetime | None) -> None:
    folder = paths.cycle_dir(paths.local_home(study), cycle_name)
    archived = [datetime.fromisoformat(row["since"]) for row in rows
                if row["name"] == cycle_name and row["event"] in ARCHIVINGS]
    files = [f for f in folder.rglob("*") if f.is_file()]
    if not archived or not files:
        return
    newest = max(datetime.fromtimestamp(f.stat().st_mtime) for f in files)
    if newest >= max(archived):
        return                              # made since the cycle was last archived: it is current work
    stamp = (now or datetime.now()).strftime(STAMP)
    _zip(paths.local_home(study), folder, f"{cycle_name}_{stamp}_from-{socket.gethostname()}.zip")
    shutil.rmtree(folder)


# ---- The file ----

def _locked(study: dict, source: Path, admin: str, doing: str):
    """Hold the admin lock for the length of a `with` block."""
    return _Locked(paths.rdm_home(source, study), admin, doing)


class _Locked:
    def __init__(self, rdm_home: Path, admin: str, doing: str):
        self.rdm_home, self.admin, self.doing = rdm_home, admin, doing

    def __enter__(self):
        try:
            admin_lock.take(self.rdm_home, self.admin, self.doing)
        except OSError as problem:
            raise share.Unreachable(str(problem)) from problem

    def __exit__(self, *_):
        admin_lock.give_back(self.rdm_home)


def _entry(row: dict, current: bool = False) -> Entry:
    return Entry(when=datetime.fromisoformat(row["since"]), name=row["name"], event=row["event"],
                 admin=row["admin"], computer=row["computer"], archive=row["archive"], current=current)


def _changes(rows: list[dict]) -> list[dict]:
    """The rows that changed which cycle is current."""
    return [row for row in rows if row["event"] != ARCHIVED]


def _current(rows: list[dict]) -> str | None:
    changes = _changes(rows)
    return changes[-1]["name"] if changes else None


def _local(study: dict) -> Path:
    return paths.local_home(study) / paths.HISTORY_FILE


def _copy(study: dict) -> list[dict]:
    return _parse(_local(study).read_text(encoding="utf-8")) if _local(study).exists() else []


def _fetch(study: dict, source: Path) -> list[dict]:
    """The history from the RDM, saved as the copy on this computer.

    If the RDM has no history but this computer has a copy (the cycles'
    folder was given another name in study.toml), the copy is put on the
    RDM: the history carries over and is not started again.
    """
    file = paths.rdm_home(source, study) / paths.HISTORY_FILE
    if not share.reachable(Path(source)):
        raise share.Unreachable(f"cannot open {source}")
    try:
        if file.exists():
            mirror.copy(file, _local(study))
        elif _local(study).exists():
            mirror.copy(_local(study), file)
    except OSError as problem:
        raise share.Unreachable(str(problem)) from problem
    return _copy(study)


def _add(study: dict, source: Path, rows: list[dict], cycle_name: str, event: str, admin: str,
         now: datetime | None, archive_name: str = "") -> None:
    """Add one row: in the copy on this computer, then on the RDM. If it
    cannot be put on the RDM it is taken back here too."""
    row = {
        "since": (now or datetime.now()).replace(microsecond=0).isoformat(),
        "name": cycle_name,
        "event": event,
        "admin": admin,
        "computer": socket.gethostname(),
        "archive": archive_name,
    }
    previous = _local(study).read_bytes() if _local(study).exists() else None
    _write(_local(study), [*rows, row])
    try:
        mirror.copy(_local(study), paths.rdm_home(source, study) / paths.HISTORY_FILE)
    except OSError as problem:
        if previous is None:
            _local(study).unlink(missing_ok=True)
        else:
            _local(study).write_bytes(previous)
        raise share.Unreachable(str(problem)) from problem


def _parse(text: str) -> list[dict]:
    """Rows of the file. A row written before a column existed has it empty;
    one written before events were recorded is a start."""
    return [{"since": row["since"], "name": row["name"], "event": row.get("event") or STARTED,
             "admin": row.get("admin") or "", "computer": row.get("computer") or "",
             "archive": row.get("archive") or ""}
            for row in csv.DictReader(io.StringIO(text)) if row.get("name")]


def _write(file: Path, rows: list[dict]) -> None:
    """Write the whole history under a temporary name, then rename it."""
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_name(file.name + mirror.PARTIAL)
    with partial.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    partial.replace(file)


# ---- A cycle's folder ----

def _cycle_folders(home: Path) -> set[str]:
    folder = Path(home) / paths.CYCLES_DIR
    return {p.name for p in folder.iterdir() if p.is_dir()} if folder.is_dir() else set()


def _n_folders(folder: Path) -> int:
    return sum(1 for p in folder.iterdir() if p.is_dir()) if folder.is_dir() else 0


def _holds_files(study: dict, source: Path, cycle_name: str) -> bool:
    """Does the cycle's folder hold any file, here or on the RDM?"""
    homes = (paths.local_home(study), paths.rdm_home(source, study))
    try:
        return any(f.is_file() for home in homes for f in paths.cycle_dir(home, cycle_name).rglob("*"))
    except OSError as problem:
        raise share.Unreachable(str(problem)) from problem


def _zip(home: Path, folder: Path, zip_name: str) -> tuple[Path, list[str]] | None:
    """Zip a cycle's folder into the archive folder on this computer, and
    check the zip. Returns (the zip, the names in it), or None if the folder
    holds no file that is archived. Raises OSError if the zip is not whole."""
    files = [f for f in sorted(folder.rglob("*"))
             if f.is_file() and not f.name.lower().endswith(NOT_ARCHIVED)] if folder.is_dir() else []
    if not files:
        return None
    names = sorted(f.relative_to(home).as_posix() for f in files)
    target = home / paths.ARCHIVE_DIR / zip_name
    if target.exists():
        raise FileExistsError(f"{zip_name} already exists; an archive is never overwritten")
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + mirror.PARTIAL)
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as packed:
        for file in files:
            packed.write(file, file.relative_to(home).as_posix())
    if not _whole(partial, names):
        partial.unlink(missing_ok=True)
        raise OSError(f"{zip_name} could not be made whole; nothing was removed")
    partial.replace(target)
    return target, names


def _whole(zip_file: Path, names: list[str]) -> bool:
    with zipfile.ZipFile(zip_file) as packed:
        return packed.testzip() is None and sorted(packed.namelist()) == names


def _archive(study: dict, source: Path, cycle_name: str, now: datetime | None) -> str:
    """Zip a cycle's folder, put the zip on the RDM, check it there, then
    remove the cycle's folder here and on the RDM. Returns the zip's name,
    or "" if the cycle holds no files. Raises share.Unreachable (and removes
    nothing) if the RDM cannot be reached or the zip does not arrive whole."""
    local_home, rdm_home = paths.local_home(study), paths.rdm_home(source, study)
    here, there = paths.cycle_dir(local_home, cycle_name), paths.cycle_dir(rdm_home, cycle_name)
    if not share.reachable(Path(source)):
        raise share.Unreachable(f"cannot open {source}")
    stamp = (now or datetime.now()).strftime(STAMP)
    try:
        mirror.sync(here, there)            # so the zip holds what any computer put there
        if (rdm_home / paths.ARCHIVE_DIR / f"{cycle_name}_{stamp}.zip").exists():
            raise FileExistsError(f"{cycle_name}_{stamp}.zip already exists; an archive is never overwritten")
        made = _zip(local_home, here, f"{cycle_name}_{stamp}.zip")
        if made is None:
            return ""
        kept_here, names = made
        kept_there = rdm_home / paths.ARCHIVE_DIR / kept_here.name
        try:
            mirror.copy(kept_here, kept_there)
            if not _whole(kept_there, names):       # read it back from the RDM before anything is removed
                raise OSError(f"{kept_here.name} did not arrive whole on the RDM; nothing was removed")
        except Exception:
            kept_here.unlink(missing_ok=True)       # no archive is claimed that the RDM does not hold
            try:
                kept_there.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        if there.is_dir():
            shutil.rmtree(there)
    except FileExistsError:
        raise
    except (OSError, zipfile.BadZipFile) as problem:
        raise share.Unreachable(str(problem)) from problem
    shutil.rmtree(here)
    return kept_here.name
