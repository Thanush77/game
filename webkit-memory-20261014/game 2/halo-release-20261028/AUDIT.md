# Release audit — 28 October 2026

Imported37 files; Downloads originals unchanged. IMPORT.json records archive/
original hashes; HANDOVER.original.md preserves supplied brief. Current entry
point [HANDOVER.md](HANDOVER.md); outputs [RESULTS.md](RESULTS.md). No GTA120 claim.

| Supplied finding | Current disposition |
|---|---|
| Synthetic60 software/socketpair data; failed loss case; no GTA/NVENC/iPhone120 evidence | Historical data retained; benchmark labels scene and observed decode rate. New local60 loss fixture passes, no game120. |
| Swift drops FEC; Python retries only on parity arrival | FIXED both receivers: retry affected group on data. One-loss/short-tail/reorder and two-loss refusal cross-language controls pass. |
| Parity header24+1180=1204, not1200 | Corrected declarations/tested geometry; original wire layout preserved. |
| Pending incomplete frames unbounded; weak packet consistency | FIXED eight-frame cap,4MiB encoded limit, exact geometry/flags/metadata/duplicates/rollover checks. |
| Wrong ProMotion key; helper unused | FIXED OnPhone key and connected helper. Refresh callbacks are not game frames. |
| Cross-device uptime subtraction called latency | REMOVED. Client echo RTT retained; motion-to-photon unmeasured. |
| Empty decoder callback can spin; no explicit hardware requirement | Output/display-driven bounded drain; required+queried hardware. Mac decode passes; phone pending. |
| No OS/controller input injection, only saved input snapshots | OPEN custom path. Managed input integration exists separately; real game verification required. |
| No audio in supplied path | OPEN. Managed GameStream/Opus work separate. |
| Telegram fetch flattens paths, ignores offsets, trusts sizes/prints hashes | REPLACED with exact-manifest adapter/shared verified preparer.73service tests pass including12new loader controls. Actual GTA offline plan and202 live document bindings pass; full real restore remains unqualified. |
| Encoder list mistaken for availability; software fallback allowed | VideoToolbox options now refuse fallback. Host throughput still needs runtime test. |
| Default intra-refresh makes recovery request no-op | Default real keyframes; software encoder control passes. Explicit optional rolling refresh remains unqualified for player. |
| UDP unauthenticated/unencrypted | OPEN lab transport. Managed authenticated GameStream remains product baseline. |
| iPhone16 profiles use iPhone15 dimensions/odd YUV height | Fixed16Pro2622×1206 / ProMax2868×1320; no zero compositor cost guarantee follows. |

## Evidence corrections

NVENC/phone120 estimates have no matching raw game/device run. Same-host latency
is not motion-to-photon;100% delivery does not mean120fps. Callback/sample counts
do not establish distinct presented game frames. HUD now leaves these unmeasured.

SOFTWARE-GPU.md says compute tests ran on the Mac while Serverless was waitlisted;
not measured Telegram throughput. A benchmark GFLOPS is not a universal hard
ceiling; one per-frame FLOP estimate is not all AAA workloads. No shared memory
alone does not rule out distributed rendering. These corrections do not create
available execution: no approved/configured Telegram or other game host exists.
Stored software is data until a physical processor executes it.

No suitable host supplied; no paid/additional hardware authorized. Telegram GTA
and phone verified27October; no re-upload needed. Do not overwrite/re-sign/remove
installed HALLOW local.PCGameRuntime. This review did not access phone/account or
send messages. Game/audio/input/authentication and physical FPS/load/thermal
acceptance remain required; “8 of9 delivered” is not a defensible release status.

Apple primary references:
[ProMotion](https://developer.apple.com/documentation/quartzcore/optimizing-iphone-and-ipad-apps-to-support-promotion-displays),
[OnPhone key](https://developer.apple.com/documentation/bundleresources/information-property-list/cadisableminimumframedurationonphone),
[hardware requirement](https://developer.apple.com/documentation/videotoolbox/kvtvideodecoderspecification_requirehardwareacceleratedvideodecoder),
[16 Pro](https://support.apple.com/en-us/121031),
[16 Pro Max](https://support.apple.com/en-us/121032).
