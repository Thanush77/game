#!/usr/bin/env python3
"""Prepare and exercise all-state lookup hardware; explicitly records host work."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import sys
import time
from dataclasses import asdict
from machine import Machine, STATE_COUNT, TABLE_BYTES, prepare
from checks import PROGRAMS, oracle


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
               "model": "SM14, complete bounded custom computer; not PC/GPU hardware",
               "physicalExecution": "this Mac's CPU executes Python during preparation and every lookup",
               "stateBits": 14, "inputBits": 2, "states": STATE_COUNT,
               "tableEntriesPerProgram": STATE_COUNT * 4, "tablePayloadBytes": TABLE_BYTES,
               "internetUsed": False, "telegramContacted": False, "phoneUsed": False,
               "hardwareFreeExecutionAchieved": False, "aaaGameplayQualified": False,
               "phone10PercentQualified": False, "fps120Qualified": False,
               "fiveHourThermalsQualified": False,
               "sourceSHA256": {p.name: sha(p.read_bytes()) for p in sorted(source.glob("*.py"))}}
    try:
        snapshots = out / "sources"
        snapshots.mkdir()
        for p in source.glob("*.py"):
            (snapshots / p.name).write_bytes(p.read_bytes())
        with (out / "checks.stdout").open("w") as stdout, (out / "checks.stderr").open("w") as stderr:
            subprocess.run([sys.executable, str(source / "checks.py")], cwd=source,
                           stdout=stdout, stderr=stderr, timeout=60, check=True)
        receipt["independentOracleComparisons"] = len(PROGRAMS) * STATE_COUNT * 4
        receipt["programsCoverEveryOpcode"] = True
        cpu_start = time.process_time()
        package = prepare(PROGRAMS[0])
        receipt["preparationProcessCPUSeconds"] = time.process_time() - cpu_start
        (out / "machine.sm14").write_bytes(package)
        receipt["packageSHA256"] = sha(package)
        receipt["packageBytes"] = len(package)
        receipt["preparationCompletedBeforeInputsChosen"] = True

        controls = list(range(4))
        secrets.SystemRandom().shuffle(controls)
        controls += [secrets.randbelow(4) for _ in range(12)]
        receipt["freshInputSequence"] = controls
        m = Machine(package)
        expected = 0
        rows = []
        cpu_start = time.process_time()
        for control in controls:
            before = m.state.pixels
            for _ in range(8):
                expected = oracle(PROGRAMS[0], expected, control)
                m.tick(control)
                assert m.word == expected
            assert m.state.ram0 == control and m.state.pixels == before ^ (1 << control)
            rows.append({"control": control, "ticks": m.ticks, "state": asdict(m.state)})
        receipt["runtimeWithOracleProcessCPUSeconds"] = time.process_time() - cpu_start
        (out / "live-input-trace.json").write_text(json.dumps(rows, indent=2) + "\n")

        before = m.save()
        # Input data can exist while no transition function/lookup is called.
        pending_inputs = [secrets.randbelow(4) for _ in range(100)]
        wall_start = time.monotonic()
        time.sleep(0.05)
        receipt["noClockControl"] = {"elapsedWallSeconds": time.monotonic() - wall_start,
                                    "pendingInputs": len(pending_inputs),
                                    "ticksAdvanced": m.ticks - before["ticks"],
                                    "wholeSnapshotUnchanged": m.save() == before}
        assert m.save() == before
        (out / "saved-state.json").write_text(json.dumps(before, indent=2) + "\n")
        for value in pending_inputs:
            m.tick(value)
        restored = Machine(package)
        restored.restore(json.loads((out / "saved-state.json").read_text()))
        for value in pending_inputs:
            restored.tick(value)
        assert m.save() == restored.save()
        receipt["saveRestoreContinuationIdentical"] = True
        receipt["machineAdvancedWithoutHostTicks"] = False

        svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="500" height="660" viewBox="0 0 500 660">',
               '<rect width="500" height="660" fill="#101827"/>',
               '<text x="20" y="28" fill="white" font-family="sans-serif" font-size="17">JSNOW: prepared whole-machine transitions</text>',
               '<text x="20" y="49" fill="#b7c6d9" font-family="sans-serif" font-size="12">4-pixel teaching display. Each lookup runs on the Mac CPU.</text>']
        for i, row in enumerate(rows):
            y = 69 + 35 * i
            svg.append(f'<text x="20" y="{y+18}" fill="white" font-family="monospace" font-size="12">input {row["control"]}, tick {row["ticks"]:03}</text>')
            for pixel in range(4):
                color = "#56e0ba" if row["state"]["pixels"] >> pixel & 1 else "#26384f"
                svg.append(f'<rect x="{195+65*pixel}" y="{y}" width="52" height="26" rx="4" fill="{color}"/>')
        svg.append('<text x="20" y="647" fill="#b7c6d9" font-family="sans-serif" font-size="12">Fresh inputs chosen after preparation. No AAA or hardware-free result.</text></svg>')
        (out / "display-trace.svg").write_text("\n".join(svg))
        assert all(sha((source / name).read_bytes()) == digest for name, digest in receipt["sourceSHA256"].items())
        receipt["status"] = "WHOLE_TINY_MACHINE_PRECOMPUTED_AND_VERIFIED_HOST_CPU_STILL_REQUIRED"
    except BaseException as error:
        receipt["failure"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        receipt["finishedUTC"] = datetime.now(timezone.utc).isoformat()
        receipt["artifactsSHA256"] = {str(p.relative_to(out)): sha(p.read_bytes())
                                       for p in sorted(out.rglob("*")) if p.is_file() and p.name != "receipt.json"}
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ["status", "independentOracleComparisons", "packageBytes",
                                             "saveRestoreContinuationIdentical", "hardwareFreeExecutionAchieved"]}))


if __name__ == "__main__":
    main()
