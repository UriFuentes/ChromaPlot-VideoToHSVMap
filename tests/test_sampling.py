import unittest
from chromaframe.sampling import targets, windows


class SamplingTests(unittest.TestCase):
    def test_cap_and_coverage(self):
        for duration, cap in [(0.1, 10000), (60, 13), (100000, 10000)]:
            values = targets(duration, cap)
            self.assertLessEqual(len(values), cap)
            self.assertGreaterEqual(values[0], 0)
            self.assertLess(values[-1], duration)
            self.assertEqual(values, sorted(set(values)))

    def test_frame_count(self):
        self.assertEqual(targets(1, 100, 1), [0])
        self.assertEqual(len(targets(10, 100, 5)), 5)

    def test_invalid(self):
        for duration, cap in [(0, 1), (-1, 1), (float('nan'), 1), (1, 0), (1, True), (1, 100001)]:
            with self.assertRaises(ValueError):
                targets(duration, cap)

    def test_windows(self):
        self.assertEqual(list(windows([1, 2, 8, 9])), [[1, 2], [8, 9]])
        self.assertTrue(all(group[-1] - group[0] <= 10 for group in windows(targets(60, 1000))))