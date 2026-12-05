# Next engineering steps

## Immediate acceptance gates

1. The physical Phase3 guest, live Telegram restore, matched streams and
   manual touch check are complete. Next repeat longer controlled sessions
   with energy/presentation instrumentation and capture Pause/Resume events
   within the measurement window. Preserve build/session identity. USB is
   an engineering connection only; enqueue counts do not measure photons.
2. Add a clean distribution target with supported Xcode/SDK tooling; remove
   old experimental runtime links and audit privacy/licensing/signing. Verify
   account/save migration using a disposable test account before release.
3. Build a real compatibility ladder on an authorized qualified worker: open
   source 3D game, distributable Windows fixture, then licensed lightweight
   commercial title and the exact GTA edition. Require actual menus, input,
   audio and frame-time/energy receipts at each step.

## Three near-term experiments

- Replace JSON/base64 video framing with a versioned binary media channel,
  retaining TLS/authentication/bounds. Compare CPU, network bytes and p95
  input-to-decode on the same60s trace; reject if drops or latency worsen.
- Add a host/client monotonic-clock and presentation telemetry specification.
  Pair camera/high-speed input capture with frame lineage. Measure latency
  percentiles through actual display, not just decoder callback.
- Publish authenticated package identities and interruption-safe manifests.
  Corrupt/reorder/interrupt each range and prove exact recovery without
  overwriting saves or re-downloading verified chunks.

## Three ambitious research paths

- For cooperating games, transfer a deterministic execution checkpoint between
  workers. Test100 forced failures; require identical resumed state and an
  explicitly bounded interruption. Not applicable to arbitrary GTA memory.
- Decoder-first GPU admission plus verified asset-local placement: replay100
  cold/warm sessions, measure paid allocation time, startup and false accepts.
- Capability-bounded interpreter superinstructions and portable graphics
  operations: compare exact CPU/register/pixel traces with the simple engine,
  then measure total phone power. No downloaded native compiler/JIT assumption.

Apple currently documents Metal4, newer MetalFX neural upscaling and Game
Porting Toolkit4. Investigate on supported SDKs/hardware with runtime feature
checks; compare GPU time, image quality and total power against an unscaled
baseline. These have not been exercised by this Xcode16.1 build and do not
make Windows compatibility automatic.
[Apple Metal updates](https://developer.apple.com/metal/whats-new/).

Reduce service cost through actual allocation-time reduction, warm asset
reuse and admission control before considering GPU sharing. Benchmark each
with one session first. Reduce phone energy via hardware decode, fewer media
copies and restrained display/bitrate choices; require paired energy tests.
Telegram delivery should request only verified necessary chunks and persist
restart state. Large title throughput remains an actual transfer experiment.

Abandon: treating stored code as executing hardware; presenting local/laptop
FPS as an internet/iPhone/AAA result; requiring customer-side JIT; blindly
repeating a preflight without a new prerequisite; calling every standard
optimization a world-first invention. Preserve useful experiments and evidence.
