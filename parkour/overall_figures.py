"""Two pictures that sum up every participant whose timestamps have been read.

    repeated timestamps a minute    one value for each 1,800 frames in a row
    frame rate over a second        one value for each 30 frames in a row

A "minute" and a "second" here are counts of frames (as many as the camera
films in that time at its own rate), not clock time: 30 frames saved at 15
frames a second span two seconds by their timestamps. The pictures therefore
say "frames in a row" and "blocks", never minutes or seconds.

Each picture shows a histogram of all participants together, one thin curve
for each participant and one thick curve for all of them together. The
curves are kernel density estimates (a Gaussian kernel; its width is written
on the picture). Measured values only: nothing is corrected.

The pictures go into the page itself, not in as images, so that pointing at
a curve or a name can highlight it and show its numbers. This needs no
script: the rules are in a <style> inside each picture.
"""

from collections import Counter
from math import ceil, exp, floor, log10, pi, sqrt
from statistics import median, quantiles, stdev

from .dataset import Video

PURPLE, WARM, INK, SOFT, LINE = "#51247a", "#c0480a", "#2b2622", "#6a6561", "#e4dfda"
THIN, BARS = "#b3a3c6", "#ece8e4"       # one participant's curve; the histogram
WIDTH, HEIGHT = 1000, 496
LEFT, RIGHT, TOP, BOTTOM = 66, 176, 44, 100
ALL = "All together"

RATE_LOW, RATE_HIGH = 10.0, 45.0        # frames a second shown; what lies outside is counted in a note
RATE_BIN = 0.5                          # histogram bin, frames a second
RATE_WIDTH = 0.5                        # kernel width for the frame rate (see rate_picture)
SHARE_SHOWN = 0.9                       # repeats: the axis runs to where this share of minutes has been passed
FAST_ABOVE = 1                          # a block is fast when its rate is this far above the camera's
POINTS = 320                            # places along the axis at which a curve is worked out


# ---- the values ----

def _timed(videos: list[Video]) -> list[Video]:
    return [v for v in videos if v.times and v.frame_rate]


def repeats_per_minute(videos: list[Video]) -> list[int]:
    """One value for each minute of video: how many frames carry the same
    timestamp as the frame before. A minute is as many frames in a row as
    the camera films in a minute, counted through the session from video to
    video. The frames left over at the end, less than a minute, are left out."""
    timed = _timed(videos)
    if not timed:
        return []
    block = round(timed[0].frame_rate * 60)
    flags = [i > 0 and v.times[i] == v.times[i - 1] for v in timed for i in range(len(v.times))]
    return [sum(flags[k:k + block]) for k in range(0, len(flags) - block + 1, block)]


def rate_per_second(videos: list[Video]) -> list[float]:
    """One value for each second of video: N / (t[k+N] - t[k]), where N is
    the number of frames the camera films in a second and k = 0, N, 2N ...
    inside one video. Never across two videos."""
    rates = []
    for v in _timed(videos):
        t, n = v.times, round(v.frame_rate)
        rates += [n / ((t[k + n] - t[k]) / 1_000_000) for k in range(0, len(t) - n, n) if t[k + n] > t[k]]
    return rates


def fast_blocks(sessions: dict[str, list[Video]]) -> dict[str, int]:
    """Are blocks with a high frame rate always blocks with repeated
    timestamps? Among the blocks `rate_per_second` works on, in all sessions:

        fast            rate above FAST_ABOVE (camera's rate + 1)
        with_repeats    fast, and at least one frame repeats a timestamp
        still_fast      fast even when repeats are left out of the count:
                        (N - repeats) / (t[k+N] - t[k]) above the same limit

    If still_fast is 0, the timestamps never show more different times in
    a second than the camera can film."""
    found = {"limit": 0, "fast": 0, "with_repeats": 0, "still_fast": 0}
    for videos in sessions.values():
        for v in _timed(videos):
            t, n = v.times, round(v.frame_rate)
            found["limit"] = limit = n + FAST_ABOVE
            for k in range(0, len(t) - n, n):
                span = (t[k + n] - t[k]) / 1_000_000
                if span <= 0 or n / span <= limit:
                    continue
                repeats = sum(t[i] == t[i - 1] for i in range(k + 1, k + n + 1))
                found["fast"] += 1
                found["with_repeats"] += repeats > 0
                found["still_fast"] += (n - repeats) / span > limit
    return found


