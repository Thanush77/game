"""Coordinator: owns the job table and leases one job at a time to each worker that asks.

A lease ends when the worker returns a result, disconnects, or misses its deadline.
In the last two cases the job goes back to the front of the queue. Results are keyed
by job id, so a late duplicate from a slow worker is ignored.
"""
from __future__ import annotations

import argparse
import socket
import secrets
import threading
import time
from collections import Counter, deque
from dataclasses import dataclass

from . import protocol


@dataclass(frozen=True)
class Job:
    job_id: int
    start: int
    end: int  # exclusive


def split_range(start: int, end: int, chunk: int) -> list[Job]:
    """Split [start, end) into jobs of at most `chunk` numbers each."""
    if chunk <= 0:
        raise ValueError("chunk must be positive")
    return [Job(i, a, min(a + chunk, end)) for i, a in enumerate(range(start, end, chunk))]


def expected_sum(start: int, end: int) -> int:
    """Closed form of sum(range(start, end)), used to check the aggregate."""
    n = max(end - start, 0)
    return n * (start + end - 1) // 2


class Coordinator:
    def __init__(self, jobs: list[Job], host: str = "127.0.0.1", port: int = 0,
                 lease_seconds: float = 5.0, wait_seconds: float = 0.05):
        self.jobs = {job.job_id: job for job in jobs}
        if len(self.jobs) != len(jobs):
            raise ValueError("job ids must be unique")
        self.lease_seconds = lease_seconds
        self.wait_seconds = wait_seconds
        self._address = (host, port)
        self._pending = deque(self.jobs)
        self._leases: dict[int, tuple[str, float, str, str]] = {}  # worker, deadline, lease token, connection
        self._results: dict[int, tuple[int, str]] = {}     # job id -> (value, worker)
        self._cond = threading.Condition()
        self._stopping = threading.Event()
        self._connections: set[socket.socket] = set()
        self._listener: socket.socket | None = None
        self._started_at = 0.0
        self.finished_at: float | None = None
        self.leased = Counter()      # worker -> jobs handed out
        self.completed = Counter()   # worker -> results accepted
        self.requeued = 0
        self.rejected = 0

    # Lifecycle

    def start(self) -> int:
        """Bind, start accepting workers in the background, and return the port."""
        listener = socket.create_server(self._address)
        listener.settimeout(0.2)
        self._listener = listener
        self._started_at = time.monotonic()
        threading.Thread(target=self._accept_loop, name="coordinator-accept", daemon=True).start()
        return listener.getsockname()[1]

    def wait(self, timeout: float | None = None) -> bool:
        """Block until every job has a result. Returns False on timeout."""
        with self._cond:
            return self._cond.wait_for(self.done, timeout)

    def drain(self, timeout: float = 2.0) -> bool:
        """After the last result, keep answering "shutdown" until connected workers leave."""
        with self._cond:
            return self._cond.wait_for(lambda: not self._connections, timeout)

    def stop(self) -> None:
        self._stopping.set()
        if self._listener:
            self._listener.close()
        with self._cond:
            connections = list(self._connections)
        for conn in connections:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()

    # Results

    def done(self) -> bool:
        return len(self._results) == len(self.jobs)

    def total(self) -> int:
        with self._cond:
            if not self.done():
                raise RuntimeError(f"{len(self.jobs) - len(self._results)} jobs still outstanding")
            return sum(value for value, _ in self._results.values())

    def elapsed(self) -> float:
        end = self.finished_at if self.finished_at is not None else time.monotonic()
        return end - self._started_at

    # Serving workers

    def _accept_loop(self) -> None:
        while not self._stopping.is_set():
            try:
                conn, _ = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            conn.settimeout(None)
            with self._cond:
                self._connections.add(conn)
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn: socket.socket) -> None:
        worker = None
        session = secrets.token_hex(16)
        try:
            hello = protocol.recv(conn)
            if (hello["type"] != "hello" or not isinstance(hello.get("worker_id"), str)
                    or not 1 <= len(hello["worker_id"]) <= 64):
                return
            worker = hello["worker_id"]
            protocol.send(conn, {"type": "welcome"})
            while not self._stopping.is_set():
                message = protocol.recv(conn)
                if message["type"] == "request":
                    protocol.send(conn, self._next_for(worker, session))
                elif message["type"] == "result":
                    accepted = self._record(worker, message, session)
                    protocol.send(conn, {"type": "ack", "accepted": accepted})
                else:
                    return
        except (protocol.ConnectionClosed, OSError, ValueError, KeyError, TypeError):
            pass
        finally:
            with self._cond:
                self._connections.discard(conn)
                if worker is not None:
                    self._requeue(lambda job_id, holder, deadline: self._leases[job_id][3] == session)
                self._cond.notify_all()
            conn.close()

    def _next_for(self, worker: str, session: str) -> dict:
        with self._cond:
            now = time.monotonic()
            self._requeue(lambda job_id, holder, deadline: deadline < now)
            if self.done():
                return {"type": "shutdown"}
            if any(lease[3] == session for lease in self._leases.values()):
                return {"type": "wait", "seconds": self.wait_seconds}
            if not self._pending:
                return {"type": "wait", "seconds": self.wait_seconds}
            job = self.jobs[self._pending.popleft()]
            token = secrets.token_hex(16)
            self._leases[job.job_id] = (worker, now + self.lease_seconds, token, session)
            self.leased[worker] += 1
            return {"type": "job", "job_id": job.job_id, "start": job.start, "end": job.end, "lease": token}

    def _record(self, worker: str, message: dict, session: str) -> bool:
        job_id, value = message["job_id"], message["value"]
        if type(job_id) is not int or type(value) is not int:
            raise ValueError("result needs integer job_id and value")
        with self._cond:
            lease = self._leases.get(job_id)
            if (job_id not in self.jobs or job_id in self._results or lease is None
                    or lease[0] != worker or lease[3] != session
                    or message.get("lease") != lease[2] or lease[1] < time.monotonic()):
                self.rejected += 1
                return False
            job = self.jobs[job_id]
            if value != expected_sum(job.start, job.end):
                self.rejected += 1
                self._requeue(lambda candidate, holder, deadline: candidate == job_id)
                return False
            self._results[job_id] = (value, worker)
            self.completed[worker] += 1
            self._leases.pop(job_id, None)
            if job_id in self._pending:  # it had been requeued, but the original holder finished first
                self._pending.remove(job_id)
            if self.done():
                self.finished_at = time.monotonic()
                self._cond.notify_all()
            return True

    def _requeue(self, should) -> None:
        """Return matching leased jobs to the front of the queue. Caller holds the lock."""
        for job_id, (holder, deadline, token, session) in list(self._leases.items()):
            if should(job_id, holder, deadline):
                del self._leases[job_id]
                self._pending.appendleft(job_id)
                self.requeued += 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Lease range-sum jobs to HaloMesh workers.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5055)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=10_000_000)
    parser.add_argument("--chunk", type=int, default=250_000)
    parser.add_argument("--lease", type=float, default=5.0, help="seconds before an unanswered job is reassigned")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()

    coordinator = Coordinator(split_range(args.start, args.end, args.chunk), args.host, args.port, args.lease)
    port = coordinator.start()
    print(f"coordinator on {args.host}:{port}, {len(coordinator.jobs)} jobs; start workers with:")
    print(f"  python3 -m halomesh.worker --port {port} --id w1")
    try:
        if not coordinator.wait(args.timeout):
            print("timed out waiting for workers")
            return 1
        coordinator.drain()
    finally:
        coordinator.stop()
    return report(coordinator, args.start, args.end)


def report(coordinator: Coordinator, start: int, end: int) -> int:
    total, expected = coordinator.total(), expected_sum(start, end)
    print(f"{len(coordinator.jobs)} jobs in {coordinator.elapsed():.3f}s, requeued {coordinator.requeued}")
    for worker in sorted(coordinator.leased):
        print(f"  {worker}: leased {coordinator.leased[worker]}, completed {coordinator.completed[worker]}")
    print(f"sum [{start}, {end}) = {total}, expected {expected}: {'OK' if total == expected else 'MISMATCH'}")
    return 0 if total == expected else 1


if __name__ == "__main__":
    raise SystemExit(main())
