# GTA startup: the reached locked memory add

10 November 2026 (IST). Actual GTA startup passes the Windows1252 best-fit
conversion, then stops at original address `0x1418104c7`. The captured bytes
begin `F0 0F C1 01`: LOCK XADD dword [RCX], EAX. RCX is `0x141e7da80`, and EAX
contains `FFFFFFFF`. GTA has just entered its critical section and is using a
locked integer operation on original image data. The old instruction emitter
explicitly rejects XADD; this is not an inferred missing Windows API.

In simple terms, GTA asks: “add this number, and give me the old number back
without another thread getting between those actions.” JSNOW now implements
that exact request using a native atomic operation. It still runs on physical
Mac/iPhone processing; it does not replace hardware or establish the power goal.

## Smallest admitted instruction

`PrepareInstructions.py` admits only the actual four-byte encoding. It requires
a naturally aligned four-byte operand within the private image, stack or heap.
Both read and write access/object bounds must succeed, and their checked host
pointers must agree and be aligned. A sequentially consistent native atomic
fetch-add publishes the sum; EAX receives the old value with correct zero
extension. Existing ADD helpers calculate CF/PF/AF/ZF/SF/OF; other CPU state
stays unchanged. No original bytes, stale-code guards or permissions change.

Other XADD encodings, byte/word/qword/register forms, extra prefixes, unaligned
x86 atomics and external shared/backend mappings remain explicit requirements.
This subset does not claim a complete x86 multiprocessor memory model.

## Independent qualification

`locked-xadd-v1/receipt.json` binds the actual capture, unchanged earlier sources
and sealed pre-change compiler. The Intel oracle executes real LOCK XADD for
512 edge/random input pairs and captures actual flags before/after. The emitted
JSNOW body is checked through the real PreparedPE memory core at ASan/UBSan O1
and O3: 1,536 full-CPU/memory comparisons per build across stack, stack-tail and
writable image locations, plus ten rejected addresses. Results include wrap,
signed overflow, zero, parity, auxiliary carry and upper-EAX clearing. Neighbor
bytes, all unrelated registers/flags and rejected outputs remain intact.

Eighteen other encodings/prefix variants reject during preparation. Four
source-built original fixture PEs exercise actual dispatch: normal execution
exits with the expected value; null, unaligned and external pointers stop with
explicit unsupported status before the guest ExitProcess call. Retained core
guards pass. The emitted body compiles for ARM64 iOS; no phone execution follows.
The instruction contract follows [Intel's instruction reference](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html).

## Original preparation and next run

`gta-locked-xadd-code-v1` keeps all 55 acknowledged execution windows and every
other old instruction unchanged. It admits the reached operation and discovers
11 additional instructions within those same windows. Total partial discovery
is 4,629 instructions; unrelated static unsupported stops remain. The 2,825
independently qualified state-projection functions are inherited byte-identically;
other generated functions retain full CPU state copies. Original binary assets,
live execute/byte guards and checked return targets are retained.

An initial script preflight referenced the older return-check freeze directory;
it rejected before creating an output or running the game. Correcting that
preflight path does not change runtime semantics or prior evidence.

`gta-locked-xadd-startup-v1` now completes in 710.551 seconds at
14,500,590,127 native-budget units / 147 dispatches / 143 backend records.
It passes this exact instruction and LeaveCriticalSection, then stops at
`GetModuleFileNameA`, original caller `0x14180901e`. The actual request is
NULL module, writable guest buffer `0x142f764f0`, capacity 260. This asks for
the program's own Windows path; a physical Mac path must not be substituted.

`locked-xadd-transition-v1.json` verifies all earlier backend records and
representative states, the original byte guard and unchanged limits. It rejects
five deliberately changed evidence cases. Relative to the prior run, the
advance is 30 native-budget units and two dispatches, with one additional
observed backend call. An unaccepted import produces no backend record; the
next missing function is verified against the actual static IAT metadata.
No original entry, checkpoint, code or budget was skipped/changed.

The smallest next requirement is an explicitly configured primary-module path
and correct `GetModuleFileNameA` copy/truncation behavior. See
[the module-path implementation](JSNOW-MODULE-FILENAME.md).

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.
No completed initialization, graphics, gameplay, complete bake/private upload,
phone deployment, max-quality/120FPS/~10% power or five-hour thermal result is
established. The [original asset path](JSNOW-GTA-ASSET-DECODE.md) and base-archive
intake are separate scene dependencies.
