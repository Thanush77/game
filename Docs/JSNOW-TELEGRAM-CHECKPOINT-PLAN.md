# File-based state feedback: the next candidate

7 November 2026. Retain HALLOW + JSNOW + Telegram only, real original-game
behavior, minimal phone media/control/transport work, Telegram permanent storage
and the requested AAA/max-settings/120FPS/long-session thermal targets. None of
the game or performance targets is newly qualified by this work.

The creator's idea is to use Telegram's messages and files as the computation
medium. The earlier live finite-media result provides a real, narrow operation:
Telegram calculated small Boolean state updates while making a preview.

The new proposal is to return that result as a compressed video checkpoint,
then copy its encoded state into the next instruction file. HALLOW would move
encoded bytes and fresh controls; it must not calculate the new game state.
This avoids assuming a server decoder survives between unrelated uploads.
It is a proposed alternative to the stalled live-stream path, not a working
CPU/GPU, a proof of global novelty or a prediction of AAA success.

## Why investigate this before more livestream requests

Telegram's [media-file documentation](https://core.telegram.org/api/files#handling-audio-video-and-vector-previews)
describes server-generated scaled/trimmed video previews and the MPEG4 preview
type `v` in `document.video_thumbs`. The earlier own-media probes inspected
`document.thumbs` JPEGs, but did not record `document.video_thumbs`. Consequently
the old receipts do not establish that coded previews were present or absent.

| Approach | Actual evidence | Remaining assumption |
|---|---|---|
| Message forwarding, filters, timers | Documented server actions; prior investigation retained | No demonstrated output-to-next-operation loop with composable state computation |
| Persistent livestream decoder | Publishing/listener access; no returned playback segment | Actual server transformation, reference continuity and usable output |
| Finite media with opaque checkpoint feedback | Finite Telegram calculations already verified; coded-preview interface documented | A usable computed-state video checkpoint must actually be returned and reused |

The third approach needs fewer new interface assumptions for the next experiment.
This is an engineering prioritization, not a measured superiority or success
probability. The [continuous-state investigation](JSNOW-TELEGRAM-CONTINUATION.md)
and all unsuccessful attempts remain intact.

