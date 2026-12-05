# GTA startup: real bounded semaphore objects

Latest continuation, 6 November: [serialized write-fence qualification and actual next callback-release request](JSNOW-WRITE-BUFFERS.md).
The current original-entry replay resolves FlushProcessWriteBuffers and stops at
GetProcAddress(FreeLibraryWhenCallbackReturns),`0x141816c2a`:14,500,575,529 native
budget /0 interpreted,49 attempts /48 handled,16,035 post-rewrite. The fence body
has not executed in GTA. Original prefix/assets/guards/limits are unchanged.
Next is real callback-instance/module-release lifetime, not an empty export.
The iPhone is already wired over USB; installed HALLOW's cached GTA Telegram
catalog contains199files/202parts,48,861,697,255declared bytes. Catalog read only:
no full game download, cloud integrity check, app install/launch or data change.
No GTA frame, phone gameplay,120FPS or long-session heat qualification. Earlier
source-bound sections below retain their historical results.

Latest continuation: [never-bound wait lifecycle and actual memory-barrier request](JSNOW-THREADPOOL-WAIT.md).
Real wait records retain callback/context and support NULL cancellation, empty
callback wait and close; all binding/timeouts remain unsupported. Actual original
GTA resolves3 wait exports, then requests FlushProcessWriteBuffers at
`0x141816c0c`:14,500,575,524 native-budget /0 interpreted,48 attempts /47 handled,
16,030 post-rewrite. No wait body or worker executed in GTA. Same original prefix,
assets, guards and limits; no game frame or phone/FPS/heat result. Connected
paired iPhone detected read-only; no app installed/launched. Earlier source-bound
results below retain their own boundaries and evidence.

Latest continuation: [never-armed timer lifecycle and next wait request](JSNOW-THREADPOOL-TIMER.md).
Real timer records retain callback/context and support unset query, cancellation,
empty wait and close; deadlines remain unsupported. Actual original GTA resolves
four timer exports, then requests CreateThreadpoolWait at `0x141816bb2`:
14,500,575,509 native-budget /0 interpreted,45 attempts /44 handled,
16,015 post-rewrite. No timer body or worker executed in GTA. Same original
prefix/assets/guards/limits; no game frame, phone run or FPS/heat qualification.
Earlier results below retain their own source/evidence boundaries.

Latest continuation: [stack-guarantee query and actual timer request](JSNOW-STACK-GUARANTEE.md).
The zero-size query is qualified; nonzero emergency reservations remain explicit
stops. Original GTA resolves its address, then requests CreateThreadpoolTimer at
`0x141816b3a`: 14,500,575,489 native-budget /0 interpreted,
41 attempts /40 handled, 15,995 post-rewrite. The function body is not
invoked in GTA. Same original prefix/assets/guards/limits; no frame or phone/FPS/
heat result. Timer worker/callback lifecycle is the next actual requirement.
Earlier observations below retain their original boundaries and sources.

6 November 2026. Continues [the observed semaphore request](JSNOW-BUILTIN-MODULE.md).
Native JSNOW runs on the device's physical processor; Telegram is storage. The
product target remains install/open HALLOW → connect Telegram once → upload and
automatic preparation → Play → synced saves.

In simple terms, a semaphore is a box of tickets. A successful wait takes one
ticket. Release puts tickets back, up to a limit. JSNOW now maintains that real
state, and closing the box invalidates its handle. It does not pretend a ticket
exists when the box is empty or pretend a blocked wait has completed.

## Starting evidence and scope

The preceding original replay, `gta-startup-critical-ex-v1`, stopped at
GetProcAddress(CreateSemaphoreExW), `0x141816afe`: 39 attempted /38 handled calls,
14,500,575,479 native instruction-budget count, zero interpreted, 15,985 after
the unchanged original rewrite entry 14,500,559,494. This establishes an export
lookup, not semaphore creation arguments or a wait pattern.

## Latest original replay

`gta-startup-semaphore-v1/receipt.json` starts at the unchanged original entry
with v11 preparation and the current 37-entry backend. It passes the preceding
boundary and returns the implemented creator's address:

| Observation | Actual result |
|---|---|
| Call 39 | GetProcAddress(CreateSemaphoreExW), `0x141816afe` |
| Exact name | 19 ASCII bytes including NUL at `0x141ba9a08` |
| Actual returned entry | `0x76001200`, LastError 0 preserved |
| Call 40 / final PC | GetProcAddress(SetThreadStackGuarantee), `0x141816b1c` |
| Next exact name | 24 ASCII bytes including NUL at `0x141ba9a20` |
| Next name bytes | `536574546872656164537461636b47756172616e74656500` |
| Next result | Explicit unsupported stop, status 9; RAX/LastError preserved |
| Attempted / handled calls | 40 /39, complete untruncated trace |
| Native instruction-budget count | 14,500,575,484, zero interpreted |
| Original rewrite-entry count | 14,500,559,494, unchanged |
| Post-rewrite count | 15,990; five more than the preceding original run |
| Replay elapsed time | 739.853302433 seconds |
| First-write / short baseline time | 77.751023619 /2.821364574 seconds |

The previous replay took 718.342514016 seconds. Timing varies on this Mac; these
are uncontrolled startup wall times, not a game frame rate or an efficiency claim.
All 41 baseline states/API comparisons and the meaningful original first-write
check still pass. The normal and diagnostic caps, guards, original assets and
prepared program remain unchanged. The native counter includes charged failing
attempts; five additional counted steps are not five game frames.

Final RAX is `0x23c35f2b60d7`, RCX/RBX `0x76000000`, RDX `0x141ba9a20`, RSP
`0x7000ff38`, flags `0x206`. The preceding original XOR uses a process-dependent
encoded function address: differing RAX/parity from another process is not by
itself a translation bug. Its low byte `0xd7` has even parity, consistent with
the captured PF bit; CF/OF/SF/ZF are clear. This is a result/flag consistency
observation, not independent verification of every operand or Windows behavior.
The complete 16-register and readable 264-byte stack snapshot is retained in
`semaphore-result-v1/receipt.json` and the raw replay log. No unsupported opcode
was newly executed before this API stop; static discovery remains incomplete.

`semaphore-result-v1` checks archived/current sources, artifacts, raw JSON,
unchanged original/preparation/prefix/limits and the actual creator address
against the independently parsed qualified module. It preserves the earlier
API control path and explicitly rejects unnamed native invocations that would
need further investigation. No independent local CPU execution is added here.
**GTA has resolved the semaphore export; it has not invoked the creator, wait,
release or close bodies in this trace.** FLS/lock bodies also remain uninvoked.
This is genuine removal of the reached lookup blocker with a component-qualified
implementation behind the address, not complete game initialization or gameplay.

The current source implements a bounded coherent subset before registering its
export. `PreparedWin32.c` adds CreateSemaphoreExW, ReleaseSemaphore,
WaitForSingleObject, WaitForSingleObjectEx and CloseHandle. The builtin module
now has 37 entries; previous entry addresses remain unchanged. The new creator
is `0x76001200`, followed by release/wait/wait-ex/close at 16-byte intervals.
These addresses dispatch compiled native services through the existing checked
ABI. There is no downloaded native code, JIT or original-game patch.

## Implemented behavior

- **Ownership and lifetime:** 32 concurrent unnamed, non-inheritable objects per
  backend/process. Each object retains count, maximum and granted access. A
  monotonic identity produces a new opaque handle after close and record reuse;
  an old handle cannot revive. At 65,535 successful lifetime creations, this
  prototype reports resource exhaustion rather than wrapping identifiers.
  Handles contain no host pointer and are disjoint from other runtime gates.
  This is an owned handle model, not Windows handle-bit compatibility or a
  cryptographic authentication boundary.
- **Creation:** NULL attributes/name and reserved flags 0 only. Signed LONG
  counts require 0 ≤ initial ≤ maximum and maximum > 0. Invalid counts return
  NULL/error 87; real record/identity exhaustion returns NULL/error 8 without
  disturbing existing objects. New creation clears LastError in this model.
  Fifth/sixth Win64 arguments use checked RSP+40/RSP+48 reads, with overflow and
  inaccessible-stack rejection. DWORD/LONG parameters use their low 32 bits.
