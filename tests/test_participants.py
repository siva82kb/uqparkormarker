"""The admin's table of participants, with a folder standing in for the RDM."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from parkour import clipset, config, dataset, extract, participants, share
from parkour.sampling import Segment

STUDY = config.load_study()


class Participants(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.base = Path(base.name)
        self.source = self.base / "study folder"
        self.share = self.source / STUDY["share"]["folder"]
        # P01: videos the app can read. P02: session subfolders. P03: nothing.
        (self.source / "P01" / "Video").mkdir(parents=True)
        (self.source / "P01" / "Video" / "task_000_1.avi").write_bytes(b"")
        (self.source / "P02" / "Video" / "Session 1").mkdir(parents=True)
        (self.source / "P03").mkdir()
        (self.source / "Notes").mkdir()
        for name, value in (("CLIPS_ROOT", self.base / "clips"), ("LOCAL_FILE", self.base / "local.toml")):
            patch = mock.patch.object(config, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        config.set_local("role", "admin")
        config.set_local("source_dir", str(self.source))
        from app import app
        self.client = app.test_client()

    def clips(self, subject, n=3, cut=3):
        rows = [Segment(f"seg_{i:04d}", "task_000_1.avi", 100 * i, 100 * i + 29,
                        "2026-01-01T10:00:00+10:00", "2026-01-01T10:00:01+10:00", "")
                for i in range(1, n + 1)]
        clipset.write_plan(subject, rows)
        for row in rows[:cut]:
            clipset.clip_path(subject, row.segment_id).write_bytes(b"clip")

    def rows(self, **options):
        return {row.name: row for row in participants.overview(self.source, self.share, **options)[0]}

    def test_each_folder_is_one_row_with_its_layout(self):
        rows = self.rows()
        self.assertEqual(list(rows), ["P01", "P02", "P03"])             # not "Notes"
        self.assertEqual([rows[n].layout for n in rows], [dataset.FLAT, dataset.SESSIONS, dataset.NO_VIDEOS])
        self.assertEqual([rows[n].usable for n in rows], [True, False, False])
        self.assertEqual((rows["P01"].clips, rows["P01"].shared, rows["P01"].raters), ("none", False, []))

    def test_clips_sharing_and_ratings_show_as_they_happen(self):
        self.clips("P01", n=3, cut=2)
        row = self.rows()["P01"]
        self.assertEqual((row.clips, row.clips_cut, row.clips_planned), ("partial", 2, 3))   # local: seen at once
        self.clips("P01")
        share.pack(self.share, "P01")
        ratings = self.share / share.RATINGS
        ratings.mkdir(parents=True)
        for name in ("P01_ann_annotations_20260101-100000.csv", "P01_ann_annotations_20260102-100000.csv",
                     "P01_bo_annotations_20260101-100000.csv", "notes.txt"):
            (ratings / name).write_bytes(b"")
        self.assertFalse(self.rows()["P01"].shared)                     # the RDM is not asked again by itself
        participants.note_shared("P01")                                 # what the upload page does
        self.assertEqual((self.rows()["P01"].shared, self.rows()["P01"].raters), (True, []))
        row = self.rows(fresh=True)["P01"]                              # "Look again"
        self.assertEqual((row.clips, row.shared, row.raters), ("complete", True, ["ann", "bo"]))

    def test_what_the_rdm_said_is_saved_and_reused_until_asked_again(self):
        _, first = participants.overview(self.source, self.share)
        (self.source / "P05").mkdir()
        self.assertNotIn("P05", self.rows())
        with mock.patch.object(participants, "_ask_rdm", side_effect=AssertionError("asked again")):
            self.client.get("/participants")                            # opening the page does not ask
        response = self.client.post("/participants")                    # "Look again" does
        self.assertTrue(response.headers["Location"].endswith("/participants"))
        self.assertIn("P05", self.rows())
        # Out of reach: said so, and what was saved stays.
        config.set_local("source_dir", str(self.base / "not connected"))
        config.set_local("source_dir", str(self.source))
        with mock.patch.object(participants, "_ask_rdm", side_effect=share.Unreachable("no")):
            page = self.client.post("/participants").get_data(as_text=True)
        self.assertIn("The study folder cannot be reached", page)
        self.assertIn("P05", self.rows())

    def test_the_page_lists_them_and_opens_only_what_can_be_read(self):
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn("In session subfolders", page)
        self.assertIn("No videos found", page)
        self.assertEqual(page.count('name="subject"'), 1)               # one Open button: P01
        self.assertEqual(self.client.post("/participants/open", data={"subject": "P02"}).status_code, 400)
        self.assertEqual(self.client.post("/participants/open", data={"subject": "P09"}).status_code, 400)
        self.assertNotIn("subject", config.load_local())
        response = self.client.post("/participants/open", data={"subject": "P01"})
        self.assertTrue(response.headers["Location"].endswith("/summary"))
        self.assertEqual(config.load_local()["subject"], "P01")
        self.assertIn('class="current"', self.client.get("/participants").get_data(as_text=True))

    def test_another_participant_is_not_opened_while_work_is_under_way(self):
        (self.source / "P04" / "Video").mkdir(parents=True)
        (self.source / "P04" / "Video" / "task_000_1.avi").write_bytes(b"")
        config.set_local("subject", "P01")
        with mock.patch.object(extract._progress, "state", "running"):
            response = self.client.post("/participants/open", data={"subject": "P04"})
            self.assertIn("refused=P04", response.headers["Location"])
            page = self.client.get(response.headers["Location"]).get_data(as_text=True)
            self.assertIn("P04 was not opened", page)
            self.assertIn("generating clips", page)
        self.assertEqual(config.load_local()["subject"], "P01")

    def test_study_folder_out_of_reach_is_said_plainly(self):
        config.set_local("source_dir", str(self.base / "not connected"))
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn("The study folder cannot be reached", page)


if __name__ == "__main__":
    unittest.main()
