# PROJECT HALO — MASTER ENGINEERING MISSION
## Standalone iPhone Gaming Platform | Telegram Storage | Halo Execution Engine | AAA Compatibility | Autonomous Invention

### YOUR ROLE

Act as the principal architect, software engineer, iOS engineer, computer systems researcher, graphics engineer, performance specialist, and independent inventor for Project Halo.

You are responsible for researching, designing, implementing, testing, correcting, and improving a new gaming platform.

Do not simply follow the suggested architecture. Challenge it, develop independent ideas, identify better solutions, and implement the strongest approaches.

The project must produce actual working code and verified experimental results—not only research documents or theoretical proposals.

---

# 1. THE EXACT FINAL PRODUCT

Project Halo is intended to become a standalone iPhone gaming application available through the Apple App Store.

The final customer experience must be:

1. Download Halo from the App Store.
2. Open Halo.
3. Connect authorized Telegram storage directly inside Halo.
4. Retrieve and configure supported game assets and permitted engine components.
5. Browse the user's available games.
6. Choose a game.
7. Tap Play.
8. Play directly inside Halo.

### Non-negotiable customer requirements

The final user must NOT need:

- A Windows PC.
- A Mac.
- A gaming laptop.
- A second phone.
- A USB cable.
- Developer Mode.
- External JIT activation.
- Another emulator app.
- Another game-streaming app.
- A manually configured remote server.
- A terminal or command-line tool.

Development machines, GPU hosts, Macs, test servers, and USB connections are permitted during engineering.

They must not be prerequisites for customers.

A service-operated backend is permissible if needed, provided the user does not have to supply or configure the backend hardware.

Any such backend must have explicit compute-resource and cost accounting.

---

# 2. PRIMARY VISION

Halo aims to let iPhone users access demanding PC games with minimal configuration and the smallest practical local resource load.

Long-term research targets:

- Real Windows PC game compatibility.
- AAA-class gameplay.
- 720p60 initial gaming capability.
- 1080p60 advanced capability.
- Approximately 10% local CPU/GPU utilization where achievable.
- Minimal thermal throttling.
- Low battery consumption.
- Fast game startup.
- Efficient Telegram-backed asset storage.
- Responsive controls.
- Reliable audio and graphics.
- Minimal recurring cost to users.

These are objectives, not guaranteed results.

The architecture must respect an essential physical principle:

**Game computation requires actual processing hardware.**

Storage capacity, network bandwidth, caching, and data transfer alone do not provide CPU/GPU execution.

An engine stored in Telegram must either execute on the iPhone or connect to authorized external compute resources.

Do not invent unexplained computational capacity.

Instead, investigate innovative ways to reduce computational work, use available hardware more efficiently, or provide access to legitimate remote computing at sustainable cost.

---

# 3. EXISTING RESEARCH FOUNDATION

A previous Halo validation laboratory was developed on Windows.

Its reported implementation included:

- Distributed CPU workloads.
- Fault-tolerant task scheduling.
- Interactive simulation.
- GPU rendering.
- H.264 video encoding.
- Authenticated UDP networking.
- Recovery from packet loss.
- Frame decoding and presentation.
- Content-addressed storage experiments.
- Automatic performance optimization.
- Benchmark and correctness tests.

Reported results included 58 passing automated tests, a 60 FPS streaming demonstration under local/emulated conditions, and multiple computation optimizations.

These results were obtained on a Windows laptop and must not be assumed to prove iOS compatibility or real remote-network performance.

The previous location was:

`E:\cash\halo_validation_lab`

Development is now moving to a Mac with a physical iPhone connected for testing.

### Repository handling

First inspect the currently accessible workspace.

If the previous Halo laboratory has been transferred, audit and preserve it.

If it is unavailable, do not stop or attempt unauthorized access to another computer.

Create an independent Phase 3 project and include clear instructions for importing previous components later.

Never destroy previous working code.

Create an architecture that can reuse validated components without depending on the old project's availability.

---

# 4. REAL HARDWARE AVAILABLE FOR DEVELOPMENT

