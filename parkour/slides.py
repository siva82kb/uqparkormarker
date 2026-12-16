"""What the presentation on the data needs from a subject's report: its
numbers, a few figures and a table of timestamps.

The slides themselves are `presentation/data-problems.qmd`. They hold no
numbers. Each number is written `{{< var name >}}` there and comes from the
file made here, so that a new report gives new slides with nothing retyped.

    presentation/_variables.yml     the numbers, by name
    presentation/_stamps.md         the first timestamps of one video, as a table
    presentation/figures/*.svg      the plots (three of them from slide_figures.py:
                                    a gap and catch-up, a surplus at the start, missing frames)
    presentation/_fonts.html        the website's two fonts, held inside the page
"""

import base64
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from . import config, overall_figures, slide_figures, video_report_page
from .dataset import Video
from .video_report import START_FRAMES, Row

STAMPS_SHOWN = 8            # frames in the table of timestamps
SURPLUS_MS = video_report_page.SURPLUS_MS
# The fonts the slides use: family name and file in static/fonts. Montserrat
# (headings) is the website's; the text of the slides is in Nunito, which the
# website does not use. Roboto is kept for anything that still asks for it.
FONTS = {"Montserrat": "montserrat-latin.woff2", "Nunito": "nunito-latin.woff2",
         "Roboto": "roboto-latin.woff2"}
PICTURE_FONT = "Nunito"                 # the words in the pictures: the slides' text font
# Rough numbers for planning how many clips to annotate (the user's, 2026-12-16;
# first guesses, to be replaced by the figures of the earlier study).
PLAN_FPR, PLAN_FNR = 0.20, 0.35         # the error rates expected of the detector
PLAN_MARGIN = 0.025                     # d: half the width of the interval wanted
PLAN_Z = 1.96                           # for a 95% interval
PLAN_KAPPA = 0.9                        # agreement expected between two raters (Cohen's kappa)
PLAN_SHARE = 0.5                        # pi: the share of clips that show use
# The most the video and the sensors may drift apart over a session (the
# user's, 2026-12-16): half a clip. A clip counts as use when more than half
# of it shows use, so a clip that is all use, with none around it, keeps its
# label when shifted by less than this.
DRIFT_LIMIT_MS = 500


def clips_needed(rate: float, margin: float = PLAN_MARGIN, z: float = PLAN_Z) -> int:
    """Clips of one class needed to know an error rate to within `margin`:
    z^2 p (1 - p) / d^2, rounded up. Treats the clips as independent."""
    return math.ceil(z * z * rate * (1 - rate) / margin ** 2 - 1e-9)


def clips_for_agreement(kappa: float = PLAN_KAPPA, share: float = PLAN_SHARE,
                         margin: float = PLAN_MARGIN, z: float = PLAN_Z) -> int:
    """Clips two raters must both label to know their kappa to within
    `margin`: z^2 p0 (1 - p0) / ((1 - pe)^2 d^2), rounded up. pe is the
    agreement expected by chance, p0 the agreement that gives this kappa.
    An approximation, for planning."""
    chance = share ** 2 + (1 - share) ** 2
    agree = chance + kappa * (1 - chance)
    return math.ceil(z * z * agree * (1 - agree) / ((1 - chance) * margin) ** 2 - 1e-9)


def sampling() -> dict[str, str]:
    """The planning numbers the slide on sampling clips shows."""
    return {
        "plan_fpr": f"{PLAN_FPR:g}", "plan_fnr": f"{PLAN_FNR:g}", "plan_margin": f"{PLAN_MARGIN:g}",
        "plan_n_fpr": str(clips_needed(PLAN_FPR)), "plan_n_fnr": str(clips_needed(PLAN_FNR)),
        "plan_kappa": f"{PLAN_KAPPA:g}", "plan_share": f"{PLAN_SHARE:g}",
        "plan_n_agreement": f"{clips_for_agreement():,}",
    }


