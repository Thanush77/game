#!/bin/zsh
# Brings the kilometre's pictures from the repository to this Mac: STREAM/playback. The run's number stands in
# Reports/local/saltline-lane/PLAYBACK_KM; what is there already is not fetched again. The pictures that lay there before are kept
# beside it (playback-before-...). Called by run_saltline.sh; exits 0 when there is nothing to do.
STREAM=$1; HERE=${0:A:h}; ROOT=${HERE:h:h}; WANT=$ROOT/Reports/local/saltline-lane/PLAYBACK_KM
# Right round the car (24 December): Reports/local/saltline-lane/LOOK360_KM names the packs of the ring (one number or several, spaces between; ring.py). They go to
# STREAM/playback-ring, one part after another: after a break only what is missing is fetched, and each part takes no more room than itself on the way.
RINGS=$ROOT/Reports/local/saltline-lane/LOOK360_KM
if [[ -f $RINGS && -d $STREAM ]]; then
  PACKS=$(tr -c '0-9' ' ' < $RINGS | xargs); mkdir -p $STREAM/playback-ring /tmp/saltline-ring
  if [[ -n $PACKS ]]; then
    KM_TMP=/tmp/saltline-ring python3 $HERE/../SaltlineBake/playback/ring.py join https://github.com/Thanush77/game.git "$PACKS" $STREAM/playback-ring && echo "the pictures round the car are here: $(du -sh $STREAM/playback-ring | cut -f1)" || echo "the pictures round the car: not all could be fetched (they go on from there next time)"
  fi
fi
[[ -f $WANT && -d $STREAM ]] || exit 0
RUN=$(tr -dc '0-9' < $WANT); [[ -n $RUN ]] || exit 0
[[ -f $STREAM/playback/km-run.txt && $(<$STREAM/playback/km-run.txt) == $RUN ]] && exit 0
export KM_TMP=$STREAM/km-fetching; rm -rf $KM_TMP; mkdir -p $KM_TMP
echo "fetching the kilometre's pictures (run $RUN)"
python3 $HERE/../SaltlineBake/playback/km.py join https://github.com/Thanush77/game.git $RUN $KM_TMP/playback || { echo "the pictures could not be fetched; the ones that are here stay"; rm -rf $KM_TMP; exit 1; }
if grep -q '"views": \[\]' $KM_TMP/playback/index.json; then echo "no views came"; rm -rf $KM_TMP; exit 1; fi
# (a pack of views alone keeps the car, and whatever else lies there, of the one before it)
if [[ -f $STREAM/playback/index.json ]] && ! grep -q '"car"' $KM_TMP/playback/index.json; then python3 $HERE/../SaltlineBake/playback/km.py keep $STREAM/playback $KM_TMP/playback || { rm -rf $KM_TMP; exit 1; }; fi
echo -n $RUN > $KM_TMP/playback/km-run.txt
[[ -d $STREAM/playback ]] && mv $STREAM/playback $STREAM/playback-before-$(date +%Y%m%d-%H%M%S)
mv $KM_TMP/playback $STREAM/playback; rm -rf $KM_TMP; echo "the kilometre's pictures are here: $(du -sh $STREAM/playback | cut -f1)"
