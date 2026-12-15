"""The report on a subject's videos as one page that opens by itself: a
table of every video and a frame-rate plot for each.

Drawing only. The numbers come from `video_report`. The page carries its own
styles, so it can be copied anywhere and opened without the app.
"""

from html import escape

from .video_report import START_FRAMES, WINDOW, Row

CLOSE_UP = 150          # frames in the plot of the start of a video
BANDS = 230             # columns in the plot of a whole video
PURPLE, GREY, LATE, RULE, GRID = "#51247a", "#9a948f", "#c0480a", "#6a6561", "#e6e2de"
SURPLUS_MS = 100        # a start surplus above this is marked
# Written into every page. A page without it was made by an earlier version
# and is made again when it is next asked for (check_job.details).
MARK = "<!-- summary page 3: the row under the pointer is shaded -->"

STYLE = """
.belongs { margin: 2px 0 4px; padding: 6px 10px; border-left: 3px solid #51247a; background: #f5f1f8; }
body { font: 14px/1.45 'Segoe UI', Roboto, sans-serif; margin: 28px auto; max-width: 1240px;
       padding: 0 20px; color: #2b2622; background: #fff; }
h1 { font-size: 1.6rem; margin: 0 0 4px; color: #51247a; }
h2 { font-size: 0.8rem; letter-spacing: 0.08em; text-transform: uppercase; margin: 34px 0 8px; }
h3 { font-size: 1rem; margin: 26px 0 2px; }
p { margin: 0 0 8px; max-width: 78ch; }
.dim { color: #6a6561; }
table { border-collapse: collapse; font-size: 0.85rem; font-variant-numeric: tabular-nums; }
th, td { padding: 3px 10px 3px 0; border-bottom: 1px solid #e6e2de; text-align: right; white-space: nowrap; }
th { font-weight: 600; vertical-align: bottom; }
th:nth-child(-n+3), td:nth-child(-n+3) { text-align: left; }
.videos { font-size: 0.8rem; }
.videos td:nth-child(3) { max-width: 190px; overflow: hidden; text-overflow: ellipsis; }
/* The row under the pointer is shaded, to follow a video across the columns.
   Cells that carry a colour of their own keep it. */
table.videos tbody tr:hover td { background: #f0eeec; }
table.videos tbody tr:hover td.surplus { background: #fbe3d0; }
table.videos tbody tr:hover td.step { background: #e6daf2; }
/* Two problems, two colours, each on the cell that shows it. */
td.surplus, .swatch.surplus { background: #fbe3d0; }
td.step, .swatch.step { background: #e6daf2; }
.swatch { display: inline-block; width: 12px; height: 12px; border-radius: 2px; vertical-align: -1px; margin-right: 5px; }
.colours { margin: 0 0 8px; } .colours span + span { margin-left: 22px; }
.facts td, .facts th { border: 0; text-align: left; padding-right: 18px; }
.facts th { font-weight: 500; color: #6a6561; }
.sum { margin: 2px 0 10px; font-size: 0.95rem; }
.sum tr:last-child td, .sum tr:last-child th { border-top: 1px solid #c9c3be; padding-top: 5px; }
ul { margin: 0 0 8px; padding-left: 20px; max-width: 78ch; }
li { margin-bottom: 4px; }
code { font-size: 0.9em; }
.explained { font-size: 0.85rem; width: 100%; }
.explained th, .explained td { text-align: left !important; white-space: normal; vertical-align: top; padding: 6px 16px 6px 0; }
.explained tbody th { white-space: nowrap; font-weight: 600; }
.explained td:nth-child(2) { width: 34%; }
.explained b { font-weight: 700; }
.pair { display: flex; gap: 18px; flex-wrap: wrap; }
.key span { margin-right: 14px; }
a { color: #51247a; }
"""


def render(subject: str, rows: list[Row], made_at: str, limit_ms: float, belongs_to: str = "") -> str:
    """The page. `limit_ms` is the step that counts as a gap (from study.toml).
    `belongs_to` says, in plain words, which check the page is part of; a page
    must say, so that it can be read on its own."""
    usable = [r for r in rows if r.moving]
    marked = [r for r in usable if (r.start_surplus_ms or 0) > SURPLUS_MS]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(subject)} video report</title>
