# Local GTA V Lite ZIP — static inspection, 2026-09-27

**The smaller package is present. It has not run on an iPhone, and the
application still lacks an integrated Windows execution/graphics backend.**
Android reports do not establish the necessary iOS execution permissions,
driver compatibility or performance. No 100% guarantee is justified.

The user supplied `GTA V LITE V13.2 OptiJuegos.zip` in Mac Downloads. We
read the ZIP central directory and selected small entries; we did not
download it again, execute its payloads, install its crack tools, modify
the original or extract the whole game.

| Observation | Result |
|---|---|
| Archive bytes | 47,154,931,278 — 47.15 GB |
| Declared extracted bytes | 48,989,524,547 — 48.99 GB |
| Entries | 921; stored/DEFLATE methods |
| Game folder inside ZIP | `GTA V LITE V13.2 OptiJuegos/gta_data` |
| Executable | `gta_data/GTA5.exe`, 46,263,280 bytes |
| PE / architecture | PE32+ / x86-64 |
| Embedded version | 1.0.2845.0, version strings and fixed-version structure agree |
| Requirements observed statically | TLS, relocations, 445 imported symbols in 33 DLLs |
| Executable SHA-256 | `e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7` |
| Execution | Not attempted |

The complete central-directory list had no detected traversal, duplicate
case-folded paths, symlink entries or encryption flags. This is a metadata
check, not a malware scan or full archive-integrity result. Python's ZIP
reader verified CRCs for the selected entries actually read, including the
executable, settings/readme texts and two saves. Most asset payloads remain
unread. Archive CRC consistency does not establish game authenticity.
[Machine-readable report](../Reports/gta-lite-inspection.json).

The index also declares `gta_data/common.rpf` and the `update` and `x64`
directories required by the current folder importer. This establishes the
expected package layout only; it is not a completed import or a check that
all files needed for gameplay are present.

## Included save

The ZIP contains both of these under
`extra/Partidas guardas y Completas/Partida Completa/`:

- `SGTA50015`
- `SGTA50015.bak`

Each is 536,184 bytes and their SHA-256 values match:
`6aee744f549aaa14fff0743d411d225b751c21dfaee6be1535d0978555857419`.
The directory describes a completed save; its actual progression and
compatibility have not been loaded or verified. A `.bak` beside an identical
file is a supplied duplicate, not a backup of any future player progress.

For a standard Windows GTA V profile, Rockstar documents a directory under
`C:\Users\<user>\Documents\Rockstar Games\GTAV\Profiles\<profile>`.
An iOS compatibility runtime must map that into its own sandbox, and the
actual active profile must be identified after the legitimate game/launcher
creates it. Do not assume a random profile ID or use a crack-specific path.
[Rockstar profile-location documentation](https://support.rockstargames.com/articles/4YCEXeZHZXBkQuzdTJcqLB/rockstar-games-error-code-17).

When the runtime reaches a usable profile, copy a compatible save into the
identified profile with the game closed, preserve any existing save first,
and test loading it. Keep the source in place. This can change story
progress; it does not replace the Windows runtime or repair missing game
assets. No save has been applied or game profile fabricated in this project.

## Package-specific limits

The included readme identifies removed/downscaled content and reliance on
a crack, and the directory contains crack tools. These were not executed
or integrated. This report does not certify a legitimate installation or
make the supplied authentication workaround part of our application.
Runtime development continues with original Windows fixtures and the
normal launcher/authentication requirements.

The bundled `settings.xml` presets use 800×600 and aggressive quality/LOD
reductions; their “ultra” label refers to optimization, not high visual
quality. They are not tested iPhone profiles. Applying them cannot be
reported as optimizing iPhone 15–18 Pro/Pro Max devices. Per-device tuning
requires local rendered frames, frame-time measurements, memory and thermal
data. Initial 720p/30 FPS remains a target only.

## Storage

At inspection the Mac had approximately 55.8 GB free. Extracting this ZIP
would leave about 6.8 GB, before additional build work or temporary files.
The chosen 20 GB operating reserve means another approximately 14 GB should
be freed before extraction (remeasure at the time). This supersedes the
160 GB target for the previous, much larger Android archive. Do not delete
the user's downloaded ZIP automatically to make room.

An alternative avoids extracting the full game on the Mac: transfer the
existing ZIP over USB to an installed File Sharing app, then extract it
on the iPhone using Files. Apple documents both
[Finder USB file transfer](https://support.apple.com/en-au/119585) and
[ZIP extraction in Files](https://support.apple.com/en-gb/102532).
Our app has File Sharing and in-place document access enabled. This is
a proposed storage route, not a verified transfer or extraction of this
47 GB archive; check device capacity and the extracted files afterward.

Archive plus one declared extracted copy is 96.14 GB, before temporary
files and runtime/cache space, within the user's reported 212 GB free.
After a development-signed app is installed on the confirmed phone:

1. In Finder, select that phone, open Files, and copy the ZIP into
   PCGameRuntime. Keep the Mac source.
2. In the phone's Files app, open On My iPhone → PCGameRuntime and tap the
   ZIP to extract it. Wait for completion; do not infer integrity from
   the folder merely appearing.
3. In our app's Settings, turn off “Copy files into iPhone storage,” then
   import the extracted `GTA V LITE V13.2 OptiJuegos/gta_data` folder.
   It contains `GTA5.exe`; the outer package folder is not the game root.
   The reference avoids another game copy and must survive app relaunch
   before it can be considered validated.

The app currently imports folders, not ZIP archives. These steps prepare
storage only; PLAY stays disabled while the Windows/CPU/graphics backend
is missing. No full-game USB transfer, iPhone extraction or import of this
package has occurred. Do not delete either source automatically.
