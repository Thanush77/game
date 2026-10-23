"""End-to-end checks for HaloMesh. Run from HaloMesh/: python3 -m unittest -v"""
from __future__ import annotations

import socket
import subprocess
import sys
import threading
import unittest
from pathlib import Path

from halomesh import protocol
from halomesh.coordinator import Coordinator, expected_sum, split_range
from halomesh.worker import range_sum, run_worker

ROOT = Path(__file__).resolve().parent.parent


def start_workers(port: int, specs: list[tuple[str, int | None]]) -> tuple[list[threading.Thread], dict]:
    """Run workers on threads; specs are (worker id, fail_after)."""
    outcomes: dict[str, object] = {}

    def run(worker_id: str, fail_after: int | None) -> None:
        try:
            outcomes[worker_id] = run_worker("127.0.0.1", port, worker_id, fail_after)
        except Exception as error:  # surfaced by the test's assertions
            outcomes[worker_id] = error

    threads = [threading.Thread(target=run, args=spec, daemon=True) for spec in specs]
    for thread in threads:
        thread.start()
    return threads, outcomes


class SplitTests(unittest.TestCase):
    def test_covers_range_exactly_once(self):
        jobs = split_range(-7, 103, 10)
        self.assertEqual([j.job_id for j in jobs], list(range(len(jobs))))
        covered = [n for j in jobs for n in range(j.start, j.end)]
        self.assertEqual(covered, list(range(-7, 103)))
        self.assertEqual(jobs[-1].end, 103)

    def test_empty_and_invalid(self):
        self.assertEqual(split_range(5, 5, 3), [])
        self.assertEqual(split_range(9, 5, 3), [])
        with self.assertRaises(ValueError):
            split_range(0, 10, 0)

    def test_expected_sum_matches_loop(self):
        for start, end in [(0, 0), (0, 1), (0, 10), (-5, 6), (3, 2), (10**12, 10**12 + 5)]:
            self.assertEqual(expected_sum(start, end), range_sum(start, end))


class ProtocolTests(unittest.TestCase):
    def test_round_trip_and_big_integers(self):
        a, b = socket.socketpair()
        with a, b:
            message = {"type": "result", "job_id": 3, "value": 10**40}
            protocol.send(a, message)
            self.assertEqual(protocol.recv(b), message)

    def test_closed_peer_and_malformed(self):
        a, b = socket.socketpair()
        with b:
            a.sendall(b"\x00\x00\x00\x02[]")
            with self.assertRaises(ValueError):
                protocol.recv(b)
            a.close()
            with self.assertRaises(protocol.ConnectionClosed):
                protocol.recv(b)


