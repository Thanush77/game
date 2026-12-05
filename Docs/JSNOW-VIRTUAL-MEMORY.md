# GTA's next virtual-memory requirement

11 November update: the actual allocation consumer's BSR r64/IDIV r32 candidates
now have [qualified lowering and a guarded continuation](JSNOW-CONSUMER-ARITHMETIC.md).
The completed VM results below remain historical evidence; no older receipt is
rewritten to use the new compiler hash. The pre-arithmetic compiler snapshot
resolves those historical source hashes. Original gameplay remains unverified.

10 November 2026. The bounded data-memory layer below is implemented and
independently checked. The original-entry replay passes the actual allocation
and protection calls; this is not completed GTA startup, gameplay or a phone result.

## Actual original-game result

`Reports/local/jsnow-gta-intake-20261109/virtual-memory-evidence-v1.json`
seals the six completed implementation/preparation/replay/analysis/regression
records after rechecking their artifacts and current source hashes. All build,
native-run and phone lanes are released. Wall times here are diagnostics, not
an FPS or comparative-throughput benchmark.

`gta-vm-wrapper-startup-v1` completes in676.253454 seconds from the original entry
at the unchanged bounds:14,500,593,655native-budget units,229 dispatches and226
handled backend records. All223earlier records/34representative states compare;
record 224(the earlier critical-section initialization) is also unchanged.
Relative to the preceding v2initializer run this is35more units and two actual
API calls. There is no interpreter, wall-limit or trace truncation.

Actual record 225at 0x1412e9c6b calls VirtualAlloc(NULL,0x1d201000,0x3000,4),
returning guest 0x3000000000. Record 226at 0x1412e9c8d successfully protects
0x301d200000/4096 bytes as NOACCESS, returning old protection 4 through the actual
guest stack output. LastError remains0. Post-stop queries identify488,636,416RW
data bytes plus the4 KiB NOACCESS tail; sampled first/last legal32 bytes are zero
and a checked tail read rejects. These are actual contents at the stop, not an
independent initial-content oracle. CPU/result/snapshot remain unchanged during
post-stop observation. No original game file or asset is patched.

`vm-startup-investigation-v1.json` binds raw native output, source/preparation/
VM qualification, the actual calls and page state, with eight altered-evidence
rejections. The new CODE_CHANGED boundary is0x1412e5118: an original allocation-
consumer routine whose live bytes are captured. This passes a real startup
dependency; it does not complete initialization or establish any game frame.

The next actual consumer's512-byte observed prefix is prepared separately in
`gta-vm-consumer-code-v1`, within the unchanged total window budget:
56 windows/64,996 bytes/6,790 instructions. Its original branch/callee code contains
explicit BSR r64 and IDIV r32stops; neither instruction is yet proven executed in
an original-entry run. Qualify those candidate requirements before treating
this preparation as an executable continuation. The first preparer attempt
assumed a duplicated manifest field; it stopped before producing output and
was corrected to check the exact capture's bound manifest digest.

## Implemented subset and qualification

`Reports/local/jsnow-gta-intake-20261109/virtual-memory-v4/receipt.json` seals
the new runtime, fixtures, commands and outputs. The four changed runtime files
were copied and hashed in `virtual-memory-before-v1` before editing, bound to
the previous original GTA receipt. The public `JNPreparedCPU` layout is unchanged.

The process owns at most 64 data reservations and 1 GiB aggregate reserved bytes
in guest range `[0x3000000000,0x3400000000)`. These are prototype capacity bounds,
not physical memory, throughput or phone-power results. Automatic reservations
are 64 KiB aligned; explicit reservation addresses round to that granularity,
and commit ranges round to 4 KiB guest pages. Guest addresses never expose host
pointers. Anonymous private host backing is initially zero without an eager
large fill; host pages remain RW and all guest permissions are checked in the
shared core before pointer access. No native executable mapping is created.

Supported: data RESERVE, COMMIT or both with NOACCESS/READONLY/READWRITE,
same-protection recommit preserving existing bytes, query/protection changes,
and whole-reservation MEM_RELEASE. Invalid sizes/ranges/overlap and resource
limits fail explicitly. Host mapping failure releases temporary metadata and
does not consume a guest allocation slot. Root and guest workers share the same
map; the last session releases its host mappings. Backend worker reservations
may not overlap this namespace. Released guest ranges cannot fall through to a
backend memory provider.

