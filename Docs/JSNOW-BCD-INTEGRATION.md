# Using BCD in HALLOW / JSNOW

19 November 2026. Requested reference: `thebcd69/bcd-games`.

BCD is useful because it exposes a much broader Windows-on-iPhone compatibility
stack, including GTA-specific graphics fixes. We have taken two concrete
improvements from this review: better upload dependency inspection and a real
draw-batch bug fix in our existing DXMT source. This is not a completed GTA run.

The PDF's pages 6 and 9 and the current
[delivery checklist](JSNOW-GTA-PREPARATION.md) were rechecked. The selected route
remains Mac preparation, private Telegram packages and an embedded native
JSNOW player. Original interactive GTA on the Mac still precedes playable
package publication. The phone targets remain measured acceptance goals.

## Source and reported results

The sparse reference checkout is
`ThirdParty/references/bcd-games`, pinned to
`41e972b4bada9f3ea26fb8c3c17f097559b51a7f` (BCD 0.1.665).
[The lock file](../ThirdParty/references/bcd-games.lock.json) records that commit,
the four dependency revisions and hashes of the 24 reviewed files. No upstream
installer/build script was executed, no BCD application was installed, and its
FEX/Wine/DXMT/Dock submodules have not been fetched or integrated.

The upstream [README](https://github.com/thebcd69/bcd-games/blob/41e972b4bada9f3ea26fb8c3c17f097559b51a7f/README.md)
links a recording labelled GTA V Legacy on an iPhone 17 Pro Max and describes
Wine, FEX and Metal graphics. This is upstream evidence, not our device result.
Its installation section requires JIT and the full local game installation.
Those requirements differ from our baked-code and Telegram-storage workflow.

The pinned recommendation data distinguishes Legacy/Enhanced and Steam/other
stores. Its Legacy Steam notes report 38–60 FPS in an earlier build, while newer
defaults recommend a lower frame limit and graphics. These are historical
upstream notes, not proof of our 120 FPS, maximum-quality, ≤10% work or five-hour
thermal requirements. We do not apply its configuration strings to our game.

## Improvements implemented

### 1. Inspect delay-loaded DLLs during upload preparation

BCD's `app/Madeira/BCDGraphicsScan.swift` inspects static and delay-loaded
dependencies. Our existing reader previously inspected only static imports.
`CloudGaming/gameStream/HallowGamePreparation.swift` now independently parses
RVA-based PE32 and PE32+ delay-load descriptors, including named and ordinal
imports. The implementation follows Microsoft's
[PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#delay-load-import-tables-image-only);
it is not a copied BCD parser.

New version-2 metadata marks delayed libraries. Historical version-1 records
remain readable; resume upgrades require identical original and static-import
facts. A helper-filled delay IAT cannot stand in for the lookup table. Legacy
VA descriptors, missing tables, bad ranges, reserved bits, missing terminators
and exhausted budgets remain explicit unresolved results. Existing read/report
bounds, cancellation, original checksums and account/upload bindings remain.
The collector does not compile the game or grant Play readiness.

`Reports/local/jsnow-bcd-20261119/pe-delay-intake-v2/receipt.json` records:

- 54 parser/metadata/resume checks and 70 actual uploader fixture checks passed
  with AddressSanitizer and compiler warnings treated as errors.
- Build and run diagnostic logs are empty; current source hashes match.
- The archived original GTA executable still has 33 static libraries and 445
  imports, exactly matching the earlier inventory, and no delay-import directory.
  This particular executable gains no additional dependencies from this change;
  the improvement covers DLLs and other/new game inputs with delayed imports.
- The optional archived-file inspection is read-only. It is not a live Telegram
  identity check, game execution or full installation.

The v1 build timed out and is retained as incomplete. The check driver now
cleans up its own compiler process group on timeout. v2 passed.
`unified-ios-v1/receipt.json` separately records the actual unified app sources
type-checking for ARM64 iOS, with an empty diagnostic log. It is not a linked,
signed or installed app.

### 2. Fix an actual draw-batch loop in our existing DXMT

BCD's `tools/patch-dxmt-gsts-marshal.py` identifies upstream DXMT's missing
task increment and empty-draw guard. Both defects are present in our existing
DXMT pin `ca8a2516d819e7e1f366981825ad1f0d26f80fdd`.

The backport updates `src/dxmt/dxmt_command.metal` in that checkout and the
reproducible `ThirdParty/patches/dxmt-ios-local-d3d11.patch`:

- Geometry and tessellation marshallers advance after a non-terminal task.
  Previously a batch could repeat its first task indefinitely.
- Empty draws produce zero dispatch dimensions rather than underflow-derived
  work. Normal terminal single-draw handling stays in the same place.

The source pin and all pre-existing local modifications are retained. Original
game files, current guest permission checks and changed-code checks are untouched.
The prior shader source and patch are saved in `gsts-backport-input-v1/`.

This change is in the DXMT graphics dependency. It does not connect the currently
limited JSNOW graphics backend to a complete GTA renderer, rebuild all dependent
DLLs or alter an installed phone binary. Old compiled artifacts are not claimed
to contain it.

`gsts-backport-v2/receipt.json` records 12,330 independent host-body checks across
2,060 scenarios, including multiple tasks, early termination, empty draws and
dispatch limits. The saved old code fails the watchdog, and removing only the
new empty-draw guard fails the arithmetic oracle. ASan/UBSan check the host
bodies with explicitly recorded Metal-attribute substitutions; they do not run
on the GPU. The complete corrected shader separately compiles and links into
an iOS 18 Metal library. Build and successful-run logs are empty except for the
host result JSON; negative controls have the expected error messages.

The first harness build omitted the host spelling of Metal's `ulong` type and
is preserved as incomplete in v1. v2 declares and size-checks the host types;
it does not change the production shader to accommodate the harness. Tests
cover valid positive denominators, whole tessellation patches and dispatch
products within 32-bit range; other draw-input validation is not qualified here.

## Highest-value next uses, in order

| Order | Source to reuse or study | Concrete JSNOW application and acceptance gate |
|---|---|---|
| 1 | Wine native process/thread support under `build/`; pinned Wine/FEX dependency revisions | Compare the next reached original GTA requirement with the full implementation. Port only understood behavior with real state and error handling. Preserve current-code guards; do not release live locks just to advance startup. A JIT-specific solution is not automatically an iOS AOT solution. |
| 2 | `tools/patch-airconv-gs-input-siv.py`, DXMT geometry/tessellation path | Expand the offline shader profile and actual runtime resource bindings. Our older local airconv already handles GS input declarations through raw registers, so applying this patch blindly is redundant. Verify real GTA shader inputs/outputs and actual first-scene draws. |
| 3 | `tools/patch-winemetal-pso-warm.py` | Bake shader libraries on Mac, then warm the actual complete Metal pipeline descriptors on the target device. Key caches by device/OS/compiler and full render state. Shader-bytecode conversion alone cannot eliminate every first-draw compilation. |
| 4 | GTA rules in `recommended/recommendations.json` | Match original edition/store identity before choosing an adapter. Use notes to investigate memory residency, TLS ownership and launcher services; do not copy environment overrides, memory limits or low-quality presets blindly. Preserve normal ownership/licensing behavior. |
| 5 | `BCDFrameRing`, `BCDPerfTraceCore/Live`, `BCDPresentFX`, `BCDVTInterp` | Track simulation, render, generated and presented rates separately, plus input latency, all app CPU/GPU work, battery and thermal state. Record long stalls separately instead of hiding them in an average. Interpolated pictures do not prove 120 independently simulated game frames. |

The FEX SMC fast-path patch is architecture-specific. Its reviewed handler hashes
are useful discipline, but it must not replace JSNOW's live-byte validation or
turn stale translations into executable code. BCD's JIT helpers and local-store
launcher are not imported into HALLOW's user flow.

## Delivery checklist

- [x] Clone and pin the requested source; retain its licences and provenance.
- [x] Review GTA-specific recommendations, graphics fixes, frame generation and telemetry.
- [x] Implement and verify static/delay dependency inspection in the actual uploader.
- [x] Type-check the unified HALLOW sources for ARM64 iOS.
- [x] Backport the draw-marshalling corrections into the exact existing DXMT source and patch.
- [x] Verify the actual marshaller bodies, detect the old defects and compile/link the corrected full shader for iOS Metal.
- [ ] Integrate the needed broader Windows and graphics behavior through the selected baked-code architecture.
- [ ] Observe completed original initialization and the first original interactive GTA scene.
- [ ] Qualify the private package, Telegram delivery and real iPhone game/audio/input/save behavior.
- [ ] Measure requested image quality, FPS/frame provenance, whole-phone work and five-hour thermal stability.

## Provenance and reproduction

Preserve BCD/Madeira and component authorship and the checked-out licence texts.
BCD-marked material is GPL-3.0-only with its additional section-7 terms; other
files retain their own licences. Any future source port must retain the applicable
notices, mark changes and satisfy its source/credit obligations. The upload reader
is original JSNOW code; this review does not claim BCD's runtime as our invention.

The draw-marshaller correction is attributed by BCD to upstream
`3Shain/dxmt` change `aadf0fb` and `willfaust/dxmt` backport `d811847f2`.
Our existing DXMT checkout retains its Feifan He MIT notice and Madeira notices.
The explanatory comments identify the BCD reference. No BCD-marked app source
was copied into HALLOW by this task.

Fresh-directory checks:

```sh
python3 Scripts/check_hallow_pe_requirements.py \
  --output Reports/local/jsnow-bcd-20261119/pe-delay-intake-NEXT \
  --owned-pe Reports/local/jsnow-gta-intake-20261109/local-source-v1/Source/GTA5.exe
python3 Scripts/check_hallow_preparation_ios.py \
  --output Reports/local/jsnow-bcd-20261119/unified-ios-NEXT
python3 Scripts/check_jsnow_dxmt_gsts_marshal.py \
  --output Reports/local/jsnow-bcd-20261119/gsts-backport-NEXT \
  --before Reports/local/jsnow-bcd-20261119/gsts-backport-input-v1/dxmt_command-before.metal
```

Keep the single build lane. None of these commands requires the iPhone,
contacts Telegram or runs GTA. The new reference does not change which gameplay
and performance milestones remain unverified.
