# GTA numeric-field continuation — 16 November 2026

This task follows PDF pages 6 and 9: native JSNOW in HALLOW, with a first original
interactive scene on the Mac before a playable private package is uploaded. The
Mac is preparing and investigating the original executable. No game frame or
iPhone GTA run has been produced.

The previous observer was interrupted during finalization. Its child had already
saved the guest result and the complete read-only diagnostic closure.
`gta-extended-header-reconciled-v1/receipt.json` preserves the interrupted receipt
and binds the original output, binary, sources and translation objects. It does
not invent a process exit status, elapsed run time or normal observer completion.
All paths below are under `Reports/local/jsnow-gta-intake-20261109/`.

The recorded original-entry result is 14,503,896,758 native-budget units,
30,880 API dispatches and 30,877 handled records. Compared with the last completed
header run, that is 7,435 units and 314 dispatches. All 30,563 previous handled
records compare. The new tail contains 39 balanced lock pairs, 78 each pointer
encode/decode calls, 39 heap-size queries and 41 lock initializations. The retained
contract validator checks their actual history, arguments, import targets and
results; five altered controls reject. This is not a complete Windows oracle.
Thirty-seven common CPU checkpoints compare; vectors are present at four and
compare there. Raw stack differences remain visible. Five paired read-only pages
match, charging 40,960 bytes; the closure records unchanged public guest state
and no resumption.

The new actual stop is `JN_PREPARED_UNSUPPORTED` at `0x141959042`, bytes
`f3 0f 5b c8`: CVTTPS2DQ XMM1,XMM0. Inspection finds a straight-line 721-byte,
197-instruction continuation, ending at RET. It converts vectors to integers,
extracts bytes and combines them into eight consecutive DWORD fields. Its two
RIP-relative input vectors and all eight existing output fields are captured.
Their game-specific names are unproven. This routine is not a rendering frame.
Actual guest MXCSR was not captured; qualification varies its retained controls
and sticky flags independently rather than inventing an observed value.

`Scripts/jsnow_packed_float_int.py` adds offline emission of only the reached
CVTTPS2DQ register form and three PSRLDQ register/count forms. The conversion uses
integer bit operations, supports all binary32 inputs under the existing default,
masked guest MXCSR contract, and accrues invalid/precision flags. It does not
change the host floating-point environment. Other encodings and unsupported
control modes retain explicit stops. Intel behavior was checked against its
[instruction manual, printed pages 3-249–3-251](https://cdrdv2-public.intel.com/868140/253666-089-sdm-vol-2a.pdf).

`packed-float-int-qualified-v1/receipt.json` records O1/O3 ASan/UBSan checks:
65,536 full-state conversion comparisons and 1,536 byte-shift comparisons against
Intel per optimization, eight rejected MXCSR controls and 20 rejected encodings.
An owned Windows executable through the real frozen core verifies four execution
prefixes and four permission/stale-code/control/budget rejection cases per
optimization. ARM64 compilation is a compilation result, not phone execution.

`gta-numeric-fields-code-v1` retains the same 448 code windows, 1,511,968 admitted
bytes, roots, guards and runtime. It changes one prior unsupported operation,
adds 196 discovered operations, preserves earlier group membership and appends
one dispatch group: 124,569 operations in 282 groups. Only old group 72 changes.
The new emitter is admitted only at exact captured instruction addresses.

`numeric-fields-qualified-v2/receipt.json` compares the entire original
continuation against Intel in 2,305 complete returns per optimization. It checks
all general/vector registers, defined flags, MXCSR, the whole output page,
unchanged literals/code and stack. Seven owned rejection cases and all 124,584
dispatch probes pass at O1/O3 with sanitizers. Actual-core guard coverage is in
the separate instruction qualification; the routine fixture's guard scaffolding
is not passed off as real-core permission testing. The failed v1 fixture
incorrectly treated JSNOW's internal `completed` accounting field as an unchanged
guest register. The corrected fixture checks its actual last-block value; the
runtime was unchanged and the failed source/receipt remain.

`gta-numeric-fields-startup-v1` completed: 14,503,897,137 native-budget units,
30,880 dispatches and 30,877 handled records. It advanced 379 units without new
API dispatches; all earlier 30,877 records compare. The original code passed the
numeric routine and reached a split-instruction window at `0x140505fff`.
The link/run took 288.627641/920.827668 seconds. The next implementation and
boundary are recorded in [the settings-tail report](JSNOW-SETTINGS-TAIL.md).

Still unverified: complete original initialization; graphics initialization;
an original interactive GTA scene; extended stable gameplay; a complete private
playable package; Telegram delivery of that package; GTA in HALLOW on iPhone;
graphics quality, 120 FPS, <=10% phone work, battery and five-hour thermal behavior.
These milestones require separate direct evidence.
