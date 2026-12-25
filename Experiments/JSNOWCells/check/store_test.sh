#!/bin/bash
# A small made-up level folder, its list by saltline_store.py, then the app's own carrying of it to and fro, and the Mac's sender into the same messages. usage: store_test.sh OUT.txt
set -e
HERE=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); L=$W/saltlinetest.stream
python3 "$HERE/store_level.py" "$L"
python3 "$HERE/../saltline_store.py" list "$L" "$W/list.json" > /dev/null
# ... and what the Mac's sender (saltline_telegram.py) puts into Telegram, with a stand-in for Telethon: its own checks first, then the phone's code reads the very same messages
python3 -B "$HERE/tg_send_test.py" "$L" "$W/tg" > "$W/tg.txt" 2>&1 || true
xcrun -sdk macosx swiftc -O -swift-version 5 -parse-as-library "$HERE/../Sources/Store.swift" "$HERE/store_test.swift" -o "$W/test" 2> "$W/build.txt" || { { grep error: "$W/build.txt"; cat "$W/tg.txt"; } | tee "$1"; exit 1; }
{ "$W/test" "$L" "$W/list.json" "$W/work" "$W/tg" 2>&1; echo "--- the Mac's sender"; cat "$W/tg.txt"; } | tee "$1"; rm -rf "$W"
