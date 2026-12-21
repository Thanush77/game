# Ready-made GTA runtime search, 11 December 2026

The creator redirects work away from implementing collision/rules components
and asks for an existing game package or tool. Collision source changes stay
as an unfinished, unintegrated prototype; no build or phone operation is active.

## Strongest inspected candidate

[andrewnakas/gtav-recomp v0.5.0](https://github.com/andrewnakas/gtav-recomp/releases/tag/v0.5.0)
provides an existing original-game runtime with a documented iPhone build path.
Its installer recompiles the owner's Xbox 360 executable and translates shaders
on a computer. This could supply original behavior instead of independently
recreating movement, vehicles, NPCs and combat. This is a candidate assessment
from upstream source/release documentation, not an executed HALLOW port.

Required inputs: owned GTA V Xbox 360 Disc 1 (Install), Disc 2 (Play), and
Title Update 27. ISO images or the documented extracted layout are accepted.
The current GTA Legacy Windows repack is a different version/architecture and
is not that input. The tool downloads do not include the game.

The release's Mac build requires Apple Silicon/macOS 15+, while this Mac is
Intel. Windows/Linux x64 packages have their own documented requirements.
An Intel-Mac host build adaptation has not been established. About 25 GB setup
space and 17 GB installed space are documented upstream; this checkout's disk
currently has about 8.6 GiB free. No large download/build was started.

The existing iPhone app uses the phone CPU/GPU and local game files. It does not
include HALLOW integration, Telegram-backed file reads, JSNOW surface-light
rendering or the user's <=10%/120-FPS/five-hour performance qualification.
The release author reports iPhone 13 mini figures around 37–41 FPS walking when
cool and 25–30 when hot. These are upstream reports on another phone, not our
measurements. A 120-FPS limiter option is not evidence of 120-FPS gameplay.

Inspected GPL-3 license header, release metadata, public app entry point and
native renderer/control file list. No complete source/provenance audit or
execution occurred. Any integration must preserve licenses, original inputs,
account/save data and current Play readiness checks.

## Other tools

- Five Star Port was already researched in FIVE-STAR-PORT-RESEARCH.md. Current
  direct GitHub source lookup still returns 404. This is not a newly verified
  drop-in source backend for HALLOW.
- mempage4k/glue5 returns GitHub HTTP 451 with a DMCA block. No mirror or blocked
  content was fetched.
- FiveM's documented installation requires an existing GTA V installation;
  it does not furnish HALLOW with an independent mobile execution engine.

## Input availability resolved: Xbox route excluded

The creator confirms he has no Xbox. The required owned console input is not
available; do not recommend buying a console or downloading replacement disc
images. Retain the existing PC copy. The Xbox-specific recompiler is excluded
from the current execution plan, rather than treated as ready for integration.

Follow-up PC-compatible search checked the public Winlator README: it runs
Windows x86_64 applications through Wine/Box86/Box64 on Android. Its APK is not
an iOS backend for HALLOW. Five Star Port's current FAQ/translation URLs were
unavailable through the browser; indexed old descriptions do not establish a
working current converter for this PC input. No verified ready-made runtime
accepting this PC copy inside HALLOW was found in these checks. A new game
download by itself would not fill that engine gap. The collision work remains
paused under the creator's instruction; no alternative implementation is
silently substituted.

Review artifacts: Reports/local/hallow-ready-runtime-20261211/review-v1/.
No copyrighted game package, release executable or new app was downloaded.

## Paused collision prototype

The independent YBN43 reader preserves all 30,622 polygons across three cached
original collision resources (29,540 triangles, 1,058 boxes, 19 capsules and
5 cylinders). In-memory preparation produces three separate nominal-query
payloads; layer selection/physical response remains unimplemented. Eleven
focused Python cases and 231 native sanitizer checks passed. The new extraction
CLI, original-data native queries, iOS compilation and runtime integration are
not verified. This is not GTA gameplay or a completed pipeline milestone.
