# Project cleanup — 11 November 2026

The creator authorized removing unwanted project duplicates/caches, up to 60 GB,
then continuing GTA work. No iPhone or Telegram operation was performed.

Two completed receipts record the actions:

- `Reports/local/jsnow-gta-intake-20261109/generated-image-clone-dedup-20261111.json`:
  consolidated 86 byte-identical generated binary images with APFS clones.
  Available space rose from 220,651,520 to 4,939,284,480 bytes during that pass.
- `Reports/local/hallow-cleanup-20261111/receipt.json`: removed 21 Xcode rebuild
  cache directories and consolidated another 385 duplicate generated files and
  large files inside app bundles. This pass measured 5,291,053,056 bytes recovered,
  ending with 10,242,691,072 bytes available.

Together the available-space observations improved by about 10.0 GB. These are
filesystem free-space observations, affected by APFS sharing and other writes;
do not add logical duplicate-file sizes and call that physical space recovered.
The 60 GB request is a ceiling, not a reason to delete necessary material.

Only Xcode `ModuleCache.noindex`, `SDKStatCaches.noindex` and
`Build/Intermediates.noindex` directories below project report `derived` roots
were deleted. They are rebuilt when needed. Products and source snapshots beside
them remain. No whole HALLOW installation or unique app bundle was deleted.

Duplicates retain their original paths, bytes and SHA-256 hashes. APFS clones
share unchanged disk blocks but remain independent when written. The second pass
also preserves each replaced file's mode and timestamps. Each replacement was
verified before and after installation. This keeps evidence paths and signed
product contents available, rather than removing artifacts needed by reports.

Preserved: source code, original game inputs, libraries/toolchains, unique
generated artifacts, raw receipts/traces, signed products, game saves,
Telegram sessions and account information. The cleanup tool is project-scoped:
`Scripts/cleanup_hallow_project_duplicates.py`. Its default is inventory only;
this authorized run used `--apply` and a fresh audit directory.

GTA work continues separately. Space recovery is not evidence of completed game
initialization, graphics, gameplay, phone deployment, 120 FPS or thermal targets.
