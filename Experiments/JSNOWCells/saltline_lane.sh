#!/bin/zsh
# The SALTLINE build lane for the night. Start it once in Terminal on the Mac:
#     ~/game/Experiments/JSNOWCells/saltline_lane.sh
# It keeps the Mac awake and waits for a request file (Reports/local/saltline-lane/REQUEST) holding one word: compile, build, auto or play.
# It runs only ./run_saltline.sh with that word, and writes the result to Reports/local/saltline-lane/ (last.log, DONE).
# Stop it any time with Ctrl-C.
HERE=${0:A:h}; ROOT=${HERE:h:h}; LANE=$ROOT/Reports/local/saltline-lane; mkdir -p $LANE
caffeinate -dimsu -w $$ &
echo "SALTLINE lane running (Ctrl-C to stop). Keep the Mac on power and the iPhone connected and unlocked."
echo "$(date) lane started" >> $LANE/history.log
while true; do
  if [[ -f $LANE/REQUEST ]]; then
    W=$(head -1 $LANE/REQUEST | tr -cd 'a-z'); mv -f $LANE/REQUEST $LANE/RUNNING
    case $W in
      build|auto|play|compile)
        echo "$(date) $W" | tee -a $LANE/history.log
        $HERE/run_saltline.sh $W > $LANE/last.log 2>&1; echo "$? $(date +%s) $W" > $LANE/DONE ;;
      *) echo "refused $W $(date +%s)" > $LANE/DONE ;;
    esac
    rm -f $LANE/RUNNING
  fi
  sleep 8
done
