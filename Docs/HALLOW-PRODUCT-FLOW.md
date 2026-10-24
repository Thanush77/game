# HALLOW product flow

Latest user clarification, 2026-10-24: engine/game storage and game CPU/GPU
execution must be in Telegram; iPhone receives video/audio and sends controls.
Cocoon is retired and no paid resources are authorized. Do not substitute a
rented worker, ask repeated budget/provider questions or advertise engine
upload as execution. The preceding standalone-worker discussion was corrected
by this latest instruction. Preserve all existing game/account/save data.

Current evidence boundary: Telegram engine-file storage/restore and original
Mac-to-iPhone streaming were tested separately. The Mac performed execution.
A subsequent broader review identifies Telegram Serverless: the official
platform documents V8 JavaScript execution on Telegram infrastructure. Earlier
platform-wide statements that no server-side code execution existed were too
broad. See CloudGaming/telegramServerless/README.md for the bounded GTA runtime
capability test. Public platform access is verified, but this project's test
has not executed there: the actual BotFather Mini App shows Serverless beta
and "You're on the waitlist"; the user confirms this state. Telegram must
grant beta access before a separate Serverless CLI token can be linked. A bot
API token does not substitute for this access. GPU/Windows/x64/encoding
capability and actual GTA remain unqualified.
Do not silently move game execution to the iPhone or invent successful tests.
The earlier architecture notes below remain history where they conflict.

2026-10-23 clarification: the consumer iPhone is a thin client. It presents
video/audio, sends touch/controller input, and handles UI/networking. Game
simulation, physics, graphics rendering and PC instruction execution belong
off-device. Native Arena and earlier Wine/jsnow runs are engineering controls,
not the final execution architecture. Telegram is the intended authoritative
store for game, save and engine packages. Actual execution on Telegram-provided
CPU/GPU hardware remains a research requirement, not an established capability;
record the real hardware/operator of every worker. Storing an engine package
does not itself execute it. An external development Mac must not be presented
as Telegram infrastructure or as a customer prerequisite.

The user explicitly includes GTA V and AAA games, long sessions up to five
hours, low heat and responsive controls. Consumer game installations and working
caches live on the remote worker; iPhone retains only account/settings/library
metadata and bounded media/input buffers. Existing diagnostic game data must
be preserved until migration is verified. Zero screen/radio/decoder energy or
guaranteed zero heating is not claimed. See `Docs/AAA-THIN-CLIENT-ACCEPTANCE.md`.

User-confirmed direction, 2026-10-20:

1. Install and open HALLOW.
2. Connect the user's own Telegram account inside HALLOW once, including normal authentication.
3. Select and upload a game. HALLOW shows upload, preparation and readiness progress.
4. Tap Play. HALLOW presents the game and its controls.

Android, Winlator and Windows are internal runtime components. Their desktops,
installers, configuration screens and diagnostic tools are not part of the
intended user flow. HALLOW must handle supported runtime preparation itself.
Users must not need a Mac, USB, VPN, developer settings, JIT preparation or a
separate helper app to play. This is the acceptance target, not a claim that
the current implementation satisfies it.

Use app-owned storage and user-selected files. Avoid unrelated permission
requests; required iOS consent and Telegram authentication cannot be silently
bypassed. Account access and file operations must be clear to the user.

Telegram holds the uploaded originals. HALLOW manages a bounded local working
cache and saves automatically; users must not configure runtime directories
or storage mounts. Actual rendering, startup time and FPS require device
qualification before they are advertised.

Retire obsolete generated builds, disposable caches and stopped diagnostic
VM copies. Preserve source, Telegram credentials/sessions/manifests, user games
and saves, active runtime inputs and useful rollback packages. Keep compact
source snapshots and results when retiring historical test packages.
