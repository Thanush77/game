# Telegram execution: continuous-state investigation

7 November 2026. The selected architecture is HALLOW + JSNOW + Telegram only.
Telegram must perform original game logic and rendering; the iPhone supplies
necessary media, network and controls. No extra execution/rendering host, GPU,
bot, Serverless or Cocoon is selected. This report does not qualify game execution.

In simple language: the earlier experiment let Telegram calculate the answer
to a small puzzle. This investigation asks whether we can keep that calculator
running and give it another instruction, instead of starting the puzzle again.
We reached a private streaming connection. We have not obtained a playback
segment or established that Telegram keeps the calculator's memory alive.

## What was built

- `jsnow/Runtime/TelegramRTMPTransport.py`: original, bounded RTMP chunk and AMF0
  transport, standard AVC packaging, optional AAC demux/transport and endpoint
  checks. No video decoder, renderer, game simulation or next-state evaluator.
- `Scripts/probe_jsnow_telegram_continuation.py`: creates a new private channel
  with one member, starts its RTMP call, publishes synthetic media, joins as a
  listener, refreshes the media location and requests bounded playback chunks.
  Stops the call and removes only the channel created by that invocation.
  No existing channel is used or changed; nobody is invited.
- `jsnow/Runtime/TelegramLiteralVideoControl.py`: a conventional320x240/15Hz
  transport control, with literal keyframes every three seconds and P-copy
  pictures between them. Its pixels are supplied inputs, not computed answers.
- Two offline test scripts cover wire framing/rejection, ordinary-control
  structure, invalid-fixture rejection before account access, redacted errors,
  rate-limit stopping and conservative output classification. These tests do
  not independently qualify full codec behavior, remote computation or gameplay.

Actual streams were sent only to the API-issued Telegram endpoint. Stream keys,
account IDs and access hashes were kept out of saved receipts. Existing session,
API configuration and game inventory bytes were checked unchanged in every run.
Apple's installed `afconvert` encoded one second of literal zero PCM for the
silent-audio transport control. This was synthetic media preparation, not local
game computation. The live probe never decodes its source video; no game
payload was decoded or read. A separate offline check later decoded only the
ordinary literal-video control, as described below. It did not decode the
state calculation or supply answers to Telegram.

## Observations, including stopped attempts

Evidence is under `Reports/local/jsnow-telegram-compute-20261107/`.

| Attempt | Observation | Boundary |
|---|---|---|
| `continuation-v1/receipt.json` | New private channel/call created; listener-before-publisher path did not complete | Telethon logged an RPC call failure and surfaced ValueError; no media sent |
| `continuation-v2/receipt.json` | Publishing first received `NetStream.Publish.Start`; listener joined;328 video messages written | Five successful stream-channel responses were empty; stopped at the explicit1MiB sender budget, not a proven server-state failure |
| `continuation-control-v1/receipt.json` | Publishing accepted, before audio fixture parsing | Local ADTS reader rejected a valid MPEG-2 AAC header; no media sent; failure and original source preserved |
| `continuation-control-v2/receipt.json` | Corrected AAC reader;33 small literal video messages and750 silence packets written; listener joined | Seven successful channel responses empty; no playback chunk |
| `continuation-control-v3/receipt.json` | Conventional320x240 keyframe/P-copy control plus audio;180 video messages and559 audio packets written | Four successful channel responses empty; next query raised FloodWaitError; no retry or further live request experiment |

Every created call was stopped and all five newly created private channels were
removed. No cleanup errors were recorded. No public username, invite, recording,
existing-channel change, explicit chat message, paid resource or phone action
occurred. Call lifecycle service messages were confined to the newly created
owner-only channels, which were removed. All original source/receipt versions
are retained; each attempt's sources are copied beside its receipt.

The source payload counters record bytes written to the RTMP connection, not
server acknowledgements of decoding or a media throughput benchmark. Nominal
video timestamps and15Hz control metadata are not measured game FPS. No returned
playback segment was available to check for transcoding versus forwarding.

