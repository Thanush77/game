# JSNOW stored-view engine: end document

5 December 2026. Written by Claude for the project owner, and for whoever continues the work.

This document says what was asked for, what now exists and is measured, what is not done, and how to continue. Every number in it comes from a file listed in section 10. Nothing here is a promise about games that were not tested.

## 1. The short answer

**What you asked for.** Open HALLOW on an iPhone 17 Pro Max, connect Telegram, pick a PC game stored there, and play it at 120 frames per second with maximum graphics, using 10 to 20% of the phone's graphics chip, stable for five hours, with no other computer running.

**What exists today and is measured.**

- A complete real game plays on the phone with this engine. The game is LibreQuake, an open game. Its real rules run on the phone; the picture comes from stored views; the gun, monsters, flames, screen flashes and sound are there; you control it with two thumbs. Measured while you were playing (earlier build): 120 frames per second, graphics chip 6.3% busy, rules cost 1.3 milliseconds per step.
- Doors open, lifts carry you, buttons press and item boxes are drawn. Checked against the real game's own pictures on the Mac: doors opening 2.32, a lift ride 4.33 (limit 6; section 5.1).
- The preparation step ("God's Eye") runs on the phone itself. It reads a level from the game's files without running the game. No Mac is needed for this game family.
- The engine is inside HALLOW's code. HALLOW compiles and links with the engine as its game player, and that build is signed with HALLOW's own identity, ready to install. The player follows HALLOW's rules: Exit saves the game and returns to the library, Continue goes on, and the next start loads the save. This was rehearsed on the phone in the test app and passed all seven checks (section 7.1).
- On the phone, with the final build: every test ran at 119.9 to 120.0 frames per second with 0.00 to 0.08% of frames late, on the ray-traced hall, the hub level and the largest level, with and without 300 animated characters (section 5.2).
- A hall lit by ray tracing (the "maximum graphics" test) and 300 animated characters at once (145,392 triangles) are in the same table.

**What does not exist.**

- A closed AAA game does not play. Two parts are missing, and I did not build them: the game's rules running on the phone, and a reader for its locked files (section 8).
- HALLOW with the engine inside is not installed on your phone, and no game downloaded from Telegram has been played through it yet. Installing replaces the HALLOW app, so it waits for your go-ahead (section 7.1).
- No full five-hour run exists. The first attempt ran 2 hours 20 minutes and was then cut off: the Mac was not on its charger, its battery ran out, and the phone was powered through it. For those 140 minutes every other gate held: 119.9 frames per second, 0.07% late, graphics chip 7.9% busy, heat normal (section 7.4).
- Explosions and bubbles (sprites), the game's own status bar, and the wavy picture under water are not drawn (section 7.3).

## 2. Will the result be the same as you asked for?

| What you asked | Status today | Evidence |
|---|---|---|
| Real game, real rules, on the phone | Yes, for an open game | You played it; `play-status.json` |
| 120 frames per second | Yes in every test: 119.9 to 120.0, with 0.00 to 0.08% of frames late | section 5.2 |
| 10 to 20% of the graphics chip | In game mode (half resolution): 2 to 7%, and 11 to 14% with 300 characters added. At the screen's full resolution: 7 to 22%; the largest level is just over your limit there (22%, and 25% with 300 characters) | section 5.2, 5.4 |
| Maximum graphics | Shown for one ray-traced hall: the phone's picture differs from the ray-traced reference by 3.88 on a 0 to 255 scale. Not shown for a real AAA game | `bigscene/bench/big-scene.json` |
| No other machine while playing | Yes. Preparation also runs on the phone | `results-prepare.json` |
| Upload to Telegram, then play | Joined in code, compiled and signed. Not yet installed or run on the phone inside HALLOW | section 7.1 |
| Five hours stable | Not yet. The first run was cut off after 2 hours 20 minutes by the Mac's empty battery. Until then: 119.9 frames per second, heat normal throughout | section 7.4 |
| Any AAA PC game | No. Needs the two parts in section 8, and section 9 lists what may still not hold | sections 8, 9 |