<style>{STYLE}</style></head><body>
{MARK}
<h1>{escape(subject)}: timestamps of every video</h1>
<p class="belongs"><strong>{escape(belongs_to or "Not part of any check.")}</strong></p>
<p class="dim">Made {escape(made_at)} from the timestamp files. Everything here is measured. Nothing is corrected.</p>

<h2>What this page shows</h2>
<p>For each video, three times are lined up: the last timestamp of the video before it, the time in
this video's file name (when the recording program named the file), and the timestamp of this video's
first frame. Then the frame rate is worked out from the timestamps, frame by frame.</p>
<table class="facts">
<tr><th>Videos</th><td>{len(rows)}, of which {len(usable)} have timestamps for at least {WINDOW + 1} frames</td></tr>
<tr><th>With a surplus over {SURPLUS_MS} ms at the start</th><td>{len(marked)}</td></tr>
</table>

<h2>Two numbers for each video, and how they are worked out</h2>
{_worked(usable)}

<h2>The wait against the surplus, for every video</h2>
<p>This plot asks one question: <strong>when the program waits before saving the first frame of a
video, do extra frames show up at the start of that video?</strong></p>
<ul>
<li><strong>One dot is one video.</strong> There are {len(usable)} dots.</li>
<li><strong>Left to right: the wait.</strong> A dot further right is a video whose first frame was
saved longer after its file was named.</li>
<li><strong>Bottom to top: the surplus.</strong> A dot higher up is a video with more extra frames at
its start. A dot below 0 has too few frames at its start: frames are missing or the program was held up.</li>
<li><strong>The dashed line</strong> is where the surplus is equal to the wait. A dot on the line is a
video whose extra frames match the time it waited.</li>
</ul>
{scatter(usable)}
{_reading(usable)}

<h2>The columns of the table, and how each is worked out</h2>
<p>The table after this one has a row for every video. Each of its columns is explained here, with
the sum done on two videos so that the numbers can be checked against the table.</p>
{_columns(rows, limit_ms)}

<h2>Every video</h2>
<p class="dim">Times in ms unless marked. The full set of values is in videos.csv beside this page.</p>
<p class="colours">
<span><i class="swatch surplus"></i>Surplus at start over {SURPLUS_MS} ms: {len(marked)} videos</span>
<span><i class="swatch step"></i>Longest step over {limit_ms:g} ms (the gap limit): {sum(_long_step(r, limit_ms) for r in rows)} videos</span>
</p>
{_table(rows, limit_ms)}

<h2>Frame rate of each video</h2>
<p class="key"><span style="color:{PURPLE}">&#9632; over the last {WINDOW} frames (starts at frame {WINDOW})</span>
<span style="color:{GREY}">&#9632; from frame 0 up to this frame</span>
<span style="color:{LATE}">&#9632; repeated timestamp</span></p>
<p class="dim">Left: the first {CLOSE_UP} frames. Right: the whole video; where it is too long to draw
every frame, the band runs from the lowest to the highest rate in each short run of frames.</p>
{''.join(_video(r, limit_ms) for r in usable)}
</body></html>"""


def _worked(rows: list[Row]) -> str:
    """How the wait and the surplus are worked out, on the video with the
    largest surplus and, beside it, on the video recorded after it."""
    with_numbers = [r for r in rows if r.start_surplus_ms is not None and r.frame_rate]
    if not with_numbers:
        return ""
    shown = max(with_numbers, key=lambda r: r.start_surplus_ms)
    other = next((r for r in with_numbers if r.order > shown.order), None)

    def sums(r: Row) -> tuple[str, str]:
        start = min(START_FRAMES, r.frames - 1)
        filming = start / r.frame_rate
        span = filming - r.start_surplus_ms / 1000
        wait = (f"<tr><th>File named</th><td>{r.named_at[11:]}</td></tr>"
                f"<tr><th>Timestamp of frame 0</th><td>{r.first_frame_at[11:]}</td></tr>"
                f"<tr><th>Wait</th><td><strong>{r.wait_ms:,.0f} ms</strong></td></tr>")
        surplus = (f"<tr><th>Frames counted</th><td>frame 0 to frame {start}: {start} steps</td></tr>"
                   f"<tr><th>Time to film them</th><td>{start} &divide; {r.frame_rate:g} = {filming:.3f} s</td></tr>"
                   f"<tr><th>Time their timestamps span</th><td>timestamp of frame {start} minus timestamp of frame 0 = {span:.3f} s</td></tr>"
                   f"<tr><th>Surplus</th><td>{filming:.3f} &minus; {span:.3f} = <strong>{r.start_surplus_ms:,.0f} ms</strong></td></tr>")
        return wait, surplus

    wait, surplus = sums(shown)
    text = f"""