# ---- the curves ----

def rule_of_thumb(values: list[float]) -> float:
    """Silverman's width for a Gaussian kernel: 0.9 * min(sd, IQR / 1.34) * n^(-1/5)."""
    if len(values) < 2:
        return 1.0
    q = quantiles(values, n=4)
    spread = min(s for s in (stdev(values), (q[2] - q[0]) / 1.34) if s > 0) if stdev(values) > 0 else 0
    return 0.9 * spread * len(values) ** -0.2 or 1.0


def kde(values: list[float], grid: list[float], width: float, mirror_at: float | None = None) -> list[float]:
    """The density at each place in `grid`. With `mirror_at`, what the curve
    would put below that value is folded back above it (for counts, which
    cannot be below zero). Values are first gathered into fine bins, a fifth
    of the kernel's width, which is quicker and changes nothing visible."""
    if not values:
        return [0.0] * len(grid)
    fine = width / 5
    bins = Counter(round(v / fine) for v in values)
    scale = 1 / (len(values) * width * sqrt(2 * pi))
    out = []
    for g in grid:
        total = 0.0
        for b, count in bins.items():
            for centre in (b * fine,) if mirror_at is None else (b * fine, 2 * mirror_at - b * fine):
                z = (g - centre) / width
                if abs(z) < 5:
                    total += count * exp(-0.5 * z * z)
        out.append(total * scale)
    return out


# ---- the two pictures ----

def repeats_picture(sessions: dict[str, list[Video]], source: str = "") -> str:
    by_name = {name: repeats_per_minute(videos) for name, videos in sorted(sessions.items())}
    by_name = {name: values for name, values in by_name.items() if values}
    if not by_name:
        return ""
    pooled = sorted(v for values in by_name.values() for v in values)
    block = round(_timed(next(iter(sessions.values())))[0].frame_rate * 60)
    high = _round_up(pooled[min(len(pooled) - 1, int(SHARE_SHOWN * len(pooled)))])
    beyond = sum(v > high for v in pooled)
    grid = [high * k / (POINTS - 1) for k in range(POINTS)]
    width = rule_of_thumb(pooled)
    curves = {name: kde(values, grid, rule_of_thumb(values), mirror_at=0) for name, values in by_name.items()}
    curves[ALL] = kde(pooled, grid, width, mirror_at=0)

    def about(name: str, values: list[float]) -> str:
        q = quantiles(values, n=4) if len(values) > 1 else [values[0]] * 3
        return (f"{name}  ·  {len(values):,} blocks of {block:,} frames  ·  median {median(values):g} a block  ·  "
                f"middle half {q[0]:g} to {q[2]:g}  ·  most {max(values):,}")

    return _picture(
        grid, curves, _bars(pooled, 0, high, high / 30),
        {**{name: about(name, values) for name, values in by_name.items()}, ALL: about(ALL, pooled)},
        x_label=f"Repeated timestamps in each {block:,} frames in a row",
        notes=[f"{beyond / len(pooled):.0%} of blocks have more than {high:g} and are off the right edge (most: {pooled[-1]:,}).",
               f"Curves: Gaussian kernel, width {width:.1f} for all together (0.9 · min(sd, IQR / 1.34) · n^(−1/5)), "
               "folded back at zero."],
        source=source, log=False)