Decommit, write-watch, executable allocation, placeholders and recommitting an
already committed page with a different protection remain explicit unsupported
service stops. No success response is fabricated for these requests. Other
unknown query regions retain their previous stop behavior. Fixed-image exact
section bounds, heap bounds and stale-code guards remain in force.

Measured qualification:

- Six source-built Windows SDK fixtures use actual imported APIs: 27 calls and
  normal exit for the successful case; protected-page reads/writes, a reserved
  page read, write-watch and decommit all stop as expected. The exact
  488,640,512-byte request is made, with sampled initial zeros, adjacent-byte
  preservation, real query/protection changes and whole release. These are
  independent documented-behavior assertions, not a Windows execution oracle.
- 42 core cases at O1 and O3 under ASan/UBSan cover the exact large size,
  overflow, overlap, bounded exhaustion, injected mmap failure, reservation/
  commitment, atomic rejection, independent 4 KiB subpages, workers, root-before-
  worker teardown, session isolation, freed-range access and complete cleanup.
- All five existing permission/stale-code regression cases pass.
- `vm-regressions-v2` rebuilds seven older service/query consumers against both
  the frozen pre-change runtime and current runtime; their actual results match
  exactly. Direct heap checks also match: two sessions and 1,103 backend calls,
  size bounds, zero extension, failure preservation, LastError, exhaustion and
  isolation. One broad historical services fixture already stops at
  GetProcAddress in both versions (44 calls, rather than its older 71-call
  successful run). This existing mismatch remains visible; it is not a fully
  passing broad Windows-service fixture. Six other old cases retain their
  rejected behavior. Failed `vm-regressions-v1` preserves the initial discovery.
- The actual core, Win32 backend and owned fixture compile for ARM64 iOS. This
  is a partial archive, not a signed app, live 16 KiB-page phone run or game result.
  No host subpage mprotect/unmap operation is used for guest protection changes.

Failed checker attempts v1–v3 are preserved. They concern an assumed fault-target
field, an in-memory manifest's integer keys and the checker-only reuse admission
check. The runtime did not change between those attempts. v4 reuses only two
sealed byte-identical native fixture binaries after verifying source, PE,
generated-program and binary hashes; all other builds are fresh.

The implementation follows Microsoft's [VirtualAlloc](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc),
[VirtualFree](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree),
[VirtualQuery](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualquery)
and [VirtualProtect](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect)
contracts within the stated subset. Host mappings use Apple's documented
[anonymous mapping interface](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/mmap.2.html).

`gta-vm-wrapper-code-v1` adds the actual captured 4 KiB wrapper, retaining
55 windows/64,484 bytes and 6,739 partial instructions. Only one previously
uncovered stop operation is replaced; all prior admitted operations, original
binary assets, guarded roots and 2,825 proven projected function bodies remain
exact. No unsupported instruction remains inside the added wrapper.
`gta-vm-wrapper-startup-v1` completes with the original entry, CPU profile and
18b/1485-second bounds. Its actual result is recorded above; the lane is released.

## Evidence and the exact boundary

The original initializer now enters `0x1412de060`, initializes an original
object and its critical section, then calls `0x1412e9c30`. The actual stop there
is CODE_CHANGED: its old uncovered instruction byte is rejected. No VirtualAlloc
call has executed in this capture, and no allocation has been performed.

`Reports/local/jsnow-gta-intake-20261109/initializer-memory-boundary-v1.json`
binds the native output, source closure, 224 API records, eight negative controls,
final general registers/defined flags, eight stack words and the original
pointer installed at the object start. It does not qualify the pointer's C++
type or the complete object contents. The new critical-section call at
`0x1412de0f3` uses address `0x141f1b498`, spin input 1000, returns 1 and updates
the actual 40-byte object. SpinCount zero agrees with the declared one-processor
guest and Microsoft's documented [single-processor behavior](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionandspincount).
The opaque Windows object representation itself is JSNOW's qualified model,
not a guarantee that every Windows version uses those exact bytes.

The next wrapper's 4 KiB live bytes and the actual input registers establish
this **derived candidate**, not an observed API invocation:

| Operation | Derived input |
|---|---|
| VirtualAlloc address | NULL |
| Size | `0x1d201000` = 488,640,512 bytes |
| Allocation type | `0x3000`: MEM_RESERVE plus MEM_COMMIT |
| Protection | `0x4`: PAGE_READWRITE |
| Following VirtualProtect, if allocation succeeds | Last 4 KiB at allocation + `0x1d200000`, PAGE_NOACCESS |

The wrapper rounds the incoming `0x1d200000` size to 4 KiB and adds a trailing
page. Its captured DL input is zero, so the conditional MEM_WRITE_WATCH bit is
clear. Exact captured relative IAT calls identify VirtualAlloc and VirtualProtect.
The successful-allocation branch and protection result have not executed.
Keep these facts separate from the measured earlier constructor/lock call.

## Original implementation contract

This contract was written before the implementation above. The bounded subset
and remaining explicit stops are stated in the current qualification section.

The pre-change core tracks image, stack and thread pages. The Windows backend's
4 MiB process heap is a separate model. Neither is a suitable substitute for this
large virtual allocation. Returning a pointer without real checked backing,
or returning TRUE for protection without enforcing it, would be incorrect.

Add a process-owned virtual-memory map shared by the root and guest workers:

1. Maintain guest allocation boundaries, reserved/committed state, allocation
   protection and current protection per 4 KiB guest page. Return guest addresses,
   never host pointers. Choose a bounded disjoint guest arena after checking
   image/stack/thread/heap/module address ranges and maximum application address.
   Proposed allocation counts/byte limits are implementation decisions to
   qualify; no new numeric capacity is advertised yet.
2. Use private anonymous host backing, with lazy physical commitment where the
   platform supports it. Do not eagerly fill hundreds of megabytes merely to
   return an address. Windows guarantees initial zero contents and may defer
   physical pages until access; [VirtualAlloc's documented reservation and
   commitment rules](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc)
   define the guest contract. Actual RAM and all JSNOW work still count as
   device use; this is not a 10% power result.
3. Resolve every guest load/store through the same committed-state and
   permission checks. Reserved pages and the NOACCESS tail must fail before a
   host access. Preserve exact original-image sections, existing heap bounds,
   per-thread permissions and stale-code checks.
4. Make VirtualQuery and VirtualProtect use that same map. Validate an entire
   protection range before mutation; cross-allocation/reserved/overflow ranges
   fail atomically. Return the correct previous protection and write it only
   through a valid guest output pointer. The actual wrapper needs READWRITE and
   NOACCESS data pages; it does not justify native writable-executable memory.
5. Establish commit/recommit/decommit/release lifetime semantics before adding
   success paths. If VirtualFree is not in the first qualified subset, keep it
   explicitly unsupported. Shared guest workers must see the same allocation
   and permission changes under the existing execution lease.
6. Preserve 4 KiB guest-page behavior on hosts with larger physical pages. Do not
   pass an unaligned 4 KiB subrange to host mprotect and assume it works on iOS.
   Guest access checks and host backing management have distinct roles. Releasing
   or zeroing a subpage must not corrupt an adjacent live guest page.
7. Handle invalid arguments, overlap, overflow, unsupported flags and actual
   backing exhaustion with explicit Windows-style failure/error reporting.
   Do not fall back to a success-only allocation or patch GTA's failure branch.
   Any dynamically written executable content still requires the legitimate
   prepared-code/byte-guard path; this data allocator does not introduce JIT.

The host backing policy and shared lifetime integration required independent
qualification; current results and larger-host-page limitations are stated above.
The captured wrapper alone does not establish correctness; it identifies the
concrete consumer.

## Ranked next compatibility requirements