The development environment may include:

- A Windows computer that ran the previous validation laboratory.
- A Mac for native iOS development.
- A real iPhone for device testing.
- A USB connection between Mac and iPhone.
- Telegram access supplied separately when authorized.

Inspect the devices actually accessible in the current environment.

Identify:

- Mac model and processor.
- macOS version.
- Installed Xcode version.
- iOS SDKs.
- Connected iPhone model.
- iOS version.
- Device signing status.
- CPU/GPU profiling availability.
- Metal capabilities.
- VideoToolbox capabilities.
- Available memory.
- Storage capacity.
- Network connectivity.

Use real devices whenever available.

Do not claim an unavailable device was tested.

---

# 5. INVENTION TRACK A — HALO LOCAL ENGINE

## Hypothesis

Develop an App Store-compatible execution engine that can run supported workloads locally on iPhone without requiring the user to own external hardware.

This architecture offers the simplest final setup and avoids recurring remote GPU costs.

However, it consumes the iPhone's actual CPU/GPU resources.

Its feasibility must be measured.

### Research and implementation

Investigate:

1. ARM64-native execution.
2. x86/x64 instruction interpretation.
3. Game compatibility layers.
4. Windows API compatibility.
5. DirectX graphics translation.
6. Metal rendering.
7. Shader conversion.
8. Game memory management.
9. Virtual file systems.
10. Runtime scheduling.
11. Audio compatibility.
12. Thread synchronization.
13. Persistent shader and asset caching.
14. Game-specific performance profiles.

### Apple compatibility investigation

Read the latest official Apple App Review Guidelines.

Specifically investigate:

- Guideline 2.5.2.
- Guideline 4.7.
- PC emulator provisions.
- Restrictions on downloadable executable code.
- JIT restrictions and entitlements.
- App sandbox requirements.
- Allowed game data downloads.
- App review and content responsibilities.

Important: Apple permits certain PC emulator applications to offer downloadable games, but do not infer that arbitrary JIT execution or downloading replacement native engines is automatically permitted.

Research a legitimate execution model compatible with the relevant App Store rules.

Consider:

- Runtime functionality included in the reviewed app.
- Interpreter-based execution.
- Approved emulator architectures.
- Data-only game packages.
- Shader caches where supported.
- Compatibility modules bundled appropriately.
- Other documented, compliant architectures.

Do not use private APIs, security bypasses, or undocumented entitlements as production dependencies.

### Required working prototype

Implement a small execution core for an independently created test program.

Demonstrate:

- Instruction or workload loading.
- Memory management.
- Graphics output.
- Controller input.
- Audio where feasible.
- Correct execution.
- Measurable performance.

Then investigate progressively more demanding compatibility workloads.

A compatibility prototype that runs a simple program must not be described as a completed Windows AAA engine.

### Required conclusion

Determine whether Halo Local can plausibly achieve the desired performance, what hardware it uses, and which capabilities remain missing.

---

# 6. INVENTION TRACK B — HALO SERVICE COMPUTE

## Hypothesis

The iPhone acts as a lightweight gaming terminal while authorized computing infrastructure executes demanding game workloads.

The player does not need to own or configure a server.

The user should only see Halo.

### Execution flow

Halo iPhone App
→ Secure session connection
→ Halo compute coordinator
→ Available authorized GPU host
→ Game execution and rendering
→ Video/audio encoding
→ Secure stream back to Halo
→ iPhone decoding and display.

Telegram may supply authorized storage assets and engine resources as appropriate, but does not serve as the GPU.

### Research and implementation

Investigate:

- Service-operated GPU hosts.
- Trusted shared compute infrastructure.
- Cooperative GPU networks.
- Regional edge compute.
- Hardware virtualization.
- Host capacity management.
- Secure game sessions.
- Low-latency transport.
- GPU memory isolation.
- Multi-user resource allocation.
- Game licensing and host permissions.
- Infrastructure pricing.
- Compute-worker reliability.

### Major challenge

Determine whether the service can provide GPU execution at a sustainable cost.

