#!/usr/bin/env python3
"""Summarize bounded saved guest-thread snapshots; never attach or execute.

Wait edges and cycles are candidates for investigation, not proof of deadlock:
an external signal or a timeout can still release a recorded wait.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re


def fields(line):
    return dict(re.findall(r"(\w+)=([^ ]+)", line))


def analyze(trace):
    snapshots = []
    current = None
    for line in trace.splitlines():
        if line.startswith("session boundedThreadSnapshot "):
            row = fields(line)
            current = {"processID": int(row["processID"]), "reason": row["reason"],
                       "presentCalls": int(row["presentCalls"]), "threads": {}}
            snapshots.append(current)
        elif current is not None and line.startswith("session thread "):
            row = fields(line)
            if int(row["processID"]) != current["processID"]:
                raise ValueError("Interleaved process snapshots")
            tid = int(row["threadID"])
            current["threads"][tid] = {
                "threadID": tid, "waiting": bool(int(row["waiting"])),
                "exited": bool(int(row["exited"])), "suspendCount": int(row["suspended"]),
                "instructionPointer": "0x" + row["pc"], "elapsedMilliseconds": float(row["elapsedMs"])}
        elif current is not None and line.startswith("session dependency "):
            row = fields(line)
            thread = current["threads"].get(int(row["threadID"]))
            if thread is None or int(row["processID"]) != current["processID"]:
                raise ValueError("Dependency lacks matching saved thread")
            objects = []
            for match in re.finditer(
                    r"\[(\d+):(\d+)/(\d+),open=(\d+),pid=(\d+),tid=(\d+)"
                    r"(?:,owner=(\d+),recursion=(\d+),abandoned=(\d+))?\]", line):
                t, v, m, o, p, i, owner, recursion, abandoned = match.groups()
                obj = {"type": int(t), "value": int(v), "maximum": int(m),
                       "handleOpen": bool(int(o)), "targetProcessID": int(p), "targetThreadID": int(i)}
                if owner is not None:
                    obj.update(ownerThreadID=int(owner), recursion=int(recursion), abandoned=bool(int(abandoned)))
                objects.append(obj)
            if len(objects) != int(row["waitCount"]):
                raise ValueError("Truncated saved wait set")
            thread.update(ntCalls=int(row["ntCalls"]), lastNtSyscall="0x" + row["lastNt"],
                          entryPoint="0x" + row["entry"], waitAll=bool(int(row["waitAll"])),
                          delayOnly=bool(int(row["delay"])), alertWaiting=bool(int(row["alert"])),
                          alertPending=bool(int(row["pending"])), remainingMicroseconds=int(row["remainingUs"]),
                          objects=objects, rawStackWords=["0x" + word for word in row.get("stack", "").split(",") if word])
    for snapshot in snapshots:
        threads = list(snapshot["threads"].values())
        snapshot["threads"] = threads
        snapshot["counts"] = {"total": len(threads),
                              "waiting": sum(t["waiting"] for t in threads),
                              "exited": sum(t["exited"] for t in threads),
                              "suspended": sum(t["suspendCount"] > 0 for t in threads),
                              "runnable": sum(not t["waiting"] and not t["exited"] and not t["suspendCount"] for t in threads)}
        snapshot["topNativeCallThreads"] = [
            {k: thread.get(k) for k in ("threadID", "ntCalls", "lastNtSyscall", "instructionPointer", "waiting", "delayOnly", "remainingMicroseconds")}
            for thread in sorted(threads, key=lambda t: t.get("ntCalls", 0), reverse=True)[:10]]
        # Keep actual targets, including zero/unknown, rather than inventing
        # owners for events or semaphores that do not have a thread owner.
        snapshot["waitEdges"] = [
            {"fromThreadID": t["threadID"], "waitAll": t.get("waitAll"), **obj}
            for t in threads if t["waiting"] for obj in t.get("objects", [])]
    return snapshots


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trace", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Fresh output required")
    data = args.trace.read_bytes()
    snapshots = analyze(data.decode("utf-8", errors="replace"))
    result = {"scope": "Saved guest wait evidence; no deadlock or gameplay qualification",
              "traceSHA256": hashlib.sha256(data).hexdigest(), "snapshots": snapshots,
              "deadlockProven": False, "gameplayQualified": False, "fpsQualified": False}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"snapshots": len(snapshots), "summaries": [
        {k: s[k] for k in ("processID", "reason", "presentCalls", "counts", "topNativeCallThreads")}
        for s in snapshots]}))


if __name__ == "__main__":
    main()
