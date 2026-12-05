# Development environment inspection

Observed on 2026-09-26, before installing project dependencies.

| Item | Observed value |
|---|---|
| Mac | MacBook Air, model MacBookAir8,1 |
| CPU | Dual-Core Intel Core i5, x86_64; **not Apple Silicon** |
| Memory | 8 GB |
| macOS | 14.8.5 (23J423), Darwin 23.6.0 |
| Xcode | 16.1 (16B40), `/Applications/Xcode.app/Contents/Developer` |
| Swift | Apple Swift 6.0.2, swiftlang-6.0.2.1.2 |
| clang | Apple clang 16.0.0, clang-1600.0.26.4 |
| iOS SDK | iPhoneOS 18.1 |
| Simulator SDK/runtime | iOS 18.1, runtime build 22B81 |
| Other SDKs | macOS 15.1; tvOS 18.1; watchOS 11.1; visionOS 2.1; DriverKit 24.1 |
| GPU | Intel UHD Graphics 617, Metal 3 reported by System Information |
| Free disk before work | Approximately 98 GiB on the 233 GiB volume |
| Package manager | Existing Homebrew at `/usr/local/bin/brew` |
| Existing useful tools | Git, Python 3.13, CocoaPods 1.16.2, Ruby, Node, GitHub CLI |
| Not found on PATH | CMake, Ninja, XcodeGen, Wine, QEMU |

Existing developer tools were reused. No system package manager upgrades,
SDK reinstalls, purchases, subscriptions or paid cloud services were used.
Unicorn 2.1.4 is installed in an isolated project `.venv` for a Mac-only
conformance test. Project generation uses Python's standard library.

The iPhone 16 Pro Max / iOS 18.1 simulator was selected from the installed
runtime for a host UI smoke test. It is not an iPhone 17 Pro Max hardware
test and does not establish iOS 27 compatibility. No physical-device
deployment has been authorized or attempted.

Update 2026-09-27: the user reports an iPhone 17 Pro Max running iOS 27 with
212 GB available. These are user-reported values, not device measurements.
[Apple's Xcode 27 release notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-27-release-notes)
require Apple Silicon and macOS 26.6 or later. This Intel Mac cannot run
that Xcode release. Existing Xcode 16.1 pairing/debugging behavior on the
actual phone remains untested; no conclusion is inferred from SDK age alone.
See [the updated test method](LOCAL-GTA-RESEARCH.md).

[Apple's Xcode support table](https://developer.apple.com/xcode/system-requirements)
and [Xcode 16.1 release notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-16_1-release-notes/)
are the reference for SDK/host requirements. A newer connected device may
need a compatible Xcode/OS combination; verify its actual OS and pairing
result when the user explicitly starts USB testing. Do not assume that an
older SDK alone proves installation or debugging is impossible, and do
not automatically upgrade this Mac or purchase hardware.

Device serial numbers, hardware UUIDs, signing identities and account
information are deliberately absent from this report.
