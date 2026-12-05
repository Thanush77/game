#!/bin/zsh
# Shared by the rehearsal and the phone run: put both scene packages and their camera paths into the app, join the sources.
set -e
HERE=${0:A:h}; R=${HERE:h:h}/Reports/local/jsnow-neural-world-20261203
ROOT=${HERE:h:h}; T=$ROOT/ThirdParty/downloads/jsnow-phase0-tyrquake/tyrquake-67db338ff4d27fdbcead61d4e54938d758ae62cb; GAME=$ROOT/ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1
for f in $R/package-start-lit/start.jsnw $R/package-lq_e2m1-lit/lq_e2m1.jsnw $R/package-start-g128/eval-poses.json $R/bigscene/bighall.jsnw $R/bigscene/bench/bighall-poses.json $R/bigscene/bench/ours-mac.rgb $GAME/pak0.pak; do
  [[ -f $f ]] || { echo "missing $f (run the Mac steps first)"; exit 1 }
done
rm -rf $HERE/Data; mkdir -p $HERE/Data
# The packages that go into the app are made by the app's own preparation code, run here on the Mac's graphics chip (mac/prepare_mac):
# doors, lifts and buttons drawn live, and stored views also where a player rides, falls or swims.
if [[ ! -x $HERE/mac/prepare_mac || $HERE/Sources/Core.swift -nt $HERE/mac/prepare_mac || $HERE/Sources/Prepare.swift -nt $HERE/mac/prepare_mac ]]; then
  xcrun swiftc -O -sdk "$(xcrun --sdk macosx --show-sdk-path)" $HERE/Sources/Core.swift $HERE/Sources/Prepare.swift $HERE/mac/prepare/main.swift -o $HERE/mac/prepare_mac
fi
INAPP=$R/package-inapp-v2; mkdir -p $INAPP
for lv in start lq_e3m1; do
  [[ -f $INAPP/$lv.jsnw && $INAPP/$lv.jsnw -nt $HERE/mac/prepare_mac ]] || $HERE/mac/prepare_mac level $GAME $lv $INAPP/$lv.jsnw > $INAPP/$lv.json
done
cp $INAPP/start.jsnw $HERE/Data/start.jsnw; cp $R/package-start-g128/eval-poses.json $HERE/Data/start-poses.json;
# Other levels are NOT shipped: the app prepares them on the phone from the game's files when the player enters them.
mkdir -p $HERE/Data/id1; cp $GAME/pak0.pak $GAME/pak1.pak $HERE/Data/id1/
cp $R/bigscene/bighall.jsnw $HERE/Data/bighall.jsnw; cp $R/bigscene/bench/bighall-poses.json $HERE/Data/bighall-poses.json
PY=$ROOT/Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python
# The game's table of 162 directions used by its model files, as plain numbers for the moving-things renderer.
$PY -B $HERE/normals.py $T/common/anorms.h $HERE/Data/anorms.bin
# The largest prepared level and a fast tour through all of its stored views (streaming test).
if [[ -f $INAPP/lq_e3m1.jsnw ]]; then
  cp $INAPP/lq_e3m1.jsnw $HERE/Data/lq_e3m1.jsnw; $PY -B $ROOT/Experiments/JSNOWNeuralWorld/tour.py $HERE/Data/lq_e3m1.jsnw $HERE/Data/lq_e3m1-poses.json
fi
cat $HERE/Sources/Core.swift $HERE/Sources/Normals.swift $HERE/Sources/Prepare.swift $HERE/Sources/App.swift $HERE/Sources/TestApp.swift > $HERE/Sources/CellsApp.swift
# The rules side for the iPhone: the open engine host plus the bridge export, as one static library (the engine core was built earlier).
mkdir -p $HERE/build-ios; SDK=$(xcrun --sdk iphoneos --show-sdk-path)
# 30 rule steps per second: the host file itself is not changed (HALLOW's build pins its bytes); this app compiles a copy that also accepts 30.
sed 's/(fps!=60 \&\& fps!=120)/(fps!=30 \&\& fps!=60 \&\& fps!=120)/' $ROOT/jsnow/Phase0/TitleHost.c > $HERE/build-ios/TitleHost.c
grep -q 'fps!=30' $HERE/build-ios/TitleHost.c || { echo 'could not allow 30 steps per second in the host copy'; exit 1 }
for src in $HERE/build-ios/TitleHost.c $ROOT/Experiments/JSNOWNeuralWorld/bridge_host.c; do
  xcrun clang -target arm64-apple-ios18.0 -isysroot $SDK -std=gnu11 -O2 -fno-strict-aliasing -DHAVE_STDINT_H -DHAVE_INTTYPES_H -D__LIBRETRO__ -DNQ_HACK \
    -I$T/common -I$T/libretro-common/include -I$ROOT/jsnow/Phase0 -I$ROOT/Experiments/JSNOWNeuralWorld -c $src -o $HERE/build-ios/${src:t:r}.o
done
xcrun libtool -static -o $HERE/build-ios/libjsnowbridge.a $HERE/build-ios/TitleHost.o $HERE/build-ios/bridge_host.o $ROOT/ThirdParty/build/jsnow-phase0-native-ios-v1/libjsnow_phase0.a 2>/dev/null
