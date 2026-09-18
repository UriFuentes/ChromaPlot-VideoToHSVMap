import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from chromaframe.dependencies import executable


class DependencyTests(unittest.TestCase):
    def test_winget_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / 'Microsoft' / 'WinGet' / 'Packages' / 'Tool.Package' / 'tool.exe'
            package.parent.mkdir(parents=True)
            package.write_bytes(b'')
            with patch.dict(os.environ, {'LOCALAPPDATA': directory, 'PATH': ''}, clear=False):
                with patch('chromaframe.dependencies.shutil.which', return_value=None):
                    self.assertEqual(executable('tool'), str(package))
                    self.assertIn(str(package.parent), os.environ['PATH'])

    def test_override_failure_is_actionable(self):
        with patch.dict(os.environ, {'CHROMAFRAME_MISSING': 'C:\\not-there\\missing.exe'}, clear=False):
            with patch('chromaframe.dependencies.shutil.which', return_value=None):
                with self.assertRaisesRegex(ValueError, 'CHROMAFRAME_MISSING'):
                    executable('missing')