class SchedulingTests(unittest.TestCase):
    def test_unleased_spoofed_stale_and_incorrect_results_are_rejected(self):
        coordinator = Coordinator(split_range(0, 100, 50), lease_seconds=5)
        original = coordinator._next_for("worker", "connection-a")
        good = {"job_id": original["job_id"], "lease": original["lease"], "value": expected_sum(0, 50)}
        self.assertFalse(coordinator._record("worker", good, "connection-b"))
        self.assertFalse(coordinator._record("other", good, "connection-a"))
        self.assertFalse(coordinator._record("worker", dict(good, lease="forged"), "connection-a"))
        self.assertFalse(coordinator._record("worker", dict(good, job_id=1), "connection-a"))
        self.assertEqual(coordinator._next_for("worker", "connection-a")["type"], "wait")
        self.assertFalse(coordinator._record("worker", dict(good, value=-1), "connection-a"))
        replacement = coordinator._next_for("worker", "connection-a")
        self.assertNotEqual(replacement["lease"], original["lease"])
        self.assertFalse(coordinator._record("worker", good, "connection-a"))
        new = dict(good, lease=replacement["lease"])
        self.assertTrue(coordinator._record("worker", new, "connection-a"))
        self.assertFalse(coordinator._record("worker", new, "connection-a"))
        self.assertEqual(len(coordinator._results), 1)
        self.assertEqual(coordinator.requeued, 1)

    def run_mesh(self, coordinator: Coordinator, specs) -> dict:
        port = coordinator.start()
        self.addCleanup(coordinator.stop)
        threads, outcomes = start_workers(port, specs)
        self.assertTrue(coordinator.wait(timeout=30), "jobs did not finish")
        for thread in threads:
            thread.join(timeout=10)
        return outcomes

    def test_three_workers_share_jobs_and_sum_is_exact(self):
        coordinator = Coordinator(split_range(0, 3_000_000, 50_000))
        outcomes = self.run_mesh(coordinator, [("a", None), ("b", None), ("c", None)])
        self.assertEqual(coordinator.total(), expected_sum(0, 3_000_000))
        self.assertEqual(sum(coordinator.completed.values()), len(coordinator.jobs))
        self.assertEqual(sum(outcomes.values()), len(coordinator.jobs))
        self.assertEqual(coordinator.requeued, 0)

    def test_crashed_worker_job_is_requeued(self):
        coordinator = Coordinator(split_range(0, 1_000_000, 25_000))
        outcomes = self.run_mesh(coordinator, [("crashy", 1), ("steady", None)])
        self.assertEqual(outcomes["crashy"], 1)
        self.assertGreaterEqual(coordinator.requeued, 1)
        self.assertEqual(coordinator.total(), expected_sum(0, 1_000_000))
        self.assertEqual(coordinator.completed["crashy"] + coordinator.completed["steady"], len(coordinator.jobs))

    def test_stalled_worker_lease_expires(self):
        coordinator = Coordinator(split_range(0, 100_000, 10_000), lease_seconds=0.3)
        port = coordinator.start()
        self.addCleanup(coordinator.stop)
        # A worker that takes a job and then goes silent while keeping its connection open.
        stalled = socket.create_connection(("127.0.0.1", port))
        self.addCleanup(stalled.close)
        protocol.send(stalled, {"type": "hello", "worker_id": "stalled"})
        protocol.recv(stalled)
        protocol.send(stalled, {"type": "request"})
        held = protocol.recv(stalled)
        self.assertEqual(held["type"], "job")
        threads, _ = start_workers(port, [("steady", None)])
        self.assertTrue(coordinator.wait(timeout=30))
        threads[0].join(timeout=10)
        self.assertEqual(coordinator.total(), expected_sum(0, 100_000))
        self.assertEqual(coordinator.completed["stalled"], 0)
        self.assertGreaterEqual(coordinator.requeued, 1)
        # Its late answer is ignored rather than double counted.
        protocol.send(stalled, {"type": "result", "job_id": held["job_id"], "value": -1, "elapsed": 0})
        self.assertEqual(protocol.recv(stalled)["type"], "ack")
        self.assertEqual(coordinator.total(), expected_sum(0, 100_000))

    def test_drain_lets_workers_leave_before_stop(self):
        coordinator = Coordinator(split_range(0, 500_000, 20_000))
        port = coordinator.start()
        threads, outcomes = start_workers(port, [("a", None), ("b", None)])
        self.assertTrue(coordinator.wait(timeout=30))
        self.assertTrue(coordinator.drain(timeout=5))
        coordinator.stop()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(sorted(outcomes), ["a", "b"])
        self.assertTrue(all(isinstance(n, int) for n in outcomes.values()), outcomes)
        self.assertEqual(sum(outcomes.values()), len(coordinator.jobs))

    def test_no_jobs_finishes_immediately(self):
        coordinator = Coordinator([])
        outcomes = self.run_mesh(coordinator, [("idle", None)])
        self.assertEqual(coordinator.total(), 0)
        self.assertEqual(outcomes["idle"], 0)


class ProcessDemoTests(unittest.TestCase):
    def test_demo_with_separate_worker_processes(self):
        result = subprocess.run([sys.executable, "-m", "halomesh.demo", "--workers", "3", "--crash", "1",
                                 "--end", "5000000", "--chunk", "250000"],
                                cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(": OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
