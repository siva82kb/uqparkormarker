"""Three lean pictures for the slides, each drawn from real timestamps.

All three plot the same thing, so they can be read side by side:

    (t_i - t_0) - (i - i_0) / rate        (the label on the upright axis)

For frame i of a stretch that starts at frame a, that is the time from frame
a to frame i by their timestamps, minus the time the camera needs to film
(i - a) frames. If every frame were saved on time the line would lie flat on
zero. The three problems give three different shapes:

    a gap, then a catch-up      up at once, then back down to zero
    a surplus at the start      down, then flat: frames faster than a camera films
    missing frames              up, and it never comes back

Orange dots are frames that carry exactly the same timestamp as the frame
before them.
"""

from dataclasses import dataclass

from .dataset import Video

PURPLE, LATE, INK, SOFT, LINE = "#51247a", "#c0480a", "#2b2622", "#6a6561", "#e4dfda"
SHADE = "#f3eef7"                       # the frames a count on the picture was made over
FONT = "Nunito, 'Segoe UI', Roboto, sans-serif"
WIDTH, HEIGHT = 1000, 456
LEFT, RIGHT, TOP, BOTTOM = 112, 26, 30, 86

GAP_MIN_MS, GAP_MAX_MS = 400, 2500      # a gap worth showing, and not so long it dwarfs the rest
BACK_WITHIN = 260                       # frames by which the catch-up must be over
BACK_MS = 40                            # "back in step": the clock is this close to the count again
RATE_GAP, RATE_HEIGHT = 56, 150         # the frame-rate panel: room above it for its name, and its height
PAD = 40                                # frames shown before the gap and after the catch-up


@dataclass
class Stretch:
    """A run of frames of one video, picked out to be drawn."""

    subject: str
    order: int              # the video's place in its session, from 1
    video: Video
    first: int              # frames shown, inclusive
    last: int
    gap_at: int = 0         # for a late stretch: the frame after the gap
    back_at: int = 0        # ... and the frame by which the clock is back in step

    @property
    def period_us(self) -> float:
        return 1_000_000 / self.video.frame_rate

    def ahead_ms(self) -> list[float]:
        """For each frame shown: how far the clock is ahead of the frame count."""
        t = self.video.times
        return [((t[i] - t[self.first]) - (i - self.first) * self.period_us) / 1000
                for i in range(self.first, self.last + 1)]

    def repeats(self) -> list[int]:
        """The frames shown that repeat the timestamp of the frame before."""
        t = self.video.times
        return [i for i in range(max(self.first, 1), self.last + 1) if t[i] == t[i - 1]]

    @property
    def gap_ms(self) -> float:
        t = self.video.times
        return (t[self.gap_at] - t[self.gap_at - 1]) / 1000

    @property
    def catch_up_frames(self) -> int:
        return self.back_at - self.gap_at

    @property
    def catch_up_repeats(self) -> int:
        return sum(self.gap_at < i <= self.back_at for i in self.repeats())


def late_stretch(sessions: dict[str, list[Video]]) -> Stretch | None:
    """The clearest late stretch in the sessions given: a gap, then a
    catch-up that brings the clock back in step, all inside one video. Of
    those, the one whose gap is nearest to one second, which reads easily."""
    found = []
    for subject, videos in sessions.items():
        timed = [v for v in videos if v.times and v.frame_rate]
        for order, video in enumerate(timed, start=1):
            t, period = video.times, 1_000_000 / video.frame_rate
            for i in range(PAD + 1, len(t)):
                gap_ms = (t[i] - t[i - 1]) / 1000
                if not GAP_MIN_MS < gap_ms < GAP_MAX_MS:
                    continue
                level = t[i - 1] - (i - 1) * period         # where the clock stood before the gap
                back = next((j for j in range(i, min(len(t), i + BACK_WITHIN))
                             if (t[j] - j * period - level) / 1000 < BACK_MS), None)
                if back is None or back - i < 20 or back + PAD >= len(t):
                    continue
                found.append((abs(gap_ms - 1000), subject, order,
                              Stretch(subject, order, video, i - PAD, back + PAD, gap_at=i, back_at=back)))
    return min(found, key=lambda f: f[:3])[3] if found else None