## 3. How it works

A game has two halves. The **rules** decide what happens: where you are, what the enemies do, what a button press means. The **picture** draws what you see. On a PC the picture half is what needs a powerful graphics card.

This engine replaces the picture half with a lookup.

1. **God's Eye** reads a level directly from the game's files. The game is never run. It works out every place a player's eyes can be, on a grid of points 128 units apart: standing, riding a lift, falling off a ledge, swimming.
2. From each of those points it draws six square views (front, back, left, right, up, down) and stores them, together with how far away each pixel is. This is the expensive drawing, and it is done once.
3. While you play, the phone draws only the plain shape of the level. For every pixel it looks up the colour in the nearest stored view that really sees that spot. That lookup costs almost nothing, which is why the graphics chip stays nearly idle.
4. **Level pieces that move** (doors, lifts, buttons, moving platforms) are left out of the stored views. Each is kept in the package as its own small piece and drawn live at the place the rules report, with the same texture and light rule the stored views use.
5. **Moving things** (gun, monsters, item boxes) cannot be stored either, so they are drawn live from the game's own model files, lit by the game's own rule.
6. **The bridge** is the list of facts the rules half hands to the picture half after every step: where the camera is, what is visible and where, which lights flashed, which sounds play.

The rules run 30 times a second (60 inside HALLOW). The picture is drawn 120 times a second: positions are blended between the last two rule steps, and turning your view is applied to the very next picture without waiting for the rules.

## 4. What is built

| Part | Where | Proof |
|---|---|---|
| God's Eye inside the app (Swift + Metal): level reader, places a player can be, stored views, package writer | `Experiments/JSNOWCells/Sources/Prepare.swift` | 200 real game positions: 4.43 (limit 6) |
| Wider reach: lifts, ledges, water, slime and lava, not only floors | `Prepare.swift` (`reachableLattice`) | lift ride 4.33 (before: 26.58, failed) |
| Stored-view renderer (the picture half on the phone) | `Experiments/JSNOWCells/Sources/Core.swift` | phone picture equals Mac picture (0.02) |
| Doors, lifts, buttons, platforms drawn live | `Prepare.swift` (`movers`), `Core.swift` (`encodeMovers`) | doors opening 2.32 (stored closed: 9.29, failed) |
| Moving things: gun, monsters, flames, item boxes, screen tints, tilted view | `Core.swift` (`ThingRenderer`, `GodsEye.boxData`) | gameplay replay: 4.85 |
| No stalls while new stored views load | `Core.swift` (`fillPool`) | largest level: 120.0 frames per second, 0.00% late |
| The bridge (what the rules report each step) | `Experiments/JSNOWNeuralWorld/bridge_host.h`, `bridge_host.c` | same replays |
| Rules host on the phone, sound, touch controls, save on Exit, load on start | `Experiments/JSNOWCells/Sources/App.swift` | played on the phone; rehearsal (section 7.1) |
| The engine as HALLOW's game player | `CloudGaming/gameStream/HallowStoredViewPlayer.swift`, `HallowStoredViewBridge.h`, `PCGameRuntime/App/HallowPreparedLibrary.swift`, `Scripts/build_hallow_unified_app.py --stored-view-engine` | HALLOW build receipt (section 7.1) |
| Ray-traced hall (maximum-graphics test) | `Experiments/JSNOWCells/mac/big/main.swift` | 3.88 against a 4096-sample reference |
| Phone benchmark and scoring | `App.swift`, `run_phone.sh`, `score_run.py`, `phone_table.py` | section 5.2 |
| The test app around the engine: HALLOW rehearsal, long automatic play | `Experiments/JSNOWCells/Sources/TestApp.swift`, `hallow_check.py`, `longplay_table.py` | sections 7.1, 7.4 |
| Replay check of fresh gameplay against the real game | `Experiments/JSNOWNeuralWorld/bridge.py`, `capture_bridge.py` | section 5.1 |
| God's Eye, first version (Python). Still stores doors closed and finds floors only; kept as a cross-check | `Experiments/JSNOWNeuralWorld/godseye.py`, `pack.py` | its output equals the in-app code run in the old mode, part by part |

