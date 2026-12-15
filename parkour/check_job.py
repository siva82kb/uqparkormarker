"""Run a data check in a background thread, writing every step to its log.

One check runs at a time. For each participant it gets the timestamps of
every video (from the files already read on this computer, or from the RDM),
works out the figures for each video and writes them to the check's folder.
A participant counts as done only when its results are written, so a check
that is cut off redoes that participant from its start when it is continued.

The check works in the current cycle's folder on this computer
(cycle_paths.py) and keeps the RDM's copy of that folder in step
(mirror.py): once before it starts, after each participant, and at the end.
So a check that is stopped part-way is on the RDM as far as it got, and
readings made on another computer are used here.

While it runs it holds the admin lock (admin_lock.py), so that no other
admin starts work in the cycles' folder at the same time.

The admin can stop a check at any time (`stop`). It stops at the next file:
the participant being read is left unfinished, the ones already done are
kept, and the check can be continued later.
"""

import csv
import threading
import time
from datetime import datetime
from pathlib import Path

from . import (admin_lock, dataset, mirror, participants, recording_store, share, video_report,
               video_report_page)
from . import cycle_paths as paths
from .check import Check

_lock = threading.Lock()
_running: Check | None = None       # the check under way, if any
_error = ""                         # why the last run stopped, if it failed
_stop = threading.Event()           # set when the admin asks the check to stop


class Stopped(Exception):
    """The admin asked the check to stop."""


def stop() -> bool:
    """Ask the check under way to stop. It does so at the next file. False
    if no check is running."""
    with _lock:
        if _running is None:
            return False
        _stop.set()
        return True


def stopping() -> bool:
    """Has a stop been asked for that has not yet taken effect?"""
    with _lock:
        return _running is not None and _stop.is_set()


def _stop_if_asked() -> None:
    if _stop.is_set():
        raise Stopped


def running() -> Check | None:
    with _lock:
        return _running


def error() -> str:
    with _lock:
        return _error


def start(check: Check, source: Path, share_folder: Path, study: dict,
          admin: str = "", take_over: bool = False) -> bool:
    """Run or continue `check`, as `admin`. False if a check is already under
    way here. Raises admin_lock.Held if another admin is at work in the
    cycles' folder (unless their lock was abandoned and `take_over` is
    given), and OSError if the RDM cannot be reached for the lock."""
    global _running, _error
    with _lock:
        if _running is not None:
            return False
        admin_lock.take(paths.rdm_home(source, study), admin, f"running the data check {check.stamp}", take_over)
        _running, _error = check, ""
        _stop.clear()
    threading.Thread(target=_run, args=(check, Path(source), share_folder, study), daemon=True).start()
    return True


def _run(check: Check, source: Path, share_folder: Path, study: dict) -> None:
    global _running, _error
    try:
        if check.done or check.subjects is not None:
            check.status["restarts"].append(datetime.now().replace(microsecond=0).isoformat())
            check.save()
            check.log(f"Continued. {len(check.done)} of {len(check.subjects or [])} participants were already done.")
        else:
            check.log("Check started.")
            check.log("Rules: " + ", ".join(f"{name} = {value}" for name, value in check.rules.items()))
        _sync(check, source, study)             # what either side lacks, before work starts
        if check.subjects is None:
            _find_subjects(check, source, share_folder)
        todo = [name for name in check.subjects if name not in check.done]
        for name in check.subjects:
            if name in check.done:
                check.log(f"{name}: done earlier in this check. Kept.")
        for name in todo:
            _stop_if_asked()
            _one(check, source, name, study)
            _sync(check, source, study, f"{name}: results and reading copied to the RDM.")
        check.status["finished_at"] = datetime.now().replace(microsecond=0).isoformat()
        check.save()
        check.log(f"Check complete: {len(check.done)} participants.")
        _sync(check, source, study)
    except Stopped:
        check.log(f"Stopped by the admin, after {len(check.done)} of {len(check.subjects or [])} "
                  "participants. Nothing is lost; the check can be continued.")
        try:
            _sync(check, source, study)         # the log as it now stands
        except OSError:
            pass                                # it goes up when the check is continued
    except (OSError, share.Unreachable) as problem:
        # Most often the RDM dropping out. Nothing is lost: continue later.
        check.log(f"Stopped: {problem or 'the study folder cannot be reached'}. "
                  "Nothing is lost; the check can be continued.")
        with _lock:
            _error = str(problem) or "The study folder cannot be reached."
    except Exception as problem:            # a fault in the app: say so in the log, do not hide it
        check.log(f"Stopped by an error in the app: {type(problem).__name__}: {problem}")
        with _lock:
            _error = f"{type(problem).__name__}: {problem}"
    finally:
        admin_lock.give_back(paths.rdm_home(source, study))
        with _lock:
            _running = None


DETAILS_FILE = "videos.html"        # a participant's detailed summary, as a page


def _belongs_to(check: Check, study: dict) -> str:
    """What a participant's summary says about where it comes from: the
    cycle, the check's ID, when the check started and the rules it used.
    Every page of a check carries this, so it can be read on its own."""
    rules = ", ".join(f"{name} = {value}" for name, value in check.rules.items())
    return (f"Cycle {paths.name(study)} · Check {check.stamp} · "
            f"check started {check.started:%d %B %Y at %H:%M}. Rules: {rules}.")


