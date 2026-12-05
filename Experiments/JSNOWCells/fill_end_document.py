#!/usr/bin/env python3
"""Put measured numbers into Docs/JSNOW-END-DOCUMENT.md from result files (no number typed by hand).
  fill_end_document.py RUN_DIR PLAY_STATUS.json [LONGPLAY_DIR]
RUN_DIR is one phone benchmark folder. LONGPLAY_DIR is one long automatic play folder (run_phone.sh replace longplay). The document keeps markers (HTML comments), so this can be run again after a new run.
Filled: the phone table, the on-phone preparation lines, and the picture check of the level the phone prepared itself."""
import json, re, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent; root = here.parents[1]; doc = root/'Docs/JSNOW-END-DOCUMENT.md'; run = Path(sys.argv[1]); text = doc.read_text()
R = root/'Reports/local/jsnow-neural-world-20261203'; py = root/'Reports/local/jsnow-graphics-preview-20261201/neural-env/bin/python'

def put(marker, value):
    """Replace the text between <!-- marker --> and <!-- /marker -->."""
    global text
    block = f'<!-- {marker} -->{value}<!-- /{marker} -->'
    if f'<!-- {marker} -->' not in text: raise SystemExit(f'the document has no place marked {marker}')
    text = re.sub(r'<!-- %s -->.*?<!-- /%s -->' % (marker, marker), lambda m: block, text, flags=re.S)

out = subprocess.run([sys.executable, str(here/'phone_table.py'), str(run), sys.argv[2]], capture_output=True, text=True, check=True).stdout
table, _, prepared = out.partition('\nPrepared on the phone:')
put('phone-table', f'\nRun folder: `{run.name}` (one build, one run). The last row is from `{Path(sys.argv[2]).parent.name}`, an earlier build.\n\n{table.strip()}\n')
put('prepared-on-phone', '\n' + '\n'.join(l for l in prepared.strip().splitlines() if l.startswith('- `')) + '\n')

# The level the phone prepared by itself, drawn by the phone, against the real game's own pictures (same 200 positions, same limit).
capture = run/'capture-start-preparedOnPhone.rgb'; gate = run/'image-gate-prepared-on-phone.json'
if capture.exists():
    if not gate.exists():
        subprocess.run([str(py), '-B', str(root/'Experiments/JSNOWNeuralWorld/pack.py'), 'compare', '--capture', str(capture), '--truth', str(R/'package-start-g128/eval-truth.npy'),
                        '--label', "level prepared ON THE IPHONE by the in-app God's Eye, drawn by the iPhone renderer", '--out', str(gate)], check=True, capture_output=True)
    g = json.loads(gate.read_text()); put('prepared-gate', f"{g['meanAbsoluteError']:.2f} ({g['verdict'].lower()})")
if len(sys.argv) > 3:
    long = subprocess.run([sys.executable, str(here/'longplay_table.py'), sys.argv[3]], capture_output=True, text=True, check=True).stdout
    put('long-play', '\n' + long.strip() + '\n')
doc.write_text(text); print('filled from', run.name)
