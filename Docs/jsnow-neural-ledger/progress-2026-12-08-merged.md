
## 2026-12-08 — brutal test runs 1 and 2, any-game import path, hand-off document

- 10:13 run: the Mac held stale sources (a stale staging copy was committed at 10:02), so the 7 Dec world played; it was the
  first real-network Telegram run (0.7 MB/s with 3 downloads; 0.3 views per pixel drawn). Details:
  witcher-profile-run2-2026-12-08.md.
- 10:44 brutal run 1: 118.3 fps, 1.74% late, worst 37.5 ms, GPU 4.525 ms (53.5% busy), heat 0 to 0, loading screen
  980.2 MB from Telegram in 158.7 s (6.17 MB/s). Drops in the city gallop (t=23-27) and the boss fight (t=180-230).
  Details: brutal-run1-2026-12-08.md.
- Brutal picture check: mean error 5.55 (gate 6) with the phone's bilinear colour filter in the check (6.04 with the
  nearest texel; 6.13 against a 16-spp reference).
- Mac disk full at 10:39; the project copies only the test's files (backup of the full project file kept). The user
  freed space later.
- Witcher 3 import (Experiments/W3Import): Inno Setup reader tested on a real Inno Setup 6.3.0 installer (6,408 files,
  every SHA-1 matched); bundle reader tested on synthetic bundles of all codecs; CR2W structure reader; HALLOW import
  screen. None of it has seen a Witcher 3 file yet.
- 19:44 brutal run 2 (rules thread, particle clamp, per-part timing; over Wi-Fi): 118.6 fps, 0.21% late, GPU 5.053 ms
  (max 11.13), 60.0% busy, heat 0 to 1, worst frame 2737.8 ms (one 1.8 s gap near the end of the night flight, cause not
  found). Details: brutal-run2-2026-12-08.md.
- Any-game path: scene_bake.py (glTF area + route.json + area.json -> stored views, rules, Telegram stream folder) ran end
  to end on the Khronos Sponza sample: 91 views at 16 spp (about 10-13.5 s each on 2 cloud cores), package 31.8 MB, check
  mean error 0.92 (worst 1.47, gate 6), stream folder 6 regions, 28.2 MB. The app now takes -game NAME, ships baked games
  from Data/games, and plays a game already in Telegram without a copy in the app.
- Next build also logs a watchdog thread's own gap and how long the main thread went quiet (to explain run 2's pause),
  and skips the Quake test's moving things when id1/pak0.pak is absent (the end-of-run error of runs 1 and 2).
- Hand-off document: Docs/HALLOW-GAME-INTERFACE.md (what HALLOW takes in from any game, and what is still open).
- 20:24 any-game run on the iPhone (-game sponza-area, over Wi-Fi): upload 14 files, 60.3 MB in 18.9 s; 120.0 fps,
  0.02% late, worst 16.7 ms, GPU 4.737 ms (p95 5.905, max 8.50), 56.8% busy, CPU 3.9%, heat 0 to 0, 833 MB, 6 of 6
  regions here, 0 missing, 0 stand-in frames, FINISHED with no errors. The build compiled with 6 warnings (5 in the
  19:52 build).
