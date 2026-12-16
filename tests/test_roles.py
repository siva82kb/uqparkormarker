"""An annotator only annotates; the admin does everything before that.

Each role is sent to its home page from the pages of the other. No
participant data is used; clips are small stand-in files.
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from parkour import clipset, config, roles, share
from parkour.sampling import Segment

STUDY = config.load_study()
SUBJECT = "P99"
ADMIN_PAGES = ("/participants", f"/participants/{SUBJECT}", f"/summary/{SUBJECT}",
               f"/generate/{SUBJECT}", f"/generate/{SUBJECT}/status", f"/upload/{SUBJECT}",
               "/jumps", f"/jumps/{SUBJECT}", f"/jumps/{SUBJECT}/task_001_1.mp4", f"/jumps/{SUBJECT}/task_001_1/data")
ANNOTATOR_PAGES = ("/fetch", "/signin", "/annotate", "/annotate/0", "/done", "/annotations")


class Roles(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.base = Path(base.name)
        self.source = self.base / "study folder"
        (self.source / SUBJECT / "Video").mkdir(parents=True)
        (self.source / SUBJECT / "Video" / "task_000_1.avi").write_bytes(b"")
        self.share = self.source / STUDY["share"]["folder"]
        for name, value in (("CLIPS_ROOT", self.base / "clips"), ("LOCAL_FILE", self.base / "local.toml")):
            patch = mock.patch.object(config, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        from app import app
        self.client = app.test_client()

    def set_up(self, admin=False, rater=None):
        if admin:
            config.set_local("role", "admin")
        config.set_local("source_dir", str(self.source))
        config.set_local("subject", SUBJECT)
        if rater:
            config.set_local("name", rater)

    def clips(self, n=3):
        rows = [Segment(f"seg_{i:04d}", "task_000_1.avi", 100 * i, 100 * i + 29,
                        "2026-01-01T10:00:00+10:00", "2026-01-01T10:00:01+10:00", "")
                for i in range(1, n + 1)]
        clipset.write_plan(SUBJECT, rows)
        for row in rows:
            clipset.clip_path(SUBJECT, row.segment_id).write_bytes(b"clip")

    def get(self, address):
        response = self.client.get(address)
        text = response.get_data(as_text=True)
        response.close()
        return response, text

    def sent_home(self, response):
        return response.status_code == 302 and response.headers["Location"].endswith("/")

    def test_the_role_is_annotator_unless_local_toml_says_admin(self):
        self.assertEqual(roles.of(None), roles.ANNOTATOR)
        self.assertEqual(roles.of({"role": "something else"}), roles.ANNOTATOR)
        self.assertTrue(roles.is_admin({"role": "admin"}))

    def test_an_annotator_cannot_open_the_admin_pages(self):
        self.set_up(rater="ann")
        self.clips()
        for address in ADMIN_PAGES:
            self.assertTrue(self.sent_home(self.get(address)[0]), address)
        for address in ("/participants", f"/generate/{SUBJECT}", f"/upload/{SUBJECT}"):   # the buttons, pressed anyway
            response = self.client.post(address)
            self.assertTrue(self.sent_home(response), address)
        self.assertFalse(share.zip_path(self.share, SUBJECT).exists())  # nothing was uploaded

    def test_the_admin_cannot_open_the_annotation_pages(self):
        self.set_up(admin=True, rater="ann")
        self.clips()
        for address in ANNOTATOR_PAGES:
            self.assertTrue(self.sent_home(self.get(address)[0]), address)
        response = self.client.post("/annotate/confirm", data={"segment_id": "seg_0001", "right": "1", "left": "1"})
        self.assertTrue(self.sent_home(response))
        self.assertEqual(list(clipset.folder(SUBJECT).glob("*_annotations*.csv")), [])  # nothing was saved

    def test_each_role_sees_its_own_links_in_the_title_bar(self):
        self.set_up()
        _, page = self.get("/docs")
        self.assertIn("Annotation summary", page)
        self.assertNotIn(">Participants<", page)
        config.set_local("role", "admin")
        _, page = self.get("/docs")
        self.assertIn(">Participants<", page)
        self.assertNotIn("Annotation summary", page)
        self.assertIn("Admin", page)
        self.assertNotIn(SUBJECT, page)                 # the admin has no one participant

    def test_the_admin_needs_no_participant_in_local_toml(self):
        config.set_local("role", "admin")
        config.set_local("source_dir", str(self.source))
        self.clips()
        self.assertEqual(self.get(f"/generate/{SUBJECT}")[0].status_code, 200)
        self.assertNotIn("subject", config.load_local())
        # A docs page with measurements asks which participant, until one is named.
        _, page = self.get("/docs/timing-evidence")
        self.assertIn("Which participant?", page)

    def test_an_annotator_is_told_when_nothing_is_ready(self):
        # Setting up while nothing is shared: said plainly, and nothing saved.
        response = self.client.post("/setup", data={"folder": str(self.source)})
        self.assertIn("Nothing is ready to annotate yet", response.get_data(as_text=True))
        self.assertIsNone(config.load_local())
        # Set up, but the clips for the participant are not shared.
        self.set_up()
        _, page = self.get("/")
        self.assertIn("Nothing is ready to annotate yet", page)
        self.assertIn(SUBJECT, page)

    def test_the_admin_starts_at_the_participants_and_the_clips_page_has_no_annotating(self):
        self.set_up(admin=True)
        self.assertTrue(self.get("/")[0].headers["Location"].endswith("/participants"))
        self.clips()
        _, page = self.get(f"/generate/{SUBJECT}")
        self.assertIn("Upload to RDM", page)
        self.assertNotIn("Annotate clips", page)


if __name__ == "__main__":
    unittest.main()
