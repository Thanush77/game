# Prepared native title through the existing Telegram account

9 November 2026 (IST). This continues the selected Invention Plan: prepare
once on the Mac, keep private packages in Telegram, and run the linked native
title inside HALLOW on the iPhone. PDF pages 1, 3 and 9 were reread; its SHA-256
remains `0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e`.

The real LibreQuake player already ran on the phone in the earlier
[player experiment](JSNOW-PHASE0-PLAYER.md). This extension connects that player
to HALLOW's existing account, library and save transport. The new unified app
compiles and is signed for ARM64 iOS, with **no game PAK bundled**. It has not yet been
installed, used for a live Telegram title transfer, or qualified for FPS/heat.
The previous isolated HALLOW Test player remains installed; human control
confirmation is pending. No new phone operation interrupted that check.

Think of the flow as a checked delivery: Telegram keeps the package, HALLOW
checks every box, and the already installed native player opens those boxes.
The manifest is a packing list. It does not provide a processor or turn an
unsupported PC game into a supported one.

## Implemented path

- `HallowPreparedTitle.swift` defines a bounded data-only package for exactly
  LibreQuake full v0.09-beta, its native runtime ABI and original `progs.dat`
  hash. Its two PAK hashes/sizes must match the built-in registry. Original
  notices are mandatory. Unknown fields, extra payloads, wrong platform/code
  identity and unsupported titles are rejected.
- `HallowPreparedSelection` binds that descriptor to the exact private catalog,
  upload ID, current account and immutable checksum index. A legacy upload
  without integrity, or a remote claim of compatibility, cannot enable Play.
- `HallowSavedCatalogClient.streamRuntimeFile` resolves actual outgoing private
  document identities, downloads each part once through the existing TDLib
  session, and streams bounded 64 KiB local slices. It checks completed size,
  sender/caption/account, cache containment, file kind and stable file metadata.
  Normal system path aliases are accepted; escaped paths and symlink documents
  are rejected. This avoids a network request for every 64 KiB read.
- `HallowPreparedTitleFiles` checks every immutable part hash and complete file
  hash before publishing a working directory. Incomplete or changed transfers
  leave no playable directory. Cancellation/account changes remove only that
  new private staging directory. Reuse rehashes files; it cannot accept a
  changed/symlink cache as valid content.
- The existing native player accepts this verified content directory and a
  separate save home. Its graphics/audio/input path remains the actual native
  game. The controller is retained between library visits: the original engine
  host is a singleton and intentionally refuses a second initialization.
  Account changes stop/invalidate the session. Startup errors retain Exit.
- `HallowPreparedLibrary.swift` connects this opt-in title to the existing
  unified HALLOW library. Other games keep their original readiness gate.
  Selecting Play uses the existing account, loads verified data, restores a
  unique cloud save if appropriate, and opens the same native player. Exit
  pauses the game, keeps its original save locally and publishes an immutable
  cloud save through the existing native upload/catalog machinery.
- `HallowSaveSessionBase` binds a backup to the cloud head from which the
  session actually began. It rejects silently rebasing old gameplay onto
  another device's newer progress. Both versions are preserved on conflict;
  no last-write-wins policy is introduced. An already acknowledged pending
  version can recover with its original session parent after a retry.

The signed executable adapter and offline display shader live in HALLOW. No
downloaded executable/dylib, JIT, helper app, bot, paid resource, live Mac game
host, DRM bypass or game patch is introduced.

## Direct evidence

Under `Reports/local/jsnow-phase0-telegram-20261109/`:

| Evidence | Result | Scope |
|---|---|---|
| `package-v2/receipt.json` | Original PAKs and notices staged for the existing uploader | No upload/network action |
| `intake-v3/receipt.json` | 28 positive/rejection checks, ASan Mac execution, ARM64 iOS archive | Local TDLib protocol fixture; not Telegram servers |
| `intake-v3/actual-native-game/receipt.json` | The actual original/native title opens the intake's working files; eight captured scenes, real input/audio/save/restore | Mac CPU; not new phone/FPS evidence |
| `save-regression-v2/receipt.json` | 63 storage/preparation checks and 34 save checks; ASan and iOS module | Local protocol fixtures; not live cloud continuation |
| `unified-v2/receipt.json` | Full unified app compiles and links the actual native adapter, display shader and library integration | Unsigned build; no installation |
| `signed-v2/receipt.json` | Official main-app profile renewed; 35 native sections and all resources preserved by signing | Signed candidate; not installed |

