import json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'launcher'))
import launcher as c
class ControlTests(unittest.TestCase):
    def state(self):return dict(project_root=str(R),pid=os.getpid(),identity=c.identity(os.getpid()),token='a'*32,state='RUNNING',python_executable=sys.executable)
    def test_kernel_identity_and_creation_reuse(self):
        d=self.state();self.assertTrue(c.owned(d));d['identity']['created_ticks']+=1;self.assertFalse(c.owned(d))
    def test_other_project_rejected(self):
        d=self.state();d['project_root']=str(R.parent);self.assertFalse(c.owned(d))
    def test_invalid_token_rejected(self):
        for token in ['../'+'a'*29,'z'*32,'a'*31,'a'*33,None]:
            d=self.state();d['token']=token;self.assertFalse(c.owned(d))
    def test_missing_pid_rejected(self):
        d=self.state();d['pid']=4294967294;self.assertFalse(c.owned(d))
    def test_request_for_unowned_server_does_not_write(self):
        with tempfile.TemporaryDirectory() as t,patch.object(c,'RUNTIME',Path(t)),patch.object(c,'owned',return_value=False):
            with self.assertRaises(RuntimeError):c.request_stop(self.state())
            self.assertEqual(list(Path(t).iterdir()),[])
    def test_control_lock_exclusion(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'lock'
            with c.file_lock(path):
                with self.assertRaises(RuntimeError):
                    with c.file_lock(path):pass
            with c.file_lock(path):pass
    def test_wait_timeout_leaves_work_running(self):
        with tempfile.TemporaryDirectory() as t,patch.object(c,'RUNTIME',Path(t)),patch.object(c,'owned',return_value=True),patch.object(c.time,'monotonic',side_effect=[0,121]):
            state=self.state();c.atomic(Path(t)/'state.json',state)
            self.assertEqual(c.stop(),2);self.assertEqual(c.read(Path(t)/'state.json')['state'],'RUNNING');self.assertTrue((Path(t)/(state['token']+'.stop.json')).is_file())
    def test_stop_without_record_is_safe(self):
        with tempfile.TemporaryDirectory() as t,patch.object(c,'RUNTIME',Path(t)):
            self.assertEqual(c.stop(),0)
    def test_existing_config_and_entry_preserved(self):
        self.assertEqual(c.config(),('127.0.0.1',8000))
        before=json.loads((R/'data/processed_v4/launcher_stage_57/preservation_before_57.json').read_text())
        import hashlib
        self.assertEqual(hashlib.sha256((R/'run_api.py').read_bytes()).hexdigest(),before['sha256']['run_api.py'])
if __name__=='__main__':unittest.main()
