"""Opt-in real Metal/encoder regression; HALLOW_VIDEO_HOST must name a sealed build."""
import json
import os
import select
from pathlib import Path
import struct
import subprocess
import tempfile
import time
import unittest


@unittest.skipUnless(os.environ.get("HALLOW_VIDEO_HOST"), "Requires a built Mac hardware-video worker")
class VideoHostTests(unittest.TestCase):
    def test_input_eof_produces_a_final_hardware_report(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "host.json"
            worker = subprocess.Popen([os.environ["HALLOW_VIDEO_HOST"], "640", "30", "30", str(report)],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                self.assertTrue(select.select([worker.stdout], [], [], 8)[0], "Worker never produced a frame")
                length = struct.unpack(">I", worker.stdout.read(4))[0]
                self.assertLessEqual(length, 3_000_000)
                self.assertEqual(json.loads(worker.stdout.read(length))["kind"], "frame")
                worker.stdin.close(); worker.stdin = None
                _, errors = worker.communicate(timeout=10)
                self.assertEqual(worker.returncode, 0, errors.decode(errors="replace"))
                result = json.loads(report.read_text())
                self.assertGreater(result["encodedFrames"], 0)
                self.assertEqual(result["failures"], 0)
                self.assertLess(result["simulationTicks"], 300)
            finally:
                if worker.poll() is None: worker.kill(); worker.wait()
                if worker.stdin: worker.stdin.close()
                worker.stdout.close(); worker.stderr.close()

    def test_pause_stops_simulation_and_resume_restores_it(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "host.json"
            worker = subprocess.Popen([os.environ["HALLOW_VIDEO_HOST"], "640", "30", "3", str(report)],
                                      stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            def send(kind, sequence, x=0):
                value = dict(kind=kind, sequence=sequence, inputSequence=0, sentAt=1.0, pts=0.0,
                             x=x, y=0, width=0, height=0, data="", sps="", pps="", token="")
                payload = json.dumps(value).encode()
                worker.stdin.write(struct.pack(">I", len(payload)) + payload); worker.stdin.flush()
            try:
                send("pause", 1)
                time.sleep(1.3)
                send("resume", 2); send("input", 3, 1000)
                self.assertEqual(worker.wait(timeout=12), 0, worker.stderr.read().decode(errors="replace"))
                result = json.loads(report.read_text())
                self.assertEqual(result["pauseCount"], 1); self.assertEqual(result["resumeCount"], 1)
                self.assertGreater(result["pausedFrames"], 15)
                self.assertLess(result["simulationTicks"], 140)
                self.assertGreater(result["inputMovementSteps"], 0)
            finally:
                if worker.poll() is None: worker.kill(); worker.wait()
                worker.stdin.close(); worker.stderr.close()

    def test_input_is_applied_without_waiting_for_pipe_eof(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "host.json"
            worker = subprocess.Popen([os.environ["HALLOW_VIDEO_HOST"], "640", "30", "2", str(report)],
                                      stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            message = dict(kind="input", sequence=42, inputSequence=0, sentAt=1.0, pts=0.0,
                           x=1000, y=0, width=0, height=0, data="", sps="", pps="", token="")
            payload = json.dumps(message).encode()
            try:
                worker.stdin.write(struct.pack(">I", len(payload)) + payload); worker.stdin.flush()
                # Keep the pipe OPEN until completion. A fill-to-64KiB read
                # would leave input unapplied and fail this physical regression.
                self.assertEqual(worker.wait(timeout=12), 0, worker.stderr.read().decode(errors="replace"))
                result = json.loads(report.read_text())
                self.assertEqual(result["inputSequence"], 42)
                self.assertGreater(result["inputMovementSteps"], 0)
                self.assertGreater(result["encodedFrames"], 0)
                self.assertTrue(result["hardwareEncoderConfirmed"])
                self.assertEqual(result["failures"], 0)
            finally:
                if worker.poll() is None: worker.kill(); worker.wait()
                worker.stdin.close(); worker.stderr.close()


if __name__ == "__main__": unittest.main()
