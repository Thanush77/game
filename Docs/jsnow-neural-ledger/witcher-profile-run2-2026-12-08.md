# Witcher-profile world, run 2 (8 Dec 2026 10:13, iPhone 17 Pro Max) — real Telegram streaming

What ran: by mistake, the Mac still held the 7 Dec night sources (a stale copy was committed at 10:02), so this was
the 7 Dec Witcher-profile world and route, not the brutal world. It is still the first run that streamed the regions
from Telegram over the network (TDLib's local copies dropped 182 of 182 before play).

Exact summary line: fps 119.8, late 0.13%, worst frame 29.2 ms, GPU 0.899 ms mean (p95 3.161, max 7.65), GPU busy 10.8%,
CPU 4.6%, views per pixel 0.3, heat 0 to 0, regions here 57 (149.6 MB), fetched 67 (176.1 MB), evicted 10,
not-yet-here 291,376, rejected 0, Telegram 74 downloads / 210.3 MB, 944.8 s waiting (summed over 3 parallel downloads).
Loading screen: 7 files in 21.6 s. Rules 0.248 ms per step (max 0.69). App memory 966 MB.

## What it shows

- **Telegram rate.** About 0.7 MB/s with 3 downloads at once (210.3 MB over 300 s); one file took 12.8 s on average.
- **The route needed more than that.** Most frames had none of their stored views yet (0.3 views per pixel against 5.8
  in run 1), so the world was mostly not drawn. The 120 FPS and 10.8% GPU of this run therefore do not measure a drawn
  world. In the last 10 s (dialogue close-up, views present) the GPU was 3.50 ms per frame, 42% busy.
- **Simulation of the brutal route** (regions.py logic, timed at 20 poses/s, 300 MB cache, 5 s look-ahead): at 0.67 MB/s
  97% of frames stall; at 8 MB/s still 18%. The brutal route needs 3.6 MB/s on average (1,014 MB in 296 s).

## Changes for the next run

- The loading screen fills the cache with the regions in the order the route first needs them
  (prefetch-order.json), up to 985 MB (cache plus the 38 MB of other files stays under 1 GB). Simulated stalls: 2.3% at
  1.7 MB/s.
- 8 downloads at once on the loading screen, 6 while playing; 4 uploads at once.
- Regions go straight into the cache and TDLib's own copy is deleted (the game is stored once).
- Missing nearest views: the nearest views that have arrived (within 3 steps) are drawn instead of nothing
  (standInFrames counts these frames).
- Telegram's speed-limit notices (updateSpeedLimitNotification) are logged.
- The Mac's disk was full ("No space left on device" copying Data). For this run the Xcode project copies only
  Data/brutal.stream, launch-args.txt and TelegramConfig.plist into the app; the original project file is kept as
  project.pbxproj.all-data-backup.
