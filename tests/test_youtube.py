import unittest
from chromaframe.youtube import canonical_url, normalize_metadata


def fmt(identifier, height, **extra):
    return {'format_id': identifier, 'width': height*16//9, 'height': height,
            'vcodec': 'avc1', 'acodec': 'none', 'ext': 'mp4', 'fps': 30, **extra}


class YouTubeTests(unittest.TestCase):
    def test_urls(self):
        expected = 'https://www.youtube.com/watch?v=abcdefghijk'
        self.assertEqual(canonical_url('https://youtu.be/abcdefghijk?t=1'), expected)
        self.assertEqual(canonical_url('https://www.youtube.com/shorts/abcdefghijk'), expected)
        for url in ('http://youtu.be/abcdefghijk', 'https://evil.example/abcdefghijk',
                    'https://youtube.com/playlist?list=x', 'https://youtube.com@evil.example/watch?v=abcdefghijk'):
            with self.assertRaises(ValueError):
                canonical_url(url)

    def test_recommended_and_filtering(self):
        result = normalize_metadata({'duration': 5, 'formats': [fmt('a', 360), fmt('b', 720),
                                    fmt('c', 1080), fmt('audio', 720, acodec='aac'),
                                    fmt('drm', 720, has_drm=True), None]})
        self.assertEqual(result['recommended'], 'b')
        self.assertEqual(len(result['choices']), 3)

    def test_fallback(self):
        result = normalize_metadata({'duration': 1, 'formats': [fmt('a', 1080), fmt('b', 2160)]})
        self.assertEqual(result['recommended'], 'a')

    def test_malformed(self):
        for data in (None, [], {}, {'duration': 5, 'formats': []}, {'is_live': True, 'duration': 2}):
            with self.assertRaises(ValueError):
                normalize_metadata(data)