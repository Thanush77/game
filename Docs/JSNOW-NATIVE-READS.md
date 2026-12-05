# Connecting native JSNOW reads to HALLOW's Telegram catalog

7 November 2026. HALLOW already has authenticated Telegram storage. The new
native guest filesystem needs a file index, offset and length to return the
corresponding bytes. That provider must retain the user's actual account and
catalog bindings, rather than read the unrelated cached startup executable.

## Current implementation boundaries

| Layer | Current evidence |
|---|---|
| Native C namespace and link state | Actual shared state and exact provider bytes qualify in symbolic-links-v3. |
| Creator's cached phone catalog | All199file indexes/lengths mount in the actual C namespace;232total nodes, no payload download. |
| Authenticated Swift range entry | HallowSavedCatalog.runtimeRange passes20ASan behavioral checks and ARM64 iOS compilation. |
| Swift-to-C synchronous provider binding | Not connected to an actual native game session yet. |
| Original executable identity | Local cached SHA matches historical extraction; current Telegram bytes have not been fetched and compared. |
| Actual HALLOW Play / writable saves | Qualified title adapter and durable guest writes remain unfinished. |

`runtimeRange` accepts the committed catalog, original file index and bounded
logical range. It selects each referenced part, checks the current account and
outgoing message ID/chat/sender/caption/declared size, and reads exact available
bytes through the existing TDLib range/cache implementation. A requested span
may cross Telegram parts. At most8MiB is returned; individual TDLib reads are
at most64KiB. It does not create a fully assembled game file.

Overlapping native range calls on the same catalog client are rejected while
one is active. Cancellation, a changed account, incomplete bytes, an invalid
reference or a failed second part rejects the operation without returning its
partial accumulated data. The existing TDLib cache still uses local working
storage; this change does not qualify a whole-app storage cap or automatic cache
reclamation. Preserve all pending uploads and unsynchronized saves.

An arbitrary byte range cannot be verified against only a whole-file or
whole-part SHA-256. This entry therefore does not label such reads as matching
that digest. It verifies authenticated references and exact available lengths.
Block hashes or a complete verified part are needed for stronger byte-identity
proof. Current legacy GTA catalog also has no per-file checksum. Do not infer
content identity from matching name and length.

## Focused qualification

The owned `native_range_probe.swift` exercises the actual production catalog
client with a local TDLib fixture and real temporary files. It asks for exact
bytes across two parts and checks invalid ranges before any request, wrong
captions/accounts/sizes, missing parts, unavailable contiguous prefixes, paths
outside the owned cache, account switch during read, stale account state,
overlapping reads, cancellation and recovery. It includes a second-part failure
after first-part bytes were read, requiring no successful partial return.

Run `Scripts/check_hallow_native_ranges.py --output NEW_LOCAL_DIRECTORY` only
after the single execution/build lane is free. It compiles and executes that
fixture with Swift AddressSanitizer and warnings as errors, then compiles the
actual catalog source for ARM64 iOS.
`Reports/local/jsnow-m6-20261107/native-ranges-v1/receipt.json` records20passed
behavioral assertions with Swift AddressSanitizer and warnings as errors, plus
successful compilation of the actual catalog source into an ARM64 iOS archive.
This is compilation evidence, not a signed app, live cloud run or game launch.
No account credentials, live Telegram, phone or game execution is involved.

## Next real connection

The native session owner must retain the Swift provider/account epoch until all
guest reads finish. A C callback runs on the engine thread, schedules the Swift
asynchronous read and copies bytes back only after success; it must not block
the main actor or let an asynchronous task retain a caller buffer after timeout
or cancellation. Namespace ownership, session teardown and provider cancellation
must be qualified together before a product session uses this path.

Next validate actual authenticated Telegram executable bytes and bind their
checksum/catalog to the admitted native translation. Writable guest file/save
state, persistence/recovery and iOS-safe prepared-code delivery remain separate
requirements. Upload or metadata success cannot enable an unqualified Play
button. No GTA frame, interactive game, phone120FPS or long-session heat result
is established by these storage components.
