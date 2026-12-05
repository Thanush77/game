# GTA's reached empty-format path — 16 November 2026

This is startup compatibility work toward the invention PDF pages 6/9: native
baked JSNOW, first original interactive Mac scene, private Telegram delivery,
then actual iPhone qualification. No GTA frame or performance result exists.
Evidence is under `Reports/local/jsnow-gta-intake-20261109/`.

## Exact next boundary

`empty-format-investigation-v1.json` binds the completed word-initializer run,
original executable and paired stopped code/data. The changed-code guard stops
at `0x14180e830`. The actual format at `0x1419c2240` begins with NUL; the
40-byte FILE-like object at `0x7000fe60` has flag `0x42`, including string-stream
bit `0x40`. The actual return slot at RSP `0x7000fe38` points to `0x1418036c5`,
the continuation of its already guarded direct caller. These are captured
inputs, not guessed game state. MSVC formatter/locale/errno symbolic names
are inferred from the instructions, not verified debug symbols.

The selected original caller has 65 instructions in three ranges, totaling
246 bytes. It sets up a frame, calls existing locale and errno-like helpers,
takes the string-stream and empty-format branches, optionally clears a bit in
thread data, checks its security cookie and returns zero. The zero result
comes from executing the original instructions, not replacing the function.
Both outcomes of the helper-controlled cleanup flag must be checked.

## Small preparation

`gta-empty-format-code-v1/receipt.json` uses existing instruction emitters.
Only old group 57 changes; new group 284 holds 64 new selected instructions
and three explicit out-of-scope stops. Totals are 124,734 operations, 285 groups,
452 windows and 1,512,880 admitted bytes. Roots, runtime, earlier semantics,
limits, original file/assets, permissions and live expected-byte guards remain.

Actual calls remain the existing real game callees at `0x1417fa93c`,
`0x141804c48` and `0x14180b850`. No fixture response is linked into game execution.
Non-string stream, nonempty format and invalid/null-input branches retain
explicit unsupported coverage boundaries. This is not a full formatter.

## Qualification and original-entry run

`empty-format-qualified-v1/receipt.json` passes both O1 and O3 with ASan/UBSan,
`-Wall -Wextra -Werror`: 128 complete Intel return comparisons and 17 rejection
cases per optimization. Checks cover both cleanup outcomes, complete GPR/XMM
state, flags, MXCSR, FILE/PTD memory and owned stack. The three callee contracts
are explicitly controlled fixture models; this does not qualify real callees.
Only the two known native return-token slots are normalized, not arbitrary
stack pointers. All 124,749 routing probes pass per optimization and the two
affected groups compile for ARM64 iOS. Compilation is not phone deployment.

Rejected paths include missing execute/read/write permission, changed code,
short ranges, budget exhaustion and out-of-scope inputs. The actual stopped
MXCSR was not captured; fixtures use controlled MXCSR inputs. Owned guard/memory
scaffolding is not additional real-core lifecycle evidence. Fixture helpers
are absent from the actual game build.

`gta-empty-format-startup-v1/receipt.json` completed its fresh original-entry
run in 821.195976 measured seconds after a 742.710186-second host link.
The build began with the host reporting 3% battery; a later observation showed
AC charging. It passed the formatter path and reached the changed-code guard
at `0x1412e5608`: 14,504,088,569 native-budget units, 31,867 API dispatches and
31,864 handled trace records. This adds 5,609 units and 180 dispatches. All
31,684 earlier handled records compare. The same 18-billion total unit,
four-million post-anchor, 1,485-second native and 1,500-second process bounds
remain; there is no interpreter, trace truncation or observation-wall stop.
No original work was skipped and no checkpoint restored. Actual game helpers
were used and fixture-only sources are absent from the game build commands.

Three paired post-stop read ranges charge 24,576 bytes in total. Their closure
retains unchanged public CPU/result/snapshot and no guest resumption.
`empty-format-checkpoint-comparison-v1.json` compares 37 common scalar views and
four available vector views. Raw stack differences remain visible; this does
not establish whole-Windows equivalence or full stack equality.

The generic retained tail auditor fails closed in
`empty-format-api-tail-qualified-v1.json`: it lacks explicit contracts for
GetLastError, FlsGetValue and SetLastError in this newly added tail. These APIs
already appear in historical startup and are implemented in the frozen runtime;
this is an audit-coverage gap, not a newly implemented service. Its failed receipt remains unchanged. The new separate
`empty-format-api-tail-qualified-v2.json` successfully audits all 180 records
and rejects 23 altered controls. It reconstructs the earlier FLS allocation and
set, binds the observed GetProcAddress-derived FLS target and checks 32
GetLastError/FlsGetValue/SetLastError triplets. The other 84 records compose the
retained contract model without changing its globals or source. Controlled
nonzero DWORD and callback-free slot reuse/free tests are owned model tests,
not extra observed game calls. No runtime or API service changes.

API contracts use Microsoft
[FlsGetValue](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsgetvalue),
[GetLastError](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-getlasterror)
and [SetLastError](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setlasterror).
FLS success clearing last error and void SetLastError preserving RAX are
explicitly retained JSNOW policies, not general Windows guarantees. This does
not qualify general fiber scheduling or re-audit every historical API.

The next routine conditionally enters an already initialized critical section.
Its actual input/caller/import binding is documented in
[the conditional-lock investigation](JSNOW-CONDITIONAL-LOCK.md).

Complete initialization, graphics, interactive GTA, a complete playable
private package, phone deployment and requested 120 FPS / <=10% phone work /
five-hour battery and heat goals remain unverified.
