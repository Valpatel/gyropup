"""A new native assembly must identify its own source before reading CAD."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/site/assembly'))
import collect_robot_parts as worker


class CandidateSource(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'hardware/part.py'
        self.path.parent.mkdir()
        self.path.write_bytes(b'new CAD input\n')
        self.git('init', '-q')
        self.git('add', 'hardware')
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                 '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Candidate source')
        self.head = self.git('rev-parse', 'HEAD')
        self.helper = worker.load('candidate_binding', ROOT / 'tools/engineering/robot/readme_design.py')
        self.files = {'hardware/part.py': sha256(self.path.read_bytes()).hexdigest()}
        self.helper.inputs = lambda root: self.files

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args], text=True).strip()

    def collect(self, rev):
        return worker.fresh_source(self.root, self.helper, rev)

    def test_full_commit_without_modifying_the_checkout(self):
        self.assertEqual(self.collect(self.head), self.files)
        self.assertEqual(self.git('status', '--porcelain'), '')
        for revision in ('', 'HEAD', self.head[:8], '0' * 40):
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, 'full checked-out'):
                self.collect(revision)

    def test_reject_overrides_ignored_dirty_bytes_and_untracked_inputs(self):
        with mock.patch.dict(os.environ, {'GYROPUP_TEST': '1'}), self.assertRaisesRegex(ValueError, 'overrides'):
            self.collect(self.head)
        extra = self.root / 'unexpected.py'
        extra.touch()
        with self.assertRaisesRegex(ValueError, 'clean immutable'):
            self.collect(self.head)
        extra.unlink()
        self.path.write_bytes(b'local edit\n')
        with self.assertRaisesRegex(ValueError, 'clean immutable'):
            self.collect(self.head)
        self.git('update-index', '--assume-unchanged', 'hardware/part.py')
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.files['hardware/part.py'] = sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'committed bytes'):
            self.collect(self.head)

    def test_default_checks_still_reject_the_previous_hardware_pin(self):
        old = {'source': {'files': {'hardware/part.py': '0' * 64}, 'hardware_tree': '0' * 40}}
        with self.assertRaisesRegex(ValueError, 'CAD inputs changed'):
            self.helper.verify_inputs(self.root, old)
        with self.assertRaisesRegex(ValueError, 'hardware tree changed'):
            self.helper.verify_public_tree(self.root, old)
        self.collect(self.head)
        self.assertEqual(old['source']['hardware_tree'], '0' * 40)


if __name__ == '__main__':
    unittest.main()
