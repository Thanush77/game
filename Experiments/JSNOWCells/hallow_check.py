#!/usr/bin/env python3
"""Judge the HALLOW rehearsal on the phone (run_phone.sh replace hallow-check).
  hallow_check.py RUN_DIR
Run 1 starts with game files only: it must prepare the first level, play, write the save on Exit, stay still while in the library and go on
after Continue. Run 2 is a new start of the app: it must begin from that save, at the place where run 1 pressed Exit.
The player lets go of the stick and stands still before Exit: a save made while running also stores the speed, and the restored
player then slides on (the first version of this check pressed Exit at full speed and read 72 units against its limit of 48)."""
import json, math, sys
from pathlib import Path

run = Path(sys.argv[1]); a = json.loads((run/'hallow-check-1.json').read_text()); b = json.loads((run/'hallow-check-2.json').read_text())
far = lambda p, q: math.dist(p, q)
checks = {
    'run 1 started without a save': a.get('startedFromSave') is False,
    'run 1 walked, then stood still, before Exit (more than 64 units from where it began)': 'placeAtExit' in a and far(a['placeAtStart'], a['placeAtExit']) > 64,
    'Exit wrote the save file': a.get('savedOnExit') is True and a.get('saveBytes', 0) > 0,
    'rules quiet while in the library': a.get('quietAfterExit') is True and a.get('framesWhilePaused', 99) <= 2,
    'Continue went on playing': a.get('framesAfterContinue', 0) > 200 and a.get('quietWhilePlaying') is False,
    'run 2 started from the save': b.get('startedFromSave') is True,
    'run 2 began where run 1 pressed Exit (within 48 units)': 'placeAtStart' in b and 'placeAtExit' in a and far(b['placeAtStart'], a['placeAtExit']) <= 48,
}
out = {'verdict': 'PASSED' if all(checks.values()) else 'FAILED', 'checks': checks, 'run1': a, 'run2': b}
(run/'hallow-check.json').write_text(json.dumps(out, indent=1) + '\n')
for k, v in checks.items(): print('ok  ' if v else 'FAIL', k)
print(out['verdict']); sys.exit(0 if out['verdict'] == 'PASSED' else 1)
