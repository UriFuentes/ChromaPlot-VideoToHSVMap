import sys
import threading
import time
import unittest
from chromaframe.processes import run, Cancelled, safe_diagnostic


class ProcessTests(unittest.TestCase):
    def test_output(self):
        output, _ = run([sys.executable, '-c', 'print("ok")'], threading.Event())
        self.assertEqual(output.strip(), b'ok')

    def test_failure(self):
        with self.assertRaises(ValueError):
            run([sys.executable, '-c', 'raise RuntimeError("failure")'], threading.Event())

    def test_cancel(self):
        event = threading.Event()
        timer = threading.Timer(.2, event.set)
        timer.start()
        try:
            with self.assertRaises(Cancelled):
                run([sys.executable, '-c', 'import time; time.sleep(30)'], event)
        finally:
            timer.cancel()

    def test_timeout_and_overflow(self):
        with self.assertRaises(ValueError):
            run([sys.executable, '-c', 'import time; time.sleep(30)'], threading.Event(), timeout=.1)
        with self.assertRaises(ValueError):
            run([sys.executable, '-c', 'print("x"*100000)'], threading.Event(), max_output=10)

    def test_redaction(self):
        self.assertNotIn('secret', safe_diagnostic('failed https://example.org/?token=secret'))