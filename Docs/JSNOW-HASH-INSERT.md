# Reached table insertion — 19 November 2026

This work follows the Invention Plan's pages 6/9: native preparation on the Mac,
an original interactive first scene, private Telegram delivery, then actual
HALLOW/iPhone qualification. The current result is startup compatibility work.
There is no GTA frame or playable GTA package.

## Completed original-entry run

`Reports/local/jsnow-gta-intake-20261109/gta-conditional-lock-startup-v2/receipt.json`
is complete. The older interrupted v1 receipt is untouched.

- The conditional lock wrapper passes using the real retained critical-section
  backend. All 31,864 previous handled API records compare.
- The new run adds 163 native-budget units and three handled API calls:
  two critical-section enters and one leave. The separate retained-contract
  audit rejects five altered controls. The outer lock remains held at this stop;
  no lock is released artificially to advance the game.
- The result is 14,504,088,732 native-budget units, 31,870 dispatches and 31,867
  handled records, with no interpreter, truncated API trace or wall-limit stop.
- The next actual stop is `CODE_CHANGED` at `0x1405e797c`.
- Host link/run times are 649.576659 / 927.584251 seconds. These are Mac startup
  times, not gameplay FPS or phone-workload measurements.

The post-stop reader closes normally, leaves CPU/result/snapshot state unchanged
and never resumes guest execution. Its requested image-base page is unreadable;
that rejection is retained rather than supplied with made-up bytes.

## What the reached code does

The current routine appears to insert a key/value into a chained bucket table.
That name is inferred from the instructions, not original debug symbols. It
checks the bucket count, initializes or grows the table when required, divides
the key by the bucket count, allocates a 24-byte node and links the node into its
bucket. The exact runtime object bytes were not captured, so this investigation
does not assume which conditional branch the real game takes.

The actual caller at `0x141303b8a` calls the stopped routine and has the return
token `0x141303b8f` at the real stopped RSP. The actual object/key/value argument
pointers are retained in the snapshot. Four current bodies are bound to paired
readable captures:

| Address | Bytes | Inferred role |
|---|---:|---|
| `0x1405e797c` | 187 | Reached insertion routine |
| `0x1413933e8` | 108 | Initial bucket-table allocation |
| `0x14130f844` | 189 | Bounded bucket-count selection |
| `0x1407f6954` | 196 | Rehash helper |

All nine direct call sites lead either to those captured helpers or to retained
game allocator/fill/free entry points. Their actual runtime behavior remains
required. No successful callee result is substituted in the original game run.
The exact writer that changed these code bytes remains unknown; live expected-
byte and execute-permission checks stay mandatory.

## Small implementation

The existing instruction emitters handle the captured routine's other forms.
The missing forms are unsigned DWORD division by ECX and EBP. The offline
extension reads EDX:EAX, snapshots the divisor, computes the quotient/remainder
and zero-extends the EAX/EDX results. Zero divisors and oversized quotients stop
before outputs are written because delivery of a guest divide exception is
still unimplemented. Undefined arithmetic flags are retained. Other operand
encodings and addresses remain with the earlier compiler or explicit stops.

The first look-ahead proof covered ECX only. Its earlier proposed caller path
was skipped by the actual game; it was not reported as an executed fix. The
newly reached insertion and rehash bodies genuinely contain ECX/EBP division.
Version-1 source is preserved in `unsigned-div32-before-v2/`; v2 contains its own
source snapshots and covers both forms.

`gta-hash-insert-code-v3/receipt.json` prepares 200 captured instructions using
those primitives. There are 124,937 total operations and 287 groups; groups 0
and 39 change, and group 286 is new. The selector already had an admitted page:
its complete 189 bytes match the new capture exactly and that page is reused.
Only 491 additional bytes enter the code windows. Original image/assets,
entry roots, old projected functions and the real backend stay unchanged.

Two preparation failures remain saved. v1 refused the overlapping selector page;
the fix reuses it only after exact byte comparison. v2 detected that PreparePE's
imported instruction entry point still held the old function. v3 explicitly
binds the checked extension to that entry point and verifies the generated
operations; it does not remove the unsupported-instruction assertion.

## Verification and current boundary

`unsigned-div32-qualified-v2/receipt.json` records, at both O1 and O3:
8,237 successful Intel quotient/remainder cases and 32 pre-mutation fault stops
per divisor register, plus rejected encodings/metadata and retained earlier
signed/64-bit forms. For EBP, the fixture feeds that register's value into the
Intel DIV oracle's ECX; it compares the generated source-register mapping and
all remaining CPU fields. This is an instruction proof, not a whole-game oracle.

`hash-insert-qualified-v1/receipt.json` compares the complete original selector
against Intel for all 65,536 WORD inputs, at O1 and O3, with six rejected guard/
stack/control cases per optimization. It checks all 124,952 routing probes per
optimization and compiles all changed groups for ARM64 iOS. Guard scaffolding
is owned fixture code; this is not new actual-core lifecycle qualification.
The entire insertion/rehash algorithm has not been independently oracled.

