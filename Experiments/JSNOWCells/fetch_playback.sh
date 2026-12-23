#!/bin/zsh
# Brings the kilometre's pictures from the repository to this Mac: STREAM/playback. The run's number stands in
# Reports/local/saltline-lane/PLAYBACK_KM; what is there already is not fetched again. The pictures that lay there before are kept
# beside it (playback-before-...). Called by run_saltline.sh; exits 0 when there is nothing to do.
STREAM=$1; HERE=${0:A:h}; ROOT=${HERE:h:h}; WANT=$ROOT/Reports/local/saltline-lane/PLAYBACK_KM
[[ -f $WANT && -d $STREAM ]] || exit 0
RUN=$(tr -dc '0-9' < $WANT); [[ -n $RUN ]] || exit 0
[[ -f $STREAM/playback/km-run.txt && $(<$STREAM/playback/km-run.txt) == $RUN ]] && exit 0
export KM_TMP=$STREAM/km-fetching; rm -rf $KM_TMP; mkdir -p $KM_TMP
echo "fetching the kilometre's pictures (run $RUN)"
python3 $HERE/../SaltlineBake/playback/km.py join https://github.com/Thanush77/game.git $RUN $KM_TMP/playback || { echo "the pictures could not be fetched; the ones that are here stay"; rm -rf $KM_TMP; exit 1; }
if grep -q '"views": \[\]' $KM_TMP/playback/index.json; then echo "no views came"; rm -rf $KM_TMP; exit 1; fi
echo -n $RUN > $KM_TMP/playback/km-run.txt
[[ -d $STREAM/playback ]] && mv $STREAM/playback $STREAM/playback-before-$(date +%Y%m%d-%H%M%S)
mv $KM_TMP/playback $STREAM/playback; rm -rf $KM_TMP; echo "the kilometre's pictures are here: $(du -sh $STREAM/playback | cut -f1)"
