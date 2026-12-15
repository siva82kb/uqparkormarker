"""The per-video facts for the report, on made-up videos."""

import unittest
from pathlib import Path

from parkour import video_report, video_report_page
from parkour.dataset import Video

STUDY = {"source": {"utc_offset_hours": 10}, "timing": {"max_step_seconds": 0.1}}
FRAME = 1_000_000 // 30         # microseconds between frames at 30 fps
T0 = 1_782_693_850_000_000


def video(name: str, named_at: int, times: list[int]) -> Video:
    return Video(path=Path(f"{name}.avi"), task_number=None, task_name=None,
                 filename_time=named_at, frame_count=len(times), frame_rate=30.0, times=times)


def steady(first: int, n: int) -> list[int]:
    return [first + k * FRAME for k in range(n)]


def burst(first: int, n: int, doubled: int) -> list[int]:
    """`doubled` of the early frames repeat the timestamp before them: frames
    saved twice as fast as they are filmed, then a steady pace."""
    times, t = [first], first
    for k in range(1, n):
        if not (k <= 2 * doubled and k % 2 == 0):
            t += FRAME
        times.append(t)
    return times


class Rows(unittest.TestCase):
    def test_a_steady_video_has_no_surplus_and_runs_at_the_nominal_rate(self):
        (row,) = video_report.build([video("a", T0 - 20_000, steady(T0, 300))], STUDY)
        self.assertAlmostEqual(row.wait_ms, 20.0)
        self.assertIsNone(row.since_previous_ms)            # the first video of the session
        self.assertAlmostEqual(row.start_surplus_ms, 0.0, places=1)
        self.assertEqual((row.repeats, row.gaps), (0, 0))
        self.assertAlmostEqual(row.rate_start, 30.0, places=2)
        self.assertAlmostEqual(row.rate_rest, 30.0, places=2)

    def test_repeats_at_the_start_show_as_a_surplus_that_they_account_for(self):
        times = burst(T0, 300, doubled=15)
        (row,) = video_report.build([video("a", T0 - 500_000, times)], STUDY)
        self.assertEqual(row.start_repeats, 15)
        self.assertAlmostEqual(row.start_repeats_ms, 500.0, places=0)   # 15 frames' worth
        self.assertAlmostEqual(row.start_surplus_ms, 500.0, places=0)   # and that is the surplus
        self.assertAlmostEqual(row.wait_ms, 500.0)
        self.assertGreater(row.rate_start, 35)
        self.assertAlmostEqual(row.rate_rest, 30.0, places=2)
        self.assertEqual(row.repeat_frames[:3], [2, 4, 6])

    def test_each_video_is_lined_up_with_the_one_before_it(self):
        first = steady(T0, 60)
        named = first[-1] + 300_000                 # file named 300 ms after the last frame
        second = steady(named + 200_000, 60)        # first frame 200 ms after that
        rows = video_report.build([video("a", T0, first), video("b", named, second)], STUDY)
        self.assertAlmostEqual(rows[1].since_previous_ms, 300.0)
        self.assertAlmostEqual(rows[1].wait_ms, 200.0)
        self.assertAlmostEqual(rows[1].previous_to_first_ms, 500.0)

    def test_the_moving_rate_starts_at_the_first_full_window(self):
        (row,) = video_report.build([video("a", T0, steady(T0, 100))], STUDY)
        self.assertEqual(len(row.moving), 100 - video_report.WINDOW)    # from frame WINDOW on
        self.assertEqual(len(row.since_start), 99)                      # from frame 1 on

    def test_a_video_without_timestamps_still_gets_a_row(self):
        empty = Video(path=Path("x.avi"), task_number=None, task_name=None,
                      filename_time=T0, frame_count=None, frame_rate=None, times=None)
        (row,) = video_report.build([empty], STUDY)
        self.assertEqual(row.frames, 0)
        self.assertEqual(video_report.as_text(row)["wait_ms"], "")

    def test_the_page_and_the_saved_columns(self):
        rows = video_report.build([video("a", T0 - 500_000, burst(T0, 400, 15)),
                                   video("b", T0 + 20_000_000, steady(T0 + 20_100_000, 20))], STUDY)
        page = video_report_page.render("P99", rows, "2026-01-01 10:00", limit_ms=100)
        self.assertIn("a.avi", page)
        self.assertIn("how each is worked out", page)
        self.assertIn("<svg", page)
        self.assertNotIn("moving", video_report.columns())
        self.assertEqual(set(video_report.as_text(rows[0])), set(video_report.columns()))

    def test_surplus_and_longest_step_each_colour_their_own_cell(self):
        late_start = video("a", T0 - 500_000, burst(T0, 400, 15))       # a surplus at the start
        gap_later = steady(T0 + 20_100_000, 120)
        gap_later[60:] = [t + 1_000_000 for t in gap_later[60:]]        # a one-second step, mid-video
        rows = video_report.build([late_start, video("b", T0 + 20_000_000, gap_later)], STUDY)
        page = video_report_page.render("P99", rows, "2026-01-01 10:00", limit_ms=100)
        a, b = (page[page.index(f"<tr><td>{n}</td>"):].split("</tr>")[0] for n in (1, 2))
        self.assertIn('class="surplus"', a)
        self.assertNotIn('class="surplus"', b)                          # no surplus at its start...
        self.assertIn('class="step"', b)                                # ...but its longest step is over the limit
        self.assertIn("Surplus at start over 100 ms: 1 videos", page)   # the key counts each kind
        self.assertIn(video_report_page.MARK, page)
        # With a higher gap limit the same step is no longer coloured.
        page = video_report_page.render("P99", rows, "2026-01-01 10:00", limit_ms=5000)
        self.assertNotIn('<td class="step"', page)


if __name__ == "__main__":
    unittest.main()