<p><strong>1. The wait.</strong> The recording program puts a time in each video's file name when it
starts the video. The wait is the time from then until the timestamp of the first frame.</p>
<p><strong>2. The surplus at the start.</strong> The camera films {shown.frame_rate:g} frames a second,
so a run of frames takes a known time to film. The surplus is that time, minus the time the same
frames span by their timestamps. It is 0 when frames are saved at the pace they are filmed. It is
above 0 when frames are saved faster than the camera films: more frames than there was time for.</p>
<p>Worked on video {shown.order}, <code>{escape(shown.file)}</code>:</p>
<div class="pair"><table class="facts sum">{wait}</table><table class="facts sum">{surplus}</table></div>
<p>So {START_FRAMES} frames, which take {START_FRAMES / shown.frame_rate:g} s to film, carry timestamps
only {START_FRAMES / shown.frame_rate - shown.start_surplus_ms / 1000:.2f} s apart. About
{shown.start_surplus_ms / 1000 * shown.frame_rate:.0f} frames more were saved than the camera could
film in that time. The wait is {shown.wait_ms:,.0f} ms and the surplus is
{shown.start_surplus_ms:,.0f} ms: nearly the same.</p>"""
    if other:
        wait, surplus = sums(other)
        text += f"""
<p>For comparison, video {other.order}, <code>{escape(other.file)}</code>, where nothing unusual happens:</p>
<div class="pair"><table class="facts sum">{wait}</table><table class="facts sum">{surplus}</table></div>"""
    return text + f"""
