# Service compute architecture

The available working worker is this Mac's CPU, Intel UHD 617 GPU and hardware
H264 encoder. `../CloudGaming/nativeArena/ArenaVideoHost.swift` executes the
original Arena simulation and Metal scene. The phone performs TLS networking,
control capture, hardware video decoding, audio playback and presentation.
Telegram storage and worker hardware are named separately in receipts.

```mermaid
flowchart LR
 T[Authorized Telegram storage] --> V[Verify manifest and allowed assets]
 V --> W[HALLOW worker: game CPU and GPU]
 W --> E[Hardware video encoder]
 E --> P[HALLOW iPhone: hardware decode and display]
 P -->|controls| W
 W -->|versioned saves| T
```

The current TLS research bridge authenticates before allocating its producer,
pins the certificate on iPhone, permits one active session and bounds packet
sizes, decode queues and in-flight encoder buffers. Exit closes the owned
producer and allows an orderly report. Phase3 optionally adds a 0.8-second
input lease and an in-band diagnostic stamp. They default off for ordinary
baseline usage.

Reusable service code exists in `../CloudGaming/server/hallow_cloud`: manifest
validation, preparation, independently verified ranges, archive constraints,
worker locks, game profiles, session records and pending-save recovery. Its
unit fixtures are local fakes; passing tests do not allocate a GPU or validate
a live bot, Windows runtime, multi-tenant isolation or provider economics.

For the customer product, HALLOW must operate and pay for qualified hosts,
prepare assets within the user's authorization, isolate each user/session,
automate allocation and clean up only disposable worker caches. Do not send
the user's TDLib session or whole account credentials to a worker. The existing
bot-forwarding design needs explicit in-app disclosure and consent.

No Windows/Linux GPU host is currently supplied. The Mac test is a development
control, never a customer prerequisite or a Telegram-owned GPU. A future host
must separately qualify graphics, encoder, game licensing and actual runtime.