def start_of(subject: str, order: int, video: Video, frames: int) -> Stretch:
    """The first frames of a video."""
    return Stretch(subject, order, video, 0, min(frames, len(video.times) - 1))


def whole(subject: str, order: int, video: Video) -> Stretch:
    return Stretch(subject, order, video, 0, len(video.times) - 1)


# ---- the three pictures ----

def late_picture(s: Stretch) -> str:
    values = s.ahead_ms()
    top = max(values)
    middle = (s.gap_at + s.back_at) // 2
    notes = [
        (s.gap_at, top, f"Gap: nothing is saved for {s.gap_ms:,.0f} ms", "start", 16, 4),
        (middle, values[middle - s.first],
         f"Catch-up: {s.catch_up_frames} frames saved in a rush,\n{s.catch_up_repeats} of them with a repeated timestamp", "start", 26, -30),
        (s.last, top * 0.2, "Back in step", "end", 0, 0),
    ]
    # Shaded: the frames the two counts above were made over, from the gap
    # to the first frame that is back in step.
    return _draw(s, values, notes, shade=(s.gap_at, s.back_at, "Catch-up"))


def surplus_picture(s: Stretch, frames: int, surplus_ms: float, wait_ms: float | None = None) -> str:
    """The start of a video. The surplus is worked out on the picture, at the
    frame it is measured at (ringed), and the time from the file's name to
    the first timestamp is drawn as a level to compare it with."""
    values = s.ahead_ms()
    filming_ms = frames / s.video.frame_rate * 1000
    notes = [
        (frames // 2, min(values) * 0.5,                        # in the empty part, clear of the level
         f"Surplus at frame {frames}:\n{filming_ms:,.0f} ms to film {frames} frames − "
         f"{filming_ms - surplus_ms:,.0f} ms by their timestamps = {surplus_ms:,.0f} ms", "start", 22, -4),
        (frames + 8, values[frames - s.first], f"From here on: {s.video.frame_rate:g} frames a second", "start", 4, 26),
    ]
    level = None if wait_ms is None else (
        -wait_ms, f"File named {wait_ms:,.0f} ms before\nthe timestamp of frame {s.first}")
    return _draw(s, values, notes, level=level, ring=frames)


def missing_picture(s: Stretch, missing_ms: float, rate: float | None) -> str:
    values = s.ahead_ms()
    rising = max(range(len(values)), key=lambda k: values[k] >= 0.5 * max(values))    # about half-way up
    notes = [
        (s.first + rising, values[rising],
         "Here the camera delivers fewer frames than 30 a second", "start", 26, 8),
        (s.last, values[-1], f"{values[-1] / 1000:.1f} s behind, and it never comes back: frames are missing", "end", -8, -12),
    ]
    return _draw(s, values, notes, rate_panel=True)


# ---- drawing ----

def _sub(letter: str, index: str) -> str:
    """A letter with a subscript, drawn so that every browser shows it the same."""
    return f'{letter}<tspan dy="5" font-size="70%">{index}</tspan><tspan dy="-5">\u200b</tspan>'


