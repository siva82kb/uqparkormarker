"""The jump page's material, on made-up videos and sensors. Nothing is read
from a study folder, and no video is converted."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from parkour import config, jumps
from parkour.dataset import Video

STUDY = config.load_study()
T0 = 1_700_000_000_000_000
FRAME = 1_000_000 // 30


def video(name: str, task: int | None, frames: int = 60, start: int = T0) -> Video:
    return Video(path=Path("study") / "P99" / "Video" / f"{name}.avi", task_number=task, task_name=None,
                 filename_time=start - 20_000, frame_count=frames, frame_rate=30.0,
                 times=[start + FRAME * i for i in range(frames)])


class Which(unittest.TestCase):
    def test_the_jumps_are_the_two_tasks_study_toml_names_and_repeats_are_all_listed(self):
        start, end = STUDY["jump"]["start_task"], STUDY["jump"]["end_task"]
        made = [video("a", None), video("b", start), video("c", 7), video("d", start), video("e", end)]
        with mock.patch.object(jumps.recording_store, "load", return_value=mock.Mock(videos=made)):
            found = jumps.videos(Path("study"), "P99", STUDY)
            self.assertEqual([v.name for v in found["start"]], ["b", "d"])
            self.assertEqual([v.name for v in found["end"]], ["e"])
            self.assertEqual(jumps.find(Path("study"), "P99", STUDY, "d").name, "d")
            self.assertIsNone(jumps.find(Path("study"), "P99", STUDY, "c"))        # a task, but not a jump

    def test_with_no_reading_there_are_no_jumps(self):
        with mock.patch.object(jumps.recording_store, "load", return_value=None):
            self.assertEqual(jumps.videos(Path("study"), "P99", STUDY), {"start": [], "end": []})


class Rows(unittest.TestCase):
    """Finding a stretch of a sensor's samples without reading all its times."""

    def setUp(self):
        self.times = [T0 + 10_000 * k for k in range(20_000)]          # 100 samples a second, 200 s

    def test_the_rows_are_those_from_low_to_high_inclusive(self):
        first, last = jumps._rows(self.times, 100, T0 + 50_000_000, T0 + 51_000_000)
        self.assertEqual((self.times[first], self.times[last - 1]), (T0 + 50_000_000, T0 + 51_000_000))
        self.assertEqual(last - first, 101)

    def test_missing_samples_before_the_stretch_do_not_put_it_in_the_wrong_place(self):
        holed = self.times[:1000] + self.times[4000:]                   # 30 s of samples are missing
        first, last = jumps._rows(holed, 100, T0 + 150_000_000, T0 + 151_000_000)
        self.assertEqual((holed[first], holed[last - 1]), (T0 + 150_000_000, T0 + 151_000_000))

    def test_a_time_outside_the_recording_gives_nothing(self):
        self.assertEqual(jumps._rows(self.times, 100, T0 - 9_000_000, T0 - 8_000_000), (0, 0))
        self.assertEqual(jumps._rows([], 100, T0, T0 + 1), (0, 0))

    def test_a_stretch_that_runs_past_the_end_stops_at_the_last_sample(self):
        first, last = jumps._rows(self.times, 100, self.times[-1] - 100_000, self.times[-1] + 5_000_000)
        self.assertEqual((last, last - first), (len(self.times), 11))


class Kept(unittest.TestCase):
    def test_times_are_counted_from_the_first_frame_and_nothing_is_shifted(self):
        v = video("b", 1, frames=3)
        sensor = {"id": "XI-1", "label": "Lumbar", "rate": 100, "t": [T0 - 10_000, T0, T0 + 10_000],
                  "acc": [[0, 0, 9.8]] * 3, "gyro": [[0, 0, 0]] * 3}
        made = jumps.document("P99", v, [sensor], STUDY, frames_in_mp4=3, sensor_file="x.h5")
        self.assertEqual(made["base"], T0)
        self.assertEqual(made["frames"], [0, FRAME, 2 * FRAME])
        self.assertEqual(made["named"], -20_000)                        # the file was named before the first frame
        self.assertEqual(made["sensors"][0]["t"], [-10_000, 0, 10_000])  # the sensor's own times, on the same clock
        self.assertEqual(made["frames_in_mp4"], 3)

    def test_a_jump_is_ready_only_when_both_files_are_there_and_current(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "CLIPS_ROOT", Path(folder)):
            v = video("b", 1, frames=3)
            self.assertFalse(jumps.ready(STUDY, "P99", "b"))
            with mock.patch.object(jumps, "_to_mp4", side_effect=lambda src, target, crf, **more: target.write_bytes(b"v") and 3), \
                 mock.patch.object(jumps, "_sensors", return_value=([], "x.h5")), \
                 mock.patch.object(Path, "exists", return_value=True):
                jumps.prepare(Path("study"), "P99", v, STUDY)
            self.assertTrue(jumps.ready(STUDY, "P99", "b"))
            wider = {**STUDY, "jump": {**STUDY["jump"], "margin_seconds": STUDY["jump"]["margin_seconds"] + 1}}
            self.assertFalse(jumps.ready(wider, "P99", "b"))            # kept with another margin: made again

    def test_while_a_jump_is_read_one_line_says_how_far_the_video_and_the_sensors_are(self):
        seen = []

        def sensors(subject_dir, low, high, tell=None):
            tell("sensors", "Sensors: reading 3 of 14 (Lumbar)")
            seen.append(jumps.progress("P99", "b"))             # asked while the work is going on
            return [], "x.h5"

        def copy(src, target, crf, tell=None, frames=None):
            tell("video", f"Video: 2 of {frames} frames copied")
            return target.write_bytes(b"v") and frames

        with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "CLIPS_ROOT", Path(folder)), \
             mock.patch.object(jumps, "_to_mp4", side_effect=copy), mock.patch.object(jumps, "_sensors", sensors), \
             mock.patch.object(Path, "exists", return_value=True):
            self.assertIsNone(jumps.progress("P99", "b"))       # nothing is being read yet
            jumps.prepare(Path("study"), "P99", video("b", 1, frames=3), STUDY)
        self.assertIn("Sensors: reading 3 of 14 (Lumbar)", seen[0]["words"])
        self.assertIn("Video:", seen[0]["words"])
        self.assertGreaterEqual(seen[0]["seconds"], 0)
        self.assertIsNone(jumps.progress("P99", "b"))           # ... and no longer, once it is kept
        self.assertIsNone(jumps.progress("P98", "b"))

    def test_the_video_is_copied_a_piece_at_a_time_and_each_piece_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            far, said = Path(folder) / "far.avi", []
            far.write_bytes(b"x" * (jumps.COPY_PIECE * 2 + 10))
            near = jumps._fetch(far, Path(folder) / "near.part", lambda part, words: said.append(words))
            self.assertEqual(near.read_bytes(), far.read_bytes())
            self.assertEqual(len(said), 3)                      # two whole pieces and the rest
            self.assertTrue(said[-1].startswith("Video: 0.3 of 0.3 MB copied"))

    def test_a_video_that_has_been_moved_is_said_plainly(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "CLIPS_ROOT", Path(folder)):
            with self.assertRaises(jumps.NotThere) as raised:
                jumps.prepare(Path("study"), "P99", video("b", 1), STUDY)
            self.assertIn("no longer where the data check read it", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
