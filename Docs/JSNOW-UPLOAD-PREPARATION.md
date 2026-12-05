# Automatic JSNOW intake during HALLOW uploads

The5November2026 attachment asks that every new game enter JSNOW automatically
while HALLOW uploads it, with Play available when upload and actual preparation
are complete. The target remains the real game, original rules and durable saves.
The existing Swift/SwiftUI + TDLib account remains the user-facing stack.

## Update — existing Telegram source preparation, 8 November 2026

The creator requested parallel work toward actual iPhone gameplay within the
10%device-work target. Three bounded parallel assignments examined source
binding, the real title/runtime path and session evidence; Codex alone drove
the sequential build lane. No parallel device operators or builds were used.

Implemented `HallowVerifiedGameSource.swift` and
`HallowRemoteGamePreparation.swift`, and integrated them into the real unified
`HaloCloudLibraryModel`. A checksum-indexed existing upload without its local
intake journal now starts a bounded original-executable inspection automatically.
The existing account/catalog client supplies the bytes; there is no new bot,
broker, paid resource, game host or original-file modification.

The reader binds owner, upload, exact catalog/index digests, original path/size/
SHA-256 and the part-message map. It hashes complete touched parts before
returning a requested range. Whole-file verification additionally checks their
concatenated original-file digest. A prefix alone is never presented as verified
whole-file content. This uses the existing authenticated
`HallowSavedCatalogClient.runtimeRange` path, not a new Telegram compute service.

For preparation, one executable of at most64MiB can be held temporarily in RAM
and inspected from immutable verified bytes. This avoids fetching/hashing a
large part again for each tiny PE-parser lookup. No second persistent executable
is written by this component. Logical payload reads are64KiB. Arbitrary returned
ranges remain limited to8MiB; whole-part verification has a separate default
64MiB budget and explicit limit failures. The optional reader ceiling512MiB is
not selected by automatic preparation. These are component bounds, not total
process RAM, network-wire bytes, device power or game-performance measurements.

Automatic recovery admits at most two inspection attempts per library lifetime,
serialized. Newly uploaded games retain their existing local checksum/intake
path and do not need this payload reread. An unambiguous GTA5.exe/GTAIV.exe, or a
single other executable, is an inspection candidate; a basename establishes no
game compatibility. Ambiguous executables, larger files, missing checksum
indexes and unsupported headers remain pending. Hashless legacy catalogs are
not silently upgraded into verified source records.

Only the small rebuildable inspection report persists: at most eight entries
and2MiB retained cache payload, with256KiB per record. Old recognizable cache
records may be evicted; unrelated files consume quota and are preserved. Account,
catalog and original bindings are checked on reuse. Another upload interrupting
an inspection clears its Preparing label; stale task completion cannot publish
a report. A fresh account check also occurs before recording a new result.

TDLib may retain its own downloaded file cache. This change does not remove or
cap that cache, original game data, account databases or saves. Temporary active
bytes and necessary app/metadata storage remain on the iPhone. It establishes
neither zero local storage nor a10%total hardware-power fraction.

`WorldGameplayEvidence.swift` separately defines the bounded session evidence
contract: exact title/source/runtime/settings identity; newly produced output
actually presented; contiguous whole-app CPU-time windows; separately measured
GPU busy-time; thermal coverage, interaction and duration. Missing GPU evidence,
submission/display-link counts, repeated output or an interrupted short session
cannot qualify. It is not yet hooked to a real GTA renderer, does not attest its
input records by itself, and supplies no measured phone result.

Current evidence under `Reports/local/jsnow-preparation-20261108/`:

- `remote-path-v3/`:24source-reader cases and18session-evidence regression
  groups pass with ASan/warnings-as-errors. These use owned/synthetic fixtures,
  not a live Telegram account, real phone workload or GTA gameplay.
