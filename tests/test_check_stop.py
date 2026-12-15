"""Stopping a data check part-way, and continuing it. A folder stands in for
the RDM, and the reading of the videos is acted out: no participant data."""

import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from parkour import admin_lock, check, check_job, config, dataset, recording_store
from parkour import cycle_paths as paths
from parkour.dataset import Recording

STUDY = config.load_study()


class StopAndContinue(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.base = Path(base.name)
        self.source = self.base / "study folder"
        for name in ("P01", "P02"):
            (self.source / name / "Video").mkdir(parents=True)
            (self.source / name / "Video" / "task_000_1.avi").write_bytes(b"")
        patch = mock.patch.object(config, "CLIPS_ROOT", self.base / "this computer")
        patch.start()
        self.addCleanup(patch.stop)
        self.rdm = paths.cycle_dir(paths.rdm_home(self.source, STUDY), paths.name(STUDY))
        self.reading = threading.Event()        # set once the slow reading has begun
        self.slow = True

    def read(self, subject_dir, offset, on_progress=None):
        """Stands in for dataset.load: twenty files, slowly while `slow`."""
        for done in range(1, 21):
            self.reading.set()
            if self.slow:
                time.sleep(0.02)
            on_progress(done, 20)
        return Recording(videos=[], missing=[], read_at=datetime(2026, 1, 1, 10, 0))

    def on_rdm(self, made):
        """The files of a check that are on the RDM, as paths within the check."""
        folder = self.rdm / paths.CHECKS_DIR / made.stamp
        return sorted(f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file())

    def run_check(self, made):
        check_job.start(made, self.source, self.source / STUDY["share"]["folder"], STUDY, admin="Asha")

    def wait_until_stopped(self):
        for _ in range(400):
            if check_job.running() is None:
                return
            time.sleep(0.02)
        self.fail("the check did not stop")

    def test_a_stop_takes_effect_at_the_next_file_and_the_check_can_be_continued(self):
        with mock.patch.object(dataset, "load", side_effect=self.read):
            made = check.new(STUDY, read_again=True)
            self.assertFalse(check_job.stop())                  # nothing is running yet
            self.run_check(made)
            self.assertTrue(self.reading.wait(5))
            held = admin_lock.read(paths.rdm_home(self.source, STUDY))      # while it runs, the lock says who
            self.assertEqual((held.admin, held.doing), ("Asha", f"running the data check {made.stamp}"))
            self.assertTrue(check_job.stop())
            self.assertTrue(check_job.stopping() or check_job.running() is None)
            self.wait_until_stopped()

            stopped = check.find(made.stamp)
            self.assertEqual(stopped.done, [])                  # the participant being read is not done
            self.assertFalse(stopped.finished)
            self.assertIn("Stopped by the admin", stopped.lines()[-1])
            self.assertEqual(check.standing(STUDY, running=False), "stopped")   # it can be continued
            self.assertEqual(check_job.error(), "")             # a stop is not a fault
            self.assertEqual(self.on_rdm(made), ["log.txt", "rules.json", "status.json"])   # as far as it got

            self.slow = False                                   # continue: this time it runs to the end
            self.run_check(stopped)
            self.wait_until_stopped()
        finished = check.find(made.stamp)
        self.assertEqual(finished.done, ["P01", "P02"])
        self.assertTrue(finished.finished)
        self.assertFalse(check_job.stopping())
        # Everything the check made is on the RDM too, in the cycle's own folder.
        self.assertEqual(self.on_rdm(made), ["P01/videos.csv", "P01/videos.html", "P02/videos.csv", "P02/videos.html",
                                             "log.txt", "rules.json", "status.json"])    # the detailed summaries too
        rdm = self.rdm
        self.assertEqual(rdm, self.source / STUDY["cycle"]["folder"] / "cycles" / paths.name(STUDY))
        self.assertEqual((rdm / paths.CHECKS_DIR / made.stamp / "status.json").read_bytes(),
                         (finished.folder / "status.json").read_bytes())           # the final status, not an older one
        for name in ("P01", "P02"):
            self.assertTrue((rdm / paths.READINGS_DIR / name / recording_store.FILE).is_file(), name)
        self.assertIsNone(admin_lock.read(paths.rdm_home(self.source, STUDY)))      # the lock was given back
        self.assertEqual(list(rdm.rglob("*.part")), [])


if __name__ == "__main__":
    unittest.main()