- **Access:** supported requests are 0, MODIFY_STATE, SYNCHRONIZE, their union,
  and SEMAPHORE_ALL_ACCESS. A missing required right produces the real failure
  return/error 5 without changing object count or the previous-count output.
  Generic-right mapping, named/shared objects, security descriptors, inheritance,
  impersonation and ACL APIs remain unsupported. This is not a full security model.
- **Release:** positive increments, checked against maximum before mutation;
  optional writable LONG output receives the previous count. Zero/negative
  increments fail/error 87; over-release fails/error 298, preserving count and
  output. Unsupported output memory stops before mutation. Successful release
  does not set LastError.
- **Wait:** a positive count permits immediate success and consumes exactly one,
  for any timeout on a non-alertable call. An empty object with timeout 0 returns
  WAIT_TIMEOUT without changing count. An empty object with a nonzero timeout
  stops: no fake signal, invented timeout or unbounded host sleep. Alertable mode
  also stops until APC/scheduling behavior exists. Successful/immediate-timeout
  calls do not set LastError. These APIs currently accept owned semaphores only.
- **Close:** invalidates the live owned handle and frees its record, preserving
  LastError on success. Unknown/interior/stale/foreign handles stop explicitly;
  they are not assumed invalid Windows handles when another object type may be
  unsupported. Session destruction frees its owned state. No shared reference
  counts, duplication, named namespace or concurrent guest scheduling is claimed.

