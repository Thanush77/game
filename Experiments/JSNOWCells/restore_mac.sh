#!/bin/bash
# Gets a Mac ready to build and install SALTLINE after the folder "game" was deleted and cloned again.
#
#   BEFORE the old folder goes:   Experiments/JSNOWCells/restore_mac.sh save
#       lays what is in no repository into ~/saltline-keep (this Mac only): the Telegram app keys, the lane's files, HALLOW's only copy, and the game's files
#       (as clones: they take no room while the old folder stands). It deletes nothing and sends nothing.
#   the new folder:   git clone --depth 1 --single-branch --branch saltline-bake https://github.com/Thanush77/game.git ~/game
#       (--single-branch matters: the repository has some 850 branches full of pictures; a plain clone would fetch every one of them)
#   AFTER:            ~/game/Experiments/JSNOWCells/restore_mac.sh
#       brings back 5.4 GB of the game's files (from ~/saltline-keep where they are there, the rest from the repository's branches), each checked by sha256;
#       broken off, it goes on where it was. Then it says what is still missing.
#   restore_mac.sh check          only says what is there and what is missing
set -u
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); KEEP=${SALTLINE_KEEP:-$HOME/saltline-keep}; LANE=$ROOT/Reports/local/saltline-lane; PHONE=$ROOT/Reports/local/saltline-phone
LIST=$(ls "$HERE"/store/saltline*.json.gz | tail -1); LEVEL=$(basename "$LIST" .json.gz); STREAM=$ROOT/Reports/local/saltline-small/$LEVEL.stream; HALLOW=Reports/local/jsnow-native-recovery-20261212/test-slot-signed-v1/HALLOW.app
export PYTHONDONTWRITEBYTECODE=1
clone() { cp -cR "$1" "$2" 2>/dev/null || cp -R "$1" "$2"; }          # (-c: Apple's file system shares the bytes until one of the two changes)
say() { echo "[$1] $2"; }
keys() { ls -d "$ROOT"/Experiments/JSNOWCells/Data-before-saltline-*/TelegramConfig.plist "$ROOT"/Experiments/JSNOWCells/Data/TelegramConfig.plist "$ROOT"/Reports/local/TelegramConfig.plist "$KEEP"/TelegramConfig.plist 2>/dev/null; }
# has it both keys? (nothing of them is shown)
good() { python3 -c "import plistlib,sys;d=plistlib.load(open(sys.argv[1],'rb'));sys.exit(0 if d.get('api_id') and len(str(d.get('api_hash','')))==32 else 1)" "$1" 2>/dev/null; }

if [ "${1:-}" = save ]; then
  mkdir -p "$KEEP/lane" "$KEEP/phone" && chmod 700 "$KEEP" || exit 1
  for k in $(keys | tr ' ' '?'); do if good "$k"; then [ "$k" = "$KEEP/TelegramConfig.plist" ] || cp "$k" "$KEEP/TelegramConfig.plist"; chmod 600 "$KEEP/TelegramConfig.plist"; break; fi; done
  [ -f "$KEEP/TelegramConfig.plist" ] && say kept "TelegramConfig.plist" || say MISSING "TelegramConfig.plist with both keys was not found in this folder"
  for f in STREAM_SHA PLAYBACK_KM LOOK360_KM EXTRA_ARGS VARIANTS NO_TELEGRAM NO_ICON FULL_COPY FASTBUILD history.log; do [ -f "$LANE/$f" ] && cp -p "$LANE/$f" "$KEEP/lane/"; done; say kept "the lane's files: $(ls "$KEEP/lane" | tr '\n' ' ')"
  cp -p "$PHONE"/*-on-phone-*.txt "$KEEP/phone/" 2>/dev/null && say kept "the marks of what the iPhone has already"
  if [ -d "$ROOT/$HALLOW" ]; then [ -d "$KEEP/HALLOW.app" ] || clone "$ROOT/$HALLOW" "$KEEP/HALLOW.app"; say kept "HALLOW.app (it cannot be built again from its source on this Mac)"; else say MISSING "$HALLOW"; fi
  if [ -d "$STREAM" ]; then [ -d "$KEEP/$LEVEL.stream" ] || clone "$STREAM" "$KEEP/$LEVEL.stream"; say kept "the game's files, $(du -sh "$KEEP/$LEVEL.stream" | cut -f1)"; else say note "no game files here; they come from the repository again"; fi
  echo; echo "NOT kept, look at them before the old folder goes:"
  (cd "$ROOT" && git status --short | head -15; git log --oneline '@{upstream}..' 2>/dev/null | head -5 | sed 's/^/   not pushed: /')
  du -sh "$ROOT"/Reports/local/*/ 2>/dev/null | sort -h | tail -12
  echo "(a Telegram session of the Mac, *.session, is not copied: SALTLINE does not need it, the sign-in is made in the app)"; exit 0
fi