- `remote-path-v6/`:14updated remote-preparation/cache cases pass with ASan/
  warnings-as-errors, including exact byte verification, parsing, source binding,
  ambiguity, corrupt metadata, symlink rejection and bounded safe eviction.
- `remote-library-v3/`:actual library/model fixtures verify automatic preparation,
  persisted-report reuse without another payload read, cancellation during a
  second upload and no stale report/false Play. Existing account/catalog/legacy
  transport regressions pass using the existing local test environment.
- `unified-remote-v2/`:complete updated unsigned Release ARM64 iOS app builds,
  including the native shared-world/input and session-evidence components.
  Source/dependency hashes and original project/account-configuration preservation
  checks pass. It is not signed, installed or executed on the phone. Earlier v1
  builds the pre-review snapshot; v2 contains both final review fixes.

`remote-final-evidence.json` seals these final receipts and checks the compiled
core sources against the current files. All actual-title/phone/10%/120FPS/heat
qualification fields remain false. Sole sequential build lanes are released.

Earlier attempts remain in place: v1 caught actor-isolated default constants;
v2 caught an invalid fixture game identifier; v5 caught a Swift tuple-type
declaration error. These were corrected without suppressing diagnostics. An
earlier library harness lacked aiohttp in system Python; the existing project
virtual environment resolved that harness dependency without installing anything.

**The GTA gameplay milestone remains open.** Investigation confirms that the
custom numerical importer accepts its original JSON scene, while SharedWorld
requires author-supplied rules. Neither implements GTA archives/scripts, missions,
physics, animation, shaders or a faithful title adapter. The archived original
executable's separate compatibility branch still stops before game/graphics
initialization. Source verification and import metadata do not close that gap.
No current Telegram GTA identity, GTA frame,10%phone workload,120FPS/max-settings
or five-hour thermal qualification has been observed in these fixtures.

## Update — delay-load requirements, 19 November 2026

The current reader now produces version-2 static and RVA-based delay-import
metadata, including named and ordinal symbols. It preserves the existing bounds,
source identity, cancellation and explicit unresolved results. Identical legacy
static facts permit safe version-1 upgrades in either resume direction; conflicting
facts still reject. It does not guess function implementations or Play readiness.

See [the BCD integration report](JSNOW-BCD-INTEGRATION.md) and
`Reports/local/jsnow-bcd-20261119/pe-delay-intake-v2/receipt.json`: 54 parser and
70 uploader checks pass under ASan; unified production sources type-check for
ARM64 iOS. The archived original GTA still has 445 static imports and no delay
directory. This is upload metadata, not completed GTA execution. The version-1
behavior and measurements below are retained as historical evidence.

## Update — bounded Windows requirements, 8 November 2026

The existing checksum intake now reads static PE32/PE32+ import requirements
from the same validated source descriptor. For recognized PE headers it records
the original file hash, metadata version, architecture, declared DLLs and named/
ordinal imports. Parent index/account/upload/catalog bindings remain unchanged.
This identifies declared platform dependencies, not the program's algorithms,
game rules, physics, shaders or instruction behavior. Metadata version1 identifies
this inventory format; it is not a qualified JSNOW executable-package version.

The collector runs in the checksum phase of the upload job, before original
payload transfer. It does not yet run a rule/shader compiler concurrently with
network transfer. Source fingerprints are checked after checksum and metadata
inspection. Reads are bounded and create no second game-file copy. The original
checksum index still precedes payloads; exact confirmed part references survive.

