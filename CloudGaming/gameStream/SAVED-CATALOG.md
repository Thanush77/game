# Telegram Saved Messages catalog

The foreground app can publish a small, complete inventory to its own Saved
Messages and recover that inventory after login on a fresh installation.
Recovery uses catalog documents and message metadata, not game payloads.
It does not allocate game execution or make an unavailable executor playable.

## Format and ownership

`HallowSavedCatalog.swift` and `server/hallow_cloud/catalog.py` implement
`hallow.saved-catalog.commit/1`. The document is named
`hallow-catalog-v1.json`; its five string fields are `schema`, `owner`, `upload`,
`inventory_b64` and `inventory_sha256`. Sorted ASCII JSON, compact separators,
lowercase SHA-256 and canonical base64 produce identical Python/Swift bytes.
The caption binds the upload ID to the entire document digest:

```
HALLOW-CATALOG v1 <32 lowercase hex upload ID> <64 lowercase hex document digest>
```

Version 1 deliberately accepts only the exact native legacy inventory schema:
version/chat/game/files; index/path/size/parts; offset/size/message. Unknown
fields, native version 2 and additional hash fields require an explicit schema
extension and are rejected. This prevents silently dropping stronger integrity
information. The legacy inventory has no authoritative game-content hashes:
the catalog digest protects metadata consistency, not publisher authenticity or
previously unmeasured game bytes. Existing restore provenance rules still apply.

The default upload ID is the first 32 hexadecimal characters of SHA-256 over
`hallow.saved-catalog.id/1`, a newline, decimal owner, another newline and the
canonical inventory. This refines the original plan's random ID to make retries
of an identical inventory idempotent. An explicit ID is supported; conflicting
documents under one ID are excluded entirely. Separate changed source inventories
remain separate records; filenames are never used to merge versions.

Bounds: 1 MiB canonical inventory, 1.5 MB document, 2,048 files/parts, 240 UTF-8
bytes per safe relative path. Exact native TDLib server message IDs are retained;
no filename search replaces the authoritative part/offset/size references.

## Publish and recover

Both entry points initialize the account's Saved Messages chat with
`createPrivateChat(force:false)` and verify its exact private-chat owner before
searching. This supports a fresh TDLib database as well as a previously known chat.

`HallowSavedCatalogClient.publish` checks the current account and all part
references before sending anything. `getMessages` batches at most 100 references;
chat, outgoing state, final ID, exact caption and document size must agree.
Only then does it send the metadata document to the same account's Saved
Messages. A pending send response is insufficient: bounded polling must find a
final server message and read back the exact document bytes. An identical
confirmed document is reused on retry. No game originals are deleted, forwarded
or reuploaded by this client. Temporary staging is removed on completion/error.

`discover` uses bounded pagination, owner/sender checks, canonical envelope and
digest validation, then revalidates the exact source messages. It deduplicates
identical retries, rejects ambiguous IDs and reports partial/unverified results.
Limits are ten pages of twenty messages, 16 MiB of catalog document reads and
4,096 source-reference checks per refresh. Account changes and cancellation are
checked around asynchronous operations. The default document reader accepts only
bounded regular files in this app's TDLib/staging directories and rejects unsafe
paths, symlinks, hard links, size changes and incomplete downloads.

`HaloCloudLibraryModel` recovers saved icons before looking up a game service.
It keeps those icons visible when that service is unavailable. Account changes
clear stale rows. Play requires service availability plus exact verified handoff;
recovering an icon never implies a playable game. Icons currently use a built-in
symbol; custom artwork and stronger native-v2 catalogs remain separate work.

`TelegramGameStore.upload` publishes the commit after all game parts have final
server acknowledgements and before clearing its resumable job. Catalog failure
keeps the job resumable. The isolated app's `connectUploadedGame` also publishes
before attempting service handoff. Source registration is present in both build
generators and both native project source lists. Existing installed HALLOW has not
been replaced and therefore does not gain this behavior until an authorized
future release is installed.