The earlier linked-channel idea remains recorded. Telegram documents
[channel-to-discussion forwarding](https://core.telegram.org/api/discussion)
and [scheduled messages](https://core.telegram.org/api/scheduled-messages),
but those descriptions do not establish a closed game-computation loop. Do not
silently infer recursion or arithmetic from message delivery alone.

## What is prepared

`jsnow/Runtime/TelegramMediaCheckpointCandidate.py` reuses the unchanged finite
state emitter. It adds bounded P-copy hold pictures and a contiguous MP4 muxer.
Holds tell a decoder to copy its preceding reconstructed picture. The producer
does not read or calculate that picture's state. No checkpoint import/compiler
is implemented yet: an actual returned codec format must be inspected first.

`Scripts/prepare_jsnow_checkpoint_experiment.py` prepared three files,58683bytes
total, under `Reports/local/jsnow-telegram-compute-20261107/checkpoint-approach-v1/candidates-v1/`:

- One literal hold control: initial literal pixels followed by90 copy pictures.
- Two fresh SET/RESET calculation candidates: existing state-update instructions
  followed by90 copy pictures, with no supplied answer or thumbnail.
- Both calculation cases request the static preview at the result timestamp.
  A static-preview timestamp does not guarantee the trim point of a video preview.

These are output-availability candidates chosen before submission, not proof of
interactive controls selected after a preceding server response. The repeated
hold pictures are verification aids; they are not distinct gameplay frames and
must not count toward120FPS.

The separate collector `Scripts/probe_jsnow_telegram_checkpoint_output.py`:

- Defaults to offline preparation; reads no account credentials or account data.
- Inventories `video_thumbs` explicitly, distinguishing an unrecorded field,
  a recorded empty field and an advertised-but-unverified video.
- In a later eligible explicit live invocation, uses only the existing owner
  authorization and one unattached own-media upload; no channel, call, message,
  profile change, bot, alternate account or paid resource.
- Would fetch at most one advertised `v` video, bounded to256KiB/512x512,
  without decoding source video, polling or supplying an answer thumbnail.
- Keeps every checkpoint/game qualification false even if bytes are returned.

No live invocation occurred in this continuation. The last recorded FloodWait
has no saved duration. The collector enforces a local24-hour quiet period from
that receipt; this is a conservative local policy, not a known server expiry.
Known later wait durations would also be honored. Nothing retries automatically
or uses a different account/endpoint to get around the limit.

## Required evidence before calling this state reuse

1. **Actually returned output:** one own-media request advertises and returns a
   bounded coded video. Documentation or a metadata flag alone is insufficient.
2. **Computed checkpoint:** inspect the actual MP4/codec/sample headers and
   locate a self-contained picture representing the result after computation.
   Do not select the initial literal bootstrap or an intermediate picture.
   Different container hashes alone do not prove transcoding or computation.
3. **Independent verification:** check returned pictures against the reference
   state table after receipt. The sender must not decode an answer and rebuild
   it as a new literal state. A JPEG-only result is insufficient for this opaque
   H.264 checkpoint proposal.
4. **Compatible import:** copy the returned coded state into the next candidate
   without changing its pixel-bearing data. Preserve actual SPS/PPS, frame/POC
   conventions, entropy coding and reference semantics. Implement only a
   supported, verified subset after seeing the real returned format; reject
   unknown formats instead of pretending to resume them.
5. **New causal input:** choose the next controls after receiving the prior
   result; submit the checkpoint plus only new operations, not the complete
   past operation history. Independently verify at least two successive updates.
6. **Exactness and recovery:** establish bit preservation, ordering, duplicate
   handling and restoration from the same authoritative checkpoint. Only then
   extend the computation/memory milestone. A small result is not full game RAM.

The coded state remains stored in Telegram. Copying it between requests may
require temporary client transfer buffers. State relay cost grows with checkpoint
size even if it no longer grows with session history; a full RAM upload per
game frame is not assumed to be a viable game architecture.

## Compression-error idea: conditional, not implemented

The state format uses bits represented by sample values0 and64. Returned video
could change those samples through scaling/compression. A proposed server-side
normalization model for the earlier classification bands is:

```
u = clip_0_255(5*x - 128)
v = clip_0_255(8*u - 128)
b = (v + 2) >> 2
```

As integer algebra, every input in0..20 maps to0 and every input in40..84 maps
to64. An independent66-value reference calculation is saved in
`checkpoint-approach-v1/normalization-algebra.json`. This is a mathematical
construction, not codec execution or observed error bounds. It has not been
emitted as codec instructions or applied to Telegram output. Its possible
mapping to [H.264 weighted prediction](https://www.itu.int/rec/T-REC-H.264)
needs actual codec parameters and independent conformance checks. Unknown
samples, resampled layouts and arbitrary game data do not automatically qualify.

Important distinction established during the next review: the earlier measured
bands describe the green channel after returned JPEGs were decoded to RGB by
ImageIO. They are not measured native AVC luma error bounds. The algebra cannot
be applied to an unseen returned Y plane using those measurements as evidence.
The three proposed single-reference weight/offset/denominator triples are legal
in a compatible Main-profile weighted-P path, but the frozen emitter disables
P weighting. No normalization path has been added or claimed to run remotely.

## Other correction and checks

The first-party RTMP publisher's onMetaData map used an AMF object marker.
It now emits the ECMA-array form specified by
[the FLV/RTMP metadata specification](https://veovera.org/docs/enhanced/enhanced-rtmp-v2.pdf)
and used by [FFmpeg's FLV writer](https://github.com/FFmpeg/FFmpeg/blob/master/libavformat/flvenc.c).
The corrected bytes have an independent wire fixture. This is a concrete
interoperability correction, not proof it caused the empty Telegram responses;
the corrected publisher was not tried live in this continuation.

Offline scope, syntax, epoch/bounds and redaction checks pass. A separate
single-thread decoder check reproduces all91 literal-control pictures exactly,
including90 P-copy holds, with no game state or calculation candidate decoded.
This validates the literal hold/mux path only. Source snapshots, raw artifacts,
test logs and receipts are retained under `checkpoint-approach-v1/`.

## Current boundary

### Coded-output inspection prepared offline

The next continuation added
`jsnow/Runtime/TelegramCodedCheckpointInspection.py` and
`Scripts/inspect_jsnow_checkpoint_video.py`. The collector now invokes this
inspection automatically after a future eligible coded-preview download. No new
live request has occurred and no server-generated coded checkpoint is available.

The inspector follows MP4 sample tables to locate exact compressed bytes. This
matters because a changed MP4 wrapper is not proof that the video was computed
or re-encoded. It compares exact SPS/PPS parameter bytes and length-delimited
VCL NAL bytes against the submitted program, separately from the container hash.
It identifies matches to the original bootstrap sample, which must not be
mistaken for a newly computed result. Different bytes remain unverified too:
they could represent another literal picture, corrupted data or a different
codec configuration.

The bounded subset accepts one nonfragmented AVC video track, local data,
single sample description, multiple chunks,32/64-bit offsets, explicit or
constant sample sizes and signed composition offsets. It limits files to256KiB
and512 samples; malformed ranges, overlapping samples, external data references,
unsupported encrypted/fragmented layouts and unknown AVC extensions stop
explicitly. Container dimensions and sync flags are reported as claims, not
codec or pixel validation. Movie edit mapping, SPS/PPS/slice semantics and
checkpoint import remain unimplemented. An IDR NAL alone is not a qualified
self-contained computed picture.

Independent local findings, retained under `checkpoint-inspection-v1/`:

| Check | Observed result | What it establishes |
|---|---|---|
| Existing94-sample candidate | FFmpeg stream copy and inspector extracted exactly the same21,346 coded bytes; every packet size/hash matches | Correct extraction on this local fixture, without pixel decoding |
| Identical candidate | Same coded sequence; sample1 matches the bootstrap; no novel IDR byte candidate | An unchanged upload is not qualified as a result checkpoint |
| Same candidate with changed wrapper | Container hash differs; all VCL bytes/parameters match | A metadata/container change cannot produce a state-reuse success |
| Invalid sample offset | Explicit `SAMPLE_OUTSIDE_MDAT` stop | Unsafe/incorrect byte maps are not silently accepted |
| Independent hand-built fixtures |13 container/identity rejection and success cases | Multi-chunk ordering, timing, bounds and false-positive checks; not H.264 conformance or Telegram execution |
| Collector scope |5 cases, including unknown output rejection and blocked-before-account behavior | Inspection cannot qualify reuse or bypass the existing admission gate |

The source candidate has just one IDR-coded sample: its literal bootstrap.
Its computed-state pictures are subsequent dependent samples. Returning or
remuxing that same source therefore does not supply an independent computed
checkpoint. The actual returned output must establish a usable result and its
reference dependencies before an importer is justified.

The first unit-test run had a fixture-construction error: a negative unsigned
offset could not be encoded before the inspector was called. The fixture now
uses a representable offset inside the wrong box. The initial source/test
preimages and failure are preserved. A mistyped offline output path was also
rejected before output creation and corrected; it did not access an account.

The byte maps follow Apple's
[sample-to-chunk](https://developer.apple.com/documentation/quicktime-file-format/sample-to-chunk_atom/sample-to-chunk_table),
[sample-size](https://developer.apple.com/documentation/quicktime-file-format/sample_size_atom/sample_size_table)
and [sync-sample](https://developer.apple.com/documentation/quicktime-file-format/sync_sample_atom)
descriptions. These references support the container interpretation, not remote
calculation or game compatibility.

The next evidence-changing action is still a single eligible own-media request
for an actual coded preview, followed by independent returned-picture validation
and the smallest import implementation justified by that real format. The
recorded unknown-duration FloodWait still enforces the local quiet policy; it
has not been probed for expiry and nothing is scheduled automatically. Adding
more local container checks cannot establish E3 in place of the missing output.

E3 remains open: no server-generated coded checkpoint has been obtained, imported
or reused. No general processor, graphics pipeline, GTA frame, AAA compatibility,
120FPS or extended phone thermal result follows. The serial upload/preview path
has not met a game-frame latency budget. This candidate reduces dependence on
unverified decoder residency; arithmetic scale, memory, rendering, delivery and
the requested user experience all still need their own direct evidence.

No USB connection or phone-side game execution is needed for this investigation.

### Returned-picture oracle prepared; still no returned checkpoint

7 November 2026, next implementation step. The collector now pins and snapshots
the reviewed candidate manifest, records its selected literal controls, and
records upload/request/response/download times separately. A changed manifest
requires an offline review rather than silently changing this single-request
experiment. The exact candidate bytes are frozen and hash-checked before account
initialization, then that same buffer is used for upload and comparison. No new
live request was made: the local quiet policy still applies.

`Scripts/analyze_jsnow_checkpoint_output.py` is a separate developer verifier.
It never supplies results to the sender. It requires a consistent completed
collection receipt, the frozen manifest, unchanged sources and matching output
artifact hashes. This is a local chain of evidence, not independent server
attestation. An offline/failed receipt is rejected before decoding.

Before any decode it rejects copied source samples and individual source VCL
NALs, including subsets, regrouped slices and changed nonzero reference-priority
bits. Exact and normalized byte identity cannot prove semantic nonequivalence.
Consequently automatic decoding also requires every picture to contain only
IDR/I slices and exactly one SPS/PPS pair. The source's inter-picture arithmetic
cannot enter this narrow decoder path. Returned inter-coded pictures require
review of the actual format/dependencies before a separate extraction/decoding
path is justified. This is an explicit limitation, not proof such output is unusable.
The supported initial observation layout is exactly128x48. Scaling, movie edits,
nonzero composition offsets and other unsupported layouts require review of the
actual returned format. No checkpoint importer or speculative format conversion
has been added.

For an eligible returned picture, the independent FFmpeg decoder uses native
8-bit planar luma with no resizing, rotation or color conversion, one thread,
explicit pixel/output/time bounds and error rejection. Decoded payload is bounded
to4.5MiB/512 pictures,10seconds CPU and15seconds wall time;32MiB is a per-allocation
cap, not a total-process memory claim. Each of24 blocks is
checked across all256 luma samples. The oracle distinguishes bootstrap, input,
intermediate and final-result layouts using independent truth tables. Tolerant
interior bands are diagnostics only; exact0/64 samples are reported separately.
Decoder frame order is not asserted to be compressed-sample/reference identity.
Even an exact result leaves self-contained checkpoint, reuse and G1 completion
false until dependency/reuse evidence is available.

The FFmpeg options follow its [pixel-format documentation](https://ffmpeg.org/ffmpeg.html#Advanced-Video-options)
and [decoder bounds](https://ffmpeg.org/ffmpeg-codecs.html). These describe the
local verifier; they do not establish any new Telegram computation capability.

Evidence is under `checkpoint-oracle-v1/` within the dated compute directory:

- Four deliberately literal local H.264 fixtures independently decode into the
  four expected stages, checking24,576 luma samples in total. These fixtures
  contain answers expressly to test the checker; they were not uploaded and are
  not source-calculation or remote-execution experiments.
- A malformed literal file is rejected by the actual decoder. The CLI also
  rejects the new offline collector receipt as lacking a recorded server result.
-24 picture/container cases,12 receipt/provenance cases and7 collector-scope
  cases pass. The initial copied-NAL regrouping failure is preserved; exclusion
  was strengthened from whole-sample identity to individual VCL identity and
  the narrow all-IDR/I decode subset. Final decoder fixtures exercise that gate.
- Original finite-state emitters, prepared candidate bytes and manifest remain
  unchanged. No account credentials, game payload, phone or multi-core build
  were used. Public documentation was consulted; Telegram account traffic was0.

The next live action remains G1 under the existing gate. No normalization or
importer should be built around assumed output parameters. There is still no
returned computed coded checkpoint, reusable remote memory, AAA gameplay,
120FPS result or long-session thermal qualification.

After a real eligible collector result, run the separate verifier with:

```sh
.venv/bin/python Scripts/analyze_jsnow_checkpoint_output.py \
  --receipt Reports/local/jsnow-telegram-compute-20261107/ACTUAL-COLLECTION/receipt.json \
  --prepared Reports/local/jsnow-telegram-compute-20261107/checkpoint-approach-v1/candidates-v1 \
  --output Reports/local/jsnow-telegram-compute-20261107/FRESH-ORACLE-OUTPUT
```

Placeholders deliberately do not name any existing live result. No real coded
output has been collected, and this command schedules no future account action.

Offline reproduction:

```sh
.venv/bin/python Scripts/prepare_jsnow_checkpoint_experiment.py --output Reports/local/jsnow-telegram-compute-20261107/NEW-CANDIDATE-DIRECTORY
.venv/bin/python Scripts/test_jsnow_media_checkpoint_candidate.py
.venv/bin/python Scripts/test_jsnow_checkpoint_output_scope.py
.venv/bin/python Scripts/test_jsnow_coded_checkpoint_inspection.py
```

For collector preparation, use the saved candidates under the dated evidence
directory and omit `--run-live`. Preparation schedules no future operation.