def rate_picture(sessions: dict[str, list[Video]], source: str = "") -> str:
    """The kernel's width is fixed here, not taken from the rule of thumb:
    nearly every block is at the camera's rate, so the rule gives a width
    of a few thousandths of a frame a second, and the slow and fast blocks,
    which are the point, would be drawn as separate needles. The upright
    axis is logarithmic for the same reason: to show the few beside the many."""
    by_name = {name: rate_per_second(videos) for name, videos in sorted(sessions.items())}
    by_name = {name: values for name, values in by_name.items() if values}
    if not by_name:
        return ""
    pooled = sorted(v for values in by_name.values() for v in values)
    nominal = round(_timed(next(iter(sessions.values())))[0].frame_rate)
    grid = [RATE_LOW + (RATE_HIGH - RATE_LOW) * k / (POINTS - 1) for k in range(POINTS)]
    curves = {name: kde(values, grid, RATE_WIDTH) for name, values in by_name.items()}
    curves[ALL] = kde(pooled, grid, RATE_WIDTH)
    below, above = sum(v < RATE_LOW for v in pooled), sum(v > RATE_HIGH for v in pooled)

    def about(name: str, values: list[float]) -> str:
        slow, fast = sum(v < nominal - 1 for v in values), sum(v > nominal + 1 for v in values)
        return (f"{name}  ·  {len(values):,} blocks of {nominal} frames  ·  median {median(values):.2f}  ·  "
                f"below {nominal - 1}: {slow / len(values):.1%}  ·  above {nominal + 1}: {fast / len(values):.1%}  ·  "
                f"{min(values):.1f} to {max(values):.1f}")

    return _picture(
        grid, curves, _bars(pooled, RATE_LOW, RATE_HIGH, RATE_BIN),
        {**{name: about(name, values) for name, values in by_name.items()}, ALL: about(ALL, pooled)},
        x_label=f"Frames a second over each {nominal} frames in a row:  {nominal} / (t[k+{nominal}] − t[k])",
        notes=[f"{below:,} blocks are below {RATE_LOW:g} and {above:,} above {RATE_HIGH:g}, off the edges "
               f"(lowest {pooled[0]:.1f}, highest {pooled[-1]:.1f}).",
               f"Curves: Gaussian kernel, width {RATE_WIDTH:g} frames a second, the same for every curve."],
        source=source, log=True, share=72)      # smaller: a line of text sits under it on the slide


# ---- drawing ----

def _bars(values: list[float], low: float, high: float, step: float) -> list[tuple[float, float, float]]:
    """The histogram as (from, to, density), so that it can share an axis with the curves."""
    count = Counter(min(int((v - low) / step), ceil((high - low) / step) - 1) for v in values if low <= v <= high)
    return [(low + b * step, low + (b + 1) * step, c / (len(values) * step)) for b, c in sorted(count.items())]


