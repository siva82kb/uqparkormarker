"""Keep what was read from a subject's videos on disk, so it is read once.

    data4annotation/<subject>/recording.json.gz

Reading a subject from the network drive takes a minute or two. The source
videos do not change, so the result is saved here and used on every later
start. The file records when the videos were read and from which folder.
It is replaced only when the user asks for the videos to be read again.
"""

import gzip
import json
import os
from datetime import datetime
from pathlib import Path

from . import config, dataset
from .dataset import Recording, Video

FILE = "recording.json.gz"
VERSION = 1                 # raise when the saved layout changes


def path(subject_dir: Path, readings: Path | None = None) -> Path:
    """Where a participant's reading is kept. With a cycle's readings folder
    (cycle_paths.readings), the cycle's own; without, the earlier set's."""
    return (readings or config.CLIPS_ROOT) / Path(subject_dir).name / FILE


def saved_at(subject_dir: Path, readings: Path | None = None) -> datetime | None:
    """When the saved reading was written, or None if there is none. Looks
    at the file only; it does not open it."""
    file = path(subject_dir, readings)
    return datetime.fromtimestamp(file.stat().st_mtime) if file.exists() else None


def save(subject_dir: Path, recording: Recording, readings: Path | None = None) -> None:
    """Write the recording under a temporary name, then rename it, so a file
    with the final name is always complete."""
    content = {
        "version": VERSION,
        "source": str(Path(subject_dir)),
        "read_at": recording.read_at.isoformat() if recording.read_at else None,
        "missing": recording.missing,
        "videos": [
            {
                "file": v.path.name,
                "task_number": v.task_number,
                "task_name": v.task_name,
                "filename_time": v.filename_time,
                "frame_count": v.frame_count,
                "frame_rate": v.frame_rate,
                "times": v.times,
            }
            for v in recording.videos
        ],
    }
    file = path(subject_dir, readings)
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_name(file.name + ".part")
    with gzip.open(partial, "wt", encoding="utf-8") as fh:
        json.dump(content, fh, separators=(",", ":"))
    os.replace(partial, file)


def load(subject_dir: Path, readings: Path | None = None) -> Recording | None:
    """The saved recording, or None if there is none that can be used: no
    file, a damaged file, an older layout, or one read from another folder."""
    file = path(subject_dir, readings)
    if not file.exists():
        return None
    try:
        with gzip.open(file, "rt", encoding="utf-8") as fh:
            content = json.load(fh)
        if content["version"] != VERSION or content["source"] != str(Path(subject_dir)):
            return None
        folder = Path(content["source"])
        return Recording(
            videos=[
                Video(
                    path=dataset.video_path(folder, v["file"]),
                    task_number=v["task_number"],
                    task_name=v["task_name"],
                    filename_time=v["filename_time"],
                    frame_count=v["frame_count"],
                    frame_rate=v["frame_rate"],
                    times=v["times"],
                )
                for v in content["videos"]
            ],
            missing=content["missing"],
            read_at=datetime.fromisoformat(content["read_at"]) if content["read_at"] else None,
        )
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return None


def adopt(subject_dir: Path) -> bool:
    """Point a saved recording that was made on another computer at this
    computer's study folder, so it can be used here.

    The file records the folder the videos were read from, and `load`
    ignores a file read from a different folder. A recording that came with
    shared clips was read through someone else's drive, perhaps under a
    different drive letter; the videos are the same. True if a usable file
    is in place afterwards.
    """
    file = path(subject_dir)
    try:
        with gzip.open(file, "rt", encoding="utf-8") as fh:
            content = json.load(fh)
        if content["version"] != VERSION:
            return False
        content["source"] = str(Path(subject_dir))
        partial = file.with_name(file.name + ".part")
        with gzip.open(partial, "wt", encoding="utf-8") as fh:
            json.dump(content, fh, separators=(",", ":"))
        os.replace(partial, file)
        return True
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return False


def forget(subject_dir: Path) -> None:
    """Remove the saved recording, so the videos are read again."""
    path(subject_dir).unlink(missing_ok=True)
