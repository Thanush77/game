# Telegram-side execution: first live finite computation

7 November 2026. Selected direction remains heavy execution on Telegram,
minimal iPhone media/control overhead and permanent Telegram game/save storage.
Native-phone compatibility expansion stays parked. These experiments establish
small server-side computations; they do not establish a PC-game executor.

In simple language: we sent Telegram a tiny calculation written as valid video
instructions, without supplying the answer picture. Telegram returned a new JPEG
picture containing the answer. Then we sent a sequence that changes eight bits
of state. The returned pictures followed the hold/set/reset instructions.

## What actually ran

The original H.264 generator writes conforming weighted-prediction operations.
An encoded sample of0 means false and64 means true. The fixed prediction
operation is `clip(64-a-b)`, which evaluates NOR for these samples. Two stages
evaluate `T=NOR(A,B); Y=NOR(T,C)`. Output pictures have zero residual and no
literal output pixels. This generator and fixed program were previously checked
locally; that earlier result was not Telegram execution.

The new route uses the existing authorized account and
[messages.uploadMedia](https://core.telegram.org/method/messages.uploadMedia)
with InputPeerSelf. This associates synthetic media with the owner without
sending a message. The
[video preview timestamp](https://core.telegram.org/constructor/documentAttributeVideo)
selects the computed final picture. No thumbnail or cover was uploaded.
Telegram returned JPEG previews, including retrievable full-size thumbnails.
The receiver fetched only those JPEGs; it did not decode the H.264 program.

This avoids depending on a large-channel conversion entitlement or starting a
livestream. It is a finite media-processing construction, not a new general
execution API. The public docs describe preview selection; actual circuit
evaluation is established by the live artifacts below.

| Evidence under Reports/local/jsnow-telegram-compute-20261107 | Observed result |
|---|---|
| access-v1/receipt.json | Existing authorization matches owner. One owned broadcast channel,one member,no active call. Read-only; no execution inferred |
| preview-v1/receipt.json | Two fresh input permutations of all eight Boolean triples; same frozen two-stage prediction program; no supplied thumbnail/cover; server JPEGs returned |
| preview-analysis-v2/receipt.json | Both JPEGs match all64 final blocks and4,096 interior pixels each; neither literal inputs nor the intermediate result matches |
| state-v1/receipt.json | Four successive prefixes,8 state lanes; new controls chosen after each preceding server return; no sender state evaluation or answer feedback |
| state-analysis-v1/receipt.json | Every prefix matches all24 blocks/1,536 interior pixels. Hold,set/reset,conflict-reset priority and later hold qualify |
| evidence-negatives-v1/receipt.json | Changed input layout,changed final control and invalid control chronology reject; original evidence unchanged |

Pixel levels were0 or55 in the two fixed-circuit JPEGs. Classification bands
were declared before pixel decoding: zero0..20,one40..84; all other values are
indeterminate. Apple ImageIO/sips decoded only bounded,validated JPEGs into
uncompressed BMPs for independent inspection. The first analyzer attempt is
retained: the existing minimal FFmpeg build lacked image2pipe. Switching to
ImageIO fixed the verification tool without changing the input or pixel bands.
This did not add a local H.264 execution path.

Six unattached synthetic uploads totaled204,410bytes. No message,channel,
profile change,call,bot,Serverless,Cocoon,paid host or iPhone action occurred.
No game payload was accessed. Original authorization/configuration/inventory
files remain unchanged; credentials and account/document references are absent
from the public receipts. Unattached uploads have a service-managed cache
lifetime; no deletion/expiry guarantee is claimed.

## What the state result means

The state program uses actual decoder reference pictures:

```
T      = NOR(previous_state, SET)
S_next = NOR(T, RESET)
```

Only initial state and literal SET/RESET bits are sent. Reference copying and
both NOR stages execute during Telegram's preview generation. The producer
never evaluates S_next. The independent verifier evaluates the reference table
after receiving the JPEGs; that verification is separate from producing them.

Each upload contains the initial state and all encoded operations so far.
Consequently this demonstrates sequential state reconstructed by replay. It
does not demonstrate a resident decoder shared across requests,lossless game RAM,
recovery from a remote checkpoint or interactive arbitrary game execution.
The later hold has the same returned JPEG hash as the preceding state, which is
consistent with the independently checked state staying unchanged.

Recorded control-choice-to-return intervals were approximately1.107,2.082,
0.575 and1.336seconds. Those include packaging,upload,server processing and JPEG
retrieval. They are not isolated execution timings,FPS or a stable benchmark.
The observed path is not a120FPS interactive delivery path. Nominal video
timestamps do not measure computation speed. Telegram's hardware type and its
CPU/GPU utilization were not measured.

## Execution checklist, in order

- [x] E0 Keep execution-location/provenance explicit; keep native-phone work parked.
- [x] E1 Demonstrate finite composable logic in actual Telegram processing,
  with changed inputs and newly generated output rather than a stored answer.
- [x] E2 Demonstrate bounded sequential state reconstruction through that
  processing. Qualified scope is8 lanes/four prefixes by replay only.
- [ ] E3 Establish an authorized incremental state mechanism that accepts new
  inputs without replaying all previous work. Define checkpoint identity,
  lossless state recovery and ordering. This is the next real dependency.
- [ ] E4 Establish useful bulk arithmetic,memory addressing,branching and
  bounded resource/latency behavior. NOR completeness alone does not close this.
- [ ] E5 Map legitimate PC execution/Win32/graphics/audio onto the established
  server mechanism and qualify original-title behavior. Existing Mac components
  may be reference material; they do not allocate execution on Telegram.
- [ ] E6 Connect actual game output,input and saves to HALLOW's fixed customer
  flow. Unsupported titles remain unready.
- [ ] E7 Demonstrate actual interactive GTA first,then qualified additional
  titles,requested graphics/120FPS and extended-session phone load/heat.

The full Telegram game-executor milestone remains open. No probability of AAA
success,no RTX5090-equivalent power and no universal compatibility follows from
these finite results. Global originality has not been established.

## Subsequent continuous-state investigation — 7 November 2026

The next candidate is [file-based coded-checkpoint feedback](JSNOW-TELEGRAM-CHECKPOINT-PLAN.md):
reuse a server-generated video result as opaque state rather than assuming a
decoder persists across uploads. Three finite candidates and an offline-default
coded-preview collector are prepared. No new account requests occurred;
checkpoint retrieval/reuse and E3 remain unqualified. Earlier receipts did not
record video_thumbs, so no presence/absence conclusion may be drawn from them.

A first-party bounded RTMP publisher now connects to Telegram's API-issued
endpoint; private listener join also completed. No playback segments were
retrieved. The small state candidate and ordinary literal-video controls had
empty stream-channel responses; the latest conventional control hit FloodWait
and stopped without retry. All five new owner-only test channels/calls were
removed/stopped; existing account/game/inventory bytes stayed unchanged.
Publishing acceptance does not establish server decoding or state retention.
E3 remains open; native-phone execution remains parked. See
[the investigation and actual boundaries](JSNOW-TELEGRAM-CONTINUATION.md).
No live probe or automatic retry remains running.

## Next dependency and legitimate experimental boundary

The current upload method exposes immutable media,not a decoder-session handle.
The documented [streamed upload](https://core.telegram.org/api/files#streamed-uploads)
flow permits producing file parts before the final size is known; it does not
establish decoder continuation or in-place game RAM. Do not label it state reuse
without direct evidence.

Continuous media remains a possible research input,not an enabled compute path.
The [published RTMP receiver](https://core.telegram.org/api/group-calls#downloading-media-chunks)
uses1second chunks and a customary playback buffer; it does not establish a
low-latency stateful processor. No call was active in the initial access snapshot
or created by the finite-media phase. The subsequent private-call investigation
above retrieved no playback output. A candidate must establish actual server
transformation,reference continuity,returned state and useful latency together.

Do not rely on cross-user decoder memory,malformed media,parser vulnerabilities,
unauthorized state access or rate-limit evasion. If no qualifying continuation
mechanism can be established,report E3 as unresolved; do not replace it with
phone computation or silently call this finite decoder a game CPU/GPU.
