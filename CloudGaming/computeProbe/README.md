# HALLOW compute-graphics feasibility probes

Original test geometry, CPU reference and actual GPU compute. No Direct3D/GTA
implementation, provider provisioning, network service or iPhone operation.
Run on an operator-authorized machine; this package cannot allocate Cocoon GPUs
or make a modified image trusted on the network.

## Actual results and limits

The Intel development Mac runs the Metal compute kernel, copies its actual
output into video buffers and requires hardware H264 encoding. An independent
Python reference checks every pixel and depth value in six64x36 cases, including
opposite draw orders and three positions. An ASan/UBSan C++ control checks the
same results plus extreme supported coordinates. Encoded frames then pass the
existing sealed H264 adapter/hardware decoder in keyframe-aligned batches.

The30-second640x360 run produced900encoded frames and900hardware decodes,
with13,824GPU pixel/depth comparisons and13,824CPU control comparisons. See
the matching public receipt for timings and source hashes. Service-time p95
does not establish smooth frame pacing: the shared Mac had scheduling outliers.
Decoding is a subsequent verification phase, not a concurrent/live stream.

CUDA is prepared source, **not compiled or executed on this Mac**. The Mac has
no NVIDIA GPU/CUDA toolkit. Its real preflight returns
`NOT_RUN_CUDA_TOOLCHAIN_OR_GPU_UNAVAILABLE` with exit2; it never silently renders
on the CPU. Neither a device name nor an allocation label verifies Cocoon
origin, confidential mode or attestation.

## Reproduce the qualified local control

From the full HALLOW workspace on Mac/Xcode, with the existing sealed hardware
decoder receipt available, choose a fresh directory and an idle build lane:

```sh
python3 Scripts/test_hallow_compute_probe.py --output Reports/local/compute-new-run --seconds 30 --width 640
```

This runs one compiler at a time, Swift threads2, a bounded30-second GPU probe
and hardware decoding. It uses at most one frame in flight in the producer.
Input is synthetic; no phone, Telegram account, game package or screen capture
is used. It refuses serious/critical Mac thermal states. Output frames are
bounded to64MiB total. Earlier receipts are preserved in fresh directories.

An additional local interactive control now uses `ComputeControl.swift` and
the existing TLS bridge. With `Scripts/test_hallow_compute_session.py`, a
qualified worker accepts ordered live input and Pause/Resume, freezes actual
GPU image hashes while paused, changes pixels with movement, retires on Exit/
disconnect, and starts a clean session after reconnect. Wrong credentials,
concurrent clients, stale input and malformed lengths are rejected. The current
loopback run captures55frames and subsequently hardware-decodes all55. This is
Mac development evidence, not a CUDA/Cocoon session. No phone change is implied.

The worker supports an explicit `--stdin-controls` mode and the TLS bridge's
`width fps duration report` invocation (currently30FPS). Live input is bounded
to4096-byte packets,120events/s and increasing sequence numbers. It maintains
position/pause state on the worker CPU and uses one frame in flight. These
controls are an original geometry experiment; AAA acceptance has moved to
`CloudGaming/gta/README.md` and the exact GTA target.

## Operator-side CUDA path

Prerequisites belong in an approved test image: Linux/x86-64, Python3.10+,
an actual NVIDIA GPU exposed to that image, an appropriate CUDA toolkit/driver,
and `nvidia-smi`. Optional video testing requires `ffmpeg`/`ffprobe` with the
requested encoder. No dependencies, drivers or CC settings are installed or
changed by these scripts. Use one full GPU first; do not infer MIG compatibility.

Keep the bundle's `Scripts`, `CloudGaming`, and `PCGameRuntime` directories at
the same root. Run from that root, choosing fresh output folders:

```sh
python3 Scripts/run_hallow_cuda_probe.py --preflight-only --output cuda-preflight
python3 Scripts/run_hallow_cuda_probe.py --output cuda-graphics --seconds 30 --width 640
```

The second command compiles the actual CUDA kernel using `nvcc`, runs it, copies
the output back and compares all six fixture images/depths with the independent
reference. A CPU fallback is not available. This command qualifies graphics
only. It does not encode or stream video.

For an explicitly approved encoding experiment, choose one encoder:

```sh
python3 Scripts/run_hallow_cuda_probe.py --output cuda-nvenc --seconds 30 --width 640 --encode nvenc
python3 Scripts/run_hallow_cuda_probe.py --output cuda-cpu-encode --seconds 30 --width 640 --encode cpu
```

These are separate experiments, not an automatic fallback chain. `nvenc` uses
`h264_nvenc`; `cpu` uses `libx264` with two threads on the worker CPU. Actual
CUDA-rendered BGRA frames feed the encoder, and `ffprobe` decodes/counts the
result and checks dimensions/codec. An unavailable or failed requested encoder
fails the experiment. ffprobe verification does not qualify phone hardware
decode, visual quality, concurrent end-to-end latency or maximum media queueing.

The scripts record source/artifact hashes and stage results. They always leave
`cocoonExecutionVerified`, `providerIdentityVerified` and `ccModeVerified` false:
those require independent operator allocation/approved-image/attestation proof.
No standalone script can attest itself merely by reading a GPU name.

## Before USB or GTA

1. Cocoon operator approves a suitable game workload/image and supplies an
   actual authorized allocation with the required network/storage access.
2. Qualify native graphics/encoding in that exact confidential configuration
   when available. Use this compute alternative as a separate experiment.
3. Run the CUDA graphics/encoder probe and verify provider identity/attestation.
4. Add real worker-side session input/Pause/Resume/Exit and an approved stream
   route. Current compute-probe controls are synthetic.
5. Only then prepare a signed HALLOW candidate and request iPhone USB connection
   for a specific video/input test. Do not ask for USB merely to repeat the
   already accepted original Mac Arena control.
6. Qualify Telegram restore/save access and full game runtime/graphics coverage
   before GTA. A two-triangle result is insufficient for AAA compatibility.

Research plan: `Docs/COCOON-GAME-CAPSULE-EXPERIMENT.md` in the full workspace.
Existing approved operator request: https://github.com/TelegramMessenger/cocoon/issues/79.
No new operator message is sent by these tools.

The source bundle includes GPLv3 text. It contains original source/protocol
only: no game files, credentials, account sessions or private raw test receipts.
