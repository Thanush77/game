#!/bin/zsh
# The data (from this repository's own branches), the simulator, one launch for each line of RUN, the films to ~/out. usage: run.sh APP
set -x; HERE=${0:A:h}; CELLS=${HERE:h:h}; A=$1; O=~/out; mkdir -p $O; B=dev.saltline.sim; S=$HOME/level/saltline047c416.stream; URL=https://github.com/Thanush77/game.git
SHA=047c416d09d73730f74a2d3260d53266566ffd5d; RAW=https://raw.githubusercontent.com/Thanush77/game/$SHA/saltline.stream; KM=$(sed -n 1p $HERE/PACKS); RINGS=$(sed -n 2p $HERE/PACKS); PB=$CELLS/../SaltlineBake/playback
mkdir -p $S/car $S/playback-ring $S/playback-car /tmp/kt
( for f in manifest.json openworld-poses.json openworld-extras.json openworld.rules prefetch-order.json sky.jpg sky.json car/car.json car/car.bin; do curl -fsSL --retry 3 $RAW/$f -o $S/$f || echo "no $f"; done
  for t in $(python3 -c "import json,sys;j=json.load(open(sys.argv[1]));print(' '.join(sorted({m['texture'] for m in j['materials'] if m.get('texture')})))" $S/car/car.json); do curl -fsSL --retry 3 $RAW/car/$t -o $S/car/$t; done ) &
( curl -fsSL --retry 3 $RAW/base.jsnw -o $S/base.jsnw || { rm -f $S/base.jsnw; k=0; while curl -fsSL --retry 3 $RAW/base.jsnw.part$(printf %03d $k) -o /tmp/part 2>/dev/null; do cat /tmp/part >> $S/base.jsnw; k=$((k+1)); done } ) &
# the car, what it mirrors, the road's sheet, the sea's map, the marks: branch saltline-car-files-20261225; the asphalt: the newest run of saltline-simdata.yml
( git clone -q --depth 1 -b saltline-car-files-20261225 $URL /tmp/carfiles; for id in $(gh run list -R Thanush77/game --workflow saltline-simdata.yml -L 5 --json databaseId -q '.[].databaseId'); do gh run download $id -R Thanush77/game -n sim-asphalt -D /tmp/asphalt && break; done ) &
( KM_TMP=/tmp/kt python3 $PB/km.py join $URL $KM $S/playback | tail -3 ) &
( cd $S/playback-car && python3 $PB/waves.py | tail -2; rm -f waves.png wv*.png ) &
time ( KM_TMP=/tmp/saltline-ring python3 $PB/ring.py join $URL "$RINGS" $S/playback-ring | tail -4 )
wait; cp /tmp/carfiles/playback-car/* /tmp/asphalt/* $S/playback-car/; cp $PB/car-near.bin $PB/car-world.bin $PB/car4.bin $PB/car4.json $PB/less4.bin $PB/less4.json $PB/coast.bin $S/playback-car/; cp $S/playback/index.json /tmp/index-joined.json; cp /tmp/carfiles/playback/* $S/playback/; python3 $HERE/index.py $S/playback/index.json /tmp/index-joined.json; rm -rf /tmp/carfiles; du -sh $S/*; ls $S/playback-car; df -h / | tail -1
R=$A; [[ $2 == mac ]] && R=$A/Contents/Resources; mkdir -p $R/Data/games/art $R/Data/brutal.stream; cp $CELLS/Art/title.jpg $CELLS/Art/title-front.png $R/Data/games/art/; cp $PB/ground-*.sgr $PB/shade.sls $R/Data/games/; print -r -- '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict/></plist>' > $R/Data/TelegramConfig.plist
cat > $A/Contents/Info.plist <<P
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>$B</string><key>CFBundleExecutable</key><string>JSNOWCells</string><key>CFBundleName</key><string>JSNOWCells</string><key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1</string><key>LSMinimumSystemVersion</key><string>14.0</string><key>CFBundlePackageType</key><string>APPL</string><key>UIDeviceFamily</key><array><integer>6</integer></array><key>CFBundleSupportedPlatforms</key><array><string>MacOSX</string></array><key>NSHighResolutionCapable</key><true/></dict></plist>
P
codesign -fs - $A; export CFFIXED_USER_HOME=/tmp/home; D=/tmp/home/Documents; mkdir -p $D/games /tmp/home/Library/Caches; ln -s $S $D/games/saltline047c416.stream; n=0
while read -r line; do
  [[ -z $line || $line == \#* ]] && continue; print -r -- "=== $n: $line"; rm -f $D/film-*(N) $D/drive-*(N) $D/error.txt; mkdir -p $O/$n; print -r -- "$line" > $O/$n/args.txt
  $A/Contents/MacOS/JSNOWCells -drive -pack saltline047c416-streamed -only -link 400 -cache-mb 9000 -http $RAW -playback ${=line} -autodrive > /tmp/e.txt 2>&1 &
  P=$!; set +x; for i in {1..240}; do sleep 4; [[ -s $D/error.txt ]] && { cat $D/error.txt; break }; [[ -f $D/film-done.txt ]] && break; (( i == 10 || i == 40 )) && screencapture -x -t jpg $O/$n/at-$i.jpg; kill -0 $P 2>/dev/null || { echo "THE APP IS GONE"; break }; done; set -x
  sleep 5; screencapture -x -t jpg $O/$n/end.jpg; kill $P; sleep 1; grep CELLS /tmp/e.txt | tail -60 > $O/$n/log.txt; tail -c 6000 /tmp/e.txt > $O/$n/tail.txt; cp $D/film-*(N) $D/drive-status.json(N) $D/error.txt(N) $O/$n/; ls -la $O/$n; n=$((n + 1))
done < $HERE/RUN
cp ~/Library/Logs/DiagnosticReports/JSNOWCells*(N) $O/; true
