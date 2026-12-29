#!/bin/zsh
# SALTLINE on the iPhone: build JSNOWCells with the SALTLINE level (Reports/local/saltline-stream/saltline.stream), install it in
# place of the "UITests-Runner" helper (the same signing as ./run_phone.sh replace: no account needed), then:
#   ./run_saltline.sh build   build and install only
#   ./run_saltline.sh auto    build, install, the car drives itself for 75 s; status, log and screenshots fetched to Reports/local/saltline-phone/<time>,
#                             then the game is left open for the player
#   ./run_saltline.sh play    open the installed game for the player
#   ./run_saltline.sh compile only compile the app (no level needed, nothing installed)
#   (build with no level yet: builds and installs without it, to check signing and the connection to the phone)
# The phone must be connected, unlocked and awake. Nothing in HALLOW, Telegram or any other app is touched.
set -e
MODE=${1:-auto}
DEVICE=00008150-0011394A0E61401C; BUNDLE=local.drive.uitests.xctrunner
HERE=${0:A:h}; ROOT=${HERE:h:h}; STREAM=$ROOT/Reports/local/saltline-stream/saltline.stream
OUT=$ROOT/Reports/local/saltline-phone/$(date +%Y%m%d-%H%M%S); mkdir -p $OUT; DD=${TMPDIR:-/tmp}/jsnow-cells-dd
ARGS=(-drive -pack saltline-streamed -only -render-scale 0.5 -link 400); LEVEL=saltline; WAIT=75
# A level published by the cloud bake (orphan branch saltline-stream, commit named in Reports/local/saltline-lane/STREAM_SHA):
# only its small files (about 15 MB) come to the Mac and the phone here; the phone fetches its regions itself from that commit,
# checks each against the level's sha256 list, and keeps them (so a level larger than the Mac's free space still plays).
# Lane file TG_CHECK (asked for by Andrew on 22 December): nothing is built; the Mac's own Telegram session is asked whether it is
# signed in (saltline_telegram.py: it only connects; nothing is sent or read), the answer goes to the lane folder, and the file is taken away.
# Lane file HALLOW_CARD ("look" or "install"): SALTLINE's title card into the HALLOW on the phone (SaltlineKit/install_card.sh); nothing else is done
if [[ -f $ROOT/Reports/local/saltline-lane/HALLOW_CARD ]]; then
  CARD=$(head -1 $ROOT/Reports/local/saltline-lane/HALLOW_CARD | tr -cd 'a-z'); mv -f $ROOT/Reports/local/saltline-lane/HALLOW_CARD $ROOT/Reports/local/saltline-lane/HALLOW_CARD.done
  zsh $ROOT/Experiments/SaltlineKit/install_card.sh $OUT ${CARD:-look} $DEVICE; exit $?
fi
if [[ -f $ROOT/Reports/local/saltline-lane/TG_CHECK ]]; then
  mv -f $ROOT/Reports/local/saltline-lane/TG_CHECK $ROOT/Reports/local/saltline-lane/TG_CHECK.done
  "$ROOT/Reports/local/webkit-memory-20261014/game 2/.telegram-test-venv/bin/python" $HERE/saltline_telegram.py; exit 0
fi
# Lane file RENEW (27 December, Andrew asleep: "take care of everything"): the app's seven days are renewed first (renew_signing.sh: no Apple ID is asked for; without one in Xcode the old profile goes back), then the word's own work goes on
if [[ -f $ROOT/Reports/local/saltline-lane/RENEW ]]; then
  mv -f $ROOT/Reports/local/saltline-lane/RENEW $ROOT/Reports/local/saltline-lane/RENEW.done; zsh $HERE/renew_signing.sh now 2>&1 | tee $ROOT/Reports/local/saltline-lane/renew-says.txt
fi
# Lane file SAFETY ("save" or "check"): restore_mac.sh, the safety copy in ~/saltline-keep on this Mac (clones: no room taken; nothing is deleted or sent); nothing else is done
if [[ -f $ROOT/Reports/local/saltline-lane/SAFETY ]]; then
  WHAT=$(head -1 $ROOT/Reports/local/saltline-lane/SAFETY | tr -cd 'a-z'); mv -f $ROOT/Reports/local/saltline-lane/SAFETY $ROOT/Reports/local/saltline-lane/SAFETY.done
  [[ $WHAT == save || $WHAT == check ]] || { echo "SAFETY says neither save nor check"; exit 1 }
  bash $HERE/restore_mac.sh $WHAT; R=$?; echo "--- the copy"; ls -la $HOME/saltline-keep | awk '{print $1,$5,$9}'; df -h $HOME | tail -1; exit $R
