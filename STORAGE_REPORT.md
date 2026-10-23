# Telegram and package storage

2026-10-24 worker continuation: cached game parts are now rehashed before reuse;
download lengths, claimed hashes, manifest/prior hashes and flushed disk bytes
are independently checked. ZIP members are staged/CRC-checked before replacement;
extraction receipts detect damaged assets even at the same size. Save restore
stages verified incoming data, restores old progress on commit failure and
retains recovery copies if rollback fails.40service tests pass. Live worker
Telegram retrieval and publisher authentication are still unqualified.

The existing HALLOW TDLib account and original game/save data remain intact. A storage-only run on the physical iPhone restored the 219-byte original Arena level from the user's Saved Messages. Its local Telegram document copy was absent before the request; download completed in 0.76894 s and exact bytes/SHA-256 matched. The current successful run reused an already uploaded remote reference; it is not a new-upload measurement. The earlier v5 failure lacked a precise stage, so its root cause remains inconclusive. The code now resolves Saved Messages explicitly and records safe stage diagnostics.

The new data-package store uses content-addressed 64 KiB chunks, whole-resource SHA-256, persistent verified chunks, cancellation checks, corruption repair, immutable version identity, atomic activation and verified rollback. Tests reject unsafe paths, executable extensions, malformed sizes, conflicting versions and bad chunks. This store currently accepts bounded data resources for the bundled native engine; arbitrary downloaded engine code is not run on iPhone. A manifest hash verifies integrity, not publisher identity.

Synthetic Mac experiment: 4,194,304 resource bytes required 1,048,576 fetched bytes because repeated chunks were reused. Changing one chunk fetched 65,536 bytes and reused 4,128,768. The 64× patch byte reduction is against a full 4 MiB retrieval for this fixture. Fetching was in-memory with an actual disk cache; it is not a Telegram network speedup claim.

The original 297,088-byte macOS research worker was uploaded and restored through
Telegram. A fresh v13 attempt confirms its TDLib local path was absent before
download, 0.766 s download, exact bytes and SHA-256 equal to the sealed worker.
The restored artifact then ran on this Intel Mac: actual Metal/hardware H264,
85 encoded frames in a 3 s 640×360/30 test, zero failures. It was stored as data
on iPhone, never executed there. The iPhone/USB transfer is a development
verification route, not the final worker-side Telegram retrieval architecture.

The existing GTA manifest declares 199 files, 202 parts and 48,861,697,255 bytes.
Live read-only TDLib lookups resolved every part with matching declared size.
4 KiB samples of GTA5.exe and PlayGTAV.exe have valid x86-64 PE headers and match
the Mac ZIP samples. All manifest paths/sizes match the ZIP's exact game root.
This is metadata/sample validation, not full 48.86 GB hashing or gameplay.

Consumer game installations and working caches belong on remote workers.
The new default library has no local game launch or full-game download action;
legacy local labs require explicit development entry. Existing user files/saves
are preserved until migration can be verified. Tiny metadata, credentials and
bounded media buffers still occupy phone storage/memory. Worker-side Telegram
retrieval and remote AAA execution remain the next integration gate.
