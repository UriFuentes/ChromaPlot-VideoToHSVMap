import unittest
import numpy as np
from matplotlib.colors import hsv_to_rgb
from chromaframe.colors import summarize_rgb, aggregate


class ColorTests(unittest.TestCase):
    def test_wraparound(self):
        rgb = np.rint(hsv_to_rgb(np.array([[[359/360, 1, 1], [1/360, 1, 1]]])) * 255)
        result = summarize_rgb(rgb)
        self.assertTrue(result['hue_defined'])
        self.assertLess(min(result['hsv'][0], 1-result['hsv'][0]), .01)

    def test_neutral(self):
        for level in (0, 127, 255):
            result = summarize_rgb(np.full((2, 2, 3), level))
            self.assertFalse(result['hue_defined'])
            self.assertAlmostEqual(result['hsv'][1], 0)

    def test_aggregate(self):
        sample = {**summarize_rgb(np.array([[[255, 0, 0]]])), 'timestamp_s': 0}
        result = aggregate([sample], 1)
        self.assertTrue(result['hue_defined'])
        self.assertEqual(result['hsv'], [0, 1, 1])
        self.assertIsNone(aggregate([]))