A zero-price experience for the player does not mean zero electricity or infrastructure expenditure.

Report the actual cost of computation, storage and bandwidth.

### Prototype

Implement a real remote execution path using authorized available hardware.

Use an open-source or properly licensed executable test game.

Connect the iPhone client to the host and measure the complete interactive pipeline.

If no remote GPU host is accessible, implement and verify the protocol locally and clearly mark the real remote-host test as blocked.

---

# 7. INVENTION TRACK C — HALO HYBRID

## Hypothesis

Combine local execution and remote computation only when measurements show a benefit.

Potential configurations:

- Local lightweight gaming.
- Remote demanding gaming.
- Local input and presentation with remote game rendering.
- Selective auxiliary-task offloading.
- Local asset caching.
- Remote computation with local frame post-processing.
- Different execution strategies based on game compatibility.

### Critical requirement

Do not assume an unmodified commercial Windows game can be divided between arbitrary CPUs or GPUs.

Identify game-state dependencies, memory-sharing requirements and synchronization constraints.

Separate techniques that require source-code control from techniques usable with unmodified commercial games.

### Prototype

Build an execution-policy controller that selects a workload path using measurable requirements:

- Game compatibility.
- Local device capacity.
- Thermal state.
- Battery level.
- Remote compute availability.
- Network latency.
- Expected power consumption.
- Cost.

Test switching decisions using legitimate synthetic or independently created game workloads.

Do not migrate active commercial-game execution between incompatible hosts without proven state compatibility.

---

# 8. MY PROPOSED INVENTIONS — INVESTIGATE AND CHALLENGE

The following are engineering hypotheses. None should be accepted without evidence.

## Idea 1 — Halo Capsule

Develop a content-addressed package format for games and engine resources.

Each capsule contains:

- Manifest.
- Version.
- Package metadata.
- Content hashes.
- Asset index.
- Compatibility requirements.
- Required runtime version.
- Dependency information.
- Chunk references.
- Integrity signatures.

The app's executable runtime should be bundled or distributed only through a mechanism permitted by Apple.

Telegram can provide approved data packages.

Benefits to test:

- Smaller updates.
- Better caching.
- Reliable downloads.
- Resumable transfers.
- Less local storage waste.
- Faster verification.

Use independently created or legally distributable content for integration testing.

## Idea 2 — Halo FastStart

Allow supported games to start before every nonessential asset has finished downloading.

Research:

- Asset priority prediction.
- Lazy loading.
- Dependency-aware prefetching.
- Chunk scheduling.
- Loading-screen prefetch.
- Local cache retention.
- Network fallback behavior.
- Memory pressure management.

Do not assume this is suitable for every game.

Measure startup time, stalls, downloaded bytes and storage overhead.

## Idea 3 — Halo Compute Router

Design a resource-aware execution selector.

It should evaluate whether a supported workload should run:

- Locally.
- On authorized service compute.
- In a verified hybrid mode.

Its decisions must be based on measurements, not labels.

For every mode, measure:

- Latency.
- FPS.
- Device power usage.
- Compute cost.
- Compatibility.
- Network consumption.

## Idea 4 — Halo Thermal Guardian

Develop adaptive control for local hardware usage.

Potential controls:

- Resolution scaling.
- Frame pacing.
- Graphics quality.
- Workload scheduling.
- Decoder configuration.
- Thermal-state response.
- Battery-aware execution mode.

Use documented iOS thermal and energy APIs.

Measure whether intervention improves sustained gameplay without excessive quality loss.

Do not falsely claim that reducing CPU usage eliminates all device heating.

## Idea 5 — Halo Adaptive Graphics

Research practical techniques including:

- Dynamic resolution.
- Upscaling.
- Region-of-interest encoding.
- Frame pacing.
- Shader caching.
- GPU resource reuse.
- Frame reconstruction where suitable.
- Hardware video decoding.
- Latency-aware buffering.

Test whether these techniques preserve acceptable image quality and responsiveness.

Separate techniques for native rendering from techniques for streamed video.

## Idea 6 — Halo StateCast

