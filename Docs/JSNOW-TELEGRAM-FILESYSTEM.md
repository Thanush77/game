# JSNOW guest files and actual symbolic links

Current November7 continuation: [DLL search](JSNOW-DLL-SEARCH.md) now qualifies
and the original setter name lookup passes. Latest actual stop is
GetProcAddress(EnumSystemLocalesEx),0x141816cc0,54attempts/53handled. No setter
body/full title init/frame/phone/FPS/heat result. The filesystem evidence below
retains its original source-bound result; see [the next locale work](JSNOW-LOCALE-PLAN.md).

7 November 2026. The reached GTA startup lookup is CreateSymbolicLinkW. A link
is like a sign pointing to another file. Returning success is useful only if
the runtime actually creates the sign and later follows it to the right bytes.

That state now exists in the native backend. This is compatibility work on the
Mac, not playable GTA, Telegram-side execution or an iPhone performance result.
The product remains native JSNOW with Telegram permanent storage and only
necessary local working state, under [the current product flow](HALLOW-PRODUCT-FLOW.md).

## Implemented behavior

`PreparedFiles.h/.inc` implement a process-owned logical namespace. The original
file catalog supplies immutable paths, file indexes and lengths before sealing.
Directories can be read-only or writable. Native reads resolve links to a file
index/offset/length and call an owner-supplied provider. This matches the shape
of HALLOW's existing TDLib range-fetch interface; that live connection is not
yet attached to this backend.

The namespace contains metadata rather than game assets. A read uses a temporary
buffer of at most8MiB and copies it to the caller only after exact provider
success. A missing provider, failed read or cancellation is explicit; partial
provider data is not returned as a successful read. No host filename or OS
symbolic link is used, and no original game asset is modified.

Real symbolic-link entries retain their target and file/directory type. Absolute
and relative targets resolve through shared state; directory aliases work for
later path components. Creating through an alias checks the real parent, so a
read-only game directory cannot be bypassed with another name. Removing a link
leaves its target intact. Dangling links are distinct from missing entries;
cycles stop after a bounded resolution count.

The first supported namespace is ASCII DOS C: paths shorter than260bytes,
with at most2048total nodes including directories/root. Case-insensitive catalog
collisions are rejected. Unsupported Unicode/UNC/device/drive-relative forms,
reserved names, ambiguous trailing dot/space and over-limit paths remain stops.
This is not full NTFS, arbitrary Windows path compatibility or a complete file
handle/ReadFile/WriteFile implementation. File contents and save-file writes are
not stored by this metadata component.

The Windows API now decodes checked UTF-16 guest arguments into that admitted
path subset, creates real shared link state, returns its BOOLEAN result and
sets LastError for modeled failures. Unknown pointer/encoding/mode/foreign
process inputs stop instead of manufacturing a response. Success preserves
LastError, registers and flags apart from the return register. Only the main
guest backend admits this service; the worker allowlist is unchanged.

Default diagnostic state is an empty private writable C: volume with permission
to create guest links. This is guest policy, granting no physical OS privilege.
An owner may install a sealed catalog/provider before the first guest API call;
ownership transfer prevents another process from claiming the same namespace.
Explicit unprivileged/developer-mode policy cases are separately checked.
The callable kernel32 entry is ordinal55/RVA0x1360 (address0x76001360); earlier
54names/ordinals/RVAs are unchanged.

Microsoft's [API contract](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createsymboliclinkw)
and [link-resolution examples](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-symbolic-links)
guide these operations. Owned fixtures are not an independent native-Windows
execution oracle. Actual title link paths/flags remain unknown until reached;
the current original stop is discovery of the function name.

## Checked evidence

Paths are under `Reports/local/jsnow-m6-20261107/`.

- `filesystem-core-v1/receipt.json`: first source-bound namespace qualification.
  Later ownership additions are qualified by the complete current proof below.
- `symbolic-links-v1/intake-failure.json`: a mistyped decoder path failed before
  building. `symbolic-links-v2/receipt.json` retains a subsequent old-decoder
  protocol mismatch. Neither is a successful API qualification. The check now
  requires the exact decoder hash used by the qualified predecessor.
- `symbolic-links-v3/receipt.json`: current O1/O3 ASan/UBSan/Werror namespace and
  actual SDK Windows API cases. Imported and GetProcAddress-resolved calls create
  links that the native owner actually follows to expected provider bytes.
  Checks cover real removal, original-file retention, read-only parents/aliases,
  collisions, dangling links/cycles/type mismatches, bounds, privilege policy,
  failure/cancellation without partial copy, bad pointers/UTF-16 and ownership.
  An actual invalid guest call stops before completion. LLVM independently
  checks all55exports and unchanged earlier54. Actual code/core/backend/fixture
  compile for ARM64 iOS; this is a static archive, not a signed deployed app.
