import errno, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

from simulation_worker import atomic, publish_progress
from simulation_lab import directory_bytes

class AtomicLabTests(unittest.TestCase):
    def test_retry_then_success(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"report.json"
            atomic(path,{"old":True})
            replace=Path.replace
            calls=[]
            def flaky(tmp,dest):
                calls.append(dest)
                if len(calls)<3:raise PermissionError("sharing violation")
                return replace(tmp,dest)
            with patch.object(Path,"replace",flaky), patch("simulation_worker.time.sleep") as sleep:
                atomic(path,{"new":True})
            self.assertEqual(sleep.call_count,2)
            self.assertEqual(json.loads(path.read_text()),{"new":True})
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_progress_lock_is_nonfatal_but_report_lock_is_fatal(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"progress.json"
            atomic(path,{"old":True})
            with patch.object(Path,"replace",side_effect=PermissionError("sharing violation")), patch("simulation_worker.time.sleep"), patch("simulation_worker.sys.stderr"):
                self.assertFalse(publish_progress(path,{"new":True}))
                with self.assertRaises(PermissionError):atomic(path,{"new":True})
            self.assertEqual(json.loads(path.read_text()),{"old":True})
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_disk_full_is_not_suppressed(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(Path,"write_text",side_effect=OSError(errno.ENOSPC,"disk full")), patch("simulation_worker.time.sleep") as sleep:
                with self.assertRaises(OSError):publish_progress(Path(td)/"progress.json",{})
                sleep.assert_not_called()

    def test_disk_scan_handles_disappearing_file(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"report.json").write_bytes(b"123")
            (root/"report.tmp").write_bytes(b"1234")
            stat=Path.stat
            def disappearing(path,*args,**kwargs):
                if path.name=="report.tmp":raise FileNotFoundError(path)
                return stat(path,*args,**kwargs)
            with patch.object(Path,"stat",disappearing):
                self.assertEqual(directory_bytes(root),3)

if __name__=="__main__":unittest.main()