def variables(subject: str, rows: list[Row], limit_ms: float, made_at: str,
              late: slide_figures.Stretch | None = None) -> dict[str, str]:
    """Every number the slides show, as text, by name. `first` is the video
    with the largest surplus at its start; `others` are all the rest. `late`
    is the late stretch drawn as an example, which may be another
    participant's; without one, its numbers are left empty."""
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

        "missing_total_ms": "", "missing_total_frames": "",     # filled in by `write`, which has the timestamps
        "fast_limit": "", "fast_blocks": "", "fast_with_repeats": "", "fast_without_repeats": "",   # likewise

        "late_subject": late.subject if late else "",
        "late_order": str(late.order) if late else "",
        "late_gap_ms": whole(late.gap_ms) if late else "",
        "late_frames": str(late.catch_up_frames) if late else "",
        "late_repeats": str(late.catch_up_repeats) if late else "",
        "drift_limit_ms": f"{DRIFT_LIMIT_MS:g}",
        **sampling(),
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
          study: dict, made_at: str, sessions: dict[str, list[Video]] | None = None,
          source: str = "") -> dict[str, str]:
    """Write the numbers, the table and the figures into `folder`. `sessions`
    are the videos of every participant whose timestamps have been read, by
    name: the example of a late stretch is looked for in all of them. Without
    it, only this subject's videos are looked at. `source` says which cycle
    and check the readings are from; it is printed under the two pictures
    that sum up all participants."""
    limit_ms = study["timing"]["max_step_seconds"] * 1000
    late = slide_figures.late_stretch(sessions or {subject: videos})
    values = variables(subject, rows, limit_ms, made_at, late)
    first = rows[int(values["first_order"]) - 1]
    missing = rows[int(values["missing_order"]) - 1]
    usable = [r for r in rows if r.moving]

    (folder / "figures").mkdir(parents=True, exist_ok=True)
    (folder / "_stamps.md").write_text(
        stamps_table(videos[first.order - 1], study["source"]["utc_offset_hours"]), encoding="utf-8")
    fonts = config.ROOT / "static" / "fonts"
    # Three lean pictures, each of one problem, from real timestamps.
    start = int(values["first_start_frames"])
    pictures = {
        "rate_start.svg": video_report_page.close_up(first),
        "wait_surplus.svg": video_report_page.scatter(usable),
        "late_stretch.svg": slide_figures.late_picture(late) if late else "",
        "surplus_start.svg": slide_figures.surplus_picture(
            slide_figures.start_of(subject, first.order, videos[first.order - 1], 150), start, first.start_surplus_ms, first.wait_ms),
        "missing_frames.svg": slide_figures.missing_picture(
            slide_figures.whole(subject, missing.order, videos[missing.order - 1]),
            missing.rest_missing_ms or 0, missing.rate_rest),
    }
    for name, picture in pictures.items():
        if picture:
            (folder / "figures" / name).write_text(in_slide_font(picture, fonts), encoding="utf-8")
    # Two pictures of all participants together. They go into the page itself
    # (as raw HTML, not as images), so that pointing at a curve can highlight it.
    everyone = sessions or {subject: videos}
    said = "From: " + ", ".join(sorted(everyone)) + (f"  ·  {source}" if source else "")
    for name, picture in (("_overall_repeats.md", overall_figures.repeats_picture(everyone, said)),
                          ("_overall_rate.md", overall_figures.rate_picture(everyone, said))):
        (folder / name).write_text(f"```{{=html}}\n{picture}\n```\n", encoding="utf-8")
    fast = overall_figures.fast_blocks(everyone)             # do repeats explain every fast block?
    values.update(fast_limit=str(fast["limit"]), fast_blocks=f"{fast['fast']:,}",
                  fast_with_repeats=f"{fast['with_repeats']:,}", fast_without_repeats=f"{fast['still_fast']:,}")
    # The slide on missing frames quotes the whole video, as its picture shows it.
    behind = slide_figures.whole(subject, missing.order, videos[missing.order - 1]).ahead_ms()[-1]
    values["missing_total_ms"] = f"{behind:,.0f}"
    values["missing_total_frames"] = f"{behind / 1000 * missing.frame_rate:,.0f}"
    (folder / "_variables.yml").write_text(
        "# Written by slides.py from the report. Do not edit: run slides.py again.\n"
        + "".join(f'{name}: "{value}"\n' for name, value in values.items()), encoding="utf-8")
    (folder / "_fonts.html").write_text(fonts_style(fonts), encoding="utf-8")
    return values


def in_slide_font(picture: str, fonts: Path) -> str:
    """The picture with its words in the slides' text font. A picture shown
    as an image cannot use the page's fonts, so the font is put inside it."""
    head, rest = picture.split(">", 1)                      # the opening <svg ...> tag
    head = re.sub(r'font-family="[^"]*"', "", head) + f' font-family="{PICTURE_FONT}, \'Segoe UI\', sans-serif"'
    return f"{head}><style>{_face(PICTURE_FONT, fonts)}</style>{rest}"


def _face(family: str, fonts: Path) -> str:
    data = base64.b64encode((fonts / FONTS[family]).read_bytes()).decode("ascii")
    return (f'@font-face {{ font-family: "{family}"; font-weight: 100 900; font-display: swap; '
            f'src: url("data:font/woff2;base64,{data}") format("woff2"); }}')


def fonts_style(fonts: Path) -> str:
    """A <style> block that holds the website's fonts inside the page itself,
    so the slides look the same when the one HTML file is opened anywhere."""
    faces = [_face(family, fonts) for family in FONTS]
    return "<style>\n" + "\n".join(faces) + "\n</style>\n"

def _listed(items: list[str]) -> str:
    """'40, 41, 42 and 43'."""
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]