MISS=0; lack() { MISS=$((MISS + 1)); say MISSING "$1"; }
if [ "${1:-}" != check ]; then
  mkdir -p "$LANE" "$PHONE" "$(dirname "$STREAM")" || exit 1
  # the lane's files: the kept ones, else those the list in git was made with
  for f in "$KEEP"/lane/*; do [ -f "$f" ] && [ ! -f "$LANE/$(basename "$f")" ] && cp -p "$f" "$LANE/"; done
  python3 - "$LIST" "$LANE" <<'P' || exit 1
import gzip, json, os, sys
l = json.load(gzip.open(sys.argv[1])); lane = sys.argv[2]
for n, v in (('STREAM_SHA', l['streamSha']), ('PLAYBACK_KM', l['playbackKm']), ('LOOK360_KM', l['look360Km']), ('EXTRA_ARGS', '-loud -playback'), ('NO_TELEGRAM', '')):
    p = os.path.join(lane, n)
    if not os.path.exists(p): open(p, 'w').write(v + '\n'); print('[made] lane file', n)
P
  cp -n "$KEEP"/phone/*-on-phone-*.txt "$PHONE/" 2>/dev/null
  if [ -d "$KEEP/$LEVEL.stream" ] && [ ! -d "$STREAM" ]; then clone "$KEEP/$LEVEL.stream" "$STREAM" && say back "the kept game files"; fi
  python3 "$HERE/saltline_store.py" restore "$STREAM" "$LIST" || say note "not all of the game's files came: start restore_mac.sh again, it goes on from here"
  [ -f "$STREAM/base.jsnw" ] && touch "$STREAM/.complete"          # (run_saltline.sh then does not fetch the small files again)
  # the Telegram app keys, where run_saltline.sh looks for them
  if [ -f "$KEEP/TelegramConfig.plist" ] && ! ls "$HERE"/Data-before-saltline-*/TelegramConfig.plist > /dev/null 2>&1; then mkdir -p "$HERE/Data-before-saltline-kept" && cp "$KEEP/TelegramConfig.plist" "$HERE/Data-before-saltline-kept/" && chmod 600 "$HERE/Data-before-saltline-kept/TelegramConfig.plist"; fi
  if [ -d "$KEEP/HALLOW.app" ] && [ ! -d "$ROOT/$HALLOW" ]; then mkdir -p "$(dirname "$ROOT/$HALLOW")" && clone "$KEEP/HALLOW.app" "$ROOT/$HALLOW"; fi
  chmod +x "$HERE"/*.sh "$ROOT"/SALTLINE-lane.command 2>/dev/null
fi

echo; echo "What a build and an install need:"
python3 "$HERE/saltline_store.py" check "$STREAM" "$LIST" quick > /tmp/saltline-check.$$ 2>&1 && say there "the game's files ($(du -sh "$STREAM" | cut -f1))" || { lack "game files: $(head -1 /tmp/saltline-check.$$)"; }; rm -f /tmp/saltline-check.$$
for f in STREAM_SHA PLAYBACK_KM LOOK360_KM EXTRA_ARGS NO_TELEGRAM; do [ -f "$LANE/$f" ] || lack "lane file $f"; done
for f in Experiments/JSNOWCells/build-ios/libjsnowbridge.a Experiments/SaltlineBake/playback/ground-${LEVEL#saltline}.sgr Experiments/SaltlineBake/playback/shade.sls Experiments/JSNOWCells/Art/title.jpg Experiments/W3Import/w3_inno.h jsnow/Phase0/TitleHost.h Experiments/JSNOWNeuralWorld/bridge_host.h; do [ -s "$ROOT/$f" ] || lack "$f (is this a whole clone of saltline-bake?)"; done
[ "$(head -c 8 "$HERE/build-ios/libjsnowbridge.a" 2>/dev/null)" = "!<arch>" ] && say there "libjsnowbridge.a" || lack "libjsnowbridge.a is not a library"
K=""; for k in "$HERE"/Data-before-saltline-*/TelegramConfig.plist; do [ -f "$k" ] && good "$k" && K=1; done
[ -n "$K" ] && say there "the Telegram app keys" || lack "Data-before-saltline-kept/TelegramConfig.plist, the Telegram app keys. The game builds and plays without it; only its Telegram does not. It must never go into git"
[ -d "$ROOT/$HALLOW" ] && say there "HALLOW.app" || say note "HALLOW.app is not here: only the card in HALLOW needs it, not SALTLINE"
if command -v xcodebuild > /dev/null; then say there "$(xcodebuild -version 2>/dev/null | head -1)"; else lack "Xcode"; fi
if command -v security > /dev/null; then security find-identity -v -p codesigning 2>/dev/null | grep -q "Apple Development" && say there "the signing certificate" || lack "a signing certificate: Xcode, Settings, Accounts, sign in with the Apple ID (Andrew himself)"; fi
S=$(python3 "$HERE/signing.py" state local.drive.uitests.xctrunner 2>&1) && say there "$S" || lack "$S"
say note "free on this disk: $(df -h "$ROOT" | tail -1 | awk '{print $4}'); a build needs about 5 GB, and fetches Telegram's library (TDLib) once"
echo; if [ $MISS = 0 ]; then echo "READY: ./run_saltline.sh build"; else echo "$MISS missing (above)"; exit 1; fi
