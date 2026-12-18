import tempfile, unittest, json
from pathlib import Path
from types import SimpleNamespace
from nexus.candidate_build import snapshot, build
class BuildTests(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory(prefix='NEXUS_candidate_') as tmp:
            root=Path(tmp); (root/'build_progress.ps1').write_text('test')
            (root/'CANDIDATE_REVIEW.json').write_text(json.dumps(dict(status='manual_review_required',files=snapshot(root))))
            with self.assertRaises(ValueError): build(root)
            def runner(args, **kw):
                self.assertEqual(kw['cwd'],root)
                p=root/'release'/'JARVIS_AI_Studio_Setup.exe'; p.parent.mkdir(); p.write_bytes(b'test')
                return SimpleNamespace(returncode=0)
            self.assertTrue(build(root,True,runner).exists())
            with self.assertRaises(ValueError): build(root,True,runner)
