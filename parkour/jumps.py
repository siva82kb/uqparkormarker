"""The jump videos and the sensor data recorded with them, for the jump page.

Each session starts and ends with a jump task (`[jump]` in study.toml says
which tasks). The page plays one jump video with one sensor's data under it,
so that a landing can be looked for in both.

Nothing here is corrected or lined up. A frame's time is its own timestamp
from the .vidt, a sensor sample's time is its own time from the APDM file,
and both are kept exactly as recorded: any shift seen between the two on the
page is the thing to be measured.

For one jump video, two files are made once and kept in the cycle's folder
on this computer (`cycle_paths.jumps`), so that the study folder is read
only the first time:

    <Pxx>/<video>.mp4           the video in a form a browser plays, with
                                every frame kept and a key frame every few
                                frames, so that it can be stepped frame by frame
    <Pxx>/<video>.json.gz       the frame timestamps, and each sensor's
                                samples from `margin_seconds` before the
                                first frame to `margin_seconds` after the last

The APDM file is HDF5, which the standard library cannot read: h5py is used,
here only, and loaded only when a jump is prepared.
"""

import gzip
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg

from . import check, recording_store
from . import cycle_paths as paths
from .dataset import Video

VERSION = 1                 # of the .json.gz layout; a file of another version is made again
SENSOR_DIR = "APDM"         # in a participant's folder: the sensor recording, one .h5 for the session
SIGNALS = (("acc", "Accelerometer", 3), ("gyro", "Gyroscope", 4))   # key, name in the file, decimals kept
KEY_EVERY = 10              # frames from one key frame to the next in the .mp4: any frame is at most this far from one
COPY_PIECE = 128 * 1024     # bytes of a video read from the RDM at a time: small, so the page's line moves
GUESS_SLACK = 500           # samples read on each side of where a time should be (see _rows)

_making = threading.Lock()  # one jump is prepared at a time
_progress: dict = {}        # what is being read right now, for the line on the page (see `progress`)


class NotThere(Exception):
    """Something the jump needs is missing or is not as expected. The
    message is for the admin."""


# ---- which participants, which videos ----

def finished(study: dict | None = None) -> list[str]:
    """The participants the current check has finished: the only ones the
    page offers."""
    current = check.latest()
    return sorted(current.done) if current else []


def videos(source: Path, subject: str, study: dict) -> dict[str, list[Video]]:
    """The participant's jump videos, from the cycle's saved reading:
    {"start": [...], "end": [...]}, each in recording order. A session can
    hold more than one video of a jump (a jump done again): all are listed."""
    recording = recording_store.load(Path(source) / subject, paths.readings(study))
    found = {"start": [], "end": []}
    task = {study["jump"]["start_task"]: "start", study["jump"]["end_task"]: "end"}
    for video in recording.videos if recording else []:
        if video.task_number in task and video.times and video.frame_rate:
            found[task[video.task_number]].append(video)
    return found


def find(source: Path, subject: str, study: dict, name: str) -> Video | None:
    return next((v for group in videos(source, subject, study).values() for v in group if v.name == name), None)


# ---- the two files ----

def video_file(study: dict, subject: str, name: str) -> Path:
    return paths.jumps(study) / subject / f"{name}.mp4"


def data_file(study: dict, subject: str, name: str) -> Path:
    return paths.jumps(study) / subject / f"{name}.json.gz"


def ready(study: dict, subject: str, name: str) -> bool:
    """Have both files been made, in today's layout and with today's margin?"""
    file = data_file(study, subject, name)
    if not (file.exists() and video_file(study, subject, name).exists()):
        return False
    try:
        with gzip.open(file, "rt", encoding="utf-8") as fh:
            head = json.loads(fh.read())
        return head["version"] == VERSION and head["margin_seconds"] == study["jump"]["margin_seconds"]
    except (OSError, EOFError, ValueError, KeyError):
        return False


