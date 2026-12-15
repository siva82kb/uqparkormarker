"""Where every participant stands: the admin's home page.

One row for each participant folder in the study folder, saying what has
been done for it so far: whether its videos can be read, whether they have
been read on this computer, whether clips are made, whether they are shared
on the RDM, and who has uploaded ratings.

The RDM is slow (the table took 43 s for 16 participants over the VPN), so
it is asked as little as possible: one listing of the study folder, one look
inside each participant's Video folder (all at the same time), one listing
of the shared clips and one of the shared ratings. What it said is saved
with the time in `data4annotation/participants.json` and reused; it is asked
again only when the admin presses "Look again" (`fresh=True`).
"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import cycle_paths as paths
from . import clipset, config, dataset, recording_store, share, shared_ratings

FILE = "participants.json"  # what the RDM said, in data4annotation/


@dataclass
class Row:
    """One participant."""

    name: str
    layout: str                     # see dataset.layout
    read_at: datetime | None        # when its videos were read on this computer
    clips: str                      # clipset.state: none, partial or complete
    clips_cut: int
    clips_planned: int
    shared: bool                    # its clips are on the RDM
    raters: list[str] = field(default_factory=list)     # who has ratings on the RDM

    @property
    def usable(self) -> bool:
        """Can the app read this participant's videos?"""
        return self.layout == dataset.FLAT


@dataclass
class CycleRow:
    """Where one participant stands in the current cycle (see cycle.py, cycle_paths.py)."""

    name: str
    layout: str
    usable: bool
    check: str                      # "done", "part" (done in a check not yet finished), "left_out" or "no"
    result: dict | None             # its figures from the check, once checked
    read_at: datetime | None        # when the cycle's reading of its videos was made


def in_cycle(rows: list["Row"], source: Path, study: dict, last, counts: bool) -> list[CycleRow]:
    """A cycle row for each participant. `last` is the most recent check, or
    None; `counts` says whether it is complete and made with today's rules,
    which is the only kind of check that counts as step 1."""
    done = set(last.done) if last else set()
    left_out = set(last.status["left_out"]) if last else set()
    kept = paths.readings(study)
    return [
        CycleRow(
            name=row.name,
            layout=row.layout,
            usable=row.usable,
            check=("done" if counts else "part") if row.name in done
                  else "left_out" if row.name in left_out and counts else "no",
            result=last.status["results"].get(row.name) if row.name in done else None,
            read_at=recording_store.saved_at(source / row.name, kept),
        )
        for row in rows
    ]


def earlier(rows: list["Row"]) -> list["Row"]:
    """The participants for which something was made before the four steps
    existed: videos read, clips cut or shared, ratings uploaded."""
    return [row for row in rows
            if row.read_at or row.clips != "none" or row.shared or row.raters]


def overview(source: Path, share_folder: Path, fresh: bool = False) -> tuple[list[Row], datetime]:
    """(every participant in the study folder, in name order; when the RDM
    was asked). The RDM is asked only if nothing is saved for this study
    folder, or if `fresh`. Raises share.Unreachable if it cannot be asked;
    what was saved before is then left as it was."""
    source = Path(source)
    said = None if fresh else _saved(source)
    if said is None:
        said = _ask_rdm(source, share_folder)
        _save(said)
    shared, raters = set(said["shared"]), said["raters"]
    rows = [_row(source, name, layout, name in shared, raters.get(name, []))
            for name, layout in said["layouts"].items()]
    return rows, datetime.fromisoformat(said["asked_at"])


def find(source: Path, share_folder: Path, name: str) -> Row | None:
    """The row for one participant, or None if there is no such folder."""
    return next((row for row in overview(source, share_folder)[0] if row.name == name), None)


def _ask_rdm(source: Path, share_folder: Path) -> dict:
    """What the study folder holds now: the layout of each participant, the
    participants with shared clips, and the raters by participant."""
    names = share.within(30, dataset.subject_names, source)

    def layouts() -> dict[str, str]:
        with ThreadPoolExecutor(max(1, min(16, len(names)))) as pool:
            return dict(zip(names, pool.map(lambda name: dataset.layout(source, name), names)))

    return {
        "source": str(source),
        "asked_at": datetime.now().replace(microsecond=0).isoformat(),
        "layouts": share.within(120, layouts),
        "shared": share.shared_subjects(share_folder),
        "raters": shared_ratings.raters_by_subject(share_folder),
    }


def _saved(source: Path) -> dict | None:
    """What was saved for this study folder, or None."""
    try:
        said = json.loads((config.CLIPS_ROOT / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return said if said.get("source") == str(source) else None


def _save(said: dict) -> None:
    config.CLIPS_ROOT.mkdir(parents=True, exist_ok=True)
    (config.CLIPS_ROOT / FILE).write_text(json.dumps(said, indent=1), encoding="utf-8")


def note_shared(subject: str) -> None:
    """Record that a participant's clips have just been put on the RDM, so
    the table shows it without asking the RDM again."""
    try:
        said = json.loads((config.CLIPS_ROOT / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if subject not in said["shared"]:
        said["shared"] = sorted([*said["shared"], subject])
        _save(said)


def _row(source: Path, name: str, layout: str, shared: bool, raters: list[str]) -> Row:
    """Add what this computer knows (quick: all on the local disk)."""
    segments = clipset.read_segments(name)
    return Row(
        name=name,
        layout=layout,
        read_at=recording_store.saved_at(source / name),
        clips=clipset.state(name),
        clips_cut=len(segments) - len(clipset.missing(name, segments)),
        clips_planned=len(segments),
        shared=shared,
        raters=raters,
    )
