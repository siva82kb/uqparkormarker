"""The history of cycles, archiving, and the sync of the cycles' folder.

A folder stands in for the RDM. No participant data is used.
"""

import os
import tempfile
import time
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest import mock

from parkour import admin_lock, check, config, cycle_history, mirror, share
from parkour import cycle_paths as paths

T1, T2, T3, T4 = (datetime(2026, 12, 15, 10, 0), datetime(2026, 12, 20, 9, 30),
                  datetime(2026, 12, 22, 8, 0), datetime(2026, 12, 23, 8, 0))
ADMIN = "Asha"


def study(name):
    base = config.load_study()
    return {**base, "cycle": {**base["cycle"], "name": name}}


class Base(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.base = Path(base.name)
        self.source = self.base / "study folder"            # stands in for the RDM
        self.source.mkdir()
        for name, value in (("CLIPS_ROOT", self.base / "this computer"), ("LOCAL_FILE", self.base / "local.toml")):
            patch = mock.patch.object(config, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.rdm = paths.rdm_home(self.source, study("x"))
        self.here = paths.local_home(study("x"))

    def use(self, name):
        """Make `name` the cycle in study.toml, as far as the app can tell."""
        patch = mock.patch.object(config, "load_study", return_value=study(name))
        patch.start()
        self.addCleanup(patch.stop)

    def note(self, name, when):
        return cycle_history.note(study(name), self.source, ADMIN, when)

    def files_for(self, name, labels=False, when=T1):
        """Give a cycle a data check and one participant's reading and clips, on this computer."""
        with mock.patch.object(config, "load_study", return_value=study(name)):
            made = check.new(study(name), read_again=False, now=when)
        folder = paths.cycle_dir(self.here, name)
        (folder / "readings" / "P01").mkdir(parents=True)
        (folder / "readings" / "P01" / "recording.json.gz").write_bytes(b"x")
        (folder / "clips" / "P01").mkdir(parents=True)
        (folder / "clips" / "P01" / "segments.csv").write_text("the list of clips", encoding="utf-8")
        (folder / "clips" / "P01" / "seg_0001.mp4").write_bytes(b"a clip")
        if labels:
            (folder / "ratings").mkdir()
            (folder / "ratings" / "P01_ann_annotations.csv").write_text("labels", encoding="utf-8")
        for file in folder.rglob("*"):                      # made at `when`, as far as the files say
            if file.is_file():
                os.utime(file, (when.timestamp(), when.timestamp()))
        return made

    def events(self, home=None):
        file = (home or self.rdm) / paths.HISTORY_FILE
        rows = cycle_history._parse(file.read_text(encoding="utf-8"))
        return [(row["name"], row["event"]) for row in rows]

    def archives(self, home=None):
        folder = (home or self.rdm) / paths.ARCHIVE_DIR
        return sorted(folder.glob("*.zip")) if folder.is_dir() else []

    def holds(self, name, home=None):
        folder = paths.cycle_dir(home or self.here, name)
        return sorted(f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file())


class History(Base):
    def test_the_name_must_be_fit_for_a_folder(self):
        self.assertEqual(paths.name(study("final_2")), "final_2")
        for bad in ("", "  ", "a/b", "..", "final cycle"):
            with self.assertRaises(ValueError, msg=bad):
                paths.name(study(bad))

    def test_the_history_is_written_here_and_on_the_rdm(self):
        self.assertEqual(self.note("final", T1), "current")
        self.assertEqual(self.events(), [("final", "started")])
        self.assertEqual(self.events(self.here), [("final", "started")])
        (entry,) = cycle_history.entries(study("final"), self.source)
        self.assertEqual((entry.admin, entry.when, entry.current), (ADMIN, T1, True))
        self.assertTrue(entry.computer)

    def test_a_row_is_added_only_when_the_cycle_changes(self):
        self.note("final", T1)
        self.note("final", T2)                              # same cycle: nothing added
        self.note("round2", T2)
        entries = cycle_history.entries(study("round2"), self.source)
        self.assertEqual([(e.name, e.event, e.current) for e in entries],
                         [("round2", "started", True), ("final", "started", False)])     # the most recent first

    def test_the_rdm_is_not_asked_while_the_cycle_is_unchanged(self):
        self.note("final", T1)
        with mock.patch.object(share, "reachable", side_effect=AssertionError("the RDM was asked")):
            self.note("final", T2)

    def test_out_of_reach_changes_nothing_and_says_so(self):
        self.note("final", T1)
        with mock.patch.object(share, "reachable", return_value=False):
            with self.assertRaises(share.Unreachable):
                self.note("round2", T2)
        self.assertEqual(self.events(self.here), [("final", "started")])
        self.assertEqual(self.events(), [("final", "started")])

    def test_a_second_computer_takes_the_history_from_the_rdm(self):
        self.note("final", T1)
        self.note("round2", T2)
        with mock.patch.object(config, "CLIPS_ROOT", self.base / "another computer"):
            self.note("round2", T3)                         # no copy there yet
            self.assertEqual(len(self.events(paths.local_home(study("x")))), 2)
        self.assertEqual(len(self.events()), 2)             # no row added

    def test_the_history_carries_over_when_the_folder_gets_another_name(self):
        self.note("final", T1)
        renamed = study("final")
        renamed["cycle"] = {**renamed["cycle"], "folder": "Another name"}
        os.rename(self.here, paths.local_home(renamed))     # renamed here; the RDM has nothing under the new name
        (entry,) = cycle_history.entries(renamed, self.source)
        self.assertEqual((entry.name, entry.when), ("final", T1))   # nothing restarted
        self.assertTrue((paths.rdm_home(self.source, renamed) / paths.HISTORY_FILE).is_file())

    def test_another_admin_at_work_stops_a_change_of_cycle(self):
        self.note("final", T1)
        admin_lock.take(self.rdm, "Bo", "running the data check")
        self.addCleanup(admin_lock.give_back, self.rdm)
        with mock.patch.object(admin_lock.Lock, "is_mine", return_value=False):
            with self.assertRaises(admin_lock.Held) as held:
                self.note("round2", T2)
        self.assertEqual(held.exception.lock.admin, "Bo")
        self.assertEqual(self.events(), [("final", "started")])


class Returning(Base):
    def setUp(self):
        super().setUp()
        self.note("final", T1)
        self.files_for("final", labels=True)
        cycle_history.sync(study("final"), self.source, T1)         # it is on the RDM too
        self.note("test", T2)

    def test_with_nothing_held_a_return_is_just_recorded(self):
        self.note("empty", T2)
        self.note("test", T3)
        self.assertEqual(self.note("empty", T4), "current")
        self.assertEqual(self.events()[-1], ("empty", "returned"))

    def test_with_files_held_the_admin_is_asked_and_nothing_is_done(self):
        self.assertEqual(self.note("final", T3), "confirm")
        self.assertEqual(self.events()[-1], ("test", "started"))    # not recorded
        self.assertTrue(self.holds("final"))                        # nothing archived
        self.assertEqual(self.archives(), [])

    def test_files_held_only_on_the_rdm_count_too(self):
        with mock.patch.object(config, "CLIPS_ROOT", self.base / "another computer"):
            self.assertEqual(cycle_history.note(study("final"), self.source, ADMIN, T3), "confirm")

    def test_returning_always_starts_afresh_and_nothing_is_thrown_away(self):
        made = cycle_history.return_to(study("final"), self.source, ADMIN, T3)
        self.assertEqual(made, "final_20261222-080000.zip")         # the cycle and the moment
        self.assertEqual(self.events()[-1], ("final", "returned-archived"))
        self.assertEqual(self.holds("final"), [])                   # emptied here...
        self.assertEqual(self.holds("final", self.rdm), [])         # ...and on the RDM
        self.assertEqual([p.name for p in self.archives()], [made])             # the zip is on the RDM
        self.assertEqual([p.name for p in self.archives(self.here)], [made])    # and here
        with zipfile.ZipFile(self.archives()[0]) as packed:
            names = packed.namelist()
            self.assertEqual(packed.read("cycles/final/clips/P01/segments.csv"), b"the list of clips")
        self.assertIn("cycles/final/ratings/P01_ann_annotations.csv", names)    # labels are in it
        self.assertIn("cycles/final/readings/P01/recording.json.gz", names)
        self.assertTrue(any(name.startswith("cycles/final/checks/") for name in names))
        self.assertFalse(any(name.endswith(".mp4") for name in names))          # clips never are
        row = cycle_history.entries(study("final"), self.source)[0]
        self.assertEqual((row.archive, row.admin), (made, ADMIN))
        self.assertEqual(self.note("final", T4), "current")
        self.assertIsNone(admin_lock.read(self.rdm))                # the lock was given back

    def test_a_zip_that_does_not_arrive_whole_removes_nothing(self):
        real = mirror.copy

        def half_a_zip(source, target):
            if str(target).endswith(".zip"):
                Path(target).parent.mkdir(parents=True, exist_ok=True)
                Path(target).write_bytes(Path(source).read_bytes()[:40])        # the RDM dropped out part-way
            else:
                real(source, target)
        with mock.patch.object(mirror, "copy", side_effect=half_a_zip):
            with self.assertRaises(share.Unreachable):
                cycle_history.return_to(study("final"), self.source, ADMIN, T3)
        self.assertTrue(self.holds("final"))                        # every file is still here
        self.assertTrue(self.holds("final", self.rdm))
        self.assertEqual(self.archives(), [])                       # no zip pretends to be whole
        self.assertEqual(self.archives(self.here), [])
        self.assertEqual(self.events()[-1], ("test", "started"))    # nothing was recorded
        self.assertIsNone(admin_lock.read(self.rdm))


class Archiving(Base):
    def setUp(self):
        super().setUp()
        self.note("final", T1)
        self.files_for("final")
        self.note("test", T2)
        self.files_for("test", when=T2)

    def test_the_current_cycle_cannot_be_archived(self):
        self.assertEqual(cycle_history.archive(study("test"), self.source, ADMIN, "test", T3), "")
        self.assertTrue(self.holds("test"))
        self.assertEqual(len(self.events()), 2)

    def test_another_cycle_is_archived_and_it_is_recorded(self):
        made = cycle_history.archive(study("test"), self.source, ADMIN, "final", T3)
        self.assertEqual(made, "final_20261222-080000.zip")
        self.assertEqual(self.holds("final"), [])
        self.assertTrue(self.holds("test"))                         # the current one is untouched
        self.assertEqual(self.events()[-1], ("final", "archived"))
        entries = cycle_history.entries(study("test"), self.source)
        self.assertEqual([e.current for e in entries], [False, True, False])    # archiving changes no cycle
        self.assertEqual(cycle_history.archive(study("test"), self.source, ADMIN, "final", T4), "")   # nothing left

    def test_out_of_reach_removes_nothing(self):
        with mock.patch.object(share, "reachable", return_value=False):
            with self.assertRaises(share.Unreachable):
                cycle_history.archive(study("test"), self.source, ADMIN, "final", T3)
        self.assertTrue(self.holds("final"))


class Syncing(Base):
    def test_what_is_new_is_carried_both_ways_and_nothing_is_deleted(self):
        self.note("final", T1)
        self.files_for("final")
        other = paths.cycle_dir(self.rdm, "final") / "readings" / "P07" / "recording.json.gz"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"read on another computer")
        carried = cycle_history.sync(study("final"), self.source, T2)
        self.assertEqual(carried.down, 1)
        self.assertGreaterEqual(carried.up, 3)
        self.assertEqual(sorted(self.holds("final", self.rdm) + ["clips/P01/seg_0001.mp4"]), self.holds("final"))   # clips stay here
        self.assertIn("readings/P07/recording.json.gz", self.holds("final"))
        self.assertEqual(cycle_history.synced_at(study("final")), T2)
        again = cycle_history.sync(study("final"), self.source, T3)
        self.assertEqual((again.up, again.down), (0, 0))            # in step: nothing to carry

    def test_the_file_changed_more_recently_wins(self):
        here, there = self.base / "a", self.base / "b"
        (here / "c").mkdir(parents=True)
        (there / "c").mkdir(parents=True)
        (here / "c" / "status.json").write_text("older, and longer", encoding="utf-8")
        (there / "c" / "status.json").write_text("newer", encoding="utf-8")
        old = time.time() - 600
        os.utime(here / "c" / "status.json", (old, old))
        mirror.sync(here, there)
        self.assertEqual((here / "c" / "status.json").read_text(encoding="utf-8"), "newer")
        (here / "c" / "status.json").write_text("newest", encoding="utf-8")
        later = time.time() + 60
        os.utime(here / "c" / "status.json", (later, later))
        mirror.sync(here, there)
        self.assertEqual((there / "c" / "status.json").read_text(encoding="utf-8"), "newest")

    def test_a_cycle_archived_elsewhere_is_not_carried_back(self):
        self.note("final", T1)
        self.files_for("final", when=T1)                    # this computer's files, never synced
        # Another computer archived "final" later: the history says so.
        rows = cycle_history._parse((self.rdm / paths.HISTORY_FILE).read_text(encoding="utf-8"))
        rows.append({"since": T2.isoformat(), "name": "final", "event": "returned-archived",
                     "admin": "Bo", "computer": "other", "archive": "final_x.zip"})
        cycle_history._write(self.rdm / paths.HISTORY_FILE, rows)
        cycle_history.sync(study("final"), self.source, T3)
        self.assertEqual(self.holds("final", self.rdm), [])         # not put back on the RDM
        self.assertEqual(self.holds("final"), [])                   # set aside here...
        (kept,) = self.archives()                                   # ...as a zip of its own, on the RDM too
        self.assertIn("_from-", kept.name)
        with zipfile.ZipFile(kept) as packed:
            self.assertIn("cycles/final/readings/P01/recording.json.gz", packed.namelist())


class Pages(Base):
    def setUp(self):
        super().setUp()
        (self.source / "P01" / "Video").mkdir(parents=True)
        (self.source / "P01" / "Video" / "task_000_1.avi").write_bytes(b"")
        config.set_local("role", "admin")
        config.set_local("source_dir", str(self.source))
        from app import app
        self.client = app.test_client()

    def page(self, address):
        return self.client.get(address).get_data(as_text=True)

    def test_the_admin_is_asked_for_a_name_first(self):
        self.use("final")
        for address in ("/participants", "/check", "/cycles"):
            response = self.client.get(address)
            self.assertTrue(response.headers["Location"].endswith("/admin/name"), address)
        self.client.post("/admin/name", data={"name": "  Asha Rao "})
        self.assertEqual(config.load_local()["name"], "Asha Rao")
        self.assertIn("Current cycle: final", self.page("/participants"))
        self.assertEqual(cycle_history.entries(study("final"), self.source)[0].admin, "Asha Rao")

    def test_returning_asks_for_confirmation_before_any_admin_page(self):
        config.set_local("name", ADMIN)
        self.note("final", T1)
        self.files_for("final")
        self.note("test", T2)
        self.use("final")
        for address in ("/participants", "/check", "/cycles"):
            self.assertIn("You are returning to the cycle", self.page(address), address)
        self.assertEqual(self.events()[-1], ("test", "started"))    # nothing done yet
        response = self.client.post("/cycles/return")
        self.assertIn("returned=final_", response.headers["Location"])
        self.assertEqual(self.events()[-1], ("final", "returned-archived"))
        page = self.page(response.headers["Location"])
        self.assertIn("it starts afresh", page)
        self.assertIn(self.archives()[0].name, page)
        self.assertIn("what it held was archived", self.page("/cycles"))

    def test_archiving_another_cycle_needs_its_name_typed(self):
        config.set_local("name", ADMIN)
        self.note("final", T1)
        self.files_for("final")
        self.note("test", T2)
        self.use("test")
        page = self.page("/cycles")
        self.assertIn("/cycles?archive=final", page)                # offered for "final" only
        self.assertNotIn("/cycles?archive=test", page)
        self.assertIn('Archive the cycle "final"?', self.page("/cycles?archive=final"))
        self.client.post("/cycles/archive", data={"name": "final", "typed": "finel"})
        self.assertTrue(self.holds("final"))                        # a slip does nothing
        self.client.post("/cycles/archive", data={"name": "test", "typed": "test"})
        self.assertEqual(len(self.events()), 2)                     # nor can the current one go
        self.client.post("/cycles/archive", data={"name": "final", "typed": "final"})
        self.assertEqual(self.holds("final"), [])
        self.assertEqual(self.events()[-1], ("final", "archived"))
        self.assertIn(self.archives()[0].name, self.page("/cycles"))

    def test_the_history_page_shows_the_copy_when_the_rdm_does_not_answer(self):
        config.set_local("name", ADMIN)
        self.note("final", T1)
        self.use("final")
        with mock.patch.object(share, "reachable", return_value=False):
            page = self.page("/cycles")
        self.assertIn("The RDM did not answer just now", page)
        self.assertIn("<strong>final</strong>", page)

    def test_sync_now_carries_files_and_says_so(self):
        config.set_local("name", ADMIN)
        self.note("final", T1)
        self.files_for("final")
        self.use("final")
        response = self.client.post("/cycles/sync")
        self.assertIn("synced=", response.headers["Location"])
        self.assertIn("readings/P01/recording.json.gz", self.holds("final", self.rdm))
        self.assertIn("last synced on", self.page("/cycles"))

    def test_another_admin_at_work_is_named(self):
        config.set_local("name", ADMIN)
        self.note("final", T1)
        self.files_for("final")
        self.note("test", T2)
        self.use("test")
        admin_lock.take(self.rdm, "Bo", "running the data check 20261215-140831")
        self.addCleanup(admin_lock.give_back, self.rdm)
        with mock.patch.object(admin_lock.Lock, "is_mine", return_value=False):
            page = self.client.post("/cycles/archive", data={"name": "final", "typed": "final"}).get_data(as_text=True)
            self.assertIn("Another admin is at work", page)
            self.assertIn("Bo", page)
            self.assertTrue(self.holds("final"))                    # nothing was archived
            page = self.client.post("/check", data={"choice": "new"}).get_data(as_text=True)
            self.assertIn("Another admin is at work", page)
            self.assertEqual(check.every(), [])                     # and no empty check was left behind


if __name__ == "__main__":
    unittest.main()