def prepare(source: Path, subject: str, video: Video, study: dict) -> None:
    """Make the two files for one jump video, reading the study folder.
    Raises NotThere, with words for the admin, if that cannot be done."""
    with _making:
        if ready(study, subject, video.name):
            return
        _progress.clear()
        _progress.update(subject=subject, video=video.name, started=time.monotonic(),
                         parts={"video": "Video: waiting for the study folder", "sensors": "Sensors: opening the file"})
        tell = lambda part, words: _progress["parts"].__setitem__(part, words)
        target = video_file(study, subject, video.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            if not video.path.exists():     # the study folder is in reach (the caller looked), so the file has gone
                raise NotThere(f"{video.path.name} is no longer where the data check read it "
                               f"({subject}/{video.path.parent.name}). The study folder has changed since the check.")
            margin = round(study["jump"]["margin_seconds"] * 1_000_000)
            # Both are slow over the VPN (about a minute each), so they are read at the same time.
            with ThreadPoolExecutor(2) as pool:
                copy = pool.submit(_to_mp4, video.path, target, study["clips"]["crf"], tell=tell, frames=len(video.times))
                cut = pool.submit(_twice, partial(_sensors, tell=tell), Path(source) / subject,
                                  video.times[0] - margin, video.times[-1] + margin)
                frames, (sensors, sensor_file) = copy.result(), cut.result()
        except OSError as problem:
            raise NotThere(f"The study folder could not be read: {problem}") from problem
        content = document(subject, video, sensors, study, frames_in_mp4=frames, sensor_file=sensor_file)
        file = data_file(study, subject, video.name)
        unfinished = file.with_name(file.name + ".part")
        with gzip.open(unfinished, "wt", encoding="utf-8") as fh:
            json.dump(content, fh, separators=(",", ":"))
        os.replace(unfinished, file)


def progress(subject: str, name: str) -> dict | None:
    """What is being read for this jump right now, or None if it is not
    being prepared: one line of words, and the seconds since it began. The
    video and the sensors are read at the same time, so the line has both."""
    if _progress.get("subject") != subject or _progress.get("video") != name or not _making.locked():
        return None
    return {"words": "  ·  ".join(_progress["parts"].values()),
            "seconds": int(time.monotonic() - _progress["started"])}


def _twice(work, *given):
    """Do `work`, and once more if the drive fails it. A read from the RDM
    over the VPN now and then fails for no lasting reason (seen 2026-12-16)."""
    try:
        return work(*given)
    except OSError:
        return work(*given)


def document(subject: str, video: Video, sensors: list[dict], study: dict,
             frames_in_mp4: int | None = None, sensor_file: str = "") -> dict:
    """What the page is given. Times are whole microseconds counted from
    `base`, the first frame's timestamp, so that the numbers stay small:
    a frame's timestamp is base + frames[i]."""
    base = video.times[0]
    return {
        "version": VERSION, "subject": subject, "video": video.name,
        "margin_seconds": study["jump"]["margin_seconds"],
        "frame_rate": video.frame_rate, "base": base,
        "named": video.filename_time - base,                # the time in the file name
        "frames": [t - base for t in video.times],
        "frames_in_mp4": frames_in_mp4,                     # should equal len(frames); the page says if not
        "sensor_file": sensor_file,
        "sensors": [{**s, "t": [t - base for t in s["t"]]} for s in sensors],
        "made_at": datetime.now().isoformat(timespec="seconds"),
    }


def _to_mp4(source: Path, target: Path, crf: int, tell=None, frames: int | None = None) -> int | None:
    """Copy the video into a form a browser plays. Every frame is kept, at
    the video's own frame rate, with a key frame every KEY_EVERY frames, so
    that the page can go to any frame quickly. Returns the number of frames
    written."""
    part = target.with_name(target.name + ".part")
    tell = tell or (lambda part, words: None)
    fetched = _fetch(source, target.with_name(target.name + ".avi.part"), tell)
    try:
        return _convert(fetched, part, target, crf, tell, frames)
    finally:
        fetched.unlink(missing_ok=True)                     # only the .mp4 is kept


def _fetch(source: Path, to: Path, tell) -> Path:
    """Bring the video file to this computer, a piece at a time, saying how
    much has come. ffmpeg reading straight from the RDM says nothing for a
    long first stretch (seen 2026-12-16), so the page's line stood still;
    copying the file first lets the line move from the first seconds. It is
    not faster: the drive's speed decides (0.1 to 0.3 MB a second that day)."""
    size, come = source.stat().st_size, 0
    with source.open("rb") as far, to.open("wb") as near:
        while piece := far.read(COPY_PIECE):
            near.write(piece)
            come += len(piece)
            tell("video", f"Video: {come / 1e6:.1f} of {size / 1e6:.1f} MB copied")
    return to


def _convert(source: Path, part: Path, target: Path, crf: int, tell, frames: int | None) -> int | None:
    work = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-f", "avi", "-i", str(source), "-an",   # the copy's name does not end in .avi
         "-fps_mode", "passthrough",                        # no frame dropped, none made up
         "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", "-g", str(KEY_EVERY),
         "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         "-progress", "pipe:1", "-nostats", "-f", "mp4", str(part)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    done = None
    for line in work.stdout:                                # ffmpeg says how far it is, a few times a second
        if line.startswith("frame=") and line.split("=")[1].strip().isdigit():
            done = int(line.split("=")[1])
            tell("video", f"Video: copied, {done:,}{f' of {frames:,}' if frames else ''} frames converted")
    said = work.stderr.read()
    if work.wait() != 0 or not part.exists():
        part.unlink(missing_ok=True)
        raise NotThere(f"The video could not be converted: {said.strip()[-300:] or 'ffmpeg gave no reason'}")
    os.replace(part, target)
    tell("video", f"Video: done, {done:,} frames" if done is not None else "Video: done")
    return done


# ---- the sensor file ----

def sensor_file(subject_dir: Path) -> Path:
    """The participant's APDM recording: the one .h5 in its APDM folder."""
    folder = Path(subject_dir) / SENSOR_DIR
    found = sorted(p for p in folder.glob("*.h5")) if folder.is_dir() else []
    if len(found) != 1:
        raise NotThere(f"Expected one .h5 file in {subject_dir.name}/{SENSOR_DIR} and found {len(found)}.")
    return found[0]


def _sensors(subject_dir: Path, low: int, high: int, tell=None) -> tuple[list[dict], str]:
    """Every sensor's samples with low <= time <= high (unix microseconds),
    and the name of the file they came from."""
    import h5py                                             # only the admin's jump page needs it
    tell = tell or (lambda part, words: None)
    file = sensor_file(subject_dir)
    found = []
    with h5py.File(file, "r") as h5:
        if "Sensors" not in h5:
            raise NotThere(f"{file.name} has no Sensors group: not an APDM recording as expected.")
        total = len(h5["Sensors"])
        for sensor_id, group in h5["Sensors"].items():
            settings = group["Configuration"].attrs
            tell("sensors", f"Sensors: reading {len(found) + 1} of {total} ({_text(settings['Label 0']) or sensor_id})")
            times = group["Time"]
            first, last = _rows(times, int(settings["Sample Rate"]), low, high)
            sensor = {"id": sensor_id, "label": _text(settings["Label 0"]) or sensor_id,
                      "rate": int(settings["Sample Rate"]), "t": [int(t) for t in times[first:last]]}
            for key, name, decimals in SIGNALS:
                data = group[name]
                sensor[key] = [[round(float(v), decimals) for v in row] for row in data[first:last]]
                sensor[f"{key}_unit"] = _text(data.attrs.get("Units", ""))
            found.append(sensor)
    tell("sensors", f"Sensors: done, {len(found)} read")
    if not any(s["t"] for s in found):
        raise NotThere(f"{file.name} holds no sensor data at the time of this video.")
    return sorted(found, key=lambda s: s["label"]), file.name


def _rows(times, rate: int, low: int, high: int) -> tuple[int, int]:
    """The rows of a sensor's Time whose values lie from `low` to `high`.

    Reading the whole of Time over the VPN is slow, so the place is first
    guessed from the first value and the sample rate, and only that stretch,
    with slack on both sides, is read. If the stretch read does not reach
    past both ends (samples are missing somewhere before it), the whole of
    Time is read after all. `times` is anything that can be sliced and has a
    length: the h5py dataset, or a list in the tests."""
    count = len(times)
    if count == 0:
        return 0, 0
    start, step = int(times[0]), 1_000_000 // rate
    guess = lambda t: max(0, min(count, (t - start) // step))
    a, b = max(0, guess(low) - GUESS_SLACK), min(count, guess(high) + GUESS_SLACK)
    part = [int(t) for t in times[a:b]]
    reaches = part and (a == 0 or part[0] < low) and (b == count or part[-1] > high)
    if not reaches:
        a, part = 0, [int(t) for t in times[:]]
    inside = [k for k, t in enumerate(part) if low <= t <= high]
    return (a + inside[0], a + inside[-1] + 1) if inside else (0, 0)


def _text(value) -> str:
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
