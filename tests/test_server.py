import unittest
from chromaframe.server import byte_range


class RangeTests(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(byte_range(None, 10), (0, 9, False))
        self.assertEqual(byte_range('bytes=2-4', 10), (2, 4, True))
        self.assertEqual(byte_range('bytes=5-', 10), (5, 9, True))
        self.assertEqual(byte_range('bytes=-3', 10), (7, 9, True))
        self.assertEqual(byte_range('bytes=2-100', 10), (2, 9, True))

    def test_invalid_ranges(self):
        for value in ('bytes=20-', 'bytes=-0', 'bytes=3-2', 'bytes=0-1,3-4', 'foo', 'bytes=-'):
            with self.assertRaises(ValueError):
                byte_range(value, 10)