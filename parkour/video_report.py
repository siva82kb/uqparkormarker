"""One row of facts for each video of a subject, for the report on the data.

Pure calculation from the timestamps already read: no file access, no HTML.
Everything here is measured. Nothing is corrected, and nothing here changes
which clips are chosen.

Three times are lined up for each video:

    the last timestamp of the video before it   (none for the first video)
    the time in this video's file name          (when the program named the file)
    the timestamp of this video's first frame

and the frames at the start are counted against the time they span. A video
whose first frames span less time than that many frames take to film has a
*surplus* at its start: frames were saved faster than the camera films.
"""

from dataclasses import dataclass, fields
from datetime import datetime, timedelta, timezone

from . import summary
from .dataset import Video

WINDOW = 15             # frames in the moving frame rate
START_FRAMES = 90       # "the start of a video": its first three seconds at 30 fps
FIELDS_NOT_SAVED = ("moving", "since_start", "repeat_frames")   # series, for plots only


@dataclass
class Row:
    """One video. Times are on the video computer's clock, in local time.
    A value that cannot be worked out is None."""

    order: int                      # 1 for the first video of the session
    file: str
    kind: str                       # task or unlabelled
    task: str
    frames: int
    header_frames: int | None       # frame count in the .avi header
    frame_rate: float | None        # nominal, from the .avi header

    named_at: str                   # the time in the file name
    first_frame_at: str
    last_frame_at: str
    wait_ms: float | None           # file named -> first frame
    since_previous_ms: float | None     # previous video's last frame -> this file named
    previous_to_first_ms: float | None  # previous video's last frame -> this first frame

    seconds: float | None           # first frame to last frame, by the timestamps
    frames_seconds: float | None    # the same, by counting frames at the nominal rate
    start_surplus_ms: float | None  # at the start: time the frames take to film, minus the time they span
    start_repeats: int | None       # repeated timestamps in the start
    start_repeats_ms: float | None  # the time that many repeats can make up
    rest_missing_ms: float | None   # after the start: time spanned, minus time the frames take to film
    repeats: int | None             # repeated timestamps in the whole video
    gaps: int | None                # steps over the limit in study.toml
    longest_step_ms: float | None
    rate_start: float | None        # frames a second over the start, by the timestamps
    rate_rest: float | None         # and over the rest of the video

    moving: list[float]             # frame rate over the last WINDOW frames, from frame WINDOW
    since_start: list[float]        # frame rate from frame 0 to each frame, from frame 1
    repeat_frames: list[int]        # frames whose timestamp repeats the one before


def build(videos: list[Video], study: dict) -> list[Row]:
    """A row for every video, in recording order."""
    zone = timezone(timedelta(hours=study["source"]["utc_offset_hours"]))
    max_step = study["timing"]["max_step_seconds"]
    rows, previous = [], None
    for order, video in enumerate(videos, start=1):
        rows.append(_row(order, video, previous, zone, max_step))
        if video.times:
            previous = video
    return rows


def columns() -> list[str]:
    """The names of the values saved for each video, in order."""
    return [f.name for f in fields(Row) if f.name not in FIELDS_NOT_SAVED]


def as_text(row: Row) -> dict[str, str]:
    """A row as it is written to the summary file."""
    def text(value) -> str:
        if value is None:
            return ""
        return f"{value:.3f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    return {name: text(getattr(row, name)) for name in columns()}


def rates(times: list[int]) -> tuple[list[float], list[float]]:
    """(moving, since_start). `moving[k]` is the frame rate over the WINDOW
    frames that end at frame WINDOW + k. `since_start[k]` is the frame rate
    from frame 0 to frame 1 + k. A span of no time at all gives 0."""
    def rate(first: int, last: int) -> float:
        span = (times[last] - times[first]) / 1e6
        return (last - first) / span if span > 0 else 0.0
    return ([rate(i - WINDOW, i) for i in range(WINDOW, len(times))],
            [rate(0, i) for i in range(1, len(times))])


def _row(order: int, video: Video, previous: Video | None, zone: timezone, max_step: float) -> Row:
    times, fps = video.times or [], video.frame_rate
    row = Row(
        order=order, file=video.path.name, kind="task" if video.is_task else "unlabelled",
        task=summary.task_title(video) if video.is_task else "",
        frames=len(times), header_frames=video.frame_count, frame_rate=fps,
        named_at=_clock(video.filename_time, zone),
        first_frame_at=_clock(times[0], zone) if times else "",
        last_frame_at=_clock(times[-1], zone) if times else "",
        wait_ms=None, since_previous_ms=None, previous_to_first_ms=None,
        seconds=None, frames_seconds=None, start_surplus_ms=None, start_repeats=None,
        start_repeats_ms=None, rest_missing_ms=None, repeats=None, gaps=None,
        longest_step_ms=None, rate_start=None, rate_rest=None, moving=[], since_start=[], repeat_frames=[],
    )
    if previous is not None:
        row.since_previous_ms = (video.filename_time - previous.times[-1]) / 1000
    if not times:
        return row
    row.wait_ms = (times[0] - video.filename_time) / 1000
    if previous is not None:
        row.previous_to_first_ms = (times[0] - previous.times[-1]) / 1000
    if len(times) < 2:
        return row

    steps = [b - a for a, b in zip(times, times[1:])]       # microseconds
    start = min(START_FRAMES, len(times) - 1)               # the last frame of the start
    row.seconds = (times[-1] - times[0]) / 1e6
    row.repeat_frames = [i + 1 for i, s in enumerate(steps) if s <= 0]
    row.repeats = len(row.repeat_frames)
    row.start_repeats = sum(i <= start for i in row.repeat_frames)
    row.gaps = sum(s > max_step * 1e6 for s in steps)
    row.longest_step_ms = max(steps) / 1000
    row.moving, row.since_start = rates(times)
    row.rate_start = row.since_start[start - 1]
    if len(times) - 1 > start and times[-1] > times[start]:
        row.rate_rest = (len(times) - 1 - start) / ((times[-1] - times[start]) / 1e6)
    if fps:
        row.frames_seconds = (len(times) - 1) / fps
        row.start_surplus_ms = (start / fps - (times[start] - times[0]) / 1e6) * 1000
        row.start_repeats_ms = row.start_repeats / fps * 1000
        row.rest_missing_ms = ((times[-1] - times[start]) / 1e6
                               - (len(times) - 1 - start) / fps) * 1000
    return row


def _clock(microseconds: int, zone: timezone) -> str:
    """Local time of day to the millisecond, with the date."""
    return datetime.fromtimestamp(microseconds / 1e6, zone).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
