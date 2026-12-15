"""What the presentation on the data needs from a subject's report: its
numbers, a few figures and a table of timestamps.

The slides themselves are `presentation/data-problems.qmd`. They hold no
numbers. Each number is written `{{< var name >}}` there and comes from the
file made here, so that a new report gives new slides with nothing retyped.

    presentation/_variables.yml     the numbers, by name
    presentation/_stamps.md         the first timestamps of one video, as a table
    presentation/figures/*.svg      the plots
    presentation/_fonts.html        the website's two fonts, held inside the page
"""

import base64
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from . import config, video_report_page
from .dataset import Video
from .video_report import START_FRAMES, Row

STAMPS_SHOWN = 8            # frames in the table of timestamps
SURPLUS_MS = video_report_page.SURPLUS_MS
# The website's fonts (static/style.css): family name and file in static/fonts.
FONTS = {"Montserrat": "montserrat-latin.woff2", "Roboto": "roboto-latin.woff2"}


def variables(subject: str, rows: list[Row], limit_ms: float, made_at: str) -> dict[str, str]:
    """Every number the slides show, as text, by name. `first` is the video
    with the largest surplus at its start; `others` are all the rest."""
    usable = [r for r in rows if r.start_surplus_ms is not None and r.frame_rate]
    first = max(usable, key=lambda r: r.start_surplus_ms)
    others = [r for r in usable if r is not first]
    short = [r for r in others if r.start_surplus_ms < -SURPLUS_MS]
    missing = max(usable, key=lambda r: r.rest_missing_ms or 0)
    start = min(START_FRAMES, first.frames - 1)
    filming = start / first.frame_rate
    whole = lambda v: f"{v:,.0f}"
    return {
        "subject": subject,
        "made": made_at,
        "videos": whole(len(rows)),
        "frames": whole(sum(r.frames for r in rows)),
        "repeats": whole(sum(r.repeats or 0 for r in rows)),
        "gaps": whole(sum(r.gaps or 0 for r in rows)),
        "limit_ms": f"{limit_ms:g}",
        "longest_step_ms": whole(max(r.longest_step_ms or 0 for r in rows)),

        "first_order": str(first.order),
        "first_file": first.file,
        "first_named": first.named_at[11:],
        "first_frame": first.first_frame_at[11:],
        "first_wait_ms": whole(first.wait_ms),
        "first_start_frames": str(start),
        "first_filming_s": f"{filming:.3f}",
        "first_span_s": f"{filming - first.start_surplus_ms / 1000:.3f}",
        "first_surplus_ms": whole(first.start_surplus_ms),
        "first_extra_frames": whole(first.start_surplus_ms / 1000 * first.frame_rate),
        "first_repeats": str(first.start_repeats),
        "first_repeats_ms": whole(first.start_repeats_ms),
        "first_rate_start": f"{first.rate_start:.1f}",
        "first_rate_rest": f"{first.rate_rest:.2f}",

        "others": whole(len(others)),
        "others_wait_median_ms": whole(median(r.wait_ms for r in others)),
        "others_wait_max_ms": whole(max(r.wait_ms for r in others)),
        "others_surplus_median_ms": whole(median(r.start_surplus_ms for r in others)),
        "others_surplus_max_ms": whole(max(r.start_surplus_ms for r in others)),
        "between_min_ms": whole(min(r.since_previous_ms for r in others if r.since_previous_ms is not None)),
        "between_max_ms": whole(max(r.since_previous_ms for r in others if r.since_previous_ms is not None)),

        "short_count": str(len(short)),
        "short_videos": _listed([str(r.order) for r in short]),
        "short_worst_ms": whole(-min((r.start_surplus_ms for r in short), default=0)),
        "short_from": short[0].first_frame_at[11:19] if short else "",
        "short_to": short[-1].last_frame_at[11:19] if short else "",

        "missing_order": str(missing.order),
        "missing_ms": whole(missing.rest_missing_ms or 0),
        "missing_frames": whole((missing.rest_missing_ms or 0) / 1000 * missing.frame_rate),
        "missing_rate": f"{missing.rate_rest:.1f}" if missing.rate_rest else "",
    }


def stamps_table(video: Video, utc_offset_hours: float) -> str:
    """The first timestamps of a video as a Markdown table."""
    zone = timezone(timedelta(hours=utc_offset_hours))
    clock = lambda us: datetime.fromtimestamp(us / 1e6, zone).strftime("%H:%M:%S.%f")
    lines = ["| Frame | Timestamp | Step from the frame before |", "|---:|---|---:|"]
    for i, t in enumerate(video.times[:STAMPS_SHOWN]):
        step = "" if i == 0 else f"{(t - video.times[i - 1]) / 1000:.1f} ms"
        if i and t == video.times[i - 1]:
            step = "**0.0 ms**"
        lines.append(f"| {i} | {clock(t)} | {step} |")
    return "\n".join(lines) + "\n"


def write(folder: Path, subject: str, rows: list[Row], videos: list[Video],
          study: dict, made_at: str) -> dict[str, str]:
    """Write the numbers, the table and the figures into `folder`."""
    limit_ms = study["timing"]["max_step_seconds"] * 1000
    values = variables(subject, rows, limit_ms, made_at)
    first = rows[int(values["first_order"]) - 1]
    usable = [r for r in rows if r.moving]

    (folder / "figures").mkdir(parents=True, exist_ok=True)
    (folder / "_variables.yml").write_text(
        "# Written by slides.py from the report. Do not edit: run slides.py again.\n"
        + "".join(f'{name}: "{value}"\n' for name, value in values.items()), encoding="utf-8")
    (folder / "_stamps.md").write_text(
        stamps_table(videos[first.order - 1], study["source"]["utc_offset_hours"]), encoding="utf-8")
    (folder / "figures" / "rate_start.svg").write_text(video_report_page.close_up(first), encoding="utf-8")
    (folder / "figures" / "wait_surplus.svg").write_text(video_report_page.scatter(usable), encoding="utf-8")
    (folder / "_fonts.html").write_text(fonts_style(config.ROOT / "static" / "fonts"), encoding="utf-8")
    return values


def fonts_style(fonts: Path) -> str:
    """A <style> block that holds the website's fonts inside the page itself,
    so the slides look the same when the one HTML file is opened anywhere."""
    faces = []
    for family, file in FONTS.items():
        data = base64.b64encode((fonts / file).read_bytes()).decode("ascii")
        faces.append(f'@font-face {{ font-family: "{family}"; font-weight: 100 900; font-display: swap; '
                     f'src: url("data:font/woff2;base64,{data}") format("woff2"); }}')
    return "<style>\n" + "\n".join(faces) + "\n</style>\n"

def _listed(items: list[str]) -> str:
    """'40, 41, 42 and 43'."""
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]