Instruction descriptions were cross-checked with Intel's
[Volume 2A instruction reference, BSR and IDIV](https://cdrdv2-public.intel.com/812383/253666-sdm-vol-2a.pdf).
This establishes the specification to test; it does not supply an independent
execution oracle for these new JSNOW candidate implementations.

1. **The reached original consumer at 0x1412e5118.** The512-byte observed prefix
   is prepared without changing earlier admitted instructions. Actual incoming
   RCX/RDX/R8/R9 are0x141f19190/0x3000000000/0x1d200000/0x7000fe01. Its captured
   code records the allocation and sets up an internal block inventory. R9B = 1
   and the positive size select a direct call to0x1412e5224. This is a literal
   candidate path from captured bytes and arguments, not observed execution of
   the new function. No API failure or incorrect VM state has been demonstrated.
2. **IDIV ECX (`f7f9`) at 0x1412e5251**, inside that called helper. Windows x64
   signed division uses the full signed EDX:EAX dividend and signed32-bit
   divisor, returns quotient/remainder in EAX/EDX, and faults for zero or an
   unrepresentable quotient. The captured loop resets EAX to 16304, sign-extends
   it with CDQ and derives divisors 16 through 128 in steps of 16. JSNOW currently
   emits an explicit unsupported stop for IDIV r32; its qualified unsigned64-bit
   DIV implementation does not substitute for it. The smallest next change is
   a checked register 32-bit signed divide, with quotient-range checking before
   state publication, zero-extension of written DWORD registers, preserved
   non-destination state, and explicit pre-mutation stops until guest #DE delivery
   exists. Independently compare valid and fault cases to Intel hardware at
   multiple optimization levels, including negative dividends/divisors, upper
   register bits, boundaries and overflow; do not compare undefined arithmetic
   flags as if architecturally fixed. Use an owned PE and retain unsupported
   prefixes/widths/forms. These instructions are not yet observed executing in
   the original-entry trace.
3. **BSR RAX,RBX (`480fbdc3`) at 0x1412e51b1**, later in the consumer after its
   called helper and existing prepared memory-clear routine. It selects a block
   bucket by the most-significant set bit. The present partial compiler has an
   explicit unsupported BSR stop. Qualify the required 64-bit register form
   against Intel hardware, with zero, every bit position, mixed-bit values,
   aliased registers and defined ZF/unaffected-state behavior. The zero-input
   destination and other arithmetic flags are architecturally undefined; state
   choices there must be stated and must not become a false whole-CPU oracle.
   Add the smallest supported form and a source-built owned PE, preserving
   explicit rejection of unqualified prefixes/forms. This is a candidate
   requirement, not a claim the original game has already reached BSR.

Only after independently qualifying those instructions and the new call context
should another original-entry run claim passage of this consumer. Then inspect
the next actual code/module/service boundary. Do not speculate a long list of
Windows APIs, raise instruction limits, or enable Play from this preparation.
No first scene, graphics initialization, gameplay, phone deployment or
performance/thermal milestone follows from the memory result.

## Qualification and next original run

- [x] Prepare the exact captured wrapper with all existing guarded translations
  and original binary assets preserved. Keep the existing preparation bounds.
- [x] Add a small source-built Windows fixture that calls the actual imported
  VirtualAlloc/VirtualQuery/VirtualProtect functions. Compare defined Windows
  results, page-state/zero-content behavior and explicit rejected cases, rather
  than only testing internal helpers against themselves.
- [x] Test small allocations and the exact 488,640,512-byte request; touch only
  selected committed pages, including the first and last legal data pages.
  Check reserve/commit, alignment, independent allocations, byte preservation,
  zero initialization, overflow/overlap and resource-failure behavior.
- [x] Verify the trailing 4 KiB NOACCESS read/write stop, unchanged neighbor pages,
  invalid output pointers, cross-page/atomic protection rejection and subsequent
  valid restoration. Test shared guest worker visibility and session isolation.
- [x] Re-run the original-function phase regression in the new replay builder:
  20 cases/377 actual function calls/seven expected access rejections retain
  independent CPU state/count expectations. The new query/protect fixtures,
  five existing code guards and partial ARM64 compilation are complete. Further
  reached query/heap changes require their appropriate regressions. These
  fixtures and compiles do not demonstrate GTA.
- [x] Re-run original GTA from its entry at the unchanged 18b-instruction/
  1485-second native bounds, comparing the 224 actual prior records and states.
  Confirm the actual allocation arguments, real zeroed backing, guard protection
  and subsequent original caller behavior before claiming the boundary passed.
- [ ] Continue reached original code/modules/resources to the first original
  GTA scene on Mac. Only then proceed to qualified private prepared-package
  delivery and the signed HALLOW iPhone test.

GTA gameplay, graphics initialization, iPhone GTA, maximum-quality 120FPS,
whole-app 10% chip use and five-to-six-hour thermal behavior remain unverified.
No iPhone connection is required for the next instruction-qualification work.