def _draw(s: Stretch, values: list[float], notes: list[tuple], shade: tuple | None = None,
          level: tuple | None = None, ring: int | None = None, rate_panel: bool = False) -> str:
    """The picture. With `rate_panel`, a second, shorter panel under the
    first shows the frame rate by the timestamps, over the same frames."""
    total = HEIGHT + (RATE_GAP + RATE_HEIGHT if rate_panel else 0)      # the frame numbers go under the lowest panel
    low, high, step = _range(min(values), max(values))
    span_x = (s.last - s.first) or 1
    x = lambda frame: LEFT + (frame - s.first) / span_x * (WIDTH - LEFT - RIGHT)
    y = lambda ms: TOP + (high - ms) / (high - low) * (HEIGHT - TOP - BOTTOM)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {total}" '
             f'font-family="{FONT}" font-size="17" fill="{SOFT}">']
    if shade:                                               # behind everything: a stretch of frames, named
        start, end, name = shade
        parts.append(f'<rect x="{x(start):.1f}" y="{TOP}" width="{x(end) - x(start):.1f}" '
                     f'height="{HEIGHT - TOP - BOTTOM}" fill="{SHADE}"/>')
        parts.append(f'<text x="{x(start) + 10:.1f}" y="{HEIGHT - BOTTOM - 12}" font-size="15">'
                     f'{name}: frames {start + 1:,} to {end:,}</text>')    # the steps after `start`, as counted
    tick = low
    while tick <= high + 1e-6:                              # level lines and their values
        zero = abs(tick) < 1e-6
        parts.append(f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" '
                     f'stroke="{SOFT if zero else LINE}" stroke-width="{1.5 if zero else 1}"/>')
        parts.append(f'<text x="{LEFT - 10}" y="{y(tick) + 6:.1f}" text-anchor="end">{_ms(tick)}</text>')
        tick += step
    for frame in _frame_ticks(s.first, s.last):             # frame numbers along the bottom
        parts.append(f'<text x="{x(frame):.1f}" y="{total - BOTTOM + 24}" text-anchor="middle">{frame:,}</text>')
    middle, rate = (LEFT + WIDTH - RIGHT) / 2, f"{s.video.frame_rate:g}"
    parts.append(f'<text x="{middle}" y="{total - BOTTOM + 50}" text-anchor="middle">Frame number, i</text>')
    if s.first == 0:        # from the video's own first frame: no other zero is needed, so none is written
        formula = f"{_sub('t', 'i')} − i / {rate}"
        symbols = f"{_sub('t', 'i')}: timestamp of frame i, in seconds from the timestamp of frame 0"
    else:
        formula = f"({_sub('t', 'i')} − {_sub('t', '0')}) − (i − {_sub('i', '0')}) / {rate}"
        symbols = (f"{_sub('t', 'i')}: timestamp of frame i, in seconds  ·  {_sub('i', '0')}: first frame shown "
                   f"({s.first:,}), {_sub('t', '0')}: its timestamp")
    parts.append(f'<text transform="translate(22 {(TOP + HEIGHT - BOTTOM) / 2}) rotate(-90)" text-anchor="middle">'
                 f"{formula}</text>")
    parts.append(f'<text x="{middle}" y="{total - 8}" text-anchor="middle" font-size="15">'   # what the symbols are
                 f"{symbols}  ·  {rate}: frames a second</text>")

    points = " ".join(f"{x(s.first + k):.1f},{y(v):.1f}" for k, v in enumerate(values))
    parts.append(f'<polyline points="{points}" fill="none" stroke="{PURPLE}" stroke-width="2.2" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
    for frame in s.repeats():                               # repeated timestamps, on the line
        parts.append(f'<circle cx="{x(frame):.1f}" cy="{y(values[frame - s.first]):.1f}" r="3.5" '
                     f'fill="{LATE}" stroke="#fff" stroke-width="1"/>')
    if s.repeats():                                         # the key, in whichever right-hand corner is free
        key_y = HEIGHT - BOTTOM - 22 if values[-1] > (low + high) / 2 else TOP + 12
        parts.append(f'<circle cx="{WIDTH - RIGHT - 178}" cy="{key_y}" r="5" fill="{LATE}"/>'
                     f'<text x="{WIDTH - RIGHT - 166}" y="{key_y + 6}">Repeated timestamp</text>')

    if level:                                               # a measured time, as a dashed level with its name under it
        at, words = level
        parts.append(f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(at):.1f}" y2="{y(at):.1f}" '
                     f'stroke="{INK}" stroke-width="1.2" stroke-dasharray="6 5"/>')
        notes = notes + [(s.first, at, words, "start", 8, 21)]
    if ring is not None:                                    # the frame a number on the picture is measured at
        parts.append(f'<circle cx="{x(ring):.1f}" cy="{y(values[ring - s.first]):.1f}" r="7" '
                     f'fill="none" stroke="{INK}" stroke-width="1.6"/>')

    for frame, at, words, anchor, dx, dy in notes:          # a few words on the picture itself
        px, py = x(frame) + dx, y(at) + dy
        lines = words.split("\n")
        longest = max(len(line) for line in lines) * 9.4    # a rough width, to keep the words inside
        if anchor == "start" and px + longest > WIDTH - RIGHT:
            px, anchor = WIDTH - RIGHT, "end"
        spans = "".join(f'<tspan x="{px:.1f}" dy="{0 if n == 0 else 23}">{_escape(line)}</tspan>'
                        for n, line in enumerate(lines))
        parts.append(f'<text x="{px:.1f}" y="{py:.1f}" text-anchor="{anchor}" fill="{INK}" font-weight="600">{spans}</text>')
    if rate_panel:
        parts.append(_rate_panel(s, x, HEIGHT - BOTTOM + RATE_GAP))
    parts.append("</svg>")
    return "".join(parts)


