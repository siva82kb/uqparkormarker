"""The admin lock: one admin works in the cycles' folder at a time."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from parkour import admin_lock


class Lock(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.home = Path(base.name) / "cycles folder"
        self.addCleanup(admin_lock.give_back, self.home)

    def as_another_admin(self):
        """From here on, the lock on the RDM is somebody else's."""
        patch = mock.patch.object(admin_lock.Lock, "is_mine", return_value=False)
        patch.start()
        self.addCleanup(patch.stop)

    def age(self, seconds):
        """Make the lock's holder last report in that long ago."""
        file = admin_lock.path(self.home)
        said = json.loads(file.read_text(encoding="utf-8"))
        said["alive"] = (datetime.now() - timedelta(seconds=seconds)).replace(microsecond=0).isoformat()
        file.write_text(json.dumps(said), encoding="utf-8")

    def test_nobody_holds_it_until_it_is_taken_and_it_says_who(self):
        self.assertIsNone(admin_lock.read(self.home))
        admin_lock.take(self.home, "Asha", "running the data check")
        held = admin_lock.read(self.home)
        self.assertEqual((held.admin, held.doing), ("Asha", "running the data check"))
        self.assertTrue(held.computer and held.since and held.alive)
        self.assertFalse(held.abandoned)
        admin_lock.give_back(self.home)
        self.assertIsNone(admin_lock.read(self.home))

    def test_another_admin_cannot_take_it_while_it_is_alive(self):
        admin_lock.take(self.home, "Asha", "running the data check")
        self.as_another_admin()
        with self.assertRaises(admin_lock.Held) as held:
            admin_lock.take(self.home, "Bo", "archiving")
        self.assertEqual(held.exception.lock.admin, "Asha")
        with self.assertRaises(admin_lock.Held):                # not even by asking to take over
            admin_lock.take(self.home, "Bo", "archiving", take_over=True)
        self.assertEqual(admin_lock.read(self.home).admin, "Asha")

    def test_an_abandoned_lock_can_be_taken_over_but_only_on_purpose(self):
        admin_lock.take(self.home, "Asha", "running the data check")
        with admin_lock._guard:                                 # the app was closed: it stops reporting in
            admin_lock._held = None
        admin_lock._wake.set()
        self.age(admin_lock.ABANDONED_SECONDS + 60)
        self.as_another_admin()
        self.assertTrue(admin_lock.read(self.home).abandoned)
        with self.assertRaises(admin_lock.Held):
            admin_lock.take(self.home, "Bo", "running the data check")
        admin_lock.take(self.home, "Bo", "running the data check", take_over=True)
        self.assertEqual(admin_lock.read(self.home).admin, "Bo")

    def test_the_same_admin_on_the_same_computer_takes_it_again(self):
        admin_lock.take(self.home, "Asha", "running the data check")
        admin_lock.take(self.home, "Asha", "archiving")         # for instance after the app was restarted
        self.assertEqual(admin_lock.read(self.home).doing, "archiving")


if __name__ == "__main__":
    unittest.main()
