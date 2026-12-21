# Witcher-profile open-world test, run 1 (7 Dec 2026, iPhone 17 Pro Max)

5-minute scripted route, native resolution, cold 150 MB cache, played from Telegram:
- gallop at 11 m/s round a 3 km valley road (farmland, forest, swamp, village);
- dismount and free roam on foot across the market square;
- 6 s dialogue close-up with a merchant, drawn as a full mesh.

The clock runs 08:00 to 23:00, with a storm from 1:20 to 2:30, mist and night.

Exact summary line: fps 111.3, late 4.12%, worst frame 125.0 ms, GPU 3.481 ms mean (p95 4.224, max 8.27), GPU busy 38.7%,
CPU 4.6%, views per pixel 5.8, heat 0 to 0, app memory 984 MB, regions fetched 177 (401.6 MB), evicted 112,
Telegram 184 downloads / 435.7 MB, waiting 1.6 s.
Rules: 4,674 spawns, 690 swings, 293 melee hits, 206 parries, 156 bolts, 13 Igni, 13 Aard, 318 kills; 0.284 ms per step
(max 1.59). Sounds: 1,918.

## Not proven by this run

- **Steady 120 FPS.** The stutters line up with `AVAudioPlayerNode.stop()` on the main thread. Fixed in source after the
  run: `.interrupts`, with voices kept playing.
- **Network streaming.** TDLib served the files from the phone's own copy; 435.7 MB arrived with 1.6 s waiting. Fixed in
  source after the run: uploads go from temporary copies that are deleted after sending.
- **Picture.** Mean error 7.65/255 against a path trace from 6 novel views (worst 12.83; the gate is 6).
  - Mitsuba's default far_clip (254 m) cut distant terrain. Fixed: far_clip 1e6.
  - The phone camera's far plane was 16,384 in (416 m). Raised to 130,000 in for the open world.
  - Fringes at foliage silhouettes. Still open.

## Bake cost

- **Measured:** 638 views, 2.6–2.7 s each on a 2-core cloud CPU (12 spp plus OIDN); 414 MB package; 0.65 MB per view.
- **Estimate:** full 2D coverage at 6.5 m spacing comes to about 23,700 views per km², about 15 GB and about 17 CPU-hours
  per km².
