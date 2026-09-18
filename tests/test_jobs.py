from pathlib import Path
import tempfile
import time
import unittest
from chromaframe.jobs import Jobs


class JobTests(unittest.TestCase):
    def test_retired_session_and_cleanup(self):
        jobs = Jobs()
        try:
            first = jobs.new()
            second = jobs.new()
            self.assertTrue(first.cancel.is_set())
            self.assertNotEqual(first.id, second.id)
            with self.assertRaises(ValueError):
                jobs.get(first.id)
            self.assertFalse(first.directory.exists())
        finally:
            jobs.close()
        self.assertFalse(jobs.root.exists())

    def test_user_file_is_not_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'user.video'
            source.write_bytes(b'owned by user')
            jobs = Jobs()
            session = jobs.new()
            session.media = {'path': str(source), 'duration': 1}
            jobs.close()
            self.assertTrue(source.exists())

    def test_late_results_stay_in_old_session(self):
        jobs = Jobs()
        try:
            first = jobs.new()
            jobs.start(first, lambda: (time.sleep(.1), first.samples.append({'old': True})))
            second = jobs.new()
            first.thread.join(timeout=2)
            self.assertEqual(second.samples, [])
            self.assertEqual(first.status, 'cancelled')
        finally:
            jobs.close()