fi
# Lane file TG_SEND: the whole game goes from this Mac into Andrew's own Saved Messages (saltline_telegram.py send: every file checked first, then packs of 64 MB, the list last, then the
# check). Nothing is built, the phone is not touched. Its first line may say what to do: "send" (the default), "check" or "plan" (Telegram not touched), then --minutes N, --fetch N|all,
# --list FILE. The word "beside" anywhere in it: it runs by itself in the background, so that the lane is free for builds (its lines then go to tg-send.log, not last.log).
# While it runs, and when it ended before all was there, the file is called TG_SEND.part (name it TG_SEND again: it goes on from there); after a whole run TG_SEND.done. Lane file TG_STOP stops it.
if [[ -f $ROOT/Reports/local/saltline-lane/TG_SEND ]]; then
  LANE=$ROOT/Reports/local/saltline-lane; WORDS=(${=$(head -1 $LANE/TG_SEND)}); BESIDE=${WORDS[(r)beside]}; WORDS=(${WORDS:#beside}); DO=send
  case ${WORDS[1]} in send|check|plan) DO=${WORDS[1]}; shift WORDS ;; esac
  mv -f $LANE/TG_SEND $LANE/TG_SEND.part; rm -f $LANE/TG_SEND.done
  [[ -f $LANE/STREAM_SHA ]] && { SHA=$(head -1 $LANE/STREAM_SHA | tr -dc '0-9a-f'); STREAM=$ROOT/Reports/local/saltline-small/saltline${SHA[1,7]}.stream; }
  tgsend() {
    local R=0; caffeinate -is "$ROOT/Reports/local/webkit-memory-20261014/game 2/.telegram-test-venv/bin/python" -B $HERE/saltline_telegram.py $DO $STREAM $WORDS || R=$?
    (( R == 0 )) && [[ -f $LANE/TG_SEND.part ]] && mv -f $LANE/TG_SEND.part $LANE/TG_SEND.done; echo "telegram $DO ended with $R"; return $R
  }
  if [[ -n $BESIDE ]]; then tgsend >> $LANE/tg-send.log 2>&1 < /dev/null &!; echo "telegram $DO runs beside the lane: $LANE/tg-send.log, tg-send.json"; exit 0; fi
  R=0; tgsend || R=$?; exit $R
fi
SHAFILE=$ROOT/Reports/local/saltline-lane/STREAM_SHA
if [[ -f $SHAFILE ]]; then
  SHA=$(head -1 $SHAFILE | tr -dc '0-9a-f'); LEVEL=saltline${SHA[1,7]}; RAW=https://raw.githubusercontent.com/Thanush77/game/$SHA/saltline.stream
  STREAM=$ROOT/Reports/local/saltline-small/$LEVEL.stream
  if [[ ! -f $STREAM/.complete ]]; then
    echo "fetching the small files of level $LEVEL"; mkdir -p $STREAM/car
    for f in manifest.json base.jsnw openworld-poses.json openworld-extras.json openworld.rules prefetch-order.json sky.jpg sky.json car/car.json car/car.bin; do
      curl -fsSL --retry 3 $RAW/$f -o $STREAM/$f || {
        # a file over 90 MB is kept in the level's commit in parts (<name>.part000, .part001, ...): fetch and join them
        rm -f $STREAM/$f; k=0
        while curl -fsSL --retry 3 $RAW/$f.part$(printf %03d $k) -o $STREAM/$f.part 2>/dev/null; do cat $STREAM/$f.part >> $STREAM/$f; k=$((k+1)); done
        rm -f $STREAM/$f.part
        [[ -s $STREAM/$f ]] || { echo "could not fetch $f"; [[ $f == openworld-extras.json || $f == prefetch-order.json ]] || exit 5 }
      }
    done
    for t in $(python3 -c "import json,sys;j=json.load(open(sys.argv[1]));print(' '.join(sorted({m['texture'] for m in j['materials'] if m.get('texture')})))" $STREAM/car/car.json); do curl -fsSL --retry 3 $RAW/car/$t -o $STREAM/car/$t; done
    python3 $ROOT/Experiments/SaltlineBake/car_wheels.py $STREAM/car || true
    touch $STREAM/.complete
  fi
  # Lane file FULL_COPY: the level's regions too are fetched to the Mac and copied onto the phone with the small files, so the
  # phone needs no internet of its own for the level (22 December: the phone fetched 16 of 428 files in four minutes and showed
  # an empty world). The app reads a region from the level's own folder before it asks the web for it.
  if [[ -f $ROOT/Reports/local/saltline-lane/FULL_COPY && ! -f $STREAM/.regions ]]; then
    echo "fetching the level's regions to the Mac"; mkdir -p $STREAM/regions
    python3 -c "import json,sys;print('\n'.join(json.load(open(sys.argv[1]))['regions'].keys()))" $STREAM/manifest.json | xargs -P 8 -I{} sh -c 'f="$1/regions/$2.jsnr"; [ -s "$f" ] || curl -fsSL --retry 3 "$0/regions/$2.jsnr" -o "$f"' $RAW $STREAM {}
    N=$(ls $STREAM/regions | wc -l | tr -d ' '); W=$(python3 -c "import json,sys;print(len(json.load(open(sys.argv[1]))['regions']))" $STREAM/manifest.json)
    if [[ $N == $W ]]; then touch $STREAM/.regions; echo "all $W regions are on the Mac"; else echo "only $N of $W regions were fetched; the phone fetches the rest itself"; fi
  fi
  ARGS=(-drive -pack $LEVEL-streamed -only -link 400 -cache-mb 9000 -http $RAW); WAIT=150      # full screen resolution; the self-driving test drives the kilometre
  # Storage is Telegram only (unless Reports/local/saltline-lane/NO_TELEGRAM exists): the app takes a new level off the bake's
  # output once (-intake), packs it, puts it into Saved Messages with its own signed-in session, deletes its own copy, and from
  # then on loads the level from Telegram alone. Nothing of the level is copied from the Mac.
  if [[ ! -f $ROOT/Reports/local/saltline-lane/NO_TELEGRAM ]]; then TG=1; ARGS=(-hallow2 -autoplay -ow -game $LEVEL -drive -intake $RAW -preload-mb 9000); WAIT=75; fi
fi
# extra launch options for every run (one line in Reports/local/saltline-lane/EXTRA_ARGS)
[[ -f $ROOT/Reports/local/saltline-lane/EXTRA_ARGS ]] && ARGS+=(${=$(head -1 $ROOT/Reports/local/saltline-lane/EXTRA_ARGS)})
echo "output: $OUT (level $LEVEL)"
if [[ $MODE != compile ]]; then
  # wait up to 30 minutes for the phone (asleep, charging, off the Wi-Fi for a moment)
  for i in {1..60}; do xcrun devicectl list devices 2>/dev/null | grep -E "$DEVICE|BAF81B3E-0311-477E-A0E2-057C31D013BA" | tee $OUT/device-state.txt | grep -q -E "available \(paired\)|[[:space:]]connected" && break; (( i == 1 )) && echo "waiting for the iPhone"; sleep 30; done
  xcrun devicectl list devices 2>/dev/null | grep -E "$DEVICE|BAF81B3E-0311-477E-A0E2-057C31D013BA" | tee $OUT/device-state.txt | grep -q -E "available \(paired\)|[[:space:]]connected" || { echo "the iPhone is not connected and unlocked; nothing was done"; exit 1 }
fi
# The black box of the last drive on the phone (DriveLog in Drive.swift), fetched before anything is installed or started: the player's drive as he left it.
if [[ $MODE != compile ]]; then
  for f in drive-log.csv drive-log-prev.csv; do
    xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/$f --destination $OUT/last-$f >> $OUT/copy.log 2>&1 || true
    [[ -s $OUT/last-$f ]] && echo "the last drive: $OUT/last-$f ($(wc -l < $OUT/last-$f | tr -d ' ') lines)"
  done
fi
# play with Reports/local/saltline-lane/WATCH present: nothing is built, installed or launched; the game that is already open on
# the phone is only watched (its Telegram steps, then its drive) and its status and pictures are fetched
WATCHONLY=""; if [[ $MODE == play && -f $ROOT/Reports/local/saltline-lane/WATCH ]]; then WATCHONLY=1; echo "watching the game that is already open on the phone (nothing is launched)"; fi
if [[ $MODE == play && -z $WATCHONLY ]]; then
  xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS > $OUT/launch.log 2>&1; echo "SALTLINE is open on the phone"
  # -store-fetch or -store-send in EXTRA_ARGS: the phone's own carrying from or to Telegram is watched (Documents/store-status.json) until it says it is done or in trouble, three hours at most; lane file STOP ends the watching
  if [[ "$ARGS" == *-store-fetch* || "$ARGS" == *-store-send* ]]; then
    LAST=""; for i in {1..720}; do
      sleep 15; if [[ -f $ROOT/Reports/local/saltline-lane/STOP ]]; then mv -f $ROOT/Reports/local/saltline-lane/STOP $OUT/STOP; echo "the watching was stopped"; break; fi
      rm -f $OUT/store-status.json; xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/store-status.json --destination $OUT/store-status.json > /dev/null 2>&1 || true
      NOTE=$(python3 -c "import json,sys;j=json.load(open(sys.argv[1]));print('ENDED' if j.get('done') or j.get('trouble') else 'telegram '+j.get('telegram','')+':', j.get('note'), j.get('done'), j.get('trouble'))" $OUT/store-status.json 2>/dev/null) || true
      [[ -n $NOTE && $NOTE != $LAST ]] && { echo "$(date +%H:%M:%S) $NOTE"; LAST=$NOTE }; [[ $NOTE == ENDED* ]] && break
    done
  fi
  exit 0
fi
if [[ -z $WATCHONLY ]]; then
NOLEVEL=0; [[ -f $STREAM/base.jsnw ]] || NOLEVEL=1
[[ $MODE == compile || $MODE == build || $NOLEVEL == 0 ]] || { echo "no SALTLINE level at $STREAM"; exit 1 }
# The app's Data folder carries only SALTLINE; the earlier test data is kept beside it (moved once, never deleted)
cd $HERE
if [[ -d Data && ! -f Data/.saltline ]]; then mv Data Data-before-saltline-$(date +%Y%m%d-%H%M%S); fi
rm -rf Data; mkdir -p Data/games/art Data/brutal.stream; touch Data/.saltline; cp $HERE/Art/title.jpg $HERE/Art/title-front.png Data/games/art/ 2>/dev/null || true        # brutal.stream: the Xcode project copies that folder by name (left empty)
KEEP=$(ls -d Data-before-saltline-* 2>/dev/null | head -1)
if [[ -n $KEEP && -f $KEEP/TelegramConfig.plist ]]; then cp $KEEP/TelegramConfig.plist Data/; elif [[ -f $ROOT/Reports/local/TelegramConfig.plist ]]; then cp $ROOT/Reports/local/TelegramConfig.plist Data/; else print -r -- '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict/></plist>' > Data/TelegramConfig.plist; fi
cp $HERE/../SaltlineBake/playback/ground-*.sgr $HERE/../SaltlineBake/playback/shade.sls Data/games/ 2>/dev/null || true          # the road's heights (9 MB): with the cloud's pictures the level itself is not loaded
# The level is not built into the app: it is copied into the app's own storage on the phone after installing (Documents/games),
# so the Mac holds it once and a new level needs no new build.
print -r -- "$ARGS" > Data/launch-args.txt
python3 $HERE/assemble_sources.py
echo "checking the Metal shaders (built on the phone at run time, so Xcode does not see them)"
python3 $HERE/metal_check.py $HERE/Sources > $OUT/metal.log 2>&1 || { grep -v ": ok" $OUT/metal.log | head -60; echo "A METAL SHADER DOES NOT COMPILE; nothing was installed"; exit 3 }
echo "building"
PROFILE=$(python3 $HERE/signing.py pick $BUNDLE 2>$OUT/signing.txt) || { [[ $MODE == compile ]] || { cat $OUT/signing.txt; echo "THE SIGNING HAS ENDED; nothing was built. ./renew_signing.sh now"; exit 6 } }; cat $OUT/signing.txt      # (of several the one that lasts longest)
# A quick build (Reports/local/saltline-lane/FASTBUILD present): the Swift is not optimised, so it compiles in a fraction of the
# time (the optimised build of the one large source file had grown to 13 minutes). For checking that the code compiles and for
# looking at the picture; frame rates measured with it mean nothing.
# (ENABLE_DEBUG_DYLIB=NO: no separate debug library; this script signs the app itself and would leave that one unsigned, and the
# phone then refuses to start the app)
# macOS clears temporary files that nobody has read for three days (a nightly job, about 03:15). On 23 December it took the
# TDLib package's Info.plist out of this build folder and every build failed with "There is no Info.plist found at ...
# TDLibFramework.xcframework". When that has happened the folder is thrown away and built afresh (Xcode fetches the packages
# again: a few minutes and a network connection).
XCF=$DD/SourcePackages/artifacts/tdlibframework/TDLibFramework/TDLibFramework.xcframework
if [[ -d $DD/SourcePackages && ! -f $XCF/Info.plist ]]; then echo "the system cleared part of the build folder (temporary files unread for three days): building it afresh, packages fetched again"; rm -rf $DD; fi
QUICK=(); [[ -f $ROOT/Reports/local/saltline-lane/FASTBUILD ]] && { QUICK=(SWIFT_OPTIMIZATION_LEVEL=-Onone ENABLE_DEBUG_DYLIB=NO); echo "quick build: Swift not optimised (frame rates from this build mean nothing)"; }
# Lane file CLOUD_APP: the program built by GitHub's Mac (.github/workflows/saltline-app.yml, branch cloud-app), when it was made from exactly these sources (SOURCE); waited for 25 minutes at most, else it is built here. This Mac's own Data is laid in below, before the signing.
CLOUD=""
if [[ -f $ROOT/Reports/local/saltline-lane/CLOUD_APP && -z $QUICK ]]; then
  MINE=$(md5 -q $HERE/Sources/CellsApp.swift); CD=$OUT/cloud; mkdir -p $CD; echo "waiting for the cloud's build of $MINE"
  KEPT=$ROOT/Reports/local/saltline-lane/cloud-app      # (the last one, kept: the same program is not fetched twice)
  if [[ -f $KEPT/SOURCE && $(<$KEPT/SOURCE) == $MINE && $(md5 -q $KEPT/app.tgz) == $(<$KEPT/APP) ]]; then P=$DD/Build/Products/Release-iphoneos; mkdir -p $P; rm -rf $P/JSNOWCells.app; tar xzf $KEPT/app.tgz -C $P && CLOUD=1 && echo "the cloud's build was here already"; fi
  for i in {1..75}; do [[ -n $CLOUD ]] && break
    CS=$(git ls-remote https://github.com/Thanush77/game.git refs/heads/cloud-app 2>/dev/null | cut -c1-40) || true; RAWC=https://raw.githubusercontent.com/Thanush77/game/$CS
    if [[ -n $CS && $(curl -fsSL --retry 2 $RAWC/SOURCE 2>/dev/null) == $MINE ]]; then
      rm -f $CD/app.tgz; for p in aa ab ac ad ae; do curl -fsSL --speed-limit 20000 --speed-time 15 --retry 3 -o $CD/part $RAWC/app.tgz.part$p 2>/dev/null || break; cat $CD/part >> $CD/app.tgz; rm -f $CD/part; done
      if [[ $(md5 -q $CD/app.tgz) == $(curl -fsSL --retry 2 $RAWC/APP) ]]; then
        P=$DD/Build/Products/Release-iphoneos; mkdir -p $P; rm -rf $P/JSNOWCells.app; tar xzf $CD/app.tgz -C $P && CLOUD=1 && echo "the cloud's build is here ($(date +%H:%M:%S))"; mkdir -p $KEPT; mv -f $CD/app.tgz $KEPT/app.tgz; print -r -- $MINE > $KEPT/SOURCE; md5 -q $KEPT/app.tgz > $KEPT/APP; break
      fi; echo "the cloud's build came broken; once more"
    fi; sleep 20
  done; [[ -n $CLOUD ]] || echo "no build from the cloud: built here"
fi
if [[ -n $CLOUD ]]; then
  if [[ -d $DD/Build/Products/Release-iphoneos/JSNOWCells.app/Data ]]; then rm -rf $DD/Build/Products/Release-iphoneos/JSNOWCells.app/Data; cp -R $HERE/Data $DD/Build/Products/Release-iphoneos/JSNOWCells.app/Data
  else for f in games brutal.stream launch-args.txt TelegramConfig.plist; do rm -rf $DD/Build/Products/Release-iphoneos/JSNOWCells.app/$f; cp -R $HERE/Data/$f $DD/Build/Products/Release-iphoneos/JSNOWCells.app/$f; done; fi
else
xcodebuild -project JSNOWCells.xcodeproj -scheme JSNOWCells -configuration Release -destination 'generic/platform=iOS' -derivedDataPath $DD $QUICK \
  PRODUCT_BUNDLE_IDENTIFIER=$BUNDLE CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO IPHONEOS_DEPLOYMENT_TARGET=18.0 SWIFT_OBJC_BRIDGING_HEADER=$HERE/Sources/Bridge.h \
  "HEADER_SEARCH_PATHS=$ROOT/jsnow/Phase0 $ROOT/Experiments/JSNOWNeuralWorld" "OTHER_LDFLAGS=$HERE/build-ios/libjsnowbridge.a" build > $OUT/build.log 2>&1 || {
  echo "BUILD FAILED"; grep -E "error:|error :" $OUT/build.log | head -60; tail -5 $OUT/build.log; exit 2 }
fi
if [[ $MODE == compile ]]; then echo "COMPILED OK"; $HERE/fetch_playback.sh $STREAM 2>&1; exit 0; fi          # (the kilometre's pictures come to the Mac here too, before a phone is needed)
APP=$DD/Build/Products/Release-iphoneos/JSNOWCells.app
/usr/libexec/PlistBuddy -c "Add :CADisableMinimumFrameDurationOnPhone bool true" $APP/Info.plist 2>/dev/null || true
# the game's own name and picture under the icon, and a dark launch screen (written into the finished app, before it is signed; NO_ICON in the lane folder leaves it out)
if [[ ! -f $ROOT/Reports/local/saltline-lane/NO_ICON ]]; then
  cp $HERE/Art/SaltlineIcon60x60@2x.png $HERE/Art/SaltlineIcon60x60@3x.png $APP/ 2>/dev/null || true
  for c in "Delete :CFBundleIcons" "Add :CFBundleIcons dict" "Add :CFBundleIcons:CFBundlePrimaryIcon dict" "Add :CFBundleIcons:CFBundlePrimaryIcon:CFBundleIconFiles array" \
    "Add :CFBundleIcons:CFBundlePrimaryIcon:CFBundleIconFiles:0 string SaltlineIcon60x60" "Set :CFBundleDisplayName SALTLINE" "Delete :UIUserInterfaceStyle" "Add :UIUserInterfaceStyle string Dark"; do
    /usr/libexec/PlistBuddy -c "$c" $APP/Info.plist > /dev/null 2>&1 || true
  done
fi
security cms -D -i "$PROFILE" > $OUT/profile.plist; /usr/libexec/PlistBuddy -x -c "Print :Entitlements" $OUT/profile.plist > $OUT/entitlements.plist
/usr/libexec/PlistBuddy -c "Print :ExpirationDate" $OUT/profile.plist > $OUT/profile-expires.txt 2>/dev/null || true
cp "$PROFILE" $APP/embedded.mobileprovision
IDENTITY=$(security find-identity -v -p codesigning | awk '/Apple Development/{print $2; exit}')
for fw in $APP/Frameworks/*.framework(N) $APP/Frameworks/*.dylib(N); do codesign -f -s $IDENTITY $fw >> $OUT/sign.log 2>&1; done     # embedded frameworks first (TDLib)
codesign -f -s $IDENTITY --entitlements $OUT/entitlements.plist --generate-entitlement-der $APP >> $OUT/sign.log 2>&1
codesign --verify --deep --strict $APP
echo "installing"
# lane file WAIT_PHONE (hours): the iPhone sleeps and is not to be reached: tried again every 20 s until it is there. Lane file STOP_WAIT ends that
WP=$ROOT/Reports/local/saltline-lane/WAIT_PHONE
if [[ -s $WP ]]; then
  echo "waiting for the iPhone, $(head -1 $WP) hours at most"; rm -f ${WP:h}/STOP_WAIT
  for i in {1..$(( $(head -1 $WP) * 180 ))}; do
    [[ -f ${WP:h}/STOP_WAIT ]] && { echo "stopped waiting"; exit 4 }
    xcrun devicectl device install app --device $DEVICE $APP > $OUT/install.log 2>&1 && { echo "the iPhone is there: $(date +%H:%M:%S)"; break }; sleep 20
  done
fi
xcrun devicectl device install app --device $DEVICE $APP > $OUT/install.log 2>&1 || { echo "INSTALL FAILED"; tail -20 $OUT/install.log; exit 3 }
if [[ $NOLEVEL == 0 && -z $TG ]]; then
  SUM=$( (cat $STREAM/manifest.json $STREAM/car/car.json; ls $STREAM/regions 2>/dev/null | wc -l) | shasum | cut -c1-12); LAST=$ROOT/Reports/local/saltline-phone/level-on-phone-$LEVEL.txt
  if [[ $(cat $LAST 2>/dev/null) != $SUM || -n $FORCE_LEVEL ]]; then
    [[ -f $STREAM/regions-EMPTIED.txt ]] && find $STREAM/regions -type f -size 0 -delete      # (emptied for room on 25 December; a region that is not there the phone fetches itself, an empty one it would not)
    echo "copying the level onto the phone ($(du -sh $STREAM | cut -f1))"
    xcrun devicectl device copy to --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source $STREAM --destination Documents/games/$LEVEL.stream > $OUT/level-copy.log 2>&1 && echo $SUM > $LAST || { echo "LEVEL COPY FAILED"; tail -15 $OUT/level-copy.log; exit 4 }
  else echo "the phone already has this level"; fi
  $HERE/fetch_playback.sh $STREAM 2>&1 | tee $OUT/playback-fetch.log      # (the kilometre, when Reports/local/saltline-lane/PLAYBACK_KM names a new run)
  # ... and those right round the car (STREAM/playback-ring, fetched by fetch_playback.sh when LOOK360_KM names a pack)
  if [[ -f $STREAM/playback-ring/index.json ]]; then
    RSUM=$( (cat $STREAM/playback-ring/index.json; ls -l $STREAM/playback-ring | awk '{print $5,$9}') | shasum | cut -c1-12); RLAST=$ROOT/Reports/local/saltline-phone/ring-on-phone-$LEVEL.txt
    if [[ ! -f $RLAST || $(<$RLAST) != $RSUM ]]; then
      echo "copying the pictures round the car onto the phone ($(du -sh $STREAM/playback-ring | cut -f1))"
      xcrun devicectl device copy to --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source $STREAM/playback-ring --destination Documents/games/$LEVEL.stream/playback-ring > $OUT/ring-copy.log 2>&1 && echo $RSUM > $RLAST || { echo "RING COPY FAILED (the game goes on without it)"; tail -5 $OUT/ring-copy.log; }
    fi
  fi
  # ... and the car lit live with the panoramas it mirrors (STREAM/playback-car: Real.swift)
  if [[ -f $STREAM/playback-car/car3.json ]]; then
    CSUM=$( (cat $STREAM/playback-car/envs.json; ls -l $STREAM/playback-car | awk '{print $5,$9}'; cksum $STREAM/playback-car/car3.bin $STREAM/playback-car/car3.json $STREAM/playback-car/sound.bin(N) $STREAM/playback-car/tags*.bin(N)) | shasum | cut -c1-12); CLAST=$ROOT/Reports/local/saltline-phone/car-on-phone-$LEVEL.txt
    if [[ ! -f $CLAST || $(<$CLAST) != $CSUM ]]; then
      echo "copying the car and what it mirrors onto the phone ($(du -sh $STREAM/playback-car | cut -f1))"
      xcrun devicectl device copy to --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source $STREAM/playback-car --destination Documents/games/$LEVEL.stream/playback-car > $OUT/car-copy.log 2>&1 && echo $CSUM > $CLAST || { echo "CAR COPY FAILED (the game draws the older car)"; tail -5 $OUT/car-copy.log; }
    fi
  fi
  # the cloud's own pictures for -playback (STREAM/playback): copied by themselves when they changed, without the level
  if [[ -f $STREAM/playback/index.json ]]; then
    PSUM=$( (cat $STREAM/playback/index.json; ls -l $STREAM/playback | awk '{print $5,$9}') | shasum | cut -c1-12); PLAST=$ROOT/Reports/local/saltline-phone/playback-on-phone-$LEVEL.txt
    if [[ $(cat $PLAST 2>/dev/null) != $PSUM ]]; then
      echo "copying the cloud's pictures onto the phone ($(du -sh $STREAM/playback | cut -f1))"
      xcrun devicectl device copy to --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source $STREAM/playback --destination Documents/games/$LEVEL.stream/playback > $OUT/playback-copy.log 2>&1 && echo $PSUM > $PLAST || { echo "PLAYBACK COPY FAILED"; tail -15 $OUT/playback-copy.log; exit 4 }
    else echo "the phone already has these pictures"; fi
  fi
  # the list of the game's files for the store in Telegram (path, size, sha256 of what is on this Mac now; hashes are kept beside STREAM, so only new files are read):
  # the app sends only what is in it, and only when every file on the iPhone is the right one (Store.swift). NO_STORE in the lane folder leaves it out.
  if [[ -f $STREAM/playback/index.json && ! -f $ROOT/Reports/local/saltline-lane/NO_STORE ]]; then
    { python3 $HERE/saltline_store.py list $STREAM $OUT/saltline-store.json && xcrun devicectl device copy to --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source $OUT/saltline-store.json --destination Documents/games/$LEVEL.stream/saltline-store.json; } > $OUT/store-list.txt 2>&1 || echo "the list for Telegram did not reach the phone (the game goes on without it)"
  fi
fi
if [[ $MODE == build ]]; then echo "INSTALLED OK"; cat $OUT/profile-expires.txt 2>/dev/null; exit 0; fi
echo "driving by itself for $WAIT s"
xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS -autodrive > $OUT/launch-auto.log 2>&1
fi
if [[ -n $TG ]]; then
  # until the car drives: the level may first have to be fetched, packed and uploaded (a new level, once), then loaded from Telegram
  echo "the level comes from Telegram"; LASTNOTE=""; GONE=0; DRIVING=""; T0=$SECONDS
  for i in {1..240}; do
    [[ -n $WATCHONLY && $i == 1 ]] || sleep 15
    rm -f $OUT/tg-status.json $OUT/drive-status.json
    # (a file that is not there yet makes the copy fail: that is expected, never an error of this script)
    xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/drive-status.json --destination $OUT/drive-status.json > /dev/null 2>&1 || true
    [[ -s $OUT/drive-status.json ]] && { echo "driving, $((i * 15)) s after the start of this watch"; DRIVING=1; break }
    xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/tg-status.json --destination $OUT/tg-status.json > /dev/null 2>&1 || true
    # the game must still be running: six looks in a row without it end the wait (a crash or a closed app is reported, not waited out)
    if xcrun devicectl device info processes --device $DEVICE 2>/dev/null | grep -q -i -E "JSNOW|xctrunner"; then GONE=0; else GONE=$((GONE + 1)); fi
    if (( GONE >= 6 )); then echo "THE GAME IS NOT RUNNING ON THE PHONE ANY MORE (crashed, closed, or the phone is locked); the wait ends here"; break; fi
    # Reports/local/saltline-lane/STOP ends the wait (the game is left as it is)
    if [[ -f $ROOT/Reports/local/saltline-lane/STOP ]]; then mv -f $ROOT/Reports/local/saltline-lane/STOP $OUT/STOP 2>/dev/null; echo "the wait was stopped"; break; fi
    (( i % 12 == 0 )) && echo "  still waiting, $(( (SECONDS - T0) / 60 )) min"
    NOTE=$(python3 -c "import json,sys;j=json.load(open(sys.argv[1]));print(j.get('step'),'|',j.get('note'),'|',j.get('upload'),'|',j.get('preload'),'| files in Telegram',j.get('filesInTelegram'))" $OUT/tg-status.json 2>/dev/null) || true
    [[ -n "$NOTE" && "$NOTE" != "$LASTNOTE" ]] && { echo "  telegram: $NOTE"; LASTNOTE="$NOTE" }
  done
fi
if [[ "$ARGS" == *-film* ]]; then          # the game films itself (Film.swift): until it says that all its films are done, ten minutes at most
  sleep 25; for i in {1..60}; do sleep 10; xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/film-done.txt --destination $OUT/film-done.txt > /dev/null 2>&1 && break || true; done
  [[ -s $OUT/film-done.txt ]] && echo "films done: $(cat $OUT/film-done.txt)" || echo "THE FILMS WERE NOT FINISHED"
elif [[ -n $TG && -z $DRIVING ]]; then sleep 5; elif [[ -n $WATCHONLY ]]; then sleep 60
elif [[ -f $ROOT/Reports/local/saltline-lane/LONG ]]; then
  # Lane file LONG (minutes): the car drives by itself that long; every minute one line in long.csv: how the phone stands (frames a second, GPU, heat, battery, memory)
  LONG=$(tr -dc '0-9' < $ROOT/Reports/local/saltline-lane/LONG); mv -f $ROOT/Reports/local/saltline-lane/LONG $ROOT/Reports/local/saltline-lane/LONG.done; echo "minute,fps,gpuMs,gpuMedian,gpu95,busy,heat,battery,memoryMB,ease,kmh" > $OUT/long.csv
  for m in {1..$LONG}; do sleep 57; rm -f $OUT/long.json; xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/drive-status.json --destination $OUT/long.json > /dev/null 2>&1 || true
    python3 -c "import json,sys;j=json.load(open(sys.argv[1]));p=j.get('playback') or {};print(','.join(str(round(x,3)) if isinstance(x,(int,float)) else '' for x in (int(sys.argv[2]),j.get('framesPerSecond'),j.get('gpuMs'),p.get('gpuMsMedian'),p.get('gpuMs95'),j.get('gpuBusyPercent'),j.get('heat'),j.get('battery'),j.get('memoryMB'),p.get('ease'),j.get('speedKmh'))))" $OUT/long.json $m >> $OUT/long.csv 2>/dev/null || echo "$m,no status" >> $OUT/long.csv
    [[ -f $ROOT/Reports/local/saltline-lane/STOP_LONG ]] && { mv -f $ROOT/Reports/local/saltline-lane/STOP_LONG $ROOT/Reports/local/saltline-lane/STOP_LONG.done; break }
  done; echo "--- the long drive"; tail -3 $OUT/long.csv
else sleep $WAIT; fi
[[ -f $OUT/tg-status.json ]] && { echo "--- last Telegram status"; cat $OUT/tg-status.json; echo }
xcrun devicectl device info processes --device $DEVICE 2>&1 | grep -i -E "JSNOW|xctrunner" > $OUT/processes.txt || echo "the app is not running (crashed or closed)" >> $OUT/processes.txt
xcrun devicectl device info files --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --subdirectory Documents > $OUT/documents.txt 2>&1 || true
xcrun devicectl device info files --device $DEVICE --domain-type systemCrashLogs > $OUT/crashes.txt 2>&1 || true
CRASH=$(grep -o -E 'JSNOWCells-[0-9-]+\.ips' $OUT/crashes.txt | sort | tail -1)      # the newest crash of the game itself (not its disk-write or other resource reports, which sort after it)
if [[ -n $CRASH ]]; then xcrun devicectl device copy from --device $DEVICE --domain-type systemCrashLogs --source "$CRASH" --destination $OUT/crash.ips >> $OUT/copy.log 2>&1 || true; echo "crash report: $CRASH"; fi
copyf() { xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/$1 --destination $OUT/$1 >> $OUT/copy.log 2>&1 || true }
for f in drive-status.json error.txt status.json drive-shot-0.png drive-shot-1.png drive-shot-2.png drive-shot-3.png drive-shot-4.png drive-shot-5.png drive-shot-6.png hud-shot.jpg drive-log.csv drive-log-prev.csv $( [[ "$ARGS" == *-ui-shots* ]] && print ui-{title,count,hints,pause,settings,results}.jpg ); do copyf $f; done
if [[ "$ARGS" == *-film* ]]; then sleep 3; for i in {0..19}; do copyf film-$i.mov; copyf film-$i.json; [[ -s $OUT/film-$i.mov ]] || break; done; fi
ls -la $OUT; echo "--- processes"; cat $OUT/processes.txt; echo "--- documents"; tail -30 $OUT/documents.txt
[[ -f $OUT/drive-status.json ]] && cat $OUT/drive-status.json
[[ -f $OUT/error.txt ]] && { echo "APP ERROR:"; cat $OUT/error.txt }
# Settings to compare (Reports/local/saltline-lane/VARIANTS, one line of extra launch arguments each): the same drive, measured again
VAR=$ROOT/Reports/local/saltline-lane/VARIANTS; n=0
VARSEC=$(tr -dc '0-9' < $ROOT/Reports/local/saltline-lane/VARIANT_SECONDS 2>/dev/null || true); [[ -n $VARSEC ]] || VARSEC=72          # (lane file VARIANT_SECONDS: how long each of them drives)
if [[ -n $WATCHONLY || ( -n $TG && -z $DRIVING ) ]]; then echo "done (the game was left as it is)"; exit 0; fi
if [[ -f $VAR ]]; then
  for line in "${(@f)$(<$VAR)}"; do
    [[ -z $line || $line == \#* ]] && continue; n=$((n + 1))
    echo "--- variant $n: $line"
    xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS ${=line} -autodrive > $OUT/launch-v$n.log 2>&1 || { echo "launch failed"; continue }
    sleep ${VARSEC:-72}
    xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/drive-status.json --destination $OUT/drive-status-v$n.json >> $OUT/copy.log 2>&1 || true
    xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/drive-log.csv --destination $OUT/drive-log-v$n.csv >> $OUT/copy.log 2>&1 || true
    [[ "$line" == *-proof* ]] && { xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/proof.csv --destination $OUT/proof-v$n.csv >> $OUT/copy.log 2>&1 || true }
    xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/drive-shot-3.png --destination $OUT/drive-shot-3-v$n.png >> $OUT/copy.log 2>&1 || true
    print -r -- "$line" > $OUT/variant-$n.txt
    if [[ "$line" == *-film-at* ]]; then for i in {0..5}; do for e in mov json; do xcrun devicectl device copy from --device $DEVICE --domain-type appDataContainer --domain-identifier $BUNDLE --source Documents/film-$i.$e --destination $OUT/v$n-film-$i.$e >> $OUT/copy.log 2>&1 || true; done; [[ -s $OUT/v$n-film-$i.mov ]] || break; done; fi          # (a variant with films of its own: they are kept too)
    python3 -c "import json,sys;j=json.load(open(sys.argv[1]));print('  fps %.1f  gpu %.1f%%  %.2f ms  drawable %s' % (j.get('framesPerSecond',0), j.get('gpuBusyPercent',0), j.get('gpuMs',0), j.get('drawable')))" $OUT/drive-status-v$n.json 2>/dev/null || echo "  no status"
  done
fi
xcrun devicectl device process launch --device $DEVICE --terminate-existing $BUNDLE -- $ARGS > $OUT/launch.log 2>&1 || true
echo "done; SALTLINE is open on the phone for the player"