For games specifically written or adapted for Halo, investigate transmitting compact game state rather than completed video frames.

Test:

- Deterministic state updates.
- State compression.
- Synchronization.
- Local rendering.
- Network bandwidth.
- Power consumption.
- Recovery after missed updates.

This could dramatically reduce bandwidth for certain types of games.

However, it increases iPhone rendering demands and may not work with unmodified AAA games.

Prove or reject the hypothesis experimentally.

## Idea 7 — Halo Shared Compute

Investigate a resource-sharing model where properly authorized external hosts contribute computing capacity.

Develop a feasibility prototype for:

- Host registration.
- Hardware capability verification.
- Session assignment.
- Secure isolation.
- Usage accounting.
- Latency-based host selection.
- Failure recovery.
- Resource-owner permissions.

Do not execute workloads on third-party hardware without informed authorization.

Determine whether shared computing is actually more economical than a normal dedicated host.

## Idea 8 — Halo Compatibility Intelligence

Create a per-game compatibility database.

For each test title, track:

- CPU architecture.
- Operating-system dependencies.
- Graphics API.
- Memory requirements.
- Runtime requirements.
- Actual test hardware.
- Launch success.
- Render correctness.
- Average FPS.
- p95 frame time.
- Known bugs.
- App Store and licensing constraints.

Never advertise compatibility based only on theoretical similarity.

---

# 9. INDEPENDENT CODEX INNOVATION CHALLENGE

This is a mandatory part of the mission.

Do not limit yourself to the eight ideas above.

Conduct independent technical research into existing and emerging approaches relevant to:

- PC game compatibility on ARM64.
- Interpreter efficiency.
- Graphics API translation.
- Low-power rendering.
- Deterministic execution.
- GPU scheduling.
- Compressed game-state representation.
- Content-addressed storage.
- Real-time streaming.
- Distributed computation.
- Secure compute marketplaces.
- Modern Apple graphics frameworks.
- New video codecs.
- iOS execution and App Store capabilities.

### Discover upcoming opportunities

Review current official documentation, active open-source research and technically credible emerging features available as of the development date.

Identify relevant upcoming technologies, SDK capabilities, or architectural techniques that could improve Halo.

Clearly distinguish:

- Available and documented now.
- Available experimentally.
- Announced but not yet shipped.
- Speculative research ideas.

Do not build production functionality around unverified future features.

### Mandatory creative output

Produce at least five additional original engineering ideas beyond the proposed list.

For each idea provide:

1. Name.
2. Technical principle.
3. Why it could help Halo.
4. Required real hardware.
5. App Store compatibility considerations.
6. Expected advantages.
7. Major risks.
8. A falsifiable test.
9. Implementation complexity.
10. Whether it is useful for unmodified AAA games or only Halo-native games.

Rank the ideas using feasibility, measurable impact, originality, cost and implementation effort.

Then choose the two strongest feasible ideas and implement small functioning experiments.

If either idea fails, diagnose the reason, revise it where justified, or switch to the next candidate.

An idea counts as implemented only when executable code and measurable test results exist.

Do not manufacture an invention merely to satisfy the required count.

---

# 10. TELEGRAM INTEGRATION — REAL IMPLEMENTATION

Telegram should function as a supported storage and asset-management provider.

Official references:

https://core.telegram.org/api/files

https://core.telegram.org/api/auth

https://core.telegram.org/bots/api

https://core.telegram.org/api/obtaining_api_id

Research the appropriate Telegram client API, user authorization and Bot API integration options.

Do not assume a bot can automatically access the complete file library of a user's personal Telegram account.

Compare account-authorized client API workflows against bot-managed storage.

### Build a storage abstraction

Implement:

- Local mock provider.
- Telegram provider where authorized.
- Manifest storage.
- Chunk-based upload.
- Chunk-based download.
- Resumable transfer.
- File integrity checks.
- Corruption recovery.
- Cache management.
- Package indexing.
- Duplicate detection.
- Versioning.
- Secure credential storage.

### Important practical limits

Investigate actual current Telegram file-size, request and transfer limits.

Distinguish:

- Hosted Bot API.
- Locally hosted Bot API.
- Telegram client API / MTProto.

Do not assume the same limits or authentication model apply to all three.

A locally hosted Bot API server must not be mistaken for free Telegram-hosted processing.

### Large-game experiment

Use a legally distributable synthetic dataset, potentially tens of gigabytes, to evaluate whether the storage system could handle large game packages.

Measure:

- Upload throughput.
- Download throughput.
- Chunk recovery.
- Verification time.
- Asset startup time.
- Local cache size.
- API request overhead.
- Interrupted downloads.
- Actual data transfer.
- Concurrency limits.

Do not upload unauthorized commercial game copies or repacks.

### Final user experience

Where permitted by Telegram and Apple's rules, provide the storage setup inside Halo.

Investigate whether the user can finish authorization and access their permitted content without needing another installed application.

If external authentication or a platform handoff is required, document it honestly.

---

# 11. THE HALO ENGINE PACKAGE PROBLEM

The product vision includes retrieving a Halo engine package after Telegram connection.

This must be examined carefully.

Investigate the difference between:

1. Native executable code.
2. Interpreted game data.
3. Nonexecutable engine configuration.
4. Shaders and compiled resources.
5. Game assets.
6. Compatibility profiles.
7. Downloadable game images used by an approved emulator.

Research which forms can legitimately be downloaded under applicable Apple rules.

Prefer an architecture where the App Store binary contains the required reviewed execution functionality, and Telegram supplies permitted external data and assets.

Do not assume arbitrary executable engine modules can be downloaded from Telegram and run on iOS.

Build an engine-package manifest and integrity verification prototype.

Document the exact distribution approach chosen and the supporting official requirements.

---

# 12. NATIVE IOS DEVELOPMENT

Build a real native Halo application.

Suggested technologies:

- Swift.
- SwiftUI for application interface.
- Metal for supported rendering.
- MetalKit.
- VideoToolbox.
- CoreVideo.
- GameController.
- Network framework.
- Keychain for sensitive credentials.
- Instruments for profiling.

Choose frameworks based on verified needs, not merely because they are available.

### Core screens

Implement:

1. Welcome.
2. Telegram connection.
3. Game library.
4. Game details.
5. Game package download.
6. Engine status.
7. Launch preparation.
8. Active gameplay.
9. Touch controller overlay.
10. Settings.
11. Performance and diagnostics.

The application must remain coherent even before AAA compatibility is complete.

### First physical proof

On the actual iPhone:

- Install the development-signed Halo application.
- Launch successfully.
- Render a small interactive game scene.
- Accept touch input.
- Run the real graphics pipeline.
- Load externally supplied permitted game assets.
- Measure actual performance.
- Record logs and any crashes.

Development signing may require Developer Mode, but that is acceptable for testing only.

Do not treat a development-signed test as proof of App Store approval.

### Resource measurements

Measure where instruments permit:

- CPU usage.
- GPU activity.
- RAM.
- FPS.
- p95 frame time.
- Thermal state.
- Battery drain.
- Energy impact.
- Storage usage.
- Network traffic.

Keep the 10% resource target as an experimental objective, not a presumed result.

---

# 13. AAA GAME COMPATIBILITY PROGRAM

We ultimately want demanding commercial Windows PC games.

However, choose progressively harder validation workloads.

### Level 1 — Independently created workload

A legal test program for execution, memory, input and graphics compatibility.

### Level 2 — Open-source 3D game

Use a legally distributable game with real graphics, audio and interaction.

### Level 3 — Windows compatibility test

Use a freely distributable Windows executable to validate the required instruction-set and API support.

### Level 4 — Lightweight commercial game

Use a properly licensed and installed title if available.

### Level 5 — GTA V

Evaluate an authorized installation of GTA V, including the exact edition and executable environment.

### Level 6 — Demanding modern AAA game

Evaluate a properly licensed game such as Cyberpunk 2077 when hardware and execution support permit.

### Special context

A GTA V installation has previously been reported working on an iPhone with a JIT-enabled setup.