def _picture(grid, curves, bars, about, x_label, notes, source, log, share=84) -> str:
    """The upright axis is the density and carries its values but no name
    (the user's choice, 2026-12-15): the shapes are what is compared."""
    top = max(max(d) for d in curves.values())
    top = max(top, max((d for _, _, d in bars), default=0))
    if log:
        low_y, high_y = 1e-4, 10 ** ceil(log10(top))
        ticks = [10 ** e for e in range(-4, round(log10(high_y)) + 1)]
        place = lambda d: (log10(max(d, low_y)) - log10(low_y)) / (log10(high_y) - log10(low_y))
    else:
        step = _step(top)
        low_y, high_y = 0.0, step * ceil(top / step)
        ticks = [step * k for k in range(round(high_y / step) + 1)]
        place = lambda d: d / high_y
    x = lambda v: LEFT + (v - grid[0]) / (grid[-1] - grid[0]) * (WIDTH - LEFT - RIGHT)
    y = lambda d: HEIGHT - BOTTOM - place(d) * (HEIGHT - TOP - BOTTOM)
    floor_y = HEIGHT - BOTTOM

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" class="ov" viewBox="0 0 {WIDTH} {HEIGHT}" font-size="15" '
             f'fill="{SOFT}" style="width:{share}%;display:block;margin:0 auto">', _STYLE]     # share of the slide's width
    for tick in ticks:                                      # level lines and their values
        parts.append(f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" stroke="{LINE}"/>')
        parts.append(f'<text x="{LEFT - 8}" y="{y(tick) + 5:.1f}" text-anchor="end">{tick:g}</text>')
    for start, end, density in bars:                        # the histogram of all participants together
        parts.append(f'<rect x="{x(start) + 0.5:.1f}" y="{y(density):.1f}" width="{max(x(end) - x(start) - 1, 0.5):.1f}" '
                     f'height="{max(floor_y - y(density), 0):.1f}" fill="{BARS}"/>')
    for tick in _x_ticks(grid[0], grid[-1]):
        parts.append(f'<text x="{x(tick):.1f}" y="{floor_y + 20}" text-anchor="middle">{tick:g}</text>')
    parts.append(f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{floor_y}" y2="{floor_y}" stroke="{SOFT}"/>')
    middle = (LEFT + WIDTH - RIGHT) / 2
    parts.append(f'<text x="{middle}" y="{floor_y + 42}" text-anchor="middle" fill="{INK}">{_escape(x_label)}</text>')
    lines = notes + ([source] if source else [])            # the last line says who the summary is from
    for row, line in enumerate(lines):
        parts.append(f'<text x="{LEFT}" y="{HEIGHT - 5 - 16 * (len(lines) - 1 - row)}" font-size="12.5">{_escape(line)}</text>')
    parts.append(f'<text class="hint" x="{LEFT}" y="{TOP - 16}">Point at a curve or a name to see its numbers.</text>')

    groups = []
    for row, name in enumerate([ALL] + [n for n in curves if n != ALL]):
        points = " ".join(f"{x(g):.1f},{y(d):.1f}" for g, d in zip(grid, curves[name]))
        key_y = TOP + 14 + row * 30
        kind = "all" if name == ALL else "one"
        groups.append(
            f'<g class="who {kind}">'
            f'<polyline class="reach" points="{points}"/><polyline class="curve" points="{points}"/>'
            f'<rect class="reach-key" x="{WIDTH - RIGHT + 10}" y="{key_y - 15}" width="{RIGHT - 12}" height="28"/>'
            f'<line class="curve" x1="{WIDTH - RIGHT + 18}" x2="{WIDTH - RIGHT + 46}" y1="{key_y}" y2="{key_y}"/>'
            f'<text class="name" x="{WIDTH - RIGHT + 54}" y="{key_y + 5}">{_escape(name)}</text>'
            f'<text class="about" x="{LEFT}" y="{TOP - 16}">{_escape(about[name])}</text></g>')
    # "All together" is named first but drawn last, so its thick curve lies on top.
    return "".join(parts + groups[1:] + groups[:1] + ["</svg>"])


_STYLE = f"""<style>
.ov .curve {{ fill: none; stroke-linejoin: round; stroke-linecap: round; transition: opacity .12s; }}
.ov .one .curve {{ stroke: {THIN}; stroke-width: 1.4; }}
.ov .all .curve {{ stroke: {PURPLE}; stroke-width: 3.2; }}
.ov .reach {{ fill: none; stroke: transparent; stroke-width: 14; pointer-events: stroke; }}
.ov .reach-key {{ fill: transparent; pointer-events: all; }}
.ov .who {{ cursor: default; }}
.ov .name {{ fill: {INK}; }}
.ov .about {{ visibility: hidden; fill: {INK}; font-weight: 600; }}
.ov .who:hover .about {{ visibility: visible; }}
.ov .who:hover .curve {{ stroke: {WARM}; stroke-width: 3.2; }}
.ov .who:hover .name {{ fill: {WARM}; font-weight: 700; }}
.ov:has(.who:hover) .hint {{ visibility: hidden; }}
.ov:has(.who:hover) .who:not(:hover) .curve {{ opacity: .3; }}
</style>"""


def _step(top: float) -> float:
    """A round step that gives about four levels up to `top`."""
    rough = top / 4
    power = 10 ** floor(log10(rough))
    return next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= rough)


def _round_up(value: float) -> float:
    return next(s for s in (10, 20, 30, 40, 50, 60, 80, 100, 150, 200, 300, 500, 1000, 10 ** 9) if s >= value)


def _x_ticks(low: float, high: float) -> list[float]:
    step = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200) if (high - low) / s <= 8)
    return [t for t in (step * k for k in range(ceil(low / step), floor(high / step) + 1))]


def _escape(words: str) -> str:
    return words.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
