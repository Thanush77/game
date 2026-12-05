#!/usr/bin/env python3
"""Turn one phone benchmark folder into the Markdown table used in Docs/JSNOW-END-DOCUMENT.md.
  phone_table.py RUN_DIR [PLAY_STATUS.json]
Every number is read from the result files; nothing is typed by hand."""
import json, sys
from pathlib import Path

run = Path(sys.argv[1]); names = {'bighall': 'Ray-traced hall', 'lq_e3m1': 'Largest prepared level (`lq_e3m1`)', 'start': 'Hub level (`start`)'}
print('| Scene | Test | Frame size | Frames per second | Late frames | Busy share while playing | Cost at full speed | Heat |')
print('|---|---|---|---|---|---|---|---|')
for key, title in names.items():
    p = run/f'results-{key}.json'
    if not p.exists(): print(f'| {title} | not run | | | | | | |'); continue
    r = json.loads(p.read_text()); off = r.get('offscreenGpu', {})
    for x in r['runs']:
        if 'warm-up' in x['name']: continue
        things = x.get('things', 0); label = ('half' if x['scale'] < 1 else 'native') + ('300things' if things else '') + 'MsMean'; ms = off.get(label)
        what = {'native-6cells': 'full resolution', 'half-6cells': 'half resolution', 'native-fast-4x': 'full resolution, moving 4 times faster', 'native-300things': 'full resolution + 300 animated characters',
                'half-300things': 'half resolution + 300 animated characters', 'native-6cells-again': 'full resolution, repeated at the end'}.get(x['name'], x['name'].replace('sustained-native-6cells-300things', f"{x['wallSeconds']/60:.0f} minutes without a break, full resolution + 300 characters").replace('sustained-native-6cells', f"{x['wallSeconds']/60:.0f} minutes without a break, full resolution"))
        full = f"{ms:.2f} ms = {ms*12:.0f}%" if ms and 'fast' not in x['name'] else '-'
        names = ['normal', 'fair', 'serious', 'critical']; a, b = x.get('thermalStart', 0), x.get('thermalEnd', 0)
        heat = names[a] if a == b else f'{names[a]} to {names[b]}'
        print(f"| {title} | {what} | {x['drawable'][0]} x {x['drawable'][1]} | {x['framesPerSecond']:.1f} | {100*x['lateShare']:.2f}% | {100*x['gpuBusyShare']:.0f}% | {full} | {heat} |")
if len(sys.argv) > 2:
    s = json.loads(Path(sys.argv[2]).read_text())
    print(f"| Real game, played by hand (`{s['level']}`) | rules {s['rulesStepsPerSecond']} steps a second at {s['rulesMsPerStep']:.2f} ms each, sound {'on' if s['sound'] else 'off'} | {s['drawable'][0]} x {s['drawable'][1]} | {s['framesPerSecond']:.1f} | not recorded | {s['gpuBusyPercent']:.1f}% | - | {['normal', 'fair', 'serious', 'critical'][s['heat']]} |")
print('\n"Cost at full speed" is the percentage of one 120-per-second frame (8.33 ms). "Late frames" are pictures shown later than their turn. '
      'Heat is the phone\'s own four-step scale: normal, fair, serious, critical.')
prep = run/'results-prepare.json'
if prep.exists():
    d = json.loads(prep.read_text()); print('\nPrepared on the phone:')
    for k, v in d.items():
        if isinstance(v, dict): print(f"- `{k}`: {v['latticePoints']} places to stand, {v['triangles']} triangles, {v['seconds']:.1f} s in all, of which {v['gpuSeconds']:.2f} s graphics chip ({v['device']}); {v['bytes']/1e6:.0f} MB"
                                       + (f"; {v['movingPieces']} moving pieces (doors, lifts, buttons)" if 'movingPieces' in v else ''))
        else: print(f'- {k}: {v}')