<p class="dim">The surplus is measured over the first {START_FRAMES} frames ({START_FRAMES / 30:g} s),
or over the whole video if it is shorter. In the table further down, a row is shaded when the surplus
is over {SURPLUS_MS} ms.</p>"""


def _reading(rows: list[Row]) -> str:
    """What the plot of wait against surplus shows, in counts."""
    dots = [r for r in rows if r.wait_ms is not None and r.start_surplus_ms is not None]
    if not dots:
        return ""
    out = [r for r in dots if r.start_surplus_ms > SURPLUS_MS]
    short = [r for r in dots if r.start_surplus_ms < -SURPLUS_MS]
    rest = [r for r in dots if abs(r.start_surplus_ms) <= SURPLUS_MS]
    lines = []
    if rest:
        lines.append(f"<li><strong>{len(rest)} videos sit in the cluster near 0.</strong> Their wait is between "
                     f"{min(r.wait_ms for r in rest):,.0f} and {max(r.wait_ms for r in rest):,.0f} ms and their surplus "
                     f"between {min(r.start_surplus_ms for r in rest):,.0f} and {max(r.start_surplus_ms for r in rest):,.0f} ms. "
                     f"Nothing unusual happens at the start of these videos.</li>")
    if out:
        names = ", ".join(f"video {r.order}" for r in out)
        lines.append(f"<li><strong>{len(out)} far up and to the right</strong> ({names}): a long wait and a "
                     f"surplus of about the same size.</li>")
    if short:
        names = ", ".join(f"video {r.order} ({r.start_surplus_ms:,.0f} ms)" for r in short)
        lines.append(f"<li><strong>{len(short)} well below 0</strong>: {names}. These waited no longer than the "
                     f"others, but their first frames span more time than they take to film. That is a "
                     f"different problem: a hold-up or missing frames near the start.</li>")
    return f"<p><strong>What it shows.</strong></p><ul>{''.join(lines)}</ul>"


def _columns(rows: list[Row], limit_ms: float) -> str:
    """Every column of the table: what it is, how it is worked out, and the
    sum done on two videos (the one with the largest surplus and the next)."""
    with_numbers = [r for r in rows if r.start_surplus_ms is not None and r.frame_rate and r.rate_rest]
    if not with_numbers:
        return ""
    first = max(with_numbers, key=lambda r: r.start_surplus_ms)
    second = next((r for r in with_numbers if r.order > first.order), first)
    before = {r.order: p for p, r in zip(rows, rows[1:])}       # the video recorded before each

    def sums(r: Row) -> list[str]:
        fps, start = r.frame_rate, min(START_FRAMES, r.frames - 1)
        span = start / fps - r.start_surplus_ms / 1000          # seconds spanned by the start
        rest_frames, rest_span = r.frames - 1 - start, r.seconds - span
        previous = before.get(r.order)
        return [
            f"{r.order}",
            escape(r.file),
            escape(r.task or r.kind),
            r.first_frame_at[11:],
            f"{r.frames:,}",
            "none: the first video" if r.since_previous_ms is None else
            f"{r.named_at[11:]} &minus; {previous.last_frame_at[11:]} = <b>{r.since_previous_ms:,.0f} ms</b>",
            f"{r.first_frame_at[11:]} &minus; {r.named_at[11:]} = <b>{r.wait_ms:,.0f} ms</b>",
            f"{start} &divide; {fps:g} = {start / fps:.3f} s to film; timestamps span {span:.3f} s; "
            f"{start / fps:.3f} &minus; {span:.3f} = <b>{r.start_surplus_ms:,.0f} ms</b>",
            f"<b>{r.start_repeats}</b> (they can make up {r.start_repeats} &times; {1000 / fps:.1f} = {r.start_repeats_ms:,.0f} ms)",
            f"{start} &divide; {span:.3f} = <b>{r.rate_start:.1f}</b>",
            f"{rest_frames:,} &divide; {rest_span:.3f} = <b>{r.rate_rest:.2f}</b>",
            f"timestamps span {rest_span:.3f} s; {rest_frames:,} &divide; {fps:g} = {rest_frames / fps:.3f} s to film; "
            f"{rest_span:.3f} &minus; {rest_frames / fps:.3f} = <b>{r.rest_missing_ms:,.0f} ms</b>",
            f"<b>{r.gaps}</b>",
            f"<b>{r.longest_step_ms:,.0f} ms</b>",
        ]

    start = START_FRAMES
    columns = [
        ("#", "The video's place in the session, in the order recorded."),
        ("File", "The video's file name. The number at its end is a time, put there by the recording program when it started the video."),
        ("What", "The task being done, from the study's task list. \"unlabelled\" is video between tasks."),
        ("First frame", "The timestamp of frame 0, as a time of day."),
        ("Frames", "How many timestamps the video's timestamp file holds: one for each frame."),
        ("End of previous to file named", "The time in this video's file name, minus the last timestamp of the video before it. "
         "How long the program took to go from one video to the next."),
        ("File named to first frame", "The timestamp of frame 0, minus the time in the file name. The <em>wait</em>. "
         "A little below 0 is possible: the two times are taken at slightly different points in the program."),
        ("Surplus at start", f"Take the first {start} frames. Time to film them at the camera's rate, minus the time their "
         f"timestamps span. Above 0: frames were saved faster than the camera films. Below 0: a hold-up or missing frames."),
        ("Repeats at start", f"How many of the first {start} frames have exactly the same timestamp as the frame before. "
         f"Each one makes up one frame's worth of time."),
        ("Rate at start (fps)", f"The first {start} frames, divided by the time their timestamps span. Frames a second, by the timestamps."),
        ("Rate after (fps)", f"The same for all the frames after frame {start}. The camera's own rate is 30."),
        ("Missing after start", f"For the frames after frame {start}: the time their timestamps span, minus the time they take "
         f"to film. Above 0: the video has fewer frames than its timestamps have time for, so frames are missing."),
        ("Gaps", f"How many times the step from one timestamp to the next is over {limit_ms:g} ms, in the whole video. "
         f"A normal step is 33 ms."),
        ("Longest step", "The longest step from one timestamp to the next, in the whole video."),
    ]
    a, b = sums(first), sums(second)
    body = "".join(f"<tr><th>{name}</th><td>{how}</td><td>{x}</td><td>{y if second is not first else ''}</td></tr>"
                   for (name, how), x, y in zip(columns, a, b))
    return (f'<table class="explained"><thead><tr><th>Column</th><th>What it is and how it is worked out</th>'
            f'<th>Worked on video {first.order}</th><th>{f"Worked on video {second.order}" if second is not first else ""}</th>'
            f'</tr></thead><tbody>{body}</tbody></table>')


def _long_step(r: Row, limit_ms: float) -> bool:
    """Is the video's longest step over the gap limit?"""
    return (r.longest_step_ms or 0) > limit_ms