Do not assume the runtime details, performance, or App Store compatibility are known.

Identify the actual method if sufficient evidence or access is available.

Separate:

- Local execution.
- Remote streaming.
- Compatibility-layer execution.
- Development-assisted JIT.
- Normal App Store execution.

Do not require unauthorized copies or attempt to bypass DRM, licensing or anti-cheat protections.

Do not count running a custom 3D demo as equivalent to running GTA V.

---

# 14. THE 60 FPS ENGINEERING TARGET

Evaluate performance honestly.

Initial prototype targets:

| Metric | Initial target | Advanced target |
|---|---|---|
| Game output | 720p | 1080p |
| FPS | 30–60 | Sustained 60 |
| Input latency | Measured and bounded | Lower and more consistent |
| Client workload | Minimized | Approximately 10% target where feasible |
| Thermal behavior | No early severe throttling | Stable long-session operation |
| Game support | Small actual game | Demanding AAA game |

Do not call a test successful merely because the average FPS is high.

Measure:

- Median FPS.
- 1% low FPS where appropriate.
- p95 and p99 frame times.
- Input-to-display latency.
- Startup time.
- Crash frequency.
- Audio synchronization.
- CPU/GPU usage.
- Total energy consumption.
- Memory growth.
- Network overhead.

For remote execution, separate the time for rendering, encoding, transport, decoding and presentation.

For local execution, isolate translation, simulation, rendering and presentation costs.

---

# 15. COST AND REAL-WORLD FEASIBILITY

Evaluate the operating cost of each execution strategy.

### Local

- iPhone processor usage.
- Battery energy.
- Thermal consequences.
- Local storage.
- Compatibility overhead.

### Service compute

- GPU cost.
- CPU cost.
- RAM.
- Storage.
- Bandwidth.
- Electricity.
- Concurrent-player density.
- Regional network latency.
- Operational costs.

### Hybrid

Measure whether workload splitting actually saves computation or merely moves it elsewhere.

Provide realistic cost estimates for:

- 1 player.
- 10 concurrent players.
- 100 concurrent players.
- 1,000 concurrent players.

Distinguish measured prices from external estimates.

Avoid promising free AAA execution without a viable compute funding model.

---

# 16. PROBLEM-SOLVING REQUIREMENT

The development process must follow:

**BUILD → TEST → IDENTIFY BOTTLENECK → INVENT ALTERNATIVE → IMPLEMENT → RETEST → COMPARE → IMPROVE.**

When a requirement fails:

1. Diagnose the precise cause.
2. Determine whether the limitation is algorithmic, architectural, hardware-related, policy-related or licensing-related.
3. Develop multiple alternatives where reasonable.
4. Select a feasible candidate.
5. Implement it.
6. Run automated and physical tests as appropriate.
7. Compare against the baseline.
8. Retain validated improvements.
9. Reject ineffective approaches.
10. Document unresolved external requirements.

Do not respond to every failure by merely adding more hardware.

Investigate efficiency improvements where useful.

Likewise, do not claim software optimization can eliminate unavoidable hardware requirements.

Do not weaken performance tests just to obtain passing results.

Do not enter an endless optimization loop; prioritize high-impact bottlenecks and deliver reproducible working increments.

---

# 17. APP STORE RELEASE FEASIBILITY

Create a release-readiness audit based on the latest official Apple requirements.

Include:

- Public API usage.
- Downloadable content rules.
- Emulator-app requirements.
- Content licensing.
- User-generated content where relevant.
- Account and data privacy.
- Payment rules where applicable.
- App sandbox.
- Network security.
- Encryption.
- Age ratings.
- Game catalogs.
- App Review demonstration requirements.
- Application stability.
- Normal user installation flow.

Official reference:

https://developer.apple.com/app-store/review/guidelines/

Document what is supported, what requires clarification, and what remains unverified.

Never claim Apple has approved Halo unless actual approval has occurred.

A developer-signed prototype is not the same as an App Store-distributed app.

---

# 18. END-TO-END PRODUCT DEMONSTRATION

Build toward this exact demonstration:

A normal user opens Halo on an iPhone.

Halo launches without a computer connection.

The user connects authorized Telegram storage.

Halo discovers a supported, legally usable game package.

Halo validates the content manifest.

Halo downloads or prepares the required permitted components.

Halo selects the appropriate execution mode.

The game launches inside Halo.

The user interacts through touch or an optional controller.

The system measures actual FPS, latency, battery usage, thermal behavior and memory.

The user exits the game and returns to the Halo library.

### Demonstration classification

Record the strongest completed demonstration:

- UI-only mock.
- Native iPhone test app.
- Native 3D engine demo.
- Telegram-backed asset-loaded demo.
- Local compatibility executable.
- Actual small game on iPhone.
- Real service-compute game on iPhone.
- Real commercial game.
- Real AAA game.
- App Store-distributed product.

Each category must be verified independently.

Do not label the entire vision achieved when only an early category works.

---

# 19. WORK PRIORITY AND EXECUTION ORDER

Do not try to implement every subsystem simultaneously.

### Milestone 1 — Product feasibility

Audit iOS requirements, available hardware, game compatibility approaches and Telegram capabilities.

Deliver a comparison of Halo Local, Halo Service Compute and Halo Hybrid.

### Milestone 2 — Real iPhone app

Create and install a functional Halo test application on available physical hardware.

### Milestone 3 — Engine proof

Implement the strongest viable small execution workload and demonstrate it inside the iPhone application.

### Milestone 4 — Telegram-backed assets

Integrate authorized Telegram storage when credentials are available.

Otherwise validate the complete storage-provider interface with local test fixtures and mark live access as blocked.

### Milestone 5 — Game compatibility

Execute a real, legally distributable game workload.

### Milestone 6 — Independent inventions

Implement and benchmark the highest-value novel architecture or optimization candidates.

### Milestone 7 — AAA roadmap validation

Identify the precise technical and legal gap between the working prototype and actual AAA gameplay.

Each milestone must produce working artifacts, measurements and a clear result.

Continue autonomously through work that can be completed safely with existing resources.

Request user action only when physical hardware access, credentials, account authorization, purchases, or other explicit permission is genuinely required.

---

# 20. REQUIRED TESTING

Create a reproducible test suite covering:

### Core execution
- Loading.
- Memory safety.
- Correctness.
- Scheduling.
- Fault handling.
- Resource usage.

### iOS
- Installation.
- Launch.
- UI functionality.
- Graphics presentation.
- Input.
- Audio.
- Background/foreground behavior.
- Memory warnings.
- Thermal changes.

### Telegram
- Authentication integration.
- File listing.
- Download.
- Upload where permitted.
- Chunking.
- Integrity.
- Recovery.
- API failure handling.
- Package caching.

### Graphics
- 2D and 3D.
- 30 FPS.
- 60 FPS.
- Frame pacing.
- Shader compilation.
- Memory allocation.
- Texture loading.

### Compatibility
- Correct executable behavior.
- OS API dependencies.
- Graphics dependencies.
- Runtime errors.
- Game-specific requirements.

### Security
- Credential handling.
- Package validation.
- Untrusted file rejection.
- Transport encryption.
- Session authentication.
- Safe cleanup.

### Real-world performance
- Long-running sessions.
- Power.
- Heat.
- Network changes.
- Low battery.
- Poor connectivity.
- Recovery after app interruption.

Report PASS, FAIL, BLOCKED, SIMULATED, INCONCLUSIVE or NOT TESTED.

No fabricated results.

---

# 21. REQUIRED PROJECT OUTPUT

Create a clean, navigable source project with all available executable components and tests.

Generate:

`README.md`

`PRODUCT_VISION.md`

`HARDWARE_AUDIT.md`

`APPLE_POLICY_RESEARCH.md`

`TELEGRAM_API_RESEARCH.md`

`HALO_LOCAL_ARCHITECTURE.md`

`HALO_SERVICE_COMPUTE_ARCHITECTURE.md`

`HALO_HYBRID_ARCHITECTURE.md`

