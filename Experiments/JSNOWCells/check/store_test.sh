#!/bin/bash
# A small made-up level folder, its list by saltline_store.py, then the app's own carrying of it to and fro. usage: store_test.sh OUT.txt
set -e
HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); L=$W/saltlinetest.stream
python3 - "$L" <<'P'
import os, random, sys
root = sys.argv[1]; r = random.Random(7)
def put(p, n): p = os.path.join(root, p); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(r.randbytes(n))
put('base.jsnw', 5_300_000); put('manifest.json', 4000); put('sky.jpg', 150_000); put('car/car.bin', 900_000); put('car/car_tex1.jpg', 3000); put('openworld-extras.json', 0)
put('playback-car/envs.json', 21_000); put('playback-car/tags.bin', 2_500_000); put('playback-car/road.bin', 1 << 20)
for k in range(40): put(f'playback/v{540000 + k * 300}.astc', 60_000 + k); put(f'playback/k{540000 + k}-c.astc', 9000); put(f'playback/k{540000 + k}.astc', 100)
put('playback/index.json', 900)
for k in range(300): put(f'playback-ring/r1{540000 + k}.astc', 30_000 + 7 * k); put(f'playback-ring/r1{540000 + k}-b.astc', 5000); put(f'playback-ring/r1{540000 + k}.q', 7000)
put('playback-ring/got-saltline-ringp-1.json', 50); put('playback/km-run.txt', 5); put('.complete', 0); put('playback/half.part', 5); put('notes.txt', 5); put('regions/a.jsnr', 50)
P
python3 "$HERE/../saltline_store.py" list "$L" "$W/list.json" > /dev/null
xcrun -sdk macosx swiftc -O -swift-version 5 -parse-as-library "$HERE/../Sources/Store.swift" "$HERE/store_test.swift" -o "$W/test" 2> "$W/build.txt" || { grep error: "$W/build.txt" | tee "$1"; exit 1; }
"$W/test" "$L" "$W/list.json" "$W/work" 2>&1 | tee "$1"; rm -rf "$W"