def running_rate(s: Stretch) -> list[tuple[int, float]]:
    """For each frame with enough frames on both sides: the frame rate by
    the timestamps over the frames around it, as many as the camera films
    in one second. A window is needed because two frames with the same
    timestamp have no rate of their own."""
    t, half = s.video.times, round(s.video.frame_rate) // 2
    return [(i, 2 * half / ((t[i + half] - t[i - half]) / 1_000_000))
            for i in range(s.first + half, s.last - half + 1) if t[i + half] > t[i - half]]


def _rate_panel(s: Stretch, x, top: float) -> str:
    """The running frame rate, drawn under the main panel on the same frames."""
    rates, half = running_rate(s), round(s.video.frame_rate) // 2
    if not rates:
        return ""
    nominal = s.video.frame_rate
    low = 10 * int(min(min(r for _, r in rates), nominal) // 10)
    high = 10 * (int(max(max(r for _, r in rates), nominal) // 10) + 1)
    y = lambda rate: top + (high - rate) / (high - low) * RATE_HEIGHT
    parts = [f'<text x="{LEFT}" y="{top - 12}">Frames a second over {2 * half} frames:  '
             f"{2 * half} / ({_sub('t', f'i+{half}')} − {_sub('t', f'i−{half}')})</text>"]
    for tick in range(low, high + 1, 10):
        parts.append(f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" stroke="{LINE}"/>')
        parts.append(f'<text x="{LEFT - 10}" y="{y(tick) + 6:.1f}" text-anchor="end">{tick}</text>')
    parts.append(f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(nominal):.1f}" y2="{y(nominal):.1f}" '       # the video's own rate
                 f'stroke="{INK}" stroke-width="1.2" stroke-dasharray="6 5"/>')
    points = " ".join(f"{x(i):.1f},{y(rate):.1f}" for i, rate in rates)
    parts.append(f'<polyline points="{points}" fill="none" stroke="{PURPLE}" stroke-width="2.2" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
    return "".join(parts)


def _range(lowest: float, highest: float) -> tuple[float, float, float]:
    """Round limits for the vertical axis, and the step between level lines."""
    spread = max(highest - lowest, 1.0)
    if -0.05 * spread < lowest < 0:         # a hair below zero is not worth a level of its own
        lowest = 0.0
    if 0 < highest < 0.05 * spread:
        highest = 0.0
    step = next(s for s in (50, 100, 200, 250, 500, 1000, 2000, 5000) if spread / s <= 5)
    low = step * int(lowest // step) if lowest < 0 else 0.0
    high = step * (int(highest // step) + 1) if highest > 0 else 0.0
    if low == high:
        high = low + step
    return low, high, step


def _frame_ticks(first: int, last: int) -> list[int]:
    step = next(s for s in (10, 20, 25, 50, 100, 200, 500, 1000) if (last - first) / s <= 9)
    return [f for f in range(first, last + 1) if f % step == 0]


def _ms(value: float) -> str:
    """A level on the vertical axis: milliseconds, or seconds once it is long."""
    if abs(value) >= 1000 and value % 500 == 0:
        return f"{value / 1000:g} s"
    return f"{value:,.0f} ms" if value else "0"


def _escape(words: str) -> str:
    return words.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