`gta-hash-insert-startup-v1` is the fresh original-entry run with unchanged
18-billion / four-million post-anchor / 1,485-native / 1,500-process bounds.
It must compare all 31,867 prior handled records. An incremental linker cache
is enabled to reuse compiler output; no speed improvement is claimed yet.
A preflight initially compared the retained 180-record audit with the wrong
ancestor. It rejected before game execution; that attempt is preserved, and
the corrected driver binds the audit to its actual empty-format ancestor.
That run was deliberately interrupted before a final result after a local
profile identified significant target-membership overhead. Its receipt records
`INCOMPLETE` / `KeyboardInterrupt`, and its partial progress/profile remain in
`target-membership-investigation-v1/`. It is not a passed game run.

## Measured hotspot and bounded optimization

The actual startup sample includes substantial time in `jn_prepared_stack_return`.
That path linearly checks a table containing 7,455 return sites. The core also
linearly scans 124,937 code targets for indirect control transfers. These are
membership checks, not game calculations that can be discarded.

`PreparedTargetMembership.h` now supplies binary membership for ordered immutable
tables. Each root process checks ordering once; unordered legacy tables retain
the old linear rule. Mapped-library code tables already require strict ordering
at admission; library return tables record their own ordering. Duplicate entries
remain valid. No executable-page permission, stale-byte guard, stack check,
callback gate, API response or game instruction is removed. The qualified source
is an exact reversible derivation of the retained core, recorded by
`Scripts/jsnow_target_membership.py`.

`target-membership-qualified-v2/receipt.json` records, at O1/O3 under ASan/UBSan:

- 72,620 membership-oracle comparisons for each sorted/unsorted fixture variant.
- 12 actual-root-core cases per variant, including four rejected invalid,
  non-executable or changed-code targets. Those fixture cases cover the root
  core; the separate DLL regression below covers mapped-image behavior.
- 16,882 comparisons against the old linear rule using the actual GTA tables
  per optimization: every return site and adjacent candidate, sampled code
  targets and edge values. These table checks do not execute GTA.
- The existing five-case real-core memory/permission/session regression and
  separate ARM64 iOS compilation.

The initial proof attempt used a nonexistent manifest `imageBase` key and stopped
before compiling. Its v1 receipt is retained. The successful v2 binds the exact
original GTA hash and retained prepared base instead.

`target-membership-images-qualified-v5/receipt.json` also passes the existing
owned EXE/two-DLL regression at O1/O3 with both normal and reversed DLL return
tables. It checks real mapped-image calls/returns/callbacks, serialized worker
cross-image calls, import-tail returns, failure-atomic linking, session isolation
and rejection of non-executable/changed code, invalid returns and unsupported
exports. The actual map admission records ordered/unordered return metadata.
Original fixture executable bytes and instructions remain unchanged. Copied
version-1 C descriptors explicitly zero their later-added TLS tail, retaining
`-Werror`. These are owned fixture results, not a Windows or GTA scene oracle.

Earlier DLL-check attempts are retained: pruned graphics objects had to be
rebuilt from their bound source; old descriptors needed explicit zero tails;
both combined/split fixture descriptor copies needed accounting; and the test
adapter needed to support a copied descriptor used by an existing rejection
case. No compiler warning, runtime guard or existing rejection assertion was
disabled to make these checks pass.

A separate read-only agent review found no concrete lookup defect. It confirmed
the exact frozen-core derivation, all 111 root-proof and 90 mapped-image-proof
artifact hashes, and the actual emitted GTA arrays used by the table oracle.
Automatic DLL/TLS initialization, rollback and unload are not newly exercised
by those proofs. Source inspection shows teardown clears the complete mapped
slot, including its ordering flag; this remains a bounded regression-coverage
gap, rather than a verified new lifecycle result.

`gta-hash-insert-indexed-startup-v1` completed the original-entry run.
It has the same prepared insertion code, real backend and observation limits,
and compares all 31,867 prior handled API records. Only the independently
checked target lookup changes in its runtime; all other compiled core/header
bytes remain the frozen version. It reaches the next actual changed-code stop
at `0x1412e7f98`, after 333 additional native-budget units and four new real
backend calls. The independent four-record audit passes with five altered
controls rejected. Observed native time is 641.898221 seconds, compared with
927.584251 in the prior completed run; host conditions differ, so this is not
a controlled attribution or a gameplay FPS measurement.

The next six-instruction release wrapper is investigated, prepared and checked.
`gta-conditional-unlock-startup-v1` is its fresh original-entry run, with the same
lookup/runtime/backend and limits. See [the next actual boundary](JSNOW-CONDITIONAL-UNLOCK.md).

The ordered remaining gates are completed original initialization, graphics
initialization and a controllable original scene; a complete private package
delivered through Telegram; actual HALLOW/iPhone play/audio/controls/saves; and
separate graphics/FPS/frame-provenance/workload/battery/five-hour heat checks.
None of those milestones is complete in this report.
