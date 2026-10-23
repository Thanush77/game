# Physical iPhone validation

Device: iPhone 17 Pro Max (iPhone18,2), ARM64e, iOS 27.0.1 build 24A446, paired over USB, Developer Mode and DDI services available. Mac: Intel MacBook Air8,1, 2 cores, 8 GB RAM, macOS 14.8.5; Xcode 16.1/Swift 6.0.2/iOS 18.1 SDK. SDK compilation does not imply availability of newer OS APIs.

HALLOW installs normally with the existing bundle ID and preserved Telegram Keychain group. The renewed development provisioning profile expires 2026-10-30 17:20:32 UTC. Source seals, signatures, build IDs and install receipts are retained. No debugger or JIT preparation was used for Arena.

Native control session v4: visible blue/mint/coral squares, audible sound, touch-driven blue-player movement, Pause/Resume/Exit confirmed by the user. Final report: 273 touch events, 216 movement steps, player position changed from (80,80) to (421.875,455.71875), pause 1/resume 1, clean exit after 176.386 active seconds. Scripted input count zero. The earlier raw UIKit touch path recorded zero events; explicit SwiftUI hit testing repaired the observable failure. Subsequent renderer/session binding hardening is not a proven cause of that earlier fault.

Storage-only Telegram test passes: authenticated existing account, 219 verified bytes, local cache absent before download, no local gameplay start. Account details and remote file IDs stay private.

Thin-client build v12 works on the physical phone. A missing test-certificate
server-authentication extension caused the initial TLS wait. After repairing
that and decoder backpressure/first-frame handling, the user confirms remote
video, sound and touch movement. Authored 30 s run decoded/enqueued 1,750 frames;
real-touch 40 s run 2,322, with 221 touch events and zero decode failures. The
host is this Intel Mac. Input pipe reads were corrected to return promptly.
Phone thermal samples stayed nominal; no five-hour or AAA heat claim follows.

The existing GTA V manifest is present in the account-connected app: 199 files,
202 parts and 48.86 GB declared. Read-only TDLib lookups resolved all parts;
both executable header samples match the Mac ZIP. No local GTA runtime started. Physical
controller, battery drain, long sustained thermal behavior, Internet streaming
and commercial-game gameplay remain untested.

Final v15 acceptance: user confirms Exit returns to HALLOW's GTA library.
Phone receipt is clean `user-exit`, 964 decoded/enqueued frames, 234 touch
events, acknowledged input 497, 481 echo samples (median 37.840 ms, p95 55.329 ms),
11 audio playback callbacks and zero decode failures. Host final receipt records
216 input-movement steps, Pause 1/Resume 1, 61 paused frames and zero failures.
Its `durationSeconds: 60` is the configured cap, not the shorter observed
session duration on user exit. The game worker stops and preserves its receipt.
The installed build is 20261023182432, signature verified, 365 source hashes
unchanged. Default consumer library cannot start the older local GTA runtime.