def _table(rows: list[Row], limit_ms: float) -> str:
    def cell(value, places=0) -> str:
        return "" if value is None else f"{value:,.{places}f}"
    body = []
    for r in rows:
        surplus = ' class="surplus"' if (r.start_surplus_ms or 0) > SURPLUS_MS else ""
        step = ' class="step"' if _long_step(r, limit_ms) else ""
        name = f'<a href="#v{r.order}">{escape(r.file)}</a>' if r.moving else escape(r.file)
        body.append(
            f"<tr><td>{r.order}</td><td>{name}</td><td>{escape(r.task or r.kind)}</td>"
            f"<td>{r.first_frame_at[11:]}</td><td>{r.frames:,}</td>"
            f"<td>{cell(r.since_previous_ms)}</td><td>{cell(r.wait_ms)}</td>"
            f"<td{surplus}>{cell(r.start_surplus_ms)}</td><td>{cell(r.start_repeats)}</td>"
            f"<td>{cell(r.rate_start, 1)}</td><td>{cell(r.rate_rest, 2)}</td>"
            f"<td>{cell(r.rest_missing_ms)}</td><td>{cell(r.gaps)}</td><td{step}>{cell(r.longest_step_ms)}</td></tr>")
    return ('<table class="videos"><thead><tr><th>#</th><th>File</th><th>What</th><th>First frame</th><th>Frames</th>'
            "<th>End of previous<br>to file named</th><th>File named<br>to first frame</th>"
            "<th>Surplus<br>at start</th><th>Repeats<br>at start</th><th>Rate at<br>start (fps)</th>"
            "<th>Rate after<br>(fps)</th><th>Missing<br>after start</th><th>Gaps</th><th>Longest<br>step</th>"
            f"</tr></thead><tbody>{''.join(body)}</tbody></table>")


def _video(r: Row, limit_ms: float) -> str:
    coloured = {}           # the fact that carries each colour, as in the table
    facts = [
        ("File named", r.named_at[11:]),
        ("First frame", f"{r.first_frame_at[11:]} ({r.wait_ms:,.0f} ms after the file was named)"),
        ("Video before it", "none: this is the first video" if r.since_previous_ms is None else
         f"its last frame is {r.since_previous_ms:,.0f} ms before this file was named, "
         f"{r.previous_to_first_ms:,.0f} ms before this first frame"),
        ("Frames", f"{r.frames:,}, spanning {r.seconds:,.3f} s by the timestamps"),
    ]
    if r.start_surplus_ms is not None:
        facts.append((f"First {min(START_FRAMES, r.frames - 1)} frames",
                      f"surplus {r.start_surplus_ms:,.0f} ms; {r.start_repeats} repeated timestamps, "
                      f"which can make up {r.start_repeats_ms:,.0f} ms"))
        if r.start_surplus_ms > SURPLUS_MS:
            coloured[facts[-1][0]] = "surplus"
    if r.longest_step_ms is not None:
        facts.append(("Longest step", f"{r.longest_step_ms:,.0f} ms; {r.gaps or 0} steps over the gap limit of {limit_ms:g} ms"))
        if _long_step(r, limit_ms):
            coloured["Longest step"] = "step"
    lines = "".join(
        f'<tr><th>{escape(k)}</th><td{f" class={chr(34)}{coloured[k]}{chr(34)}" if k in coloured else ""}>{escape(v)}</td></tr>'
        for k, v in facts)
    return (f'<h3 id="v{r.order}">{r.order}. {escape(r.file)} '
            f'<span class="dim">{escape(r.task or "unlabelled video")}</span></h3>'
            f'<table class="facts">{lines}</table>'
            f'<div class="pair">{close_up(r)}{_whole(r)}</div>')


