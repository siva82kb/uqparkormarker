"""The two pictures of all participants together, on made-up videos."""

import unittest

from parkour import overall_figures as overall
from tests.test_video_report import T0, steady, video

FRAME = 1_000_000 // 30


def with_repeats(start: int, frames: int, every: int) -> list[int]:
    """Steady timestamps in which every `every`-th frame repeats the one before."""
    times = steady(start, frames)
    for i in range(every, frames, every):
        times[i] = times[i - 1]
    return times


class Values(unittest.TestCase):
    def test_repeats_are_counted_for_each_whole_minute_through_the_session(self):
        a = video("a", T0, with_repeats(T0, 1000, 100))        # repeats at 100, 200 ... 900: nine
        b = video("b", T0, steady(a.times[-1] + FRAME, 2700))  # none; together 3,700 frames: two whole minutes
        self.assertEqual(overall.repeats_per_minute([a, b]), [9, 0])

    def test_the_first_frame_of_a_video_is_never_a_repeat(self):
        a = video("a", T0, steady(T0, 900))
        b = video("b", T0, steady(a.times[-1], 900))            # starts on the same stamp as a's last frame
        self.assertEqual(overall.repeats_per_minute([a, b]), [0])

    def test_frame_rate_is_worked_out_for_each_second_inside_a_video(self):
        rates = overall.rate_per_second([video("a", T0, steady(T0, 91))])
        self.assertEqual(len(rates), 3)
        for rate in rates:
            self.assertAlmostEqual(rate, 30, delta=0.01)

    def test_a_second_that_takes_two_seconds_has_half_the_rate(self):
        times = [T0 + 2 * FRAME * i for i in range(61)]
        self.assertAlmostEqual(overall.rate_per_second([video("a", T0, times)])[0], 15, delta=0.01)


class FastBlocks(unittest.TestCase):
    def test_a_block_made_fast_by_repeats_is_not_fast_without_them(self):
        times = steady(T0, 61)
        for i in range(1, 31, 5):                   # six repeats in the first block: 24 steps in the time of 24
            times[i:] = [x - FRAME for x in times[i:]]
        found = overall.fast_blocks({"P99": [video("a", T0, times)]})
        self.assertEqual((found["limit"], found["fast"], found["with_repeats"], found["still_fast"]), (31, 1, 1, 0))

    def test_a_block_that_is_fast_with_no_repeat_stays_fast(self):
        times = [T0 + FRAME // 2 * i for i in range(31)]        # 60 different times a second
        found = overall.fast_blocks({"P99": [video("a", T0, times)]})
        self.assertEqual((found["fast"], found["with_repeats"], found["still_fast"]), (1, 0, 1))


class Curves(unittest.TestCase):
    def test_a_curve_holds_everything(self):
        values = [28.0, 29.5, 30.0, 30.0, 30.2, 31.0, 33.0]
        grid = [20 + 0.05 * k for k in range(401)]
        area = sum(overall.kde(values, grid, 0.5)) * 0.05
        self.assertAlmostEqual(area, 1, delta=0.01)

    def test_folding_back_at_zero_keeps_everything_above_zero(self):
        values = [0, 0, 1, 1, 2, 3, 5, 8]
        grid = [0.05 * k for k in range(601)]
        area = sum(overall.kde(values, grid, 1.0, mirror_at=0)) * 0.05
        self.assertAlmostEqual(area, 1, delta=0.03)


class Pictures(unittest.TestCase):
    def setUp(self):
        self.sessions = {"P98": [video("a", T0, with_repeats(T0, 4000, 50))],
                         "P99": [video("b", T0, with_repeats(T0, 4000, 400))]}

    def test_each_picture_names_every_participant_all_together_and_its_source(self):
        for draw in (overall.repeats_picture, overall.rate_picture):
            picture = draw(self.sessions, "From: P98, P99 · cycle c · check 20260101-100000")
            for words in ("P98", "P99", overall.ALL, "check 20260101-100000", "Gaussian kernel"):
                self.assertIn(words, picture)
            self.assertEqual(picture.count('class="about"'), 3)     # the numbers shown when a curve is pointed at

    def test_nothing_is_drawn_when_nothing_was_read(self):
        self.assertEqual(overall.repeats_picture({}), "")
        self.assertEqual(overall.rate_picture({}), "")


if __name__ == "__main__":
    unittest.main()
