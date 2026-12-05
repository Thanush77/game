# Five Star Port reference — checked 29 October 2026

The owner requested inspection of Five Star Port while native HALLOW work was
in progress. This reference does not authorize replacing HALLOW with another
app, installing its IPA, changing the performance target or using paid resources.

The developer's [technical description](https://fivestarport.site/about/) says
its specific GTA WebAssembly game build is converted to C with wasm2c and
compiled to ARM64 ahead of time. Its renderer consumes the engine's graphics
commands through Metal, with shaders translated and compiled before play.
Input goes to that engine's controller implementation. Assets may be local or
read through a server-backed cache. These are developer descriptions; we have
not inspected its current implementation or executed it.

This is relevant to reducing runtime translation work in HALLOW. It does not
describe execution on Telegram or an automatic converter for arbitrary Windows
PC executables. HALLOW's uploaded GTA Legacy Windows executable and its own
Wine/jsnow/DXMT path are a different input/runtime. A specific prepared WASM
port is not evidence that every uploaded AAA executable is supported.

The developer's [FAQ](https://fivestarport.site/faq/) describes an unlocked
frame-rate option up to120, with actual results depending on device/settings,
and reports heat-related slowdown. Its installation guide requires a particular
web-build asset layout, not a PC installation folder. Telegram is the release
distribution channel; phone hardware executes the port. These are not a
demonstration of HALLOW's <=10% load/no-long-session-heat/max-settings120 target.

The [v1.5.2 changelog](https://fivestarport.site/changelog/) reports lower CPU
cost at30FPS and reclaiming model memory after GPU upload; earlier notes
describe replacing frame-limiter busy waiting with sleep. Those ideas are
worth evaluating against our actual engine profiles. The published performance
figures are theirs, not measurements made on our iPhone.

The historical `kevinerikjs/gta5-ios-port` repository was fetched through the
connected GitHub API and returned404 during this check. The website FAQ also
says current source is not online. No source/license audit or code import was
performed. Do not assume public download implies current source availability.

Application to the current first-party work:

1. Retain offline/native compilation and actual byte/ABI checks; pursue larger
   proven regions rather than treating a GPU as storage.
2. Measure whether actual guest frame waits spin before replacing a wait;
   never alter guest clocks or skip game instructions to manufacture FPS.
3. Keep native touch controls connected to the execution engine, with release
   and lifecycle semantics. The new async-key path does this for a limited API;
   complete queued/raw/controller compatibility remains unqualified.
4. Track CPU/GPU time, distinct gameplay frames, memory and heat independently.
   A120Hz cap, intro presentation or component speedup is not the target result.

No Five Star Port app/code was installed or executed; main HALLOW and its data
were preserved. The separately compiled native HALLOW candidate is recorded in
`Reports/local/jsnow-20261029/native-input-app-v3/RESULTS.md`.