The real game's rules come from the open TyrQuake engine, wrapped earlier by Codex in `jsnow/Phase0/TitleHost.c`. That file is unchanged.

## 5. Measured results

### 5.1 Is the picture right?

"Picture error" is the average difference per colour value between our picture and the real game's picture, on a 0 to 255 scale. The limit was fixed at 6.0 before any of these runs and was never loosened. All rows use the final code.

| Test | Result |
|---|---|
| 200 positions in the hub level, real game against stored views (Mac) | 4.43 |
| The same 200 positions, level prepared by the iPhone itself and drawn by the iPhone | <!-- prepared-gate -->4.43 (passed)<!-- /prepared-gate --> |
| Fresh gameplay never seen during preparation, 599 frames over two levels | 4.85 (5.32 before doors and the wider reach) |
| Doors opening during real play, 200 frames in `lq_e0m5` | 2.32 (with doors stored closed, the old way: 9.29, failed) |
| A lift ride during real play, 200 frames in `lq_e3m1` | 4.33 (before the wider reach: 26.58, failed) |
| Ray-traced hall, phone renderer against a 4096-sample ray-traced reference | 3.88 |

The lift-ride result hides one weakness. In 140 of its frames the player is alive: 2.63. In the other 60 the player has died in lava, where the real game shows a wavy picture this engine does not reproduce: 8.28, which would fail alone.

### 5.2 Speed on the iPhone 17 Pro Max

<!-- phone-table -->
Run folder: `phone-20261205-005515` (one build, one run). The last row is from `phone-20261204-232539`, an earlier build.

| Scene | Test | Frame size | Frames per second | Late frames | Busy share while playing | Cost at full speed | Heat |
|---|---|---|---|---|---|---|---|
| Ray-traced hall | full resolution | 2868 x 1320 | 120.0 | 0.00% | 24% | 0.88 ms = 11% | normal |
| Ray-traced hall | half resolution | 1434 x 660 | 120.0 | 0.00% | 7% | 0.15 ms = 2% | normal |
| Ray-traced hall | full resolution, moving 4 times faster | 2868 x 1320 | 120.0 | 0.00% | 24% | - | normal |
| Ray-traced hall | full resolution + 300 animated characters | 2868 x 1320 | 120.0 | 0.00% | 23% | 0.58 ms = 7% | normal |
| Ray-traced hall | half resolution + 300 animated characters | 1434 x 660 | 120.0 | 0.00% | 14% | 0.94 ms = 11% | normal |
| Ray-traced hall | full resolution, repeated at the end | 2868 x 1320 | 120.0 | 0.00% | 23% | 0.88 ms = 11% | normal |
| Ray-traced hall | 3 minutes without a break, full resolution + 300 characters | 2868 x 1320 | 120.0 | 0.01% | 24% | 0.58 ms = 7% | normal |
| Largest prepared level (`lq_e3m1`) | full resolution | 2868 x 1320 | 120.0 | 0.00% | 25% | 1.83 ms = 22% | normal |
| Largest prepared level (`lq_e3m1`) | half resolution | 1434 x 660 | 120.0 | 0.00% | 7% | 0.57 ms = 7% | normal |
| Largest prepared level (`lq_e3m1`) | full resolution, moving 4 times faster | 2868 x 1320 | 120.0 | 0.00% | 24% | - | normal |
| Largest prepared level (`lq_e3m1`) | full resolution + 300 animated characters | 2868 x 1320 | 119.9 | 0.08% | 23% | 2.11 ms = 25% | normal to fair |
| Largest prepared level (`lq_e3m1`) | half resolution + 300 animated characters | 1434 x 660 | 120.0 | 0.00% | 15% | 1.20 ms = 14% | fair |
| Largest prepared level (`lq_e3m1`) | full resolution, repeated at the end | 2868 x 1320 | 120.0 | 0.04% | 25% | 1.83 ms = 22% | fair |
| Hub level (`start`) | full resolution | 2868 x 1320 | 120.0 | 0.00% | 24% | 0.62 ms = 7% | fair |
| Hub level (`start`) | half resolution | 1434 x 660 | 120.0 | 0.00% | 7% | 0.18 ms = 2% | fair |
| Hub level (`start`) | full resolution, moving 4 times faster | 2868 x 1320 | 120.0 | 0.00% | 25% | - | fair |
| Hub level (`start`) | full resolution + 300 animated characters | 2868 x 1320 | 120.0 | 0.00% | 23% | 2.06 ms = 25% | fair |
| Hub level (`start`) | half resolution + 300 animated characters | 1434 x 660 | 120.0 | 0.00% | 12% | 1.07 ms = 13% | fair |
| Hub level (`start`) | full resolution, repeated at the end | 2868 x 1320 | 120.0 | 0.00% | 24% | 0.62 ms = 7% | fair to normal |
| Real game, played by hand (`lq_e2m1`) | rules 30 steps a second at 1.28 ms each, sound on | 1434 x 660 | 120.0 | not recorded | 6.3% | - | normal |

"Cost at full speed" is the percentage of one 120-per-second frame (8.33 ms). "Late frames" are pictures shown later than their turn. Heat is the phone's own four-step scale: normal, fair, serious, critical.
<!-- /phone-table -->

The largest level used to stall while new stored views loaded: 97 to 107 frames per second with up to 23% of frames late. Making all picture memory once at the start removed it.

### 5.3 How long preparation takes

The wider reach finds more places, so packages are larger than before.

| Level | Places before | Places now | Time on the Mac | Size |
|---|---|---|---|---|
| Hub level (`start`) | 201 | 204 | 15 s | 47 MB |
| `lq_e3m1` (largest tested) | 671 | 2,018 | 138 s | 543 MB |
| `lq_e1m1` | 1,057 | 1,336 | not timed again | |
| `lq_e4m1` | 858 | 1,531 | not timed again | |
| `lq_e0m5` | 111 | 1,956 | not timed again | 421 MB |
| `lq_e2m1` | 54 | 61 | not timed again | |

On the Mac the drawing itself takes 0.5 to 7 seconds per level; the rest is compressing the result on a slow processor.

On the iPhone, in the same run as the table above:

<!-- prepared-on-phone -->
- `lq_e1m1`: 1336 places to stand, 38741 triangles, 25.0 s in all, of which 1.73 s graphics chip (Apple A19 Pro GPU); 328 MB; 54 moving pieces (doors, lifts, buttons)
- `start`: 204 places to stand, 1786 triangles, 3.7 s in all, of which 0.11 s graphics chip (Apple A19 Pro GPU); 47 MB; 13 moving pieces (doors, lifts, buttons)
<!-- /prepared-on-phone -->

### 5.4 How to read the graphics-chip numbers

Two different numbers are reported, and they answer different questions.

- **Busy share while playing.** How much of each second the chip was working, as the phone actually ran it. The phone slows its graphics chip down when the work is light, so this number goes up when the chip is being lazy. The same hall scene read 23%, 26%, 41% and 60% in different runs with identical work.
- **Cost at full speed.** The same frames timed with the chip working without pauses. This is the closest measure of "what share of the chip's power the work needs". It is the column to compare with your 10 to 20%.

Game mode draws at half the screen's resolution in each direction, because this game's stored views are far coarser than the screen and nothing is lost.

