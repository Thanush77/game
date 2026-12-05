#!/usr/bin/env python3
"""Exercise the native diagnostic observer against an independent QMP peer."""
import ctypes
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ObserverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix='hallow-qmp-', dir='/tmp')
        library = Path(cls.work.name) / 'observer.dylib'
        subprocess.run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-dynamiclib', str(ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.c'),
                        '-o', str(library)], check=True)
        cls.library = ctypes.CDLL(str(library))
        cls.observe = cls.library.pc_android_system_observe
        cls.observe.argtypes = [ctypes.c_char_p]
        cls.observe.restype = ctypes.c_int

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def peer(self, *, events=False, error=False, disconnect=False):
        path = str(Path(self.work.name)/'qmp.sock')
        requests, failures = [], []
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(path)
            listener.listen(1)
            listener.settimeout(5)

            def serve():
                try:
                    with listener.accept()[0] as connection:
                        connection.settimeout(5)
                        stream = connection.makefile('rwb', buffering=0)
                        stream.write(b'{"QMP":{"version":{"qemu":{"major":10}}}}\r\n')
                        while True:
                            line = stream.readline()
                            if not line:
                                break
                            request = json.loads(line)
                            requests.append(request)
                            if disconnect:
                                break
                            if events:
                                stream.write(b'{"event":"RESUME","data":{}}\r\n')
                            if error:
                                stream.write(b'{"error":{"class":"GenericError","desc":"fixture failure"}}\r\n')
                                break
                            command = request['execute']
                            value = {'qmp_capabilities': {},
                                     'query-status': {'running': True, 'status': 'running'},
                                     'query-cpus-fast': [{'cpu-index': 0, 'thread-id': 123}],
                                     'human-monitor-command': 'PC=0000000040001000 X00=0000000000000001\n'}[command]
                            stream.write((json.dumps({'return': value})+'\r\n').encode())
                except Exception as exception:
                    failures.append(exception)

            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            result = self.observe(path.encode())
            worker.join(6)
            self.assertFalse(worker.is_alive(), 'observer did not close its QMP connection')
            self.assertEqual(failures, [])
        Path(path).unlink()
        return result, requests

    def test_real_responses_and_read_only_commands(self):
        result, requests = self.peer()
        self.assertEqual(result, 0)
        self.assertEqual([r['execute'] for r in requests],
                         ['qmp_capabilities', 'query-status', 'query-cpus-fast', 'human-monitor-command'])
        self.assertEqual(requests[-1]['arguments'], {'command-line': 'info registers'})

    def test_events_do_not_replace_responses(self):
        result, requests = self.peer(events=True)
        self.assertEqual(result, 0)
        self.assertEqual(len(requests), 4)

    def test_error_and_disconnection_release_observer(self):
        self.assertEqual(self.peer(error=True)[0], -1)
        self.assertEqual(self.peer(disconnect=True)[0], -1)
        self.assertEqual(self.peer()[0], 0)

    def test_invalid_paths(self):
        self.assertEqual(self.observe(None), -1)
        self.assertEqual(self.observe(b'x'*200), -1)
        self.assertEqual(self.observe(b'/tmp/hallow-nonexistent-qmp-socket'), -1)


if __name__ == '__main__':
    unittest.main()
