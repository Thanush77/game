# JSNOW processor-query compatibility

Follow-up: [the real bounded filesystem/link adapter](JSNOW-TELEGRAM-FILESYSTEM.md)
now qualifies independently. A fresh original replay is running; the last actual
original boundary remains the lookup below until its receipt finishes. The
ranked requirements here record the54-export predecessor, not missing state
in the new55-export component. Live Telegram/provider/Play integration remains open.

7 November 2026. GTA is asking which Windows functions are available, like
checking the tools in a toolbox. Finding a tool is different from using it.
These changes make two real tools available; they do not add processors or
render a game frame.

The startup input is the cached original GTA5.exe described in
[the startup report](JSNOW-OWNED-STARTUP.md). These Mac runs do not fetch the
current Telegram upload or start gameplay through HALLOW. The saved phone
catalog declares the same executable length, but its contents have not been
matched to that input by a fresh checksum.

## Actual requests and independently checked behavior

The original replay `gta-callback-startup-v1` resolved the callback-release
function, then requested GetCurrentProcessorNumber. Its unsupported lookup was
at0x141816c48. The subsequent `gta-processor-startup-v2` returned a real callable
entry0x76001340 and advanced to GetLogicalProcessorInformation at0x141816c66.
This is a concrete new resolved lookup. GTA did not call the processor-number
body in that observed prefix.

GetCurrentProcessorNumber returns0, the index of JSNOW's existing sole virtual
processor. Zero here means processor number zero, not zero phone CPU usage.
The return is a DWORD, with the high half of RAX cleared. Other registers,
flags and each thread's LastError are preserved. Three real serialized guest
workers and the main thread see the same virtual processor. Their Windows
thread identities and private state remain separate.

GetLogicalProcessorInformation describes that same model with three Windows
x64 records: one core, one NUMA node and one package, each with processor mask1.
Each SDK record is32bytes, so the required buffer is96bytes. The implementation
does not invent physical cache descriptors, host speed or parallel execution.

A short buffer receives the required length and ERROR_INSUFFICIENT_BUFFER122,
with a FALSE result and no partial record copy. A sufficiently large valid
buffer receives the real records and TRUE, preserving LastError. Unsupported
invalid/read-only/overflowing/overlapping output ranges stop explicitly before
partial copy; they do not receive fabricated successful results.

The callable mapped kernel32 exports are now53/0x1340 for the processor-number
query and54/0x1350 for topology. LLVM independently confirms that all preceding
export names, ordinals and RVAs remain unchanged. No general ordinal resolver,
worker service access or hardware-affinity policy was relaxed.

Microsoft defines the
[processor-number return](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getcurrentprocessornumber),
[topology query](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getlogicalprocessorinformation)
and [record layout](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-system_logical_processor_information).
These contracts establish the component semantics; they do not establish
whole-title Windows equivalence or performance.

## Evidence and limits

All paths below are under `Reports/local/jsnow-m6-20261107/`.

| Evidence | What it establishes |
|---|---|
| processor-number-v1/receipt.json | Preserved failed fixture: it incorrectly expected builtin ordinal lookup support. |
| processor-number-v2/receipt.json | Actual SDK import and named/native calls, main/three workers, state preservation, rejected foreign/unaligned entry, earlier52 exports unchanged. |
| processor-topology-v1/receipt.json | Actual SDK layout and import/native calls, all96 short-buffer capacities, exact copy/canaries, unaligned and large-capacity requests, invalid/read-only/alias/foreign rejection, earlier53 exports unchanged. |
| gta-processor-startup-v2/receipt.json | Original-entry execution resolves the real processor-number export, then stops at the topology lookup:14,500,575,539native-budget counts,51attempted/50handled APIs. |
| gta-topology-startup-v1/receipt.json | Original-entry execution resolves the real topology export, then stops at CreateSymbolicLinkW lookup:14,500,575,544native-budget counts,52attempted/51handled APIs. |
| processor-original-transition-v1.json | All pre-final deep samples equal; captured clock/secret-derived API differences checked against guarded original arithmetic; every other compared API field equal. |
| topology-original-transition-v1.json | Same34 pre-final deep samples; clock/secret arithmetic and every other first50 API field agree, one actual newly resolved lookup. |
| processor-replay-partial-assessment-v1.json | Explains the earlier lid-close interruption and corrects its derived post-entry count to null without changing the raw receipt. |