Static lookup/address tables and named/ordinal entries follow Microsoft's
[PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#the-idata-section).
Only file-backed ranges are read. Unsupported/ambiguous/truncated structures,
reserved-bit errors, excessive names and resource limits produce explicit
unresolved metadata. Unknown fields stay unknown. Delay imports are flagged as
partial and are not silently treated as fully inspected. A complete result means
the normal static import table was read; dynamically loaded code and actual
function implementations are outside that scope.

Bounds:256KiB extra returned source bytes and16,384logical range requests per
recognized PE,64KiB encoded report,96sections,256DLL descriptors,8,192symbols
and512ASCII bytes per name. New-upload totals allow at most2MiB extra source
reads and512KiB retained requirement metadata. An exhausted intake budget leaves
remaining files without deep requirements. Prefixes needing unsupported deeper
classification retain their pending header status and original upload. These
are bounds on this collector, not total process RAM, device utilization or power.

Optional requirement records are backward compatible with older header-only
jobs/journals. Merge only the same original file facts; keep existing deeper
metadata when an older resumable job supplies headers alone. Different source
checksums or conflicting deep records reject reuse. Malformed metadata cannot
enable Play. Cancellation and source-I/O changes propagate rather than being
turned into successful preparation. No original or confirmed part is deleted.

Current native verification is under
`Reports/local/jsnow-preparation-20261108/import-intake-v3/`:29parser/binding/
limit checks and60actual-uploader fixture controls pass under ASan and warnings-
as-errors. Upload controls include evidence before first payload acknowledgment,
interruption and old-header resume retaining deeper metadata and confirmed parts.
All compiler/test stderr logs are empty. The first narrower v1 pass is retained;
v2's added unknown-field handling exposed a shadowed-parameter validation bug.
v3 corrects it and adds a direct regression; the failed v2 artifact is retained.
`unified-ios-v1/receipt.json` separately records actual unified production app,
library, uploader, account and player sources type-checked for ARM64 iOS17 with
the real bridge headers. Its diagnostic log is empty. This is no signed/linked
app, installation, account connection or phone execution.

A read-only check of the archived46,263,280byte GTA5.exe, SHA-256
`e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7`,
finds33DLLs/445normal imports with no declared delay imports. Exact import
multisets match the earlier independently implemented preparation inventory.
The collector returned35,010extra bytes in1,373logical range requests; the
verification also hashed the entire archived executable separately. Those are
not timing, network throughput, FPS or phone-load measurements. This was not a
full game installation, a game launch or a check of the current Telegram copy.

Reproduce into a fresh directory:

```sh
python3 Scripts/check_hallow_pe_requirements.py \
  --output Reports/local/jsnow-preparation-20261108/import-intake-NEXT \
  --owned-pe Reports/local/gta-readiness/GTA5.exe
```

Omit `--owned-pe` for owned-fixture/upload checks only. The remote reader and
automatic existing-upload preparation are now implemented as described above;
actual current Telegram content identity still requires a live account run.
No account/phone operation, engine publication or
new game readiness is performed by this command. Actual rule/material/shader/
physics preparation, executable runtime delivery and original-title gameplay
remain separate work. The current10%phone allowance permits JSNOW computation;
it does not qualify120FPS/max-settings or five-hour thermal comfort.

## Implemented path

1. The existing uploader scans the selected folder and creates its resumable job.
2. Its existing streaming checksum pass now also inspects a bounded file prefix.
   Every file gets an index, original path/size/SHA-256 and observed format facts.
   Empty and unknown files remain in the complete inventory. The prefix is capped
   at64KiB and discarded after inspection; it is not another full game copy.
3. Before payload transmission, HALLOW starts an account/upload/checksum-bound
   JSNOW intake record. The same original checksum index still reaches Telegram
   before payloads. Existing upload chunking/integrity rules are retained.
4. Each confirmed Telegram part is attached to that record by file index, part
   index and exact remote message ID. A pending send is not confirmation.
5. After the final catalog is verified, its exact digest binds the intake record
   to the library entry. Source files and confirmed remote parts remain intact.
6. The unified library displays JSNOW's readiness status. It uses this native
   intake path without contacting the historical bot/worker broker. Other legacy
   streaming tools keep their default behavior unless explicitly given a native
   preparation store. Save snapshot uploads do not enter game preparation.

The format observations include bounded PE32/PE32+ header facts, DirectX shader
containers, SPIR-V, RPF7 signatures, ZIP, DDS/PNG/JPEG, Ogg/RIFF and ELF signatures.
These are observations, not full format validation or game-world extraction.
PE headers outside the prefix remain pending; opaque assets are retained.

## Readiness and the remaining runtime dependency

Uploaded files and recognized headers do not establish executable game logic,
NPC behavior, physics, rendering or a successful native launch. The new intake
does not call the Mac-side Python AOT compiler from iOS or reconstruct gameplay
from assets. It currently reports compatibility preparation pending because a
general qualified native launch adapter is still missing.

An arbitrary uploaded AAA title therefore does not become playable in this
change. The requested immediate-Play target requires that adapter plus real
translation, platform/graphics coverage, signed delivery and gameplay validation
to finish during upload. The library must enable Play only after that actual
runtime result; editing a JSON ready/FPS field cannot do it. No FPS, phone-load
or sustained-heat qualification follows from intake completion.

The file catalog and checksums feed that runtime work without inventing game
rules. Existing per-game adapters/compatibility work must retain original game
semantics. The attachment's world reconstruction proposal is not evidence that
all behavior can already be recovered from files.

## Recovery and bounds

- Resume retains the original checksum index and confirmed remote references.
  Older jobs missing inspection facts read only bounded headers on migration.
- A damaged preparation journal is preserved under an `.invalid-` filename and
  rebuilt from the validated uploader job; originals and remote parts remain.
- Library refresh can reconcile a crash between Telegram's final catalog commit
  and the local completion marker by matching the exact index and remote IDs.
- Account, upload ID, full index digest, file facts and catalog digest bind state.
  Changed inputs or conflicting references cannot reuse another preparation.
- A preparation-storage failure preserves the resumable upload and reports that
  failure. It does not label an unsupported game ready.
- Intake records are bounded to8MiB, the in-memory journal cache to8records and
  observed prefixes to64KiB/file. Existing2048file/part and path limits remain.
- Reinstall can recover Telegram's game catalog, but lost local inspection/runtime
  artifacts still need recovery through the future preparation adapter. That full
  reinstall-to-Play path is not qualified here.

## Implementation and evidence

`CloudGaming/gameStream/HallowNativeUpload.swift` owns the actual hooks.
`HallowGamePreparation.swift` owns inspection, persistence, recovery and readiness.
`PCGameRuntime/App/HallowUnifiedLibrary.swift` injects the shared store into both
the uploader and library. `HaloCloudLibrary.swift` implements native readiness
display/gating. Builders and focused checks include the real new source.

Evidence is under `Reports/local/jsnow-upload-preparation-20261105/`:

- `upload-v6/receipt.json`: actual uploader with local TDLib fixtures and Swift
  AddressSanitizer; upload-time inspection, exact references, interruption/resume,
  older jobs, damaged-journal recovery, commit reconciliation and readiness guards.
- `ios-storage-v1/receipt.json`: earlier intake/uploader compiled as an ARM64 iOS
  static module, before the later journal-recovery refinements.
- `library-v2/receipt.json`: native catalog/no-broker/no-false-Play checks and
  retained legacy library/HTTP behavior, using the existing Python venv.
- `unified-ios-v2/receipt.json`: actual production unified app/UI/model/uploader/
  account/player/Core source typecheck for ARM64 iOS with the real C bridge.
  No test stand-ins, signing, installation or game execution.
- `saves-v1/receipt.json`: retained native save-sync behavior and iOS-module
  compilation with the updated uploader; save snapshots bypass game intake.
- `receipt.json`: aggregate source/proof identities and explicit capability
  boundaries. General translation, native launch, gameplay and FPS/heat are open.

These checks do not contact Telegram, install an app or execute a game. Historical
failed attempts remain available. Follow the single JSNOW delivery checklist for
the remaining runtime and actual-game milestones.