def _write_details(check: Check, file: Path, name: str, rows: list, study: dict) -> None:
    """The detailed summary of one participant: every video, with the plots
    and what each column means (video_report_page.py)."""
    made_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    page = video_report_page.render(name, rows, made_at, limit_ms=study["timing"]["max_step_seconds"] * 1000,
                                    belongs_to=_belongs_to(check, study))
    partial = file.with_name(file.name + mirror.PARTIAL)
    partial.write_text(page, encoding="utf-8")
    partial.replace(file)


def details(check: Check, source: Path, name: str, study: dict) -> Path | None:
    """The detailed summary page of a participant that `check` has finished.

    A check writes it as it goes. For a check made before that was so (or
    before pages named their check), it is made here, the first time it is
    asked for, from the reading the cycle kept: nothing is read from the RDM. None if the participant is not done
    in this check, or its reading is no longer on this computer.
    """
    if name not in check.done:
        return None
    file = check.folder / name / DETAILS_FILE
    # Made now if it is missing, or was made by an earlier version of the
    # page (before pages named their check, or before the present colours).
    def current(page: str) -> bool:
        return f"Check {check.stamp}" in page and video_report_page.MARK in page

    if not file.exists() or not current(file.read_text(encoding="utf-8")[:20000]):
        recording = recording_store.load(Path(source) / name, paths.readings(study))
        if recording is None:
            return file if file.exists() else None
        file.parent.mkdir(parents=True, exist_ok=True)
        _write_details(check, file, name, video_report.build(recording.videos, study), study)
    return file


def _sync(check: Check, source: Path, study: dict, said: str = "") -> None:
    """Bring the current cycle's folder here and on the RDM in step, in both
    directions. Raises OSError if the RDM cannot be reached; the check then
    stops, and the sync is done when it is continued."""
    name = paths.name(study)
    mirror.sync(paths.cycle_dir(paths.local_home(study), name),
                paths.cycle_dir(paths.rdm_home(source, study), name))
    if said:
        check.log(said)


def _find_subjects(check: Check, source: Path, share_folder: Path) -> None:
    """Look at the study folder: who can be checked, and who is left out."""
    check.log("Looking at the study folder for participants. This can take a minute.")
    rows, _ = participants.overview(source, share_folder, fresh=True)
    check.status["subjects"] = [row.name for row in rows if row.usable]
    check.status["left_out"] = {
        row.name: "videos in session subfolders" if row.layout == dataset.SESSIONS else "no videos found"
        for row in rows if not row.usable}
    check.save()
    check.log(f"{len(rows)} participant folders found. To check: "
              f"{', '.join(check.subjects) or 'none'}.")
    for name, why in check.status["left_out"].items():
        check.log(f"{name}: left out ({why}).")


def _one(check: Check, source: Path, name: str, study: dict) -> None:
    """Check one participant and write its results."""
    began = time.monotonic()
    at, total = check.subjects.index(name) + 1, len(check.subjects)
    check.log(f"{name}: started (participant {at} of {total}).")
    subject_dir = source / name
    # The reading a check uses is kept with the cycle (cycle_paths.py). If
    # the cycle has none yet, the reading made for the earlier set is copied
    # in, so the same files are not fetched from the RDM twice.
    kept = paths.readings(study)
    recording = None
    if not check.status["read_again"]:
        recording = recording_store.load(subject_dir, kept)
        if recording is None and (recording := recording_store.load(subject_dir)) is not None:
            recording_store.save(subject_dir, recording, kept)
            check.log(f"{name}: copied the reading made earlier into this cycle's folder.")
    if recording is not None:
        check.log(f"{name}: using the files read on {recording.read_at:%d %b %Y at %H:%M} "
                  f"({len(recording.videos)} videos). Nothing is read from the RDM.")
    else:
        check.log(f"{name}: reading the timestamp files from the RDM.")
        def read(done: int, of: int) -> None:
            check.log(f"{name}: read video {done} of {of} ({time.monotonic() - began:.0f} s)")
            _stop_if_asked()                # between files is where a stop takes effect

        recording = dataset.load(subject_dir, study["source"]["utc_offset_hours"], read)
        recording_store.save(subject_dir, recording, kept)
        check.log(f"{name}: all {len(recording.videos)} videos read and saved on this computer.")

    check.log(f"{name}: working out the figures for each video.")
    rows = video_report.build(recording.videos, study)
    folder = check.folder / name
    folder.mkdir(exist_ok=True)
    with open(folder / "videos.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=video_report.columns())
        writer.writeheader()
        writer.writerows(video_report.as_text(row) for row in rows)
    _write_details(check, folder / DETAILS_FILE, name, rows, study)

    result = {
        "videos": len(rows),
        "frames": sum(row.frames for row in rows),
        "repeats": sum(row.repeats or 0 for row in rows),
        "gaps": sum(row.gaps or 0 for row in rows),
        "longest_step_ms": max((row.longest_step_ms or 0 for row in rows), default=0),
        "no_timestamps": sum(1 for video in recording.videos if not video.times),
    }
    check.status["results"][name] = result
    check.status["done"].append(name)
    check.save()
    check.log(f"{name}: done in {time.monotonic() - began:.0f} s. {result['videos']} videos, "
              f"{result['frames']:,} frames, {result['repeats']:,} repeated timestamps, "
              f"{result['gaps']:,} gaps, longest step {result['longest_step_ms']:.0f} ms.")
