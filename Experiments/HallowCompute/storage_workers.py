#!/usr/bin/env python3
"""Content-addressed job storage and verified local-process workers.

No Telegram API, remote machine, GPU, arbitrary code execution or secure network
transport is implied. Only the fixed integer_sum_v1 operation is accepted.
"""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import hmac
import json
import multiprocessing as mp
from pathlib import Path
import platform
import resource
import secrets
import tempfile
import time


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def expected(job):
    if (set(job) != {"op", "start", "end"} or job["op"] != "integer_sum_v1"
            or type(job["start"]) is not int or type(job["end"]) is not int
            or not 0 <= job["start"] <= job["end"] <= 50_000_000
            or job["end"] - job["start"] > 5_000_000):
        raise ValueError("Invalid bounded task")
    return (job["end"] - job["start"]) * (job["start"] + job["end"] - 1) // 2


def load_job(root, digest, signature, key):
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid task hash")
    data = (Path(root) / (digest + ".json")).read_bytes()
    if (len(data) > 1024 or hashlib.sha256(data).hexdigest() != digest
            or not hmac.compare_digest(hmac.digest(key, data, "sha256"), signature)):
        raise ValueError("Task integrity/authentication failure")
    job = json.loads(data)
    expected(job)
    return job


def worker(pipe, root, key):
    while True:
        message = pipe.recv()
        if message is None:
            return
        token, digest, signature, mode = message
        if mode == "crash":
            return
        if mode == "stall":
            time.sleep(30)
        before = time.monotonic()
        try:
            job = load_job(root, digest, signature, key)
            value = 0
            # Execute the task; do not substitute the verifier's closed form.
            for number in range(job["start"], job["end"]):
                value += number
            result = {"token": token, "job": digest, "value": value,
                      "computeSeconds": time.monotonic() - before,
                      "maxRSS": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
            if mode == "wrong":
                result["value"] += 1
            pipe.send(result)
            if mode == "duplicate":
                pipe.send(result)
        except (ValueError, OSError, KeyError, TypeError) as error:
            pipe.send({"token": token, "job": digest, "error": type(error).__name__})


def accept_result(message, active, completed, jobs):
    """Check current lease and exact result before changing coordinator state."""
    if (not isinstance(message, dict) or active is None or message.get("token") != active["token"]
            or message.get("job") != active["digest"] or message.get("job") in completed):
        return False
    return type(message.get("value")) is int and message["value"] == expected(jobs[active["digest"]])


def run(root, workers=1, end=5_000_000, chunk=125_000, fault=None, lease_seconds=2):
    if workers not in (1, 2, 4) or not 1 <= end <= 50_000_000 or not 1 <= chunk <= 5_000_000:
        raise ValueError("Unsupported bounded workload")
    root = Path(root); root.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    jobs, signatures = {}, {}
    for start in range(0, end, chunk):
        job = {"op": "integer_sum_v1", "start": start, "end": min(end, start + chunk)}
        expected(job)
        data = canonical(job); digest = hashlib.sha256(data).hexdigest()
        (root / (digest + ".json")).write_bytes(data)
        jobs[digest] = job; signatures[digest] = hmac.digest(key, data, "sha256")
    pending = deque(jobs)
    completed, attempts = {}, {digest: 0 for digest in jobs}
    slots = []
    context = mp.get_context("spawn")
    retries = rejected = payload_bytes = 0
    started = time.monotonic()

    def spawn():
        parent, child = context.Pipe()
        process = context.Process(target=worker, args=(child, str(root), key))
        process.start(); child.close()
        return {"pipe": parent, "process": process, "active": None}

    def retire(slot):
        if slot["process"].is_alive():
            slot["process"].terminate()
        slot["process"].join(timeout=5); slot["pipe"].close()

    try:
        slots = [spawn() for _ in range(workers)]
        fault_pending = fault
        while len(completed) < len(jobs):
            if time.monotonic() - started > 60:
                raise TimeoutError("Coordinator deadline")
            for i, slot in enumerate(slots):
                active = slot["active"]
                if slot["pipe"].poll():
                    try:
                        message = slot["pipe"].recv()
                    except (EOFError, OSError):
                        message = None
                    if message is not None:
                        payload_bytes += len(canonical(message))
                        if accept_result(message, active, completed, jobs):
                            completed[active["digest"]] = message
                            slot["active"] = None
                        else:
                            rejected += 1
                            if active and message.get("token") == active["token"]:
                                pending.append(active["digest"]); retries += 1; slot["active"] = None
                active = slot["active"]
                if not slot["process"].is_alive() or (active and time.monotonic() - active["started"] > lease_seconds):
                    if active:
                        pending.append(active["digest"]); retries += 1
                    retire(slot); slots[i] = slot = spawn()
                if slot["active"] is None and pending:
                    digest = pending.popleft()
                    if digest in completed:
                        continue
                    attempts[digest] += 1
                    if attempts[digest] > 3:
                        raise RuntimeError("Task repeatedly failed; no result accepted")
                    active = {"token": secrets.token_hex(16), "digest": digest, "started": time.monotonic()}
                    mode = fault_pending
                    fault_pending = None
                    slot["active"] = active
                    slot["pipe"].send((active["token"], digest, signatures[digest], mode))
            time.sleep(0.001)
        # Drain duplicate messages queued behind the final accepted answer.
        for slot in slots:
            while slot["pipe"].poll(0.01):
                try:
                    slot["pipe"].recv(); rejected += 1
                except (EOFError, OSError):
                    break
        elapsed = time.monotonic() - started
        total = sum(result["value"] for result in completed.values())
        if total != end * (end - 1) // 2:
            raise AssertionError("Incorrect verified aggregate")
        return {"workers": workers, "physicalMachines": 1, "jobs": len(jobs), "integersExecuted": end,
                "elapsedSeconds": elapsed, "workerComputeSeconds": sum(r["computeSeconds"] for r in completed.values()),
                "retries": retries, "rejectedResults": rejected, "fault": fault, "correct": True,
                "result": total, "resultPayloadJSONBytes": payload_bytes,
                "workerPeakRSSRaw": max(r["maxRSS"] for r in completed.values()),
                "rssUnits": "bytes on macOS; KiB on Linux", "executionHardware": platform.machine() + " local Mac CPU"}
    finally:
        for slot in slots:
            retire(slot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = []
    with tempfile.TemporaryDirectory(prefix="hallow-workers-") as directory:
        for workers in (1, 2, 4):
            for sample in range(3):
                result = run(Path(directory) / f"w{workers}-{sample}", workers=workers)
                result["sample"] = sample; results.append(result)
        for fault in ("crash", "stall", "wrong", "duplicate"):
            results.append(run(Path(directory) / fault, workers=2, end=1_000_000, fault=fault, lease_seconds=1))
    report = {"schema": 1, "status": "PASS", "physicalMachines": 1,
              "storage": "Local content-addressed files; no Telegram transfer",
              "transport": "Local multiprocessing pipes; no network security qualification",
              "results": results}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"runs": len(results), "allCorrect": all(r["correct"] for r in results)}))


if __name__ == "__main__":
    main()
