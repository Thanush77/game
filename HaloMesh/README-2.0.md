# HaloMesh 2.0: distributed frame rendering, measured

HaloMesh 2.0 checks the Halo idea: the iPhone only displays and sends input, while rendering
happens remotely. It measures this with real numbers. The 1.0 scheduler (`halomesh/`) is unchanged.
2.0 lives in `halomesh2/` and uses only the Python standard library.

- **Render nodes** (`node.py`) render rows of a deterministic CPU shader: a light vortex in the
  HALLOW palette that the player's stick turns. A simulated network sits in front of each
  node: one-way delay, jitter and uplink rate. Messages are pipelined like on a real network,
  and a node can be made to hiccup (`--stall-every`, `--stall-ms`).
- **Display** (`display.py`) plays the iPhone's part. It keeps a vsync clock and samples the
  stick. It issues frames as tiles to the least-busy node and keeps up to `depth` frames in
  flight. It shows the newest complete frame and drops stale ones, so old frames don't add lag.
  It can re-send ("hedge") a late tile to another node. Its single downlink is shared by all nodes.
- **Every timestamp is real.** Every sampled frame is checked byte for byte against a
  single-process reference render.

```sh
python3 -m halomesh2.bench                # 12 scenarios x 3 runs -> reports/halomesh2-<time>.{json,md}
python3 -m halomesh2.bench --only local   # a subset
python3 -m unittest -v                    # 1.0 + 2.0 tests (25)
```

## Results (2026-10-18, 320×180 at a 30 FPS target, 4 tiles per frame, median of 3 runs)

Machine: Intel i5-8210Y, 2 cores / 4 threads at 1.6 GHz, Python 3.13. The display, all nodes
and VS Code (about one core) share this CPU. One node renders a full frame in about 28 ms,
against a 33.3 ms budget.

| scenario | FPS median (range) | stutters | frame latency p50/p95 ms | input→display p50/p95 ms | Mbps | KiB/frame |
|---|---|---|---|---|---|---|
| local, 1 node | 27.7 (27.7–29.0) | 7 | 25.5/30.9 | 33.3/33.3 | 40.1 | 168.8 |
| local, 2 nodes | 29.7 (26.6–30.0) | 1 | 18.6/22.8 | 33.3/33.3 | 41.5 | 168.8 |
| local, 3 nodes | 30.0 (30.0–30.0) | 0 | 20.6/24.0 | 33.3/33.3 | 41.5 | 168.8 |
| LAN, 2 ms RTT | 30.0 (30.0–30.0) | 0 | 23.2/26.4 | 33.3/33.3 | 41.5 | 168.8 |
| metro, 20 ms RTT | 30.0 (28.7–30.0) | 0 | 47.4/55.9 | 66.7/66.7 | 41.0 | 168.8 |
| 90 ms RTT, 2 frames in flight | 14.8 (14.6–15.1) | 91 | 120.6/133.1 | 133.3/133.3 | 20.3 | 168.8 |
| 90 ms RTT, 6 frames in flight | 29.0 (28.3–30.0) | 3 | 119.3/127.1 | 133.3/133.3 | 40.1 | 168.8 |
| 25 Mbps downlink, raw pixels | 18.04 (18.04–18.04) | 59 | 148.6/164.3 | 166.7/166.7 | 24.7 | 168.8 |
| 25 Mbps downlink, zlib pixels | 30.0 (29.7–30.0) | 0 | 53.3/59.2 | 66.7/66.7 | 15.1 | 61.9 |
| 150 ms node hiccups, no hedging | 20.9 (19.4–24.3) | 36 | 21.8/184.9 | 33.3/200.0 | 31.4 | 168.8 |
| 150 ms node hiccups, hedging | 24.3 (20.9–24.4) | 20 | 20.7/126.7 | 33.3/133.3 | 35.2 | 168.8 |

All 36 runs: every sampled frame matched the reference render, and no run aborted. The full
JSON (frame-interval jitter, tile latency, node busy time, hedges, drops) is in `reports/`.

## What the numbers say

1. **Distributed rendering is correct and does help.** Splitting frames across nodes took one
   node's 27.7 FPS with 7 stutters to a locked 30 FPS with 0 stutters, even with every process
   on the same two cores.
2. **Network delay costs input lag, not frame rate, if enough frames are in flight.** At 90 ms
   RTT with 2 frames in flight the stream ran at 14.8 FPS. With 6 in flight it held 29 FPS, but
   input→display stayed at 133 ms. Lag is set by round trip + render + the wait for the next
   vsync. Only compute close to the player fixes it: at 20 ms RTT the result was 66.7 ms.
3. **Raw pixels don't scale; real video compression is required.** 25 Mbps capped raw 320×180
   frames at 18.04 FPS, the theoretical ceiling (25 Mbps ÷ 172,800 bytes = 18.1 FPS). zlib cut
   bytes to 37% and restored 30 FPS. Raw 1080p60 would need about 3 Gbps, so a real Halo stream
   needs a hardware video codec (H.264/HEVC at roughly 10–30 Mbps), not pixel tiles.
4. **Hiccups on one node show up as stutters.** In the median runs, hedging cut stutters from
   36 to 20 and p95 frame latency from 185 to 127 ms. The FPS ranges overlap on this shared
   CPU, so this needs separate machines to confirm.

## Not measured here

There's no GPU, no game, no Telegram, no real network, and no iPhone in this build. The renderer is
a Python CPU shader, and network effects are simulated by the nodes. Treat these numbers as
measurements of scheduling and pipeline behaviour, not of game performance.
