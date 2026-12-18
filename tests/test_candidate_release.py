import json
import tempfile
import unittest
from pathlib import Path
from nexus.candidate_release import prepare
from nexus.candidate_checks import sha

class ReleaseTests(unittest.TestCase):
    def test_prepare(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'source'; folder=root/'proposal'; dest=root/'dest'
            for p in (source/'nexus',source/'tests',source/'defaults',folder,dest): p.mkdir(parents=True)
            for n in ('BUILD_ALL.bat','build_progress.ps1','installer.iss','run_studio.py'): (source/n).write_text('')
            original='x=1'; candidate='x=2'; module='sample.py'
            (source/'nexus'/module).write_text(original)
            (folder/(module+'.candidate.txt')).write_text(candidate)
            manifest=dict(module=module,original_sha256=sha(original),candidate_sha256=sha(candidate))
            (folder/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(ValueError): prepare(source,folder,dest,True)
            (folder/'comparison_test.json').write_text(json.dumps(dict(manifest,status='review',baseline_tests=1,candidate_tests=1)))
            with self.assertRaises(ValueError): prepare(source,folder,dest)
            target=prepare(source,folder,dest,True)
            self.assertEqual((target/'nexus'/module).read_text(),candidate)
            self.assertEqual((source/'nexus'/module).read_text(),original)
            (folder/(module+'.candidate.txt')).write_text('x=3')
            with self.assertRaises(ValueError): prepare(source,folder,dest,True)