`continuation-control-codec-v2/receipt.json` independently decodes two ordinary
IDR/P-copy/P-copy triples using the installed single-thread FFmpeg decoder.
All six320x240 YUV420 pictures exactly match the supplied literal pixels,
including unchanged copied frames. This verifies those control templates,
not the full live transport or Telegram decoding. The earlier codec-v1 attempt
is retained: the minimal local FFmpeg lacked a raw-H.264 demuxer. The successful
check used the existing three-picture MP4 wrapper with the control dimensions;
no elementary-stream instruction was changed to make decoding pass.

The last rate-limit receipt retains the exception class but not its wait duration;
do not invent an expiry time. Future diagnostic code records a nonnegative wait
duration when supplied, omits RPC text and schedules no automatic retry. No live
probe remains running. Do not change accounts, endpoints or identities to evade
the limit, or launch further requests to find out whether it has expired.

## Corrections made

1. Publish before joining the listener; that order completed in later attempts.
   This is an observation of the later runs, not proof that ordering alone
   caused the first RPC failure.
2. Keep the sender byte budget explicit. The first candidate exhausted it
   before all planned input pictures; subsequent candidate emission is bounded
   to90 ticks. Increasing a counter is not evidence of useful state execution.
3. Accept valid MPEG-2 and MPEG-4 ADTS identification bits for AAC-LC48k mono.
   Validate the synthetic fixture before authorization, channel creation or any
   network action. The failed preflight was initially followed by a live run;
   that run sent no media and cleaned up, and this validation-order mistake is
   preserved rather than silently removed.
4. Refresh `stream_dc_id` after publishing/listener join. A media-connection
   release error must not prevent attempting to remove the new test channel.
5. Report an empty output separately from returned-but-unverified chunks.
   Both remain unqualified execution; protocol transport is not a CPU/GPU.

## What remains and what comes next

Next investigation: [opaque coded-checkpoint feedback](JSNOW-TELEGRAM-CHECKPOINT-PLAN.md)
through the finite media path, which already produced small Telegram-side
calculations. This does not require assuming persistent livestream state.
The original publisher's AMF-object metadata has also been corrected to ECMA
array form. Neither change has a new live result; no service-limit retry ran.

E3 remains open. This investigation established publishing/listener access, not
resident state, lossless checkpoints, general execution, graphics or a game.
The earlier finite-media calculation/replay results remain unchanged.

The immediate unresolved prerequisite is ordinary end-to-end playback from this
first-party publisher. An empty ordinary control means the state candidate has
no usable negative or positive oracle yet. Do not attribute the missing output
to a particular codec, account restriction, decoder behavior or server failure
without additional evidence.

After the service limit is no longer active, the next justified live attempt
must address a specific diagnosed transport/media requirement. Inspect the
published codec configuration, packet timing, current media routing and actual
stream availability; do not repeat unchanged runs, increase load or create more
channels as a substitute for diagnosis. First obtain a bounded ordinary playback
segment. Only then use fresh state inputs and check whether returned independent
pictures prove server reconstruction rather than forwarding the source program.

Required success sequence:

1. Ordinary control produces a real returned segment.
2. Establish whether Telegram transformed its coded picture data.
3. Send fresh controls after observing earlier server output, without replaying
   the previous encoded history or evaluating the new state locally.
4. Independently verify newly returned state and continuity across segments.
5. Establish exact checkpoint recovery and input ordering before general memory,
   arithmetic, game compatibility or rendering claims.

No iPhone/USB is needed for this unresolved transport/state investigation. Do not
resume on-phone game execution as a substitute. No GTA frame,120FPS result or
long-session phone thermal result was produced.

## Public interface references

Telegram documents [RTMP publishing and chunk playback](https://core.telegram.org/api/group-calls),
including joining before querying channels and choosing the active media DC.
[TDLib's GroupCallManager](https://github.com/tdlib/td/blob/master/td/telegram/GroupCallManager.cpp)
routes channel/chunk requests to that DC. These specify client interfaces, not
proof of server decoding, persistent execution or performance. The distinction
also appears in [the client-side streaming decoder](https://github.com/TelegramMessenger/tgcalls/blob/development/tgcalls/group/VideoStreamingPart.cpp):
its retained decoder state is on the receiving client, not evidence of Telegram
server-side state. All execution qualification must come from actual results.

Offline checks, with no account or network access:

```sh
.venv/bin/python Scripts/test_jsnow_rtmp_transport.py
.venv/bin/python Scripts/test_jsnow_telegram_continuation_scope.py
```
