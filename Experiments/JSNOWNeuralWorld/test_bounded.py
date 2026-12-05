import sys
import os
import signal
import subprocess
import time
import tempfile
import unittest
from pathlib import Path

try:
    from bounded import supervise, BudgetExceeded
except ImportError:
    supervise = None
    BudgetExceeded = RuntimeError


class BoundedTests(unittest.TestCase):
    def test_exited_leader_cannot_leave_a_term_ignoring_descendant(self):
        self.assertIsNotNone(supervise, 'resource supervisor is not implemented')
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            child = 'import os,signal,time;from pathlib import Path;signal.signal(signal.SIGTERM,signal.SIG_IGN);Path("descendant").write_text(str(os.getpid()));time.sleep(20)'
            leader = ('import subprocess,sys,time;from pathlib import Path;'
                      f'subprocess.Popen([sys.executable,"-c",{child!r}]);'
                      '\nwhile not Path("descendant").exists():time.sleep(.01)\n')
            try:
                with self.assertRaises((BudgetExceeded, ChildProcessError)):
                    supervise([sys.executable, '-c', leader], root, 5, 2**30, 2**20)
            finally:
                if (root/'descendant').exists():
                    pid = int((root/'descendant').read_text())
                    text = subprocess.check_output(['ps', '-p', str(pid), '-o', 'state='], text=True).strip() if os.system(f'kill -0 {pid} 2>/dev/null') == 0 else ''
                    if text and not text.startswith('Z'):
                        os.kill(pid, signal.SIGKILL)
                        self.fail('owned descendant survived supervision')

    def test_child_exit_and_timeout_are_observed(self):
        self.assertIsNotNone(supervise, 'resource supervisor is not implemented')
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            r = supervise([sys.executable, '-c', 'print("finished")'], root, 10, 2**30, 2**20)
            self.assertEqual(r['returnCode'], 0)
            self.assertEqual(r['status'], 'COMPLETED_WITHIN_BUDGET')
            with self.assertRaises(BudgetExceeded):
                supervise([sys.executable, '-c', 'import time;time.sleep(10)'], root, 0.2, 2**30, 2**20)

    def test_completed_child_cannot_evade_disk_cap(self):
        self.assertIsNotNone(supervise, 'resource supervisor is not implemented')
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(BudgetExceeded):
                supervise([sys.executable, '-c', 'from pathlib import Path;Path("blob").write_bytes(b"x"*4096)'],
                          root, 10, 2**30, 1024)


if __name__ == '__main__': unittest.main()