## Verification and limits

The first real storage test now passes:
`Reports/local/hallow-live-catalog-20261028/recovery-v3/receipt.json` records a
fresh in-memory MTProto client recovering the published GTA catalog and checking
all202source references. One33308-byte catalog was sent to the owner's Saved
Messages; recovery sent nothing and downloaded only catalog bytes. Original
session/config/inventory files remained unchanged. This receipt qualifies the
MTProto route; the separate physical result below qualifies native TDLib.
`catalog_telegram.py` and
`Scripts/publish_hallow_saved_catalog.py` supply this engineering transport;
the customer app continues to use the shared native TDLib client.

The engineering CLI defaults to an offline plan. `--publish` requires an
already-authorized session, sends only to `me` and reads back the exact server
document. `--recover-only --published-binding /private/binding.json` forbids
sends and verifies an earlier confirmed publication. `--backoff-receipt` refuses
traffic before a recorded Telegram retry deadline. Metadata requests are paced;
identity is independently verified once for each immutable in-memory auth key.
Login/logout, bot messages, forwarding and deletion are forbidden in this test.
Keep its private binding/inventory/session files out of shared artifacts.

For the isolated physical test, launch with `--hallow-catalog-check`. This mode
allows only getMe/createPrivateChat/searchChatMessages/getMessages/downloadFile
on the catalog route, skips service/bot linking and blocks publication/handoff.
It writes `Documents/HaloCatalogChecks/latest.json` only after recovery; account
changes or a new refresh remove a stale record. Reports distinguish actual iOS
hardware from a simulator/Mac and injected readers. Compare the actual device
report's digest/build against the test receipt before accepting physical recovery.
Normal customer launches do not enable this engineering mode.

The physical iPhone 17 Pro Max now passes this check, including a second launch
without another login. Reports bind the actual native reader and signed test
build `20261028165221` to the same published GTA catalog digest. Independent
phone document readback matches all 33,308 catalog bytes. This test updated the
existing `local.HaloCubeNode` diagnostic in place; protected HALLOW remains
unchanged. It is not a clean installation under a new bundle identity.

For this engineering test only, `--hallow-auto-qr-check` plus a unique
`--hallow-catalog-auth-nonce=<32hex>` enables a private native QR handoff.
`Scripts/approve_hallow_catalog_qr.py` uses the owner's existing authorized
session and Telegram's official QR-login method, with app/build/API/run/age/URI
checks and verification of the returned authorization. Offline validation is
the default; `--execute` approves the verified own diagnostic. No code/password
or session key enters logs; the Ready state removes the private QR link.
The customer flow still uses normal in-app phone-number authentication.

Run from the repository root, with the sole build lane free:

```
python3 Scripts/test_hallow_saved_catalog.py --output /new/receipt-directory
CloudGaming/server/.venv/bin/python3 Scripts/test_hallow_cloud_play.py --output /another/new-directory
python3 Scripts/build_hallow_stream_app.py --output /new/unsigned-app-directory
```

Service regression tests run from `CloudGaming/server`:

```
.venv/bin/python3 -m unittest discover -s tests -t . -v
```

The optional `--existing-upload-metadata` flag on either test runner reads only
an authoritative local inventory and records counts/digests. It neither contacts
Telegram nor downloads parts. Keep that private inventory out of public bundles.

The initial component results remain in
`Reports/local/hallow-catalog-20261028/RESULTS.md`; their TDLib doubles/local HTTPS
tests did not publish a catalog. The newer
[live results](../../Reports/local/hallow-live-catalog-20261028/RESULTS.md)
qualify separate real storage and physical native library recovery. Full unified
shipping integration, a clean new-identity install, custom icons/v2 evolution
and the independent E0 execution allocation remain unqualified. No game was
executed and no 120-FPS, phone-resource or thermal result is claimed.