# ---- drawing ----

def _frame(width: int, height: int, low: float, high: float, last: int, ticks: list[int]):
    """Axes shared by the plots: returns (x, y, the fixed parts of the drawing)."""
    left, right, top, bottom = 34, width - 8, 14, height - 30
    x = lambda i: left + (i / (last or 1)) * (right - left)
    y = lambda v: bottom - (min(max(v, low), high) - low) / (high - low) * (bottom - top)
    parts = []
    for v in range(int(low), int(high) + 1, 10 if high - low <= 40 else 30):
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{right}" y2="{y(v):.1f}" stroke="{GRID}"/>'
                     f'<text x="{left - 5}" y="{y(v) + 4:.1f}" text-anchor="end">{v}</text>')
    parts.append(f'<line x1="{left}" y1="{y(30):.1f}" x2="{right}" y2="{y(30):.1f}" stroke="{RULE}" stroke-dasharray="5 4"/>')
    for i in ticks:
        parts.append(f'<text x="{x(i):.1f}" y="{bottom + 14}" text-anchor="middle">{i:,}</text>')
    parts.append(f'<text x="{(left + right) / 2}" y="{bottom + 27}" text-anchor="middle">Frame number</text>')
    return x, y, parts, top, bottom


def close_up(r: Row) -> str:
    """The first CLOSE_UP frames: both rates, and a mark at each repeated timestamp."""
    last = min(CLOSE_UP, r.frames - 1)
    x, y, parts, top, bottom = _frame(520, 200, 20, 60, last, list(range(0, last + 1, 30)))
    since = " ".join(f"{x(i):.1f},{y(r.since_start[i - 1]):.1f}" for i in range(1, last + 1))
    moving = " ".join(f"{x(i):.1f},{y(r.moving[i - WINDOW]):.1f}" for i in range(WINDOW, last + 1))
    marks = "".join(f'<line x1="{x(i):.1f}" y1="{bottom - 6}" x2="{x(i):.1f}" y2="{bottom}" stroke="{LATE}" stroke-width="1.5"/>'
                    for i in r.repeat_frames if i <= last)
    return (f'<svg viewBox="0 0 520 200" width="520" font-size="11" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Roboto, sans-serif" fill="#6a6561">{"".join(parts)}{marks}'
            f'<polyline points="{since}" fill="none" stroke="{GREY}" stroke-width="1.5"/>'
            f'<polyline points="{moving}" fill="none" stroke="{PURPLE}" stroke-width="1.5"/></svg>')