- `gta-native-filesystem-path-audit-v1.json`: the cached real phone catalog's
  199files fit the first namespace's path/node bounds:232total nodes, maximum
  absolute path56bytes. This is a static catalog check, not a native mount,
  cloud refetch or content checksum comparison.

`gta-native-catalog-mount-v1/receipt.json` additionally feeds the actual cached
phone catalog's paths/indexes/sizes to the production C namespace under ASan/
UBSan/Werror. All199file entries and232nodes mount; a real alias resolves to
GTA5.exe's declared46,263,280bytes. With no provider it returns unavailable,
preserving caller output. No payload bytes or account/remote identifiers enter
this metadata-only bridge proof. Live Telegram content remains unverified.

The first original-entry build `gta-filesystem-startup-v1` reproduced all recorded
64m/first-write states and fresh native function/guard checks, then stopped at
its timing preflight:169.09seconds for the first-write trace projected2148.66
seconds for18b, above its unchanged1500second cap. No deep run occurred and no
new title progress is claimed. The incomplete receipt is retained unchanged.

`gta-filesystem-startup-v2` now uses the exact sealed qualified executable without
recompiling. Its observer admits only that specific preflight stop, verifies all
build artifacts/current sources/original input, and repeats native function/
guard/full64m/first-write checks before the same timing gate. No cap increase or
unrelated source admission. The deep replay remains subject to its original
18b/1500s bounds. The new observer/parent linkage does not restore guest state.

The original-entry investigation
It admits only the qualified filesystem/backend/header additions against the
sealed actual54-export predecessor. All other core/compiler/qualified fixture
sources remain unchanged. It rebuilds native units because header dependencies
changed, repeats native function/guard checks and full64m/first-write comparisons,
then uses unchanged18b/1500s investigation limits. It does not restore a guest
checkpoint, patch original assets or skip original instructions.

## Actual original result

The sealed-host retry completed in1102.40seconds, within the unchanged1500second
cap. `gta-filesystem-startup-v2/receipt.json` records14,500,575,549native-budget
instructions,0interpreted,53attempted/52handled APIs and16,055post-rewrite.
The prior GetProcAddress(CreateSymbolicLinkW) at0x141816c84 now returns the real
entry0x76001360. The next actual unsupported name is SetDefaultDllDirectories
at0x141816ca2. GTA has not invoked the symbolic-link body or supplied any link
path/flags in this trace. This is one resolved lookup, not game initialization.

The complete64m/first-write states equal the preceding corrected baseline;
all34 pre-final deep snapshots equal the topology replay.
`filesystem-original-transition-v1.json` checks original clock/security-cookie
and pointer arithmetic plus every other first51 API field. The additional five
charged instruction counts include the next failed call; the successful real
export lookup is the concrete compatibility change. Final RCX=0x76000000 is
the kernel32 handle; RDX=0x141ba9b60 points to the captured ASCII next function
name. The guarded next bytes ff158cd80b00 call GetProcAddress; the actual return
address0x141816ca8 is in the saved stack. RAX retains the preceding cookie-
encoded pointer. These observations are not a native Windows execution oracle.

SetDefaultDllDirectories changes process DLL search behavior. Windows specifies
which application/user/System32 directories are used by later loads; see the
[API contract](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-setdefaultdlldirectories)
and [search order](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order).
This native backend has a bounded prelinked module set, not general runtime
LoadLibraryEx, authoritative application/System32 mount locations or user-added
directory ownership/search. Returning success without a consumer of that policy
would leave the operation unimplemented. Next establish a real per-process search
plan and connect it to actual admitted module candidates before adding this
export. Title flags and actual load paths have not been reached yet; do not
invent them from the GetProcAddress arguments. Later literal names remain
unexecuted candidates. No further API was speculatively registered.

## Remaining integration

The app-side [native range entry](JSNOW-NATIVE-READS.md) now passes20ASan/Werror
behavioral cases and ARM64 iOS compilation. It uses actual authenticated catalog
logic with local TDLib fixtures, not a live account. The synchronous C callback/
native-session lifetime is still unconnected. Aggregate source/receipt evidence:
`Reports/local/jsnow-m6-20261107/filesystem-startup-evidence-v2.json`.

Mount the real authenticated upload's catalog into the execution owner and bind
file indexes to its verified Telegram parts. Compare the actual executable bytes
with the cached startup input before claiming they are the same title input.
Reads must stay on the engine thread and retain provider/account ownership for
the complete native session; no customer host/IP/helper setup is introduced.

This volume is currently transient. A real writable file/save implementation,
durable save/link-state upload and restore, iOS-safe prepared-code delivery and
the actual qualified HALLOW Play adapter remain unfinished. Preserve uploads
and unsynced saves; do not enable Play from metadata-only success. Continue
actual startup/graphics/gameplay requirements as observed. Full title startup,
graphics, interactive/extended gameplay, original-title iPhone deployment,
120FPS/maximum settings and long-session battery/heat remain separate milestones.
