# Original Arena streaming research

This is a real thin-client control: Mac simulation and Metal scene rendering,
required hardware H264 encoding, pinned TLS, then iPhone hardware decoding,
display, generated audio and touch/controller input. It is not GTA, a production
transport or Telegram CPU/GPU infrastructure. The shared protocol lives in
`PCGameRuntime/Core/Streaming`; the phone client in `App/HallowArenaStream.swift`.

Build one worker at a time on the existing Intel Mac:

```sh
python3 Scripts/build_hallow_video_host.py --output Reports/local/arena-worker
HALLOW_VIDEO_HOST="$PWD/Reports/local/arena-worker" .venv/bin/python -m unittest discover -s CloudGaming/nativeArena -p 'test_*.py' -v
.venv/bin/python CloudGaming/nativeArena/tls_server.py --producer Reports/local/arena-worker --directory Reports/local/arena-service --host YOUR_LAN_IP --width 1280 --fps 60 --duration 60
```

The Python environment needs `cryptography` (also required by the existing
cloud-service requirements). The opt-in hardware tests require a real Metal
device and supported encoder. Without `HALLOW_VIDEO_HOST`, those tests skip;
the TLS tests still execute. 640×360/30 and 1280×720/60 have executed on this Mac;
320×180 hardware encoding failed and is unqualified.

The service writes a **private** `client-config.json` with host, port, exact
certificate fingerprint and random token. Provision this file to the development
app's `Documents/HallowLab/stream-config.json`; do not commit/publish it. Test
identity expires after one day and is bound to the chosen IP. Restarting creates
a new identity/token/configuration. Wrong fingerprints, invalid server usage,
wrong host and untrusted certificates must fail; never bypass verification.

The development launch mode `--hallow-arena-stream` opens real touch controls;
`--hallow-arena-stream-validation` supplies automatic input. Both produce
account-free receipts in `Documents/HallowLab`. The library can also present
the stream as a cover. A bounded 40 s client and 45 s connection/session deadline
apply; this is not a five-hour test. Pause/Resume are ordered control messages,
and exiting closes input to request a final host report. The service supports
one session at a time, bounded packets/input rate, three in-flight producer
frames and client-side decoder backpressure. TCP/base64 JSON/PCM are research
choices and do not qualify loss recovery or production Internet latency.

Phone receipts distinguish decoded/enqueued frames from physical presentation.
Host `durationSeconds` records the configured session cap, so do not divide
frame counts by that value after an early input-EOF/user-exit termination.
Input-send-to-decode echo timing excludes screen photons. Nominal iOS thermal
samples do not measure surface temperature or guarantee no heating. Raw
session receipts remain under `Reports/local/hallow-mission-20261023`; selected
sanitized evidence is checkpointed under `Reports/hallow-mission-20261023`.
