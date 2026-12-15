"""The admin's table of participants, with a folder standing in for the RDM."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from parkour import check, clipset, config, cycle, dataset, extract, participants, recording_store, share
from parkour import cycle_paths as paths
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
        config.set_local("name", "Asha")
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
        self.assertEqual(page.count(">View</a>"), 0)                    # nothing has been made yet
        for step in cycle.NAMES:                                        # the four steps, in order
            self.assertIn(step, page)
        self.assertIn("Locked until steps 1 to 3 are done", page)
        for address in ("/summary/P02", "/generate/P02", "/upload/P02",        # session subfolders
                        "/summary/P09", "/generate/P09"):                       # no such folder
            self.assertEqual(self.client.get(address).status_code, 404, address)
        # A participant whose videos have not been read has nothing to view,
        # and asking for its summary reads nothing: that is the check's job.
        with mock.patch.object(dataset, "load", side_effect=AssertionError("videos were read")):
            response = self.client.get("/summary/P01")
            self.assertIn("not_yet=P01", response.headers["Location"])
            page = self.client.get(response.headers["Location"]).get_data(as_text=True)
        self.assertIn("nothing to view for P01", page)
        # Once something has been made, View is a link to the participant's own pages.
        self.clips("P01")
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertEqual(page.count(">View</a>"), 1)
        self.assertIn('href="/participants/P01"', page)
        response = self.client.get("/participants/P01")
        self.assertTrue(response.headers["Location"].endswith("/generate/P01"))
        self.assertNotIn("subject", config.load_local())                # nothing is remembered

    def test_the_table_is_the_current_cycle_and_the_earlier_set_is_listed_apart(self):
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn(f"Current cycle: {paths.name(STUDY)}", page)
        self.assertNotIn("The earlier set", page)                       # nothing was made before
        self.clips("P01")                                               # clips from before the four steps
        page = self.client.get("/participants").get_data(as_text=True)
        cycle_part, earlier_part = page.split("The earlier set", 1)
        self.assertNotIn("3 clips", cycle_part)                         # they are not the cycle's
        self.assertIn("3 clips", earlier_part)
        self.assertIn(">View</a>", earlier_part)

    def test_what_a_cycle_makes_is_kept_in_its_own_folder_here_and_on_the_rdm(self):
        folder, name = STUDY["cycle"]["folder"], paths.name(STUDY)
        here = config.CLIPS_ROOT / folder / "cycles" / name
        made = check.new(STUDY, read_again=False)
        self.assertEqual(made.folder.parent, here / "checks")
        self.assertEqual(recording_store.path(self.source / "P01", paths.readings(STUDY)),
                         here / "readings" / "P01" / recording_store.FILE)
        self.assertEqual(recording_store.path(self.source / "P01").parent, config.CLIPS_ROOT / "P01")   # the earlier set
        self.assertEqual(paths.cycle_dir(paths.rdm_home(self.source, STUDY), name),
                         self.source / folder / "cycles" / name)                    # the same layout on the RDM

    def test_a_participant_counts_as_checked_only_in_a_complete_check(self):
        made = check.new(STUDY, read_again=False)
        made.status.update(subjects=["P01"], done=["P01"], results={"P01": {"videos": 7}},
                           left_out={"P02": "videos in session subfolders"})
        made.save()
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn("the check is not complete", page)                # looked at, but step 1 is not done
        self.assertNotIn("Checked", page)
        self.assertIn(f"Current check: {made.stamp}", page)             # the check is named, with where it stands
        self.assertIn("stopped before the end", page)
        self.assertEqual(page.count("/check/details/"), 1)              # Details for P01 only: the one it finished
        self.assertIn('href="/check/details/P01"', page)
        made.status["finished_at"] = "2026-01-01T10:00:00"
        made.save()
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn("Checked", page)
        self.assertIn("7 videos", page)
        self.assertIn(f"Current check: {made.stamp}", page)
        self.assertIn('href="/check/details/P01"', page)
        self.assertIn("Done on 1 January 2026", page)                   # step 1 of the four

    def test_no_check_yet_is_said_and_no_details_are_offered(self):
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn("No check yet", page)
        self.assertNotIn("/check/details/", page)
        self.assertEqual(self.client.get("/check/details/P01").status_code, 404)

    def test_details_are_those_of_the_most_recent_check_only(self):
        from datetime import datetime
        from parkour import check_job
        from parkour.dataset import Recording
        older = check.new(STUDY, read_again=False, now=datetime(2026, 1, 1, 9, 0))
        older.status.update(subjects=["P01"], done=["P01"], results={"P01": {"videos": 0}},
                            finished_at="2026-01-01T09:30:00")
        older.save()
        (older.folder / "P01").mkdir()
        (older.folder / "P01" / check_job.DETAILS_FILE).write_text("the older check's page", encoding="utf-8")
        newer = check.new(STUDY, read_again=False, now=datetime(2026, 1, 2, 9, 0))
        newer.status.update(subjects=["P01", "P04"], done=["P01"], results={"P01": {"videos": 0}})
        newer.save()
        # The newer check has no page yet: it is made from the reading the cycle kept, not read again.
        recording_store.save(self.source / "P01", Recording(videos=[], missing=[], read_at=datetime(2026, 1, 2, 9, 0)),
                             paths.readings(STUDY))
        with mock.patch.object(dataset, "load", side_effect=AssertionError("videos were read")):
            response = self.client.get("/check/details/P01")
        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        response.close()
        self.assertNotIn("the older check's page", page)
        self.assertIn("P01", page)
        self.assertIn(f"Cycle {paths.name(STUDY)} · Check {newer.stamp}", page)        # it says what it belongs to
        self.assertIn("max_step_seconds", page)                                       # and the rules it was made under
        # A page made before pages named their check is made again, not shown as it was.
        (newer.folder / "P01" / check_job.DETAILS_FILE).write_text("<h1>P01</h1> an older page", encoding="utf-8")
        response = self.client.get("/check/details/P01")
        self.assertIn(f"Check {newer.stamp}", response.get_data(as_text=True))
        response.close()
        self.assertTrue((newer.folder / "P01" / check_job.DETAILS_FILE).is_file())    # kept with the check
        self.assertEqual(self.client.get("/check/details/P04").status_code, 404)      # not done in this check

    def test_clips_are_not_generated_before_the_three_steps_are_done(self):
        self.clips("P01", n=3, cut=1)                                   # a run that was cut off
        with mock.patch.object(extract, "ensure_running", side_effect=AssertionError("generation started")):
            page = self.client.get("/generate/P01").get_data(as_text=True)      # looking resumes nothing
            self.assertIn("Clip generation is locked", page)
            self.client.post("/generate/P01")                                   # nor does pressing a button
        self.assertFalse(cycle.may_generate(STUDY, running=False))
        # With the three steps done, the same page would carry on.
        with mock.patch.object(cycle, "may_generate", return_value=True), \
                mock.patch.object(extract, "ensure_running") as started:
            self.client.get("/generate/P01")
        started.assert_called_once()

    def test_each_page_is_about_the_participant_in_its_address(self):
        (self.source / "P04" / "Video").mkdir(parents=True)
        (self.source / "P04" / "Video" / "task_000_1.avi").write_bytes(b"")
        self.clips("P01")
        self.clips("P04", n=5, cut=5)
        first = self.client.get("/generate/P01").get_data(as_text=True)
        second = self.client.get("/generate/P04").get_data(as_text=True)
        self.assertIn("<h1>P01</h1>", first)
        self.assertIn("<h1>P04</h1>", second)
        self.assertIn("/generate/P04/status", second)
        self.assertIn("/upload/P04", second)
        self.assertEqual(self.client.get("/generate/P04/status").get_json()["total"], 5)
        self.assertEqual(self.client.get("/generate/P01/status").get_json()["total"], 3)

    def test_another_participant_is_not_opened_while_work_is_under_way(self):
        (self.source / "P04" / "Video").mkdir(parents=True)
        (self.source / "P04" / "Video" / "task_000_1.avi").write_bytes(b"")
        self.clips("P01", n=3, cut=3)
        self.clips("P04", n=3, cut=1)
        with mock.patch.object(extract._progress, "state", "running"), \
                mock.patch.object(extract._progress, "subject", "P01"), \
                mock.patch.object(cycle, "may_generate", return_value=True):
            # P04's clips would have to be cut now: that must wait.
            response = self.client.get("/generate/P04")
            self.assertIn("refused=P04", response.headers["Location"])
            page = self.client.get(response.headers["Location"]).get_data(as_text=True)
            self.assertIn("P04 was not opened", page)
            self.assertIn("generating clips for P01", page)
            # A page that starts nothing can still be looked at.
            self.assertEqual(self.client.get("/generate/P01").status_code, 200)

    def test_study_folder_out_of_reach_is_said_plainly(self):
        config.set_local("source_dir", str(self.base / "not connected"))
        page = self.client.get("/participants").get_data(as_text=True)
        self.assertIn("The study folder cannot be reached", page)


if __name__ == "__main__":
    unittest.main()