The intake's actual native game executes 188,538 prepared gameplay statements,
produces eight distinct captured frames and restores its original save. The
new compiled app is 48,248,951 bytes before development signing and contains
zero `.pak` files. These are measured file/build facts, not installed Settings
storage or energy/performance measurements.

The signed candidate is 48,664,238 bytes. Its existing account rights match
the preserved signed main app; profile expiry is 16 November 2026 at
08:51:20 UTC. Unsigned Xcode expands `$(AppIdentifierPrefix)*` to `*`. The first
signing preflight correctly rejected that mismatch. The signer now restores
only this exact substitution from the verified old signed app before signing.
It changes neither the original build nor the source Info.plist, and verifies
the intended final Info, every native section and all resources. The old
account database/key is not read, copied, exported or reset.

First intake compilation exposed Swift's nonescaping closure restriction;
the account-check callback now has an explicit escaping lifetime. The first
unified build exposed a combined stored-property declaration problem in the
session wrapper; separate declarations corrected it. Failed `intake-v1` and
`unified-v1` receipts remain retained. A pre-existing streaming display API
deprecation warning remains in the unified build; that legacy path is not
selected for this native title.

## Real storage accounting

The two original PAKs total **195,366,232 bytes**. The current upstream engine
needs seekable local files, so this first Telegram-backed adapter materializes
those files as a temporary/reusable private working set. It also keeps small
save/metadata files, and TDLib can retain another downloaded document cache.
The uploader preserves its selected source folder. Therefore this is not
app-size-only phone storage, a zero-cache filesystem or execution in Telegram.
No game/account/save data was deleted to claim a storage saving.

Cloud saves are immutable versions. Conflicts and incomplete histories stop
unsafe restoration/publication. A conflict-resolution interface, background
sync qualification and update/migration behavior remain separate product work.
The one supported package must still make the full live trip on the phone.

## Reproduce without touching the phone

```sh
python3 Scripts/package_jsnow_phase0_title.py \
  --content ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1 \
  --native-build ThirdParty/build/jsnow-phase0-host-ios-v1 \
  --output Reports/local/jsnow-phase0-telegram-20261109/package-NEXT

python3 Scripts/test_jsnow_prepared_title.py \
  --package Reports/local/jsnow-phase0-telegram-20261109/package-v2/LibreQuake \
  --output Reports/local/jsnow-phase0-telegram-20261109/intake-NEXT

python3 Scripts/build_hallow_unified_app.py \
  --phase0-native-build ThirdParty/build/jsnow-phase0-host-ios-v1 \
  --phase0-package Reports/local/jsnow-phase0-telegram-20261109/package-v2/LibreQuake \
  --output Reports/local/jsnow-phase0-telegram-20261109/unified-NEXT
```

Use the sole build lane and fresh output directories. No command above opens
an account, uploads, installs or launches anything on the phone. The default
HALLOW project/Info source and existing account identity remain preserved.

## Remaining phase gates

- [x] Bind a data-only prepared package to the exact linked native title.
- [x] Verify complete original content and immutable part/file hashes.
- [x] Exercise the verified intake with actual native gameplay, not a toy image.
- [x] Compile the existing HALLOW account/library/player/save integration.
- [x] Add session-parent save correctness and regression coverage.
- [x] Complete signing and independently verify unchanged native sections,
  original account rights and the correct signed account prefix.
- [ ] Finish the pending human touch/audio/Pause/Exit check on HALLOW Test.
- [ ] Publish this private package through the existing authenticated uploader.
- [ ] Install the unified candidate without uninstalling or resetting HALLOW.
- [ ] Run actual Telegram retrieval -> Play -> original controls/audio -> Exit
  -> acknowledged save -> restart/restore on the phone, retaining raw evidence.
- [ ] Qualify complete Phase 0, then the later PDF phases in order.

No new live Telegram title transfer, phone deployment, complete Phase 0,
GTA/Wukong gameplay, maximum-setting equivalence, 10% chip power, locked120FPS
or five-hour thermal result is established by this extension.

The final `prepared-title-evidence-v1.json` binds current frozen sources,
receipts, raw observations, the candidate and staged private data. Historical
receipts remain immutable; do not apply the earlier isolated player's measured
phone FPS to this new, not-yet-installed unified build.
