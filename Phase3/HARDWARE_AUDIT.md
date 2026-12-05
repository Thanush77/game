# Hardware audit — observed 2026-10-24

| Component | Observation | Practical boundary |
|---|---|---|
| Mac | MacBookAir8,1, dual-core Intel Core i5, 8GB RAM | One two-thread build at a time |
| Mac GPU | Intel UHD Graphics617; shared1536MB; profiler lists Metal3 | Actual worker pipeline created/rendered; not an AAA-qualified GPU |
| OS | macOS14.8.5 /23J423 | Current release Xcode toolchain not installed |
| Tools | Xcode16.1 /16B40, iOS18.1 SDK | Development build works; see submission gate |
| Free disk | Fell below1GiB during this phase | No tens-of-GB materialization/extraction performed |
| Phone | Paired iPhone17ProMax /iPhone18,2, arm64e,256GB capacity | Actual development target, no simulator substitution |
| Phone OS |27.0.1 /24A446 from current devicectl details | Older build SDK does not prove current submission eligibility |
| Signing | Existing local.PCGameRuntime identity/team/profile retained | Development signing, not distribution approval |
| Network | Actual Wi-Fi LAN available; local TLS and loopback tests | Not an internet/cellular qualification |
| Storage session | Existing in-app TDLib session preserved | No account keys exported |
| External GPU | None supplied or allocated | No commercial Windows/AAA runtime tested this phase |

The device temporarily disappeared before installation and became available
again after the user reconnected/unlocked it. This is an engineering issue;
USB is not a proposed customer dependency. Final install/launch receipts stay
private because they include device and signing identifiers.

The worker and stream client require and query actual VideoToolbox hardware
encoding/decoding. This is stronger than merely requesting H264.
[Decoder property](https://developer.apple.com/documentation/videotoolbox/kvtdecompressionpropertykey_usinghardwareacceleratedvideodecoder).

HostMetrics currently gives footprint and OS thermal state. The local guest
screen adds process getrusage CPU time over wall time. GPU utilization and
battery energy need independent instrumentation; no percentages are inferred
from hardware codec selection. Long sessions remain untested.
