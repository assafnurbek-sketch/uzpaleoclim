from pathlib import Path
import tempfile,unittest,zipfile,importlib.util,sys
from unittest.mock import patch
import io,json,os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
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

    def test_pinned_recovery_only(self):
        for run,(branch,sha,prefix) in m.APPROVED_RECOVERY.items():
            w=dict(id=run,repository_id=m.REPO_ID,head_repository_id=m.REPO_ID,
                   head_branch=branch,head_sha=sha)
            a=dict(name=f'{prefix}-{run}-2',expired=False,workflow_run=w)
            self.assertTrue(m.eligible(a))
            for changes in (dict(head_sha='other'),dict(id=123),
                            dict(repository_id=1),dict(head_repository_id=1),
                            dict(head_branch='random')):
                self.assertFalse(m.eligible({**a,'workflow_run':{**w,**changes}}))
            self.assertFalse(m.eligible({**a,'name':f'{prefix}-{run}-2/secret'}))
            self.assertFalse(m.eligible({**a,'expired':True}))
    def test_research_fingerprint_only_changes_with_research(self):
        a=b'100644 abc 0\tresults/out.csv\0'
        data=b'100644 xyz 0\tdata/input.csv\0'
        key, rows=m.additional_research(a+data)
        self.assertEqual(rows,[('results/out.csv','100644','abc')])
        self.assertEqual(key,m.additional_research(a+b'100644 xyz 0\tscripts/code.py\0')[0])
        self.assertNotEqual(key,m.additional_research(a.replace(b'abc',b'def'))[0])
    def test_targeted_retry_skips_verified_and_does_not_scan_repository(self):
        run=50013521313
        branch,sha,prefix=m.APPROVED_RECOVERY[run]
        a=dict(id=99,name=f'{prefix}-{run}-2',expired=False,
               workflow_run=dict(id=run,repository_id=m.REPO_ID,head_repository_id=m.REPO_ID,
                                 head_branch=branch,head_sha=sha))
        with patch.dict(os.environ,{'GH_TOKEN':'test'}), patch.object(m,'rc',side_effect=['','artifacts/99/VERIFIED']), patch.object(m,'urlopen',return_value=io.StringIO(json.dumps({'artifacts':[a]}))) as get, patch.object(m,'archive') as arc, patch.object(m,'archive_research') as research:
            m.main(run)
            self.assertIn(f'/actions/runs/{run}/artifacts',get.call_args.args[0].full_url)
            arc.assert_not_called()
            research.assert_not_called()
        with self.assertRaises(ValueError): m.main(123)

    def test_targeted_retry_saves_new_artifact_and_rejects_empty(self):
        run=50013521313
        branch,sha,prefix=m.APPROVED_RECOVERY[run]
        a=dict(id=100,name=f'{prefix}-{run}-2',expired=False,
               workflow_run=dict(id=run,repository_id=m.REPO_ID,head_repository_id=m.REPO_ID,
                                 head_branch=branch,head_sha=sha))
        with patch.dict(os.environ,{'GH_TOKEN':'test'}), patch.object(m,'rc',side_effect=['','']), patch.object(m,'urlopen',return_value=io.StringIO(json.dumps({'artifacts':[a]}))), patch.object(m,'archive') as arc:
            m.main(run)
            self.assertEqual(arc.call_args.args[0],'artifacts/100')
        with patch.dict(os.environ,{'GH_TOKEN':'test'}), patch.object(m,'rc',side_effect=['','']), patch.object(m,'urlopen',return_value=io.StringIO('{"artifacts":[]}')):
            with self.assertRaises(RuntimeError):m.main(run)
