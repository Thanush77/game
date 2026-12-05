# Test matrix — fresh Phase3 unless explicitly historical

| Area | Test/evidence | Result/class |
|---|---|---|
| Guest semantics | Known registers, memory, colors, clamps | PASS, Swift release tests |
| Guest safety | Bad sizes/opcodes/registers, bad address, looping branch/fuel | PASS, rollback checked |
| Raster safety | Third full-screen clear exceeds independent pixel budget | PASS, no partial publication |
| Capsule | Corruption/size/runtime substitution | PASS; authenticity still requires trusted signature/index |
| Pacer |60s trace, changed controls/release, heartbeat, invalid clocks/reset | PASS,1800→120 |
| Pixel stamp |64 single-bit faults, wrong identity, wrap, sampling | PASS |
| Core total |7 Swift tests,0 failures | VERIFIED Mac release build |
| Storage/service |55 existing tests with fake Telegram/host transports | PASS; not a live bot/GTA session |
| TLS | Fragmentation/length, certificate/hostname, unauthorized session |3 PASS |
| Real host | EOF/Exit final report, Pause/Resume, live input before pipe EOF |3 PASS with actual Metal/H264 |
| Input lease | Open pipe, one hold, no refresh | PASS,118 baseline vs46 leased movement steps |
| Live Telegram |420-byte original guest; remote completion; cache absence; hash | PASS on actual iPhone TDLib session |
| Device guest |959 frames, correct independent final position, no JIT | PASS; CPU recorded; no physical FPS claim |
| Mac720p pipeline | Metal/HWH264/TLS/HWdecode positive pair | PASS4955 matching frame stamps |
| Mac fault | One metadata corruption, unchanged H264 pixels | PASS expected one mismatch |
| iPhone720p pair | Required HWdecode;4241 matching stamps; audio callbacks | PASS correctness;60Hz target NOT qualified |
| iPhone manual |268 touch events,238 host movement steps | PASS; user separately confirms full controls |
| Fresh manual pause count |0 in telemetry before deadline | NOT independently observed in this window |
| Historical phone control proof | Existing user/host receipts from earlier Arena runs | Preserve as historical; do not relabel as Phase3 |
| GPU utilization/battery/five-hour heat | No instrumented paired data | NOT MEASURED |
| Internet/cellular impairments | LAN/loopback only | NOT RUN |
| Tens-of-GB Telegram transfer | Insufficient free disk; no bulk commercial transfer | NOT RUN |
| Open-source3D/Windows/AAA game | No new qualified title/runtime | NOT RUN; exact GTA remains blocked |
| App Store distribution | Development install only; old build SDK | NOT VERIFIED |

Source/binary hashes are in Evidence/build.json, standalone test receipt in
Evidence/tests.json, and scenario-specific JSON in Evidence. Do not sum test
counts into proof of unrelated APIs or hardware. Preparation command errors
were corrected and are not counted as passing tests. Compile-only, simulated
input, human observations, hardware decode and physical display evidence are
kept distinct.

The additional640×360 fallback passes media/stamp correctness at about59.72Hz
decode sample cadence; the720p60 acceptance remains open. See Evidence/low-profile-summary.json.
