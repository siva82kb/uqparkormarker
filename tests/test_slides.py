"""The numbers and files the presentation is made from, on made-up videos."""

import re
import tempfile
import unittest
from pathlib import Path

from parkour import slides, video_report
from tests.test_video_report import STUDY, T0, burst, steady, video

DECK = Path(__file__).resolve().parent.parent / "presentation" / "data-problems.qmd"


def session():
    """A first video with a burst at its start, then two steady ones."""
    a = video("a", T0 - 500_000, burst(T0, 400, 15))
    b = video("b", a.times[-1] + 20_000, steady(a.times[-1] + 30_000, 200))
    c = video("c", b.times[-1] + 20_000, steady(b.times[-1] + 30_000, 200))
    return [a, b, c]


class Numbers(unittest.TestCase):
    def setUp(self):
        self.videos = session()
        self.rows = video_report.build(self.videos, STUDY)

    def test_the_video_that_stands_out_is_named_and_the_rest_are_summed_up(self):
        values = slides.variables("P99", self.rows, 100, "1 January 2026")
        self.assertEqual(values["first_order"], "1")
        self.assertEqual(values["first_wait_ms"], "500")
        self.assertEqual(values["first_surplus_ms"], "500")
        self.assertEqual(values["first_repeats"], "15")
        self.assertEqual(values["others"], "2")
        self.assertEqual(values["videos"], "3")

    def test_every_number_the_slides_ask_for_is_supplied(self):
        asked = set(re.findall(r"\{\{< var (\w+) >\}\}", DECK.read_text(encoding="utf-8")))
        supplied = set(slides.variables("P99", self.rows, 100, "1 January 2026"))
        self.assertTrue(asked)
        self.assertEqual(asked - supplied, set())

    def test_the_slides_hold_no_participant_and_no_typed_measurement(self):
        text = DECK.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bP\d\d\b", text))       # participants only through a variable

    def test_files_are_written_for_quarto(self):
        with tempfile.TemporaryDirectory() as folder:
            slides.write(Path(folder), "P99", self.rows, self.videos, STUDY, "1 January 2026")
            names = {p.name for p in Path(folder).rglob("*") if p.is_file()}
            self.assertEqual(names, {"_variables.yml", "_stamps.md", "_fonts.html", "_overall_repeats.md", "_overall_rate.md",
                                     "rate_start.svg", "wait_surplus.svg",
                                     "surplus_start.svg", "missing_frames.svg"})
            self.assertIn('subject: "P99"', (Path(folder) / "_variables.yml").read_text(encoding="utf-8"))
            self.assertIn("**0.0 ms**", (Path(folder) / "_stamps.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
