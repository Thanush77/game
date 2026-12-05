# Windows GTA V on this iPhone: research and validation decision

Reviewed 2026-09-27. Target reported by the user: **iPhone 17 Pro Max,
iOS 27, 212 GB available**. The later USB preflight confirmed the model and
iOS 27.0 build 24A437; available capacity remains unverified. See the
[physical preflight](../Reports/iphone17-preflight.json) for the current
signing and device-setup blockers. **No GTA V execution or gameplay
has been verified in this project. A 100% compatibility guarantee is not
supported by the evidence.**

## Candidate selected for further evaluation

Evaluate Madeira's iOS port of **FEX + Wine ARM64EC + DXMT** before writing
an equivalent port ourselves. FEX handles x86-64 instructions, Wine supplies
Windows services, and DXMT translates Direct3D 11 to Metal. Madeira also
addresses iOS windowing and the single-process runtime model. Its author
reports Thumper and ULTRAKILL working, while explicitly describing the
project as experimental. These are upstream reports, not our device tests.
[Primary project](https://github.com/willfaust/Madeira).

This is a selection for investigation, not an integrated or approved
shipping backend. The current application still has no Windows execution
backend. PLAY remains disabled. The tiny Mac console harness is separate.

| Candidate | Evidence and relevance | Decision for this Windows installation |
|---|---|---|
| [Madeira](https://github.com/willfaust/Madeira) | Public iOS implementation with relevant CPU, Windows and graphics components | First candidate; unresolved source/build and physical-device gates below |
| [WiniOS](https://github.com/yanyantukebo1224/WiniOS) | Uses Madeira's component forks | Not independent confirmation of GTA compatibility; investigate underlying runtime first |
| [Juice](https://github.com/ExoCore-Kernel/Juice) | Experimental Wine/FEX work targeting a jailbreak/TrollStore environment | Its deployment assumptions do not meet the requested ordinary iOS development workflow |
| [Winlator](https://github.com/brunodev85/winlator) | Windows compatibility on Android | Android success does not supply an iOS build |
| [XeniOS](https://xenios.jp/compatibility/grand-theft-auto-v) | Xbox 360 GTA V reports range from no boot to unstable gameplay | Cannot execute the supplied Windows PE installation; a different platform/game build |

Vapor and reposted Madeira footage were also search leads. A usable Vapor
source/build and reproducible test record were not established in this
review; its [linked author post](https://x.com/play_vapor/status/2100557896203329735)
could not be retrieved. That is an evidence gap, not a finding that the
claims are false. Screenshots, reposts and predicted frame rates cannot
establish compatibility for our executable/device combination.

## Reproducibility findings

The [source lock](madeira-source-lock.json) records the exact reviewed
Madeira commit and three component gitlinks. We cloned the top-level tree
without recursively fetching or executing its dependencies. All three
component commits returned matching SHAs from the public GitHub API.
Consequently, the older build document's statement that those commits
were unpublished is no longer accurate for these three pins. Nested
dependency availability has not been exhaustively checked.

The [machine-readable audit](../Reports/madeira-preflight.json) records a
concrete source blocker: pinned Wine `loader.c` includes
`arm64ec_x64_export_iat.c`, but the corresponding public file returns HTTP
404. This is consistent with [upstream issue 20](https://github.com/willfaust/Madeira/issues/20).
The local source notes describe an untracked helper; we did not find a
generator supplying it. This is a source-completeness finding, not a
claimed full compiler run. Substituting a successful stub would invalidate
the runtime test.

[Build PR 14](https://github.com/willfaust/Madeira/pull/14) proposes
automation and its author reports an Apple Silicon build. It was unmerged
at review, and its 15-file change contains no missing helper or reference
to it. That reported result does not clear our pinned-source check. The PR
has not been applied or executed locally.

Our checkout also lacks the compiler/LLVM build inputs, several native
archives and Microsoft runtime DLLs listed by the
[build instructions](https://github.com/willfaust/Madeira/blob/8c050d03f4d89096e1e2e2c8bb44479fffd86619/docs/BUILDING.md).
Missing generated artifacts are setup work, distinct from missing source.
The build instructions retain unverified clean-build steps and warn about
Release-mode failures. We have not built, signed or installed Madeira.

Two source behaviors need adaptation to our requirements before reuse:

- `ContentView.swift` can select a remote Metal server using
  `DXMT_REMOTE_METAL`. The candidate build must exclude that execution
  path and demonstrate actual iPhone GPU work. A blank setting alone is
  weaker evidence than an excluded backend plus a device GPU capture.
  [Source](https://github.com/willfaust/Madeira/blob/8c050d03f4d89096e1e2e2c8bb44479fffd86619/app/Madeira/ContentView.swift).
- `JITAllocator.c` uses a private memory-accounting operation to exclude
  allocations from the application's footprint. Our build must retain
  ordinary OS memory accounting, use only legitimately provisioned
  entitlements, and measure behavior under those limits. This may change
  achievable memory capacity and performance.
  [Source](https://github.com/willfaust/Madeira/blob/8c050d03f4d89096e1e2e2c8bb44479fffd86619/app/Madeira/JITAllocator.c).

Madeira's September 24 licensing document describes an LGPL Wine branch,
GPL additions to FEX/DXMT, and an additional permission for the assembled
app. This differs from its older README license table. Preserve and check
the exact component notices before integration; do not assume upstream
MIT terms apply to every fork modification. No Madeira code or binaries
have been copied into our application.
[Component licensing record](https://github.com/willfaust/Madeira/blob/8c050d03f4d89096e1e2e2c8bb44479fffd86619/docs/LICENSING.md).

Reproduce the source/input audit from the project root:

```sh
python3 Scripts/check_madeira_candidate.py --verify-upstream > Reports/madeira-preflight.json
```

Exit **2 is the expected blocked result** for this checkout. The script
only reads files/tool versions and public source URLs. Offline mode omits
network checks and explicitly marks them unchecked. HTTP/network failures
remain unverified; only a successful HTTP 404 response establishes the
observed missing public file. This is not an execution acceptance test.

## This Mac and game storage

The current host is Intel, macOS 14.8.5, Xcode 16.1, SDK 18.1. Apple's
Xcode 27 notes require macOS 26.6 or later and Apple Silicon. This Mac
therefore cannot simply be upgraded to Xcode 27. The existing toolchain's
ability to pair, install and debug on the actual iOS 27 phone remains a
test, rather than an assumed failure. If the candidate needs newer SDK
features, use a compatible Mac or validate a source adaptation; no hardware
purchase or OS upgrade has been initiated.
[Apple release notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-27-release-notes).

The [Android inspection](ANDROID-GTA-INSPECTION.md) found a
127,267,058,000-byte archive. Its potentially partial index already accounts
for 127,894,624,532 unpacked bytes. Together that is at least **255.16 GB**,
exceeding the reported 212 GB. One extracted copy leaves at most about
84.11 GB before runtime, caches, saves, temporary files and additional
unindexed data. Capacity must be remeasured before transfer.

Use extraction on storage with enough space, followed by a single transfer
into the final phone container, or implement a bounded streaming extractor
that does not store the archive on the phone. The current importer accepts
folders, not RAR packages; streaming archive installation is not implemented.
The Mac's roughly 99 GiB free space also cannot hold the whole extraction.

The inspected executable is x64 PE32+, embedded version 1.0.3751.0, with
TLS and 447 imports. Those facts establish neither file authenticity nor
the selected renderer. D3D11 is an initial test hypothesis; verify the
actual loaded graphics DLLs. Use a complete legitimate installation for
game execution with its normal authentication path.

## Test method and stopping conditions

Record a result per exact app/component commit, executable hash, OS build,
device model, signing mode, debugger state and graphics configuration.
Keep device identifiers, account information, game data and credentials
out of exported reports. Fail a stage on incorrect output even if it exits
without crashing.

| Gate | Test | Required evidence before advancing |
|---|---|---|
| 0 — source/build | Recover the missing source or review a replacement revision; assemble dependencies and build Debug from recorded inputs | Repeatable unsigned ARM64 build; all notices; local rendering configuration; no unreviewed prebuilt runtime substitution |
| 1 — physical execution permission | After the user confirms USB connection, run a separate normally signed ARM64 probe under ordinary launch and Xcode attach | Page protections, API results, actual generated function result, crash log if denied; distinguish debugger-required from standalone operation |
| 2 — Windows execution | Run the original x64 console fixture through the candidate FEX/Wine stack on the phone | Exact output and exit code; then TLS, thread synchronization, DLL loading and exception fixtures with known outputs |
| 3 — Windows GUI | Compile and run `window-gdi.c` through that same stack | Real window, moving-square paints, input handling, completion log; no replacement native animation |
| 4 — Direct3D | Compile and run `d3d11-triangle.cpp`; add depth/texture/shader cases before GTA | Expected readback pixels, DXMT identification and an iPhone Metal GPU capture; cold/warm cache correctness |
| 5 — interaction/audio | Exercise physical controller, focus changes and a known audio waveform | Input reaches the Windows program; correct audio samples/timing; controller disconnect/reconnect handled |
| 6 — GTA startup | Import complete files, run required legitimate launcher, then GTA | Logs identify the actual executable and renderer; real title/menu output; report exact failed API/authentication stage if blocked |
| 7 — gameplay | Prologue, driving, camera/input, save/load and 30 minutes of play; three fresh process launches | Observe interactive gameplay; retain frame-time distributions, memory pressure, thermal state and crash/termination logs |
| 8 — standalone usability | Repeat after normal app relaunch and after phone restart without a Mac doing game work | State exactly whether debugger attachment is still required; test background/foreground and signing renewal separately |

Initial graphics target: about 720p, low settings, MSAA disabled and 30 FPS.
This is a target, not a measured outcome. Separate shader warmup from
sustained performance and record median/p95/p99 frame times and stalls.

For local-execution proof, exclude the remote renderer, capture local GPU
commands, and verify that another computer is not computing game frames.
Where the legitimate launcher permits offline play, repeat with network
disabled. A debugger connection is not remote gameplay, but its necessity
must be disclosed; an attached-debugger pass does not establish a standalone
consumer app. Do not bypass an online authentication requirement to create
an offline test.

Original September 27 stopping point: **Gate 0 — source/input audit blocked**.
Subsequent isolated FEX/Wine builds and physical permission tests are recorded
in [the current status](STATUS.md). The measured mmap/mprotect paths failed,
and standalone MAP_JIT allocation was denied. The
[interpreter investigation](INTERPRETER-INVESTIGATION.md) is the separate
non-JIT experiment. No GTA gate has passed.

A separate [native execution probe](DEVICE-PROBE.md) is prepared in parallel
with source recovery so the ordinary-launch/Xcode-debugger comparison does
not depend on a complete Wine build. This target never changes the main
application's runtime readiness.