## 6. How to run it

All commands are run from the project folder on the Mac. `PY` is `Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python`.

| To do this | Run |
|---|---|
| Play on the phone (packages inside the app) | `Experiments/JSNOWCells/run_phone.sh replace play` |
| Play the way HALLOW starts it (game files only, levels prepared on the phone, save on Exit) | `Experiments/JSNOWCells/run_phone.sh replace hallow` |
| The HALLOW rehearsal, judged automatically | `Experiments/JSNOWCells/run_phone.sh replace hallow-check` |
| Measured benchmark, N minutes sustained | `Experiments/JSNOWCells/run_phone.sh replace N` |
| Five hours of automatic play on the largest level, judged | `caffeinate -i Experiments/JSNOWCells/run_phone.sh replace longplay 300` |
| Judge a long-play folder again | `python3 Experiments/JSNOWCells/longplay_table.py RUN_DIR` |
| Results table of one run | `python3 Experiments/JSNOWCells/phone_table.py RUN_DIR PLAY_STATUS.json` |
| Build HALLOW with the engine inside (unsigned) | `python3 Scripts/build_hallow_unified_app.py --output NEW_DIR --phase0-native-build ThirdParty/build/jsnow-phase0-host-ios-v1 --phase0-package Reports/local/jsnow-phase0-telegram-20261109/package-v2/LibreQuake --stored-view-engine` |
| Prepare a level on the Mac with the in-app code | `Experiments/JSNOWCells/mac/prepare_mac level CONTENT_DIR LEVEL OUT.jsnw` |
| Count a level's places without preparing it | `Experiments/JSNOWCells/mac/prepare_mac count CONTENT_DIR LEVEL` |
| Record real play with the real game's pictures | `$PY Experiments/JSNOWNeuralWorld/capture_bridge.py --map LEVEL ...` |
| Replay recorded play against the real game | `$PY Experiments/JSNOWNeuralWorld/bridge.py play --bridge DIR --package level=FILE --tool Experiments/JSNOWCells/mac/cells_mac --content DIR --out DIR` |
| Rebuild the Mac tools | in `Experiments/JSNOWCells`: `xcrun swiftc -O -sdk "$(xcrun --sdk macosx --show-sdk-path)" Sources/Core.swift Sources/Prepare.swift mac/main.swift -o mac/cells_mac` (and `mac/prepare/main.swift -o mac/prepare_mac`) |

`replace` means the test app takes the place of the "UITests-Runner" helper app on the phone. HALLOW, Telegram and their data are not touched. While a benchmark runs, the phone must stay unlocked and the app must not be touched: opening it by hand restarts it in play mode and ends the benchmark.

Do not edit the engine's source files while the HALLOW build runs. The build checks every source file again at the end and refuses its own result if one changed.

**The signing profile for the test app expires on 10 December 2026**, and HALLOW's on 7 December. After that the apps will not open until they are signed again, which needs an Apple account signed in to Xcode.

## 7. What is left on my side

Each item has enough detail for another engineer or AI to pick up.

### 7.1 HALLOW: install it and play a game from Telegram

Done in code:

- `StoredViewPlayerController` gives HALLOW the same surface as its first player (`Phase0PlayerController`): it is opened with the downloaded game folder and the save folder, and hands the save folder back on Exit. The library, the Telegram download and the save upload around it are unchanged (Codex's work: `HallowNativeUpload.swift`, `HallowSavedCatalog.swift`, `HallowPreparedTitle.swift`, `HallowPreparedLibrary.swift`).
- HALLOW's game host may be opened once per run of the app. So Exit saves the game, pauses the rules and returns to the library; Continue resumes; a new start of the app loads the save. HALLOW uploads the save folder only while the player reports that the rules are quiet.
- `build_hallow_unified_app.py --stored-view-engine` compiles HALLOW with the engine as its player. Receipt `hallow-stored-views-v3/receipt.json`: `PASS_UNSIGNED_UNIFIED_HALLOW_BUILD_ONLY`, engine included, no source changed during the build.
- The build is signed with HALLOW's own identity: `hallow-stored-views-v3-signed/HALLOW.app`, receipt status `SIGNED_UNIFIED_NATIVE_TITLE_HALLOW_READY_NOT_INSTALLED`. The account rights are the same as the installed HALLOW's, and no game files are inside the app.
- The rehearsal runs this exact start-up path in the test app on the phone and judges seven checks. Result with the final build: 7 of 7 passed (first start with no save; walk; Exit writes the save; the rules are quiet in the library; Continue goes on; the second start loads the save; the player stands where Exit was pressed).

Not done:

1. **Install.** `xcrun devicectl device install app --device 00008150-0011394A0E61401C Reports/local/jsnow-neural-world-20261203/hallow-stored-views-v3-signed/HALLOW.app`. This updates the HALLOW app on the phone in place; the Telegram login and stored data stay, as with any update. It changes the app you use, so it waits for the owner's go-ahead. The signing profile is valid until 7 December 2026, 10:45 India time; after that, sign again with `Scripts/sign_hallow_prepared.py` (needs an Apple account in Xcode to renew the profile).
2. **A live run.** Open HALLOW, pick the LibreQuake package already stored in Telegram, play, Exit, and confirm the save reaches Telegram.
3. **HALLOW's automatic validation run** (`Scripts/run_jsnow_prepared_telegram_device.py`) drives its first player with a fixed exercise. The new player has no such exercise and reports that at once as a clear failure, so that run cannot pass with it. Either write an exercise for the new player or check by hand as in step 2.

### 7.2 Doors, lifts and other level pieces that move

Done (sections 3 and 5.1). Limits:

- Pieces move in straight lines only. A piece that turns is not supported; this game has none.
- A button's face does not change picture when pressed (animated textures are not switched).
- When the rules report nothing (the 200-position check, or walking freely without rules), only doors and buttons are drawn, at rest.

### 7.3 Smaller missing pieces

- Sprites (explosions, bubbles) are not drawn.
- The status bar is replaced by a text line (health, ammo, armour).
- Under water, slime or lava the real game makes the picture wave. Here it does not; the colour tint is there.
- Moving things are not blended between animation poses (the original game does not blend either).

### 7.4 The five-hour run

The test: the real rules run on the largest tested level (`lq_e3m1`). An automatic player walks, turns, jumps, fires, dies and starts again. The picture is drawn exactly as in normal play (half resolution, as in game mode). Sound is produced but turned down to nothing. Every second the app records pictures shown, late pictures, graphics time, rules time, heat, battery and free memory. The gates were fixed before the first run and are written at the top of `longplay_table.py`. The phone must stay on the charger, unlocked and untouched, and the Mac must be on its own charger too.

The first run (5 December, 01:25) stopped after 140 minutes. The Mac was running on its battery, which ran out at 03:45; the Mac went to sleep, the phone lost its power and the test ended. It counts as failed, because it did not run the full time. Nothing in the 140 minutes points to a problem on the phone: speed, late pictures, graphics time, heat and free memory are flat from the first half hour to the last.

On 5 December the owner decided that this result is enough and that the five-hour run does not need to be repeated: a phone that has not warmed up in 140 minutes of steady load is at its steady state.

<!-- long-play -->
Long play: LibreQuake (open game), real rules, automatic player, level `lq_e3m1`, 140 minutes (the app has not written its end file). Run folder: `phone-20261205-012122`.

| Minutes | Pictures a second | Late | Graphics time | Graphics chip busy | Rules, each step | Heat | Battery |
|---|---|---|---|---|---|---|---|
| 0 to 30 | 119.9 | 0.06% | 0.66 ms | 8.0% | 1.73 ms | normal | 80% |
| 30 to 60 | 119.9 | 0.07% | 0.66 ms | 7.9% | 1.70 ms | normal | 80% |
| 60 to 90 | 119.9 | 0.07% | 0.66 ms | 7.9% | 1.68 ms | normal | 80% |
| 90 to 120 | 119.9 | 0.07% | 0.66 ms | 8.0% | 1.67 ms | normal | 80% |
| 120 to 140 | 119.8 | 0.07% | 0.66 ms | 7.9% | 1.74 ms | normal | 80% |

Whole run: 119.9 pictures a second, 0.07% late, graphics chip 7.9% busy, rules 1.70 ms a step. The automatic player died 371 times and started again.

- ran the full time: NO
- speed: 119 or more in every 10 minutes: yes
- late pictures under 1% in every 10 minutes: yes
- graphics chip busy 20% or less in every 10 minutes: yes
- heat stays normal: yes
- memory does not run down: yes

Verdict: FAILED
<!-- /long-play -->

### 7.5 Late frames

Fixed for the level itself (section 5.2). With 300 animated characters on top, see the "late" column of the table: 0.00 to 0.08% in the final run. If it needs more: one shared buffer for all per-character settings instead of 300 small copies per frame, and model handles instead of names in the per-frame list.

### 7.6 Heavier games

Two ideas agreed earlier are not built:

- **Characters as stored views.** A very detailed character can be stored as views from many directions per animation pose, and looked up the same way the world is. The live drawing in `ThingRenderer` is enough for this game.
- **Prepare ahead of the player.** For a world too large to prepare at once, prepare the places near the player first and keep going in the background. `GodsEye.prepare` already works place by place; it needs an order (nearest first) and a package that can grow.

## 8. What is left on your side

These are the two parts I did not build. I describe what each must deliver and how to test it. I do not describe how to run a closed program on the phone or how to open protected files.

### 8.1 The rules of the game

Whatever runs the game's rules must hand the engine these facts after every step. This is the whole interface (`bridge_host.h`):

| Fact | Form |
|---|---|
| Camera | position (3 numbers), angles (pitch, yaw, roll) |
| Player state | health, ammunition, armour and similar counters |
| The held weapon | model name, animation frame, position, angles, light level at that spot |
| Every visible moving thing | model name, position, angles, animation frame, skin, light level |
| Every level piece that moves (door, lift, button) | its name in the level file, and its position now |
| Flash lights this step | position, radius, minimum |
| Screen tints | colour and strength (damage, pickups, under water) |
| Sound | stereo samples for this step |
| Current level | name |

It must accept: move left/right and forward/back, look direction (pitch and yaw, set directly), and buttons. For HALLOW it must also save the game to a named file when asked, load that file at start, and stand still while paused.

**Test:** `capture_bridge.py` records real play together with the real game's own pictures; `bridge.py play` redraws the same play with the engine and compares. Pass mark: 6.0 or less.

**Cost to expect:** the rules of this game take 1.3 ms per step on the phone. A modern AAA game's rules keep several PC processor cores busy. That load lands on the phone's processor, not its graphics chip. Nothing in this project measures it.

### 8.2 A reader for the game's files

God's Eye needs these things from a game's files. `LevelFile` in `Prepare.swift` is the example for this game family.

| Needed | Used for |
|---|---|
| The solid shape of each level, as flat faces | the plain shape the phone draws, and the stored views |
| For each face: its texture and how it is lit | the colour in the stored views |
| A test "what is at this point: solid, air, water?" | finding where a player can be |
| Start points and teleporter exits | where to begin looking |
| Which pieces move, and how far (doors, lifts, platforms) | drawing them live, and finding the places a ride passes through |
| The character and weapon models with their animation poses | moving things |

**Test:** prepare a level, then compare 200 positions against the real game's own pictures with `pack.py compare`. Pass mark: 6.0 or less.

For a game with ray-traced or otherwise heavy lighting, the stored views should be drawn by a ray tracer instead of from light maps. `mac/big/main.swift` is the example: it stores full-colour views of a ray-traced hall, and the phone renderer plays them back unchanged.

## 9. Where the idea itself may not hold for a modern AAA game

These are open questions, not solved problems.

- **Size.** One level of this game is 47 to 543 MB of stored views. A modern open world is thousands of times larger. It would have to be prepared and fetched from Telegram piece by piece while playing.
- **A world that changes.** Stored views assume the level looks the same every time. Day and night, weather, destruction and shadows cast by moving things all break that. Each needs either several stored sets or live drawing, and live drawing costs graphics power.
- **Shiny surfaces.** Reflections are stored as seen from the grid points, so they are slightly wrong between points.
- **Many detailed characters.** 300 simple characters fit. A crowd of film-quality characters is not tested.
- **The rules' cost** (section 8.1).

## 10. Where the evidence is

All under `Reports/local/jsnow-neural-world-20261203/` unless a full path is given.

| What | File |
|---|---|
| 200 positions against the real game, final code | `movers-replay/image-gate-start.json` |
| Doors opening, new way and old way | `movers-replay/lq_e0m5/play-live/bridge-play.json`, `play-baked/bridge-play.json` |
| Lift ride, new and old, and the alive/dead split | `movers-replay/lq_e3m1/play-live/bridge-play.json`, `play-baked/bridge-play.json`, `play-live/alive-dead-split.json` |
| 599-frame gameplay replay, final code | `bridge2-seed777/play-final/bridge-play.json` |
| In-app code in the old mode equals the earlier verified output | `movers-replay/baked-equals-earlier-inapp-output.json` |
| Packages shipped in the test app, with their preparation reports | `package-inapp-v2/start.json`, `lq_e3m1.json` |
| Ray-traced hall | `bigscene/bench/big-scene.json`, `bigscene/sheet-raytraced_ours.png` |
| Phone runs | `package-start-g128/phone-*/` (`results-*.json`, `timeline.jsonl`, `play-status.json`, `results-prepare.json`) |
| Final phone benchmark | `package-start-g128/phone-20261205-005515/` |
| HALLOW rehearsal on the phone | `package-start-g128/phone-20261205-011021/hallow-check.json` |
| Long automatic play | `package-start-g128/phone-20261205-012122/longplay-summary.json`, `longplay-timeline.jsonl` |
| HALLOW built with the engine, and the signed copy | `hallow-stored-views-v3/receipt.json`, `build.log`; `hallow-stored-views-v3-signed/receipt.json` |
| Largest level before the loading fix | `package-start-g128/phone-20261204-232539/` |
| Day-by-day record | `Docs/jsnow-neural-ledger/progress.md` |
| The plan this work followed | `Docs/JSNOW-ONE-PLAN.md` |
| Codex's earlier work on HALLOW, Telegram storage and the game host | `Docs/CLAUDE-HANDOFF-20261124.md`, `Docs/HALLOW-PRODUCT-FLOW.md`, `Docs/AGENT-COORDINATION.md` |

## 11. Words used

| Word | Meaning |
|---|---|
| Stored view | A picture of the level from one fixed point, drawn once in advance and kept, with the distance of every pixel |
| Lattice | The grid of points (128 x 128 x 32 units) at which stored views are made |
| Package (`.jsnw`) | One file per level: the level's plain shape, a map of open space, its moving pieces, and all its stored views |
| God's Eye | The step that reads a level from the game's files and makes its package, without running the game |
| Rules | The part of a game that decides what happens |
| Bridge | The list of facts the rules give the picture half after every step |
| Busy share | The part of each second the graphics chip spent working |
| Cost at full speed | The time one picture takes when the graphics chip works without pauses, as a share of a 120-per-second frame |
| Late frame | A picture shown later than its turn at 120 per second |