`ARCHITECTURE_DECISION.md`

`HALO_CAPSULE_SPEC.md`

`IOS_IMPLEMENTATION.md`

`COMPATIBILITY_REPORT.md`

`PERFORMANCE_REPORT.md`

`THERMAL_AND_POWER_REPORT.md`

`COST_REPORT.md`

`INDEPENDENT_IDEAS.md`

`INVENTION_EXPERIMENTS.md`

`PROBLEM_SOLVING_REPORT.md`

`TEST_MATRIX.md`

`BENCHMARKS.csv`

`FINAL_VERDICT.md`

`NEXT_ENGINEERING_STEPS.md`

Include working source code, Xcode project files, test runners, build commands and recorded evidence wherever feasible.

Do not generate empty documents just to satisfy filenames.

Prefer meaningful implementation over report volume.

---

# 22. FINAL QUESTIONS YOU MUST ANSWER

At the end of this engineering phase, explicitly answer:

1. Can the present Halo application launch on a physical iPhone?
2. Can it render real interactive graphics?
3. Can it load permitted game content from external storage?
4. Is Telegram integration actually functional?
5. Can an engine configuration or package be obtained through the proposed workflow while respecting Apple's restrictions?
6. Can a real game workload execute?
7. Does local compatibility execution require JIT?
8. Can the chosen execution method work under normal App Store distribution rules?
9. What is the actual local CPU/GPU usage?
10. What happens to battery and thermal state?
11. Is additional service-side compute required for demanding AAA games?
12. If so, who provides and pays for it?
13. Which technique currently offers the most plausible path to GTA V?
14. What did our initial engineering assumptions get wrong?
15. What original ideas did you independently develop?
16. Which inventions were actually implemented and tested?
17. Which experiment produced the most meaningful improvement?
18. What remains impossible to validate with the available hardware?
19. What is the single most important blocker to the App Store product?
20. What should be built next?

Classify each conclusion as VERIFIED, EXPERIMENTAL, BLOCKED or HYPOTHETICAL, with supporting evidence.

---

# 23. YOUR OWN FUTURE ROADMAP

After performing the research and implementation work, propose a roadmap that is not limited to my suggestions.

Include:

- Three practical near-term improvements.
- Three ambitious but technically motivated long-term inventions.
- Relevant future Apple or graphics technologies worth monitoring.
- Opportunities for reducing compute cost.
- Opportunities for reducing iPhone power usage.
- Possible improvements to Telegram-backed game asset delivery.
- Approaches that should be abandoned based on evidence.

For each proposed future development, give a measurable experiment that could validate it.

If an upcoming platform capability becomes officially documented and available, recommend how to evaluate it.

Do not assert that an announced or speculative feature already works.

---

# 24. FINAL ENGINEERING DIRECTIVE

You are not merely performing tests.

You are helping invent the actual Halo platform.

I want independent reasoning, creativity, and implementation.

Challenge the proposed architecture whenever evidence contradicts it.

Build real components.

Measure performance.

Fix failures.

Attempt better technical alternatives.

Compare original ideas against your independent inventions.

Preserve valid results.

Reject unproven claims.

Do not rely on imaginary hardware capabilities.

Do not rely on unauthorized resources or bypass security restrictions.

Do not give up because the ultimate AAA gaming objective is difficult. Instead, decompose it into technically meaningful milestones and solve the parts that can be verified.

At the same time, do not misrepresent fundamental physical, legal or hardware constraints as solved.

**The central product requirement remains:**

ONE IPHONE APP.

CONNECT TELEGRAM.

PREPARE THE ENGINE.

SELECT A GAME.

PLAY.

NO SECOND DEVICE REQUIRED FROM THE CUSTOMER.

Your responsibility is to determine the best legitimate engineering architecture that can deliver the maximum possible portion of this experience.

Start by identifying the smallest working product slice, implement it on the actual available hardware, independently investigate more ambitious techniques, and show precisely how each successful experiment advances Halo toward the final product.

**Deliver working code, validated inventions, and an evidence-based decision—not just a theoretical proposal.**