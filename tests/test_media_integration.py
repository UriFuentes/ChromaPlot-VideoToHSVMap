import os
from pathlib import Path
import tempfile
import threading
import unittest
import numpy as np
from chromaframe.analysis import analyze
from chromaframe.probe import probe
from chromaframe.playback import prepare
from chromaframe.jobs import Jobs
from tools.generate_test_media import generate


@unittest.skipUnless(os.environ.get('CHROMAFRAME_MEDIA_TESTS') == '1', 'Opt-in FFmpeg integration tests')
class MediaIntegrationTests(unittest.TestCase):
    def test_generated_media(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            generate(directory)
            cancel = threading.Event()
            for name in ('colors.mp4', 'short.mp4', 'vfr.mp4', 'offset.mp4'):
                with self.subTest(name=name):
                    media = probe(directory / name, cancel)
                    samples = []
                    analyze(media, 15, cancel, samples.append, lambda *_: None)
                    self.assertTrue(samples)
                    self.assertLessEqual(len(samples), 15)
                    times = [s['timestamp_s'] for s in samples]
                    self.assertEqual(times, sorted(set(times)))
                    self.assertGreaterEqual(times[0], 0)
                    self.assertLessEqual(times[-1], media['duration'] + .1)
                    if name == 'colors.mp4':
                        self.assertLess(min(samples[0]['hsv'][0], 1-samples[0]['hsv'][0]), .02)
                        self.assertAlmostEqual(samples[-1]['hsv'][0], 2/3, delta=.02)
                    playback = prepare(media, directory, cancel, lambda *_: None)
                    playable = probe(playback, cancel)
                    self.assertEqual(playable['codec'], 'h264')
                    self.assertFalse(playable['has_audio'])

    def test_complete_job_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            source = generate(directory)
            jobs = Jobs()
            try:
                session = jobs.new()
                jobs.load(session, source, 10)
                session.thread.join(timeout=30)
                self.assertFalse(session.thread.is_alive())
                self.assertEqual(session.status, 'ready', session.error)
                self.assertEqual(len(session.samples), 10)
                self.assertEqual(session.stats['count'], 10)
                with np.load(session.directory / 'analysis.npz', allow_pickle=False) as data:
                    self.assertEqual(data['hsv'].shape, (10, 3))
                    self.assertEqual(len(data['source_pts']), 10)
                second = jobs.new()
                self.assertEqual(second.samples, [])
                self.assertTrue(source.exists())
            finally:
                jobs.close()