The component checks use O1/O3 ASan/UBSan and warnings as errors. Actual code
also compiles for ARM64 iOS, which is separate from a signed app or phone run.
The original replay uses optimized unsanitized code with independently qualified
guards/functions, unchanged18b/1500s caps and full recorded64m/first-write
regression comparison. It starts from the original entry every time. Sealed
unchanged native translation objects may be reused; guest state is not restored
and original guest instructions are not skipped.

The topology original replay finished with the same limits. Its topology lookup
returns0x76001350; the next stop is0x141816c84. The additional five charged
instruction counts include the next failed call. The evidence is a newly resolved
lookup, not merely a larger counter. No processor-query body ran in this trace.
No full initialization, graphics, interactive gameplay, iPhone deployment,120FPS or
long-session heat result follows from the component checks or lookup counts.

## Current state and ranked next work

The stopped original bytes are ff15aad80b00: a real indirect call to the imported
GetProcAddress entry. RCX=0x76000000 is the modeled kernel32 handle;
RDX=0x141ba9b48 points to the captured ASCII CreateSymbolicLinkW name. RSP is
0x7000ff38, with the actual call return0x141816c8a in its stack snapshot.
RAX contains the previous pointer XOR-encoded with the original security cookie;
the transition analysis checks that arithmetic. This is a stopped function
discovery sequence, not a repeated wait or a call creating a link. R8/R9 are
not extra GetProcAddress parameters. No actual link path or link flags are known.

1. **Coherent Windows filesystem and symbolic-link state.** This is the next
   actual missing service name. Windows CreateSymbolicLinkW creates a real link
   from two UTF-16 paths and flags; later file/directory operations must see it.
   The current native C backend has no connected guest file namespace or link
   lifecycle. The older Swift path mapper/Telegram range reader belongs to a
   separate execution path; it is not automatically connected to this backend.
   Smallest correct next work: a bounded owner-supplied guest namespace with
   contained path resolution, actual link creation/lookup/removal and coherent
   read-only game versus writable save state. Qualify an owned SDK executable
   against actual shared state, including relative/absolute file/directory
   links, collisions, bad flags/pointers, loops, containment and cancellation.
   Preserve unsupported modes explicitly. Then add the real callable adapter.
   Returning invented NULL, success, or a fixed permission error merely to pass
   this lookup would not establish Windows behavior. Microsoft's
   [API contract](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createsymboliclinkw)
   and [path-resolution examples](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-symbolic-links)
   define the required operations; actual title paths and process/volume policy
   remain unobserved. Implementation of this next adapter is withheld until
   that shared state and its behavior are established.
2. **Continue actual title startup after that supported service.** The current
   preparation contains47 explicit static unsupported records; they are not47
   executed errors. Later literal names are candidates, not reached blockers.
   Observe actual calls/instructions/state before implementing more coverage.
   Full Windows-equivalent execution and native Windows admission of this exact
   input remain unproved by sampled traces or owned fixtures.
3. **Bind execution to the real HALLOW Telegram upload.** Read the actual owned
   executable through authenticated TDLib, compare content hashes, then connect
   that inventory/provider to the new backend with bounded temporary state and
   real save recovery. The cached catalog's matching filename/length is not
   byte identity, cloud integrity or a completed Play path. The present diagnostic
   still uses embedded original image data from the saved local executable.
4. **Qualify full initialization, graphics and gameplay before device targets.**
   A compiled ARM64 archive or resolved export does not establish any of these.
   A meaningful signed title test must precede original-game iPhone deployment,
   120FPS/max-settings and long-session battery/thermal qualification.

No new export or runtime behavior is added for the unknown link requirement.
Original executable/assets, checked memory permissions, stale-code stops and
explicit missing-service reporting remain intact. No phone or live Telegram
action was needed for this investigation. The sole build/execution lane is free.
