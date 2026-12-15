"""The data checks that have been run, and where each is kept.

A check looks at every participant under one set of rules. Each check has a
folder named after the date and time it was started:

    <cycles' folder>/cycles/<name>/checks/<YYYYMMDD-HHMMSS>/
        rules.json          the rules the check used (see `rules`)
        status.json         who is to be checked, who is done, and the results
        log.txt             every line of progress, with the time
        <Pxx>/videos.csv    one row for each video of a participant

A check is the first of the four steps of a cycle, and is kept in the
current cycle's folder (see cycle_paths.py), on this computer and, copied
there as it is made, on the RDM.

Nothing here is ever deleted. This module only keeps the records; the work
itself is in check_job.py.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import config
from . import cycle_paths as paths

STAMP = "%Y%m%d-%H%M%S"
RULES_FILE, STATUS_FILE, LOG_FILE = "rules.json", "status.json", "log.txt"


def rules(study: dict) -> dict:
    """The settings in study.toml that decide what a check finds. A check
    made under other rules cannot be continued, only replaced by a new one."""
    return {
        "max_step_seconds": study["timing"]["max_step_seconds"],
        "window_seconds": study["sampling"]["window_seconds"],
        "utc_offset_hours": study["source"]["utc_offset_hours"],
    }


@dataclass
class Check:
    folder: Path
    status: dict            # see `new` for what it holds

    @property
    def stamp(self) -> str:
        return self.folder.name

    @property
    def started(self) -> datetime:
        return datetime.strptime(self.stamp, STAMP)

    @property
    def subjects(self) -> list[str] | None:
        """The participants to check, or None if the study folder has not
        been looked at yet."""
        return self.status["subjects"]

    @property
    def done(self) -> list[str]:
        return self.status["done"]

    @property
    def finished(self) -> bool:
        return bool(self.status["finished_at"])

    @property
    def finished_at(self) -> datetime | None:
        return datetime.fromisoformat(self.status["finished_at"]) if self.finished else None

    @property
    def rules(self) -> dict:
        return json.loads((self.folder / RULES_FILE).read_text(encoding="utf-8"))

    def save(self) -> None:
        """Write the status under a temporary name, then rename it, so the
        file is always whole even if the app is closed at that moment."""
        partial = self.folder / (STATUS_FILE + ".part")
        partial.write_text(json.dumps(self.status, indent=1), encoding="utf-8")
        partial.replace(self.folder / STATUS_FILE)

    def log(self, line: str) -> None:
        """Add one line of progress, with the time."""
        with (self.folder / LOG_FILE).open("a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%H:%M:%S}  {line}\n")

    def lines(self, start: int = 0) -> list[str]:
        """The log from line `start` on."""
        file = self.folder / LOG_FILE
        if not file.exists():
            return []
        return file.read_text(encoding="utf-8").splitlines()[start:]


def root() -> Path:
    return paths.checks(config.load_study())


def new(study: dict, read_again: bool, now: datetime | None = None) -> Check:
    """Start the record of a new check, in a new folder."""
    folder = root() / (now or datetime.now()).strftime(STAMP)
    folder.mkdir(parents=True)
    (folder / RULES_FILE).write_text(json.dumps(rules(study), indent=1), encoding="utf-8")
    check = Check(folder, {
        "subjects": None,       # filled in once the study folder has been looked at
        "left_out": {},         # participants not checked, and why
        "done": [],             # participants finished, in order
        "results": {},          # for each finished participant, its figures
        "read_again": read_again,   # read every file from the RDM, reusing nothing
        "restarts": [],         # the times the check was continued
        "finished_at": None,
    })
    check.save()
    return check


def find(stamp: str) -> Check | None:
    """The check kept under that date and time, or None."""
    folder = root() / stamp
    try:
        datetime.strptime(stamp, STAMP)
        return Check(folder, json.loads((folder / STATUS_FILE).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def every() -> list[Check]:
    """Every check kept, the most recent first."""
    if not root().is_dir():
        return []
    found = (find(folder.name) for folder in root().iterdir() if folder.is_dir())
    return sorted((c for c in found if c), key=lambda c: c.stamp, reverse=True)


def latest() -> Check | None:
    return next(iter(every()), None)


def standing(study: dict, running: bool) -> str:
    """Where things stand, which decides what the Check button offers:

    running         a check is under way: show its progress
    none            no check has been made: offer a new one
    complete        the last check finished: offer a new one
    stopped         the last check was cut off: offer to continue it, or a new one
    stopped_rules   as above, but the rules have changed since: only a new one
    """
    last = latest()
    if running:
        return "running"
    if last is None:
        return "none"
    if last.finished:
        return "complete"
    return "stopped" if last.rules == rules(study) else "stopped_rules"


def out_of_date(study: dict) -> bool:
    """Is the last finished check made under rules other than today's?"""
    last = next((c for c in every() if c.finished), None)
    return last is not None and last.rules != rules(study)
