# Distribution readiness — not ready for submission

The current app is development-signed and installed on one paired iPhone.
This proves build/sign/install, not App Store approval, distribution entitlement
or consumer onboarding. The target flow is open → connect Telegram → upload →
Play; the customer must not need development hardware or manual JIT preparation.

Apple's current [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
include streamed games and PC emulator apps under 4.7, with additional
requirements in 4.7.1–4.7.5. Applicable privacy, moderation, indexing/linking,
age-rating and payment rules require a product-specific review. Guideline 2.5.2
also governs downloaded code. A stored engine artifact is not permission to
load executable code into the iPhone app.

Before submission:

- Ship the qualified thin-client game flow and authorized provider, with clear
  session failures and recovery, truthful availability and support/cost limits.
- Remove diagnostic launch hooks, developer/JIT/debugger preparation, probe
  interfaces, private-API/exceptional execution paths and background audio
  keep-alives from the release target. Preserve separate research evidence.
- Keep fetched game/engine execution on approved remote workers. Verify package
  authenticity, safe extraction, version policy and worker isolation.
- Complete privacy disclosures, Telegram account permissions/session protection,
  deletion/export behavior, consent and credential handling. Never publish test
  tokens, account identifiers, signing profiles or private keys.
- Qualify touch/controller/accessibility, interrupted-network recovery, saves,
  background/foreground behavior, sustained thermals, battery and real latency.
- Complete game/service licensing and required terms, age/catalog and billing
  behavior, App Review access, distribution signing and TestFlight testing.

These are outstanding release requirements, not evidence that Apple has rejected
this product. The thin client uses public Network, VideoToolbox and AVFoundation
APIs; the larger research app still contains historical experimental runtimes.
