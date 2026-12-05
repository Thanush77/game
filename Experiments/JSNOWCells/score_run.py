"""Score one run of the JSNOW Cells app (iPhone, or the Simulator rehearsal) against the plan's gates.

usage: score_run.py RUN_DIR [--rehearsal]
RUN_DIR holds what the app wrote: finished.json, results-<scene>.json, capture-<scene>.rgb, maybe error.txt.
Gates on the phone: 120 frames/s (>= 119) with under 1% late, GPU busy <= 10%, heat stays nominal, and the pictures match.
A rehearsal only checks that the whole flow works and the pictures match; speed in the Simulator means nothing.
"""
import json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; R = ROOT/'Reports/local/jsnow-neural-world-20261203'
sys.path.insert(0, str(ROOT/'Experiments/JSNOWNeuralWorld'))
run = Path(sys.argv[1]); rehearsal = '--rehearsal' in sys.argv; problems = []; out = {'kind': 'jsnow-cells-run-score', 'run': run.name, 'rehearsal': rehearsal, 'scenes': {}}
finished = json.loads((run/'finished.json').read_text()) if (run/'finished.json').exists() else {}
if not finished.get('finished'): problems.append('the app did not report that it finished')
if (finished.get('errors') or '').strip(): problems.append('app errors: ' + finished['errors'].strip())
for name in ('bighall', 'start'):
    f = run/f'results-{name}.json'
    if not f.exists(): problems.append(f'no results for scene {name}'); continue
    r = json.loads(f.read_text()); scene = {'device': r.get('device'), 'system': r.get('system'), 'lowPowerMode': r.get('lowPowerMode'), 'runs': []}
    for x in r.get('runs', []):
        ok = x['framesPerSecond'] >= 119 and x['lateShare'] < .01 and x['gpuBusyShare'] <= .10 and x['thermalEnd'] == 0
        scene['runs'].append({k: x[k] for k in ('name', 'drawable', 'cells', 'wallSeconds', 'framesShown', 'framesPerSecond', 'lateShare', 'gpuMsMean', 'gpuMsP95',
                                                 'gpuBusyShare', 'cpuShareOfAllCores', 'meanCellsUsed', 'thermalStart', 'thermalEnd')} | {'passes': bool(ok)})
        if x['framesShown'] < 100: problems.append(f'{name}/{x["name"]}: only {x["framesShown"]} frames shown')
        if x['meanCellsUsed'] < .9: problems.append(f'{name}/{x["name"]}: stored views were not ready (mean used {x["meanCellsUsed"]:.2f})')
    if len(scene['runs']) < 5: problems.append(f'scene {name}: only {len(scene["runs"])} timed runs')
    cap = run/f'capture-{name}.rgb'
    if r.get('captureError') or not cap.exists(): problems.append(f'scene {name}: no check views ({r.get("captureError")})')
    elif name == 'start':
        import godseye as g
        truth = np.load(R/'package-start-g128/eval-truth.npy'); raw = np.frombuffer(cap.read_bytes(), np.uint8).reshape(-1, 200, 320, 3)
        mae = float(np.mean([np.abs(g.shrink(raw[i])[:71]-truth[i][:71].astype(np.float32)).mean() for i in range(len(truth))]))
        scene['pictureErrorVsRealGame'] = mae; scene['pictureGatePassed'] = mae <= 6.0
        if mae > 6.0: problems.append(f'scene start: picture error {mae:.2f} above 6')
    else:
        raw = np.frombuffer(cap.read_bytes(), np.uint8).astype(np.float32); mac = np.frombuffer((R/'bigscene/bench/ours-mac.rgb').read_bytes(), np.uint8).astype(np.float32)
        ref = np.frombuffer((R/'bigscene/bench/raytraced-reference.rgb').read_bytes(), np.uint8).astype(np.float32)
        if raw.size != mac.size: problems.append(f'scene bighall: check views have the wrong size ({raw.size} vs {mac.size})')
        else:
            scene['pictureErrorVsSameRendererOnMac'] = float(np.abs(raw-mac).mean()); scene['pictureErrorVsRayTracedReference'] = float(np.abs(raw-ref).mean())
            scene['pictureMatchesMac'] = scene['pictureErrorVsSameRendererOnMac'] <= 1.0
            if not scene['pictureMatchesMac']: problems.append(f'scene bighall: pictures differ from the Mac renderer by {scene["pictureErrorVsSameRendererOnMac"]:.2f}')
    out['scenes'][name] = scene
out['problems'] = problems
if rehearsal: out['verdict'] = 'REHEARSAL OK' if not problems else 'REHEARSAL FOUND PROBLEMS'
else:
    sustained = [x for s in out['scenes'].values() for x in s['runs'] if x['name'].startswith('sustained')]
    native = [x for s in out['scenes'].values() for x in s['runs'] if x['name'] == 'native-6cells']
    out['sustainedPassed'] = bool(sustained) and all(x['passes'] for x in sustained); out['nativeResolutionPassed'] = bool(native) and all(x['passes'] for x in native)
    out['verdict'] = 'PASSED' if not problems and out['sustainedPassed'] and out['nativeResolutionPassed'] else 'FAILED'
(run/'score.json').write_text(json.dumps(out, indent=2)+'\n')
print(out['verdict']); [print('  problem:', p) for p in problems]
for name, s in out['scenes'].items():
    print(name, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items() if k != 'runs'})
    for x in s['runs']: print('  ', x['name'], x['drawable'], 'fps %.1f late %.2f%% gpu %.2f ms busy %.1f%% cpu %.1f%% cells %.1f heat %d>%d %s' % (
        x['framesPerSecond'], 100*x['lateShare'], x['gpuMsMean'], 100*x['gpuBusyShare'], 100*x['cpuShareOfAllCores'], x['meanCellsUsed'], x['thermalStart'], x['thermalEnd'], 'PASS' if x['passes'] else '-'))
