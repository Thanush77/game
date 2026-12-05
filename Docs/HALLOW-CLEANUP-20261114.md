# Project cleanup — 14 November 2026

The creator authorized deleting unwanted project storage up to 60 GB and then
continuing GTA work. The build had failed with disk full before this cleanup.

Available disk space rose from 0.38 GB to 2.85 GB during the
cleanup and fresh preparation/build: an observed increase of 2.48 GB.
These are filesystem observations, affected by APFS sharing and simultaneous
new build outputs. The overlapping pass totals must not be added together.
60 GB is the ceiling; necessary data was not deleted to reach a numeric target.

- Removed 2,249 unbound Python bytecode caches.
- Retained 21 bytecode files explicitly bound into historical evidence,
  restored byte-for-byte and checked against their original SHA-256 hashes.
- Consolidated or transparently compressed 85 generated diagnostic
  executable files, retaining their paths and exact contents.
- Consolidated another 620 byte-identical generated duplicates with
  independent APFS clones. Some canonical files are transparently compressed.
- Preserved original games/assets, saves, Telegram account/session data, source,
  signed apps, toolchains, raw traces and receipts. No phone or Telegram operation.

Receipts are in `Reports/local/hallow-cleanup-20261114-summary-v1/receipt.json`
and the two pass directories recorded there. Failed bytecode regeneration
attempts remain documented; the final `bytecode-retention-v3` result restored the
last historical file using its original relative compilation filename.

The disk-full `gta-object-page-code-v1` stays failed evidence. Fresh v2 preparation
completed with original bytes unchanged; `object-page-qualified-v1` qualifies
the reached three-instruction field routine, guarded routing and separate ARM64
compilation. `gta-object-page-startup-v1` has resumed original-entry build/run work
with unchanged native bounds and frozen runtime. No GTA game frame, playable
Telegram package, phone gameplay, 120 FPS or thermal result is established.

The subsequent continuation finished: the previous routine passed, and the next
explicit control-target boundary is caller `0x140001346` → `0x1412e1978`.
Details are in `Docs/JSNOW-OWNED-STARTUP.md`. This does not establish gameplay.