The source uses Microsoft's contracts for
[creation](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createsemaphoreexw),
[release](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-releasesemaphore),
[wait](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject),
[extended wait](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobjectex),
[access rights](https://learn.microsoft.com/en-us/windows/win32/sync/synchronization-object-security-and-access-rights)
and [close/lifetime](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle).
Wine's [authored behavior tests](https://github.com/wine-mirror/wine/blob/master/dlls/kernel32/tests/sync.c)
record clear-on-new-creation behavior for CreateSemaphore. That is related
behavior evidence, not an independent Windows CreateSemaphoreExW run here.
No Wine implementation is copied. Fixed resource bounds and unsupported modes
are explicit prototype policies, not claims about every Windows version.

## Independent component evidence

Evidence root: `ROOT/Reports/local/jsnow-m6-20261105/`.

`semaphore-v1/receipt.json` binds current source, original SDK-built test programs,
generated translation, real runtime, binaries and raw logs. ASan/UBSan and
warnings as errors are enabled.

- Ten PE/backend cases in 20 sessions: current lifecycle success, identical
  program's old missing-export stop, and eight unsupported-request rejections.
  The valid program executes 9,082 native instructions /114 APIs per session,
  zero interpreted. It calls the creator through the returned native entry and
  as a direct import, then exercises actual wait/release/close and failure states.
- A separate real-core-context harness makes 262,230 backend calls in two
  independent sessions. It checks count consumption, DWORD widths, access,
  LONG_MAX/over-release atomicity, read-only-output rejection, stack argument
  overflow/tail rejection, record exhaustion and all remaining handle identities.
  Its 130,992 create/close reuse cycles reach the lifetime identity bound without
  reviving an old handle or changing a retained live object's state.
- Rejected named/security/flag/generic-right calls, stale handles, read-only
  previous-count output, required blocking and alertable waits stop before later
  output. Cross-process handles and backend sharing are rejected; live objects
  in the other session retain their own state.

The existing core classifies rejected indirect native services as ABI (4), while
rejected imported services are UNSUPPORTED (9). Both stop. The checks retain
that known distinction; this work does not claim it is fixed. Component evidence
does not certify a Windows kernel/scheduler, complete loader or GTA gameplay.

## Reproduction and remaining work

Use ROOT and a fresh directory on the sole build/execution lane:

```sh
python3 Scripts/check_jsnow_semaphore.py \
  --decoder Reports/local/jsnow-m6-20261105/gta-startup-stack-v1/decode-pe \
  --prior-run Reports/local/jsnow-m6-20261105/gta-startup-critical-ex-v1 \
  --output Reports/local/jsnow-m6-20261105/semaphore-NEXT
```

Current source qualification refresh: builtin-module-v4, fls-v4, critical-ex-v4,
startup-services-v11, process-heap-v8, pointer-encoding-v6, code-versions-v12 and
entry-homes-v9; observer-v7-module and corrected-stack reference remain unchanged.
The replay driver accepts a source/artifact-bound semaphore receipt, retaining
the same prepared program, original assets, prefix checks and execution guards.

Normal limits remain 64 million instructions/45 seconds. The earlier measured
diagnostic remains 18 billion/1,500 seconds with 100,000 post-entry observation
steps. Instruction-budget counters include charged failing attempts, not
hardware-retired instructions. No ceiling increase, checkpoint, skipped original
check, memory-permission or stale-code bypass is part of this change.

The original export progress is qualified above. Next follow the reached
stack-guarantee request or actual object arguments. A later blocked wait requires real scheduling;
it must not be turned into a false success. Preserve FLS callback/lock-mode stops.
Complete initialization, graphics, real interactive/extended GTA, signed iPhone
delivery and FPS/battery/thermal qualification remain separate open milestones.
Play stays gated for this title; none of those results follows from finding an
export. No phone, Telegram/account, paid-resource or cleanup action occurred.
Nine earlier canonical documents are retained in
`startup-semaphore-documentation-before-v1`; original game/account/upload/save
data and the intended customer flow are unchanged.

## Ranked next compatibility requirements

1. **SetThreadStackGuarantee is the new actual requested export.** Microsoft
   specifies a per-thread/fiber stack-overflow guarantee, including a size query,
   reporting the previous value, nondecreasing requests and a reservation limit.
   JSNOW's current core allocates a fixed 64 KiB stack, marks its pages committed
   read/write and exposes basic TIB stack limits. It has no qualified overflow
   reserve/guard-growth/exception-dispatch model; preparation explicitly records
   exception dispatch as unimplemented. Returning TRUE with only a stored size
   would not establish usable overflow-handler space. The default guarantee,
   actual request size/mode and overflow behavior are not established by this
   lookup. Keep the export unsupported until an honest supported subset qualifies.
2. **Establish stack behavior independently before changing the core.** Inspect
   PE reserve/commit and current thread state; obtain a reference for initial and
   queried guarantee behavior rather than guessing a default. Owned SDK fixtures
   should cover query/previous size, page rounding, nondecrease, reserve exhaustion,
   invalid/read-only pointers and isolated thread state. Any accepted positive
   guarantee must also qualify real overflow handling and preservation of normal
   stack bounds/permissions. Preserve existing entry-home and code guards.
3. **Capture actual native-entry arguments as they are reached.** The present
   observer identifies imported calls and four register arguments. Future calls
   to resolved native entries need qualified name/target identification and
   bounded stack-argument capture before attributing creation flags/counts or
   returned object state. There are no such unnamed calls in this replay; do
   not infer their arguments from the GetProcAddress name.
4. **Extend only reached lifecycle requirements.** Named/security/shared
   semaphores, blocked or alertable waits, FLS callbacks and debug-enabled locks
   still stop. Required blocking needs scheduling/awakening semantics, not a
   false success or a forced missing-feature fallback. Correct indirect-rejection
   classification separately from actual malformed-call detection.
5. **Finish initialization and graphics before gameplay claims.** Then qualify
   real interactive play, extended sessions, signed new-title delivery, iPhone
   deployment, FPS, battery and heat. All remain unachieved for GTA.

The next API contract is
[SetThreadStackGuarantee](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadstackguarantee)
with [Windows stack reservation/commit behavior](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size).
These references do not supply the missing default/actual-call/runtime proof.
No guarantee API, overflow handler or scheduler was implemented in this step.
The new boundary requires that investigation before another success response.

Final ledger: `owned-startup-semaphore-evidence-v1.json`. Earlier ledgers and
receipts remain unchanged; current source qualification is distinguished from
actual function invocation and every downstream gameplay milestone stays false.
