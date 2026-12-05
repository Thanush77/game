# GTA null-write experiment

This is an **opt-in, one-fault suppression experiment**, not verified DRM
removal, a proven root-cause fix, or evidence of playable GTA. It tests whether
execution can progress past the observed deliberate zero store. It does not
supply any missing Windows service, game data, login, or renderer behavior.

## Physical result, October 1

Run `CEF47C45-D563-48BB-B2F7-FE9BDBBBAF7B` used the services bootstrap and
`PlayGTAV.exe`, with the experiment enabled. Debugger preparation succeeded
without expression retries and detached before Wine execution. The captured
log records `SUPPRESSED_ONCE` at guest `0x13b0e3ef8`, image `0x139e00000`,
native `0x1663e2e8c`; the matching host report records suppression count 1.
The GTA window remained present at the end of the 180-second observation.
Later thread samples show the thread near `GTA5.exe+0x12e3e58` sleeping
in `NtDelayExecution`; the captured null fault did not recur in that window.
This verifies one fault was
skipped on the physical iPhone; it does not establish the original trigger
or successful loading/gameplay. Evidence directory:
`Reports/local/gta-launch-20261001T032510Z`.
Its `experiment-assessment.json` excludes `services-wmi.jsonl`: that snapshot
predates the launch and is not evidence about this run. The host now removes
old published service snapshots at launch; this correction compiled but was
not installed over the running experiment.

The host must receive `--wine-gta-nullwrite-experiment` and hash the imported
`GTA5.exe` to exactly:

```
e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7
```

The native guard then requires all of these to match the captured fault:

- Current Wine process path ends in `\GTA5.exe`.
- Guest instruction RVA is `0x12e3ef8` relative to that process's image base.
- Live x64 bytes are `c7 04 25 00 00 00 00 00 00 00 00` (`mov dword [0],0`).
- Native translated instruction is `0x889ffcdf` (`stlr wzr,[x6]`), X6 is
  zero, and the hardware reports a write fault to address zero.
- Native PC lies inside the executable pool, with room for the next instruction.
- No suppression has happened in this app instance.

On a match, the Mach exception handler advances native PC by four bytes,
preserving the other registers and flags. It does not modify the game's file
or translated code. The ordinary signal-return trampoline is deliberately
avoided because it overwrites FEX's X17 return-stack pointer. Unmatched faults
and subsequent faults follow the existing runtime path.

The log must contain `[gta-nullwrite-experiment] SUPPRESSED_ONCE` and the host
report must contain `gtaNullWriteSuppressionCount: 1` to establish that this
experiment actually fired. Neither marker establishes that game loading or
rendering progressed. Removing the flag and restarting the app disables it.

## Phone comparison

Use a fresh launch for each test and retain the run directories:

```sh
# Same app, direct launcher, no bypass; confirm the original fault.
python3 Scripts/run_imported_game_device.py --existing-container \
  --game-launcher PlayGTAV.exe --direct-launch --observe-seconds 180

# Change only the opt-in bypass flag.
python3 Scripts/run_imported_game_device.py --existing-container \
  --game-launcher PlayGTAV.exe --direct-launch --gta-nullwrite-experiment \
  --observe-seconds 180
```

`--direct-launch` selects the earlier ARM64 explorer → launcher route,
without the new services preflight, to isolate the experimental change.
The usual launch path waits for service-manager readiness. WMI validation is
currently a separate `--services-only` run because that probe failed. Both test runs still need
debugger-prepared executable memory. `--diagnose-exit` keeps a debugger
attached and changes the experiment; omit it for this comparison.

Record whether GTA creates a window, presents an actual game frame, reaches
the menu and loads free roam. If the null store is skipped but loading remains
stuck, this was a crash symptom rather than the missing prerequisite. A
second null store is deliberately left visible instead of skipped repeatedly.

## Local validation

The guard has 30 host assertions under ASan/UBSan: exact acceptance, disabled
mode, wrong process/RVA/native instruction, every altered x64 instruction
byte, invalid pool bounds, wrong fault direction/address and repeated use.
This is matcher validation only; it does not test iOS context restoration.
The native build and physical result are recorded separately.