def _whole(r: Row) -> str:
    """The whole video: the moving rate, as a band where there are many frames."""
    last = r.frames - 1
    step = next(s for s in (30, 60, 150, 300, 600, 1500, 3000, 6000, 15000) if last / s <= 6)
    x, y, parts, top, bottom = _frame(520, 200, 0, 60, last, list(range(0, last + 1, step)))
    count = len(r.moving)
    if count <= 2 * BANDS:
        points = " ".join(f"{x(WINDOW + k):.1f},{y(v):.1f}" for k, v in enumerate(r.moving))
        drawn = f'<polyline points="{points}" fill="none" stroke="{PURPLE}" stroke-width="1.2"/>'
    else:
        size = -(-count // BANDS)
        runs = [(k, r.moving[k:k + size]) for k in range(0, count, size)]
        upper = [f"{x(WINDOW + k):.1f},{y(max(run)) - 0.6:.1f}" for k, run in runs]
        lower = [f"{x(WINDOW + k):.1f},{y(min(run)) + 0.6:.1f}" for k, run in reversed(runs)]
        drawn = f'<polygon points="{" ".join(upper + lower)}" fill="{PURPLE}"/>'
    return f'<svg viewBox="0 0 520 200" width="520" font-size="11" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Roboto, sans-serif" fill="#6a6561">{"".join(parts)}{drawn}</svg>'


def scatter(rows: list[Row]) -> str:
    """Wait before the first frame (across) against surplus at the start (up)."""
    dots = [(r.wait_ms, r.start_surplus_ms, r) for r in rows
            if r.wait_ms is not None and r.start_surplus_ms is not None]
    if not dots:
        return ""
    high = max(100.0, max(max(w, s) for w, s, _ in dots))
    high = -(-high // 200) * 200
    low = min(0.0, min(min(w, s) for w, s, _ in dots))
    low = (low // 200) * 200
    left, right, top, bottom = 96, 736, 24, 500
    x = lambda v: left + (v - low) / (high - low) * (right - left)
    y = lambda v: bottom - (v - low) / (high - low) * (bottom - top)
    step = 100 if high - low <= 800 else 200
    parts = []
    v = low
    while v <= high:
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{right}" y2="{y(v):.1f}" stroke="{GRID}"/>'
                     f'<line x1="{x(v):.1f}" y1="{top}" x2="{x(v):.1f}" y2="{bottom}" stroke="{GRID}"/>'
                     f'<text x="{left - 10}" y="{y(v) + 5:.1f}" text-anchor="end">{v:g}</text>'
                     f'<text x="{x(v):.1f}" y="{bottom + 22}" text-anchor="middle">{v:g}</text>')
        v += step
    parts.append(f'<line x1="{left}" y1="{y(0):.1f}" x2="{right}" y2="{y(0):.1f}" stroke="{RULE}"/>'
                 f'<line x1="{x(0):.1f}" y1="{top}" x2="{x(0):.1f}" y2="{bottom}" stroke="{RULE}"/>')
    parts.append(f'<line x1="{x(low)}" y1="{y(low)}" x2="{x(high)}" y2="{y(high)}" stroke="{RULE}" stroke-dasharray="6 5"/>'
                 f'<text x="{x(low + 0.22 * (high - low)) + 10:.1f}" y="{y(low + 0.22 * (high - low)) + 16:.1f}">'
                 f'on this line, surplus = wait</text>')
    parts += [f'<circle cx="{x(w):.1f}" cy="{y(s):.1f}" r="5" fill="{PURPLE}" fill-opacity="0.55">'
              f'<title>{r.order}. {escape(r.file)}: wait {w:,.0f} ms, surplus {s:,.0f} ms</title></circle>'
              for w, s, r in dots]
    # Name the video that stands furthest out, so the plot can be read against the worked sum.
    w, s, r = max(dots, key=lambda d: d[1])
    if s > SURPLUS_MS:
        parts.append(f'<text x="{x(w) - 12:.1f}" y="{y(s) + 5:.1f}" text-anchor="end" fill="#2b2622" font-weight="600">'
                     f'video {r.order}: wait {w:,.0f} ms, surplus {s:,.0f} ms</text>')
    middle = (top + bottom) / 2
    parts.append(f'<text x="{(left + right) / 2}" y="{bottom + 50}" text-anchor="middle" fill="#2b2622" font-weight="600">'
                 f'Wait: file named to first frame (ms)</text>'
                 f'<text x="24" y="{middle}" text-anchor="middle" fill="#2b2622" font-weight="600" '
                 f'transform="rotate(-90 24 {middle})">Surplus of frames at the start (ms)</text>')
    return f'<svg viewBox="0 0 760 570" width="760" font-size="15" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Roboto, sans-serif" fill="#6a6561">{"".join(parts)}</svg>'
