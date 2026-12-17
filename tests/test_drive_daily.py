from pathlib import Path
import tempfile,unittest,zipfile,importlib.util
spec=importlib.util.spec_from_file_location('drive_daily',Path(__file__).resolve().parents[1]/'scripts/drive_daily.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class DailyTests(unittest.TestCase):
    def test_allowed(self):
        a=dict(name='station-audit-1',expired=False,workflow_run=dict(head_repository_id=1490486703,head_branch='main'))
        self.assertTrue(m.eligible(a))
        for change in [dict(expired=True),dict(name='station-audit-../x'),dict(name='credentials'),dict(workflow_run={}),dict(workflow_run=dict(head_repository_id=1,head_branch='main'))]:
            self.assertFalse(m.eligible({**a,**change}))
    def test_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('sample','check')
            a=dict(size_in_bytes=p.stat().st_size,digest='sha256:'+m.fingerprint(p))
            m.validate(p,a)
            with self.assertRaises(ValueError):m.validate(p,{**a,'digest':None})

    def test_scientific_artifacts_only_from_main(self):
        for name in m.SCIENTIFIC_ARTIFACTS:
            a = dict(name=name, expired=False, workflow_run=dict(head_repository_id=1490486703, head_branch='main'))
            self.assertTrue(m.eligible(a))
            self.assertFalse(m.eligible({**a, 'expired': True}))
            self.assertFalse(m.eligible({**a, 'workflow_run': {**a['workflow_run'], 'head_branch': 'untrusted'}}))
            self.assertFalse(m.eligible({**a, 'name': name + '/credentials'}))
