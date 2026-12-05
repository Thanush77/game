"""Capture a larger verified LibreQuake dataset (no training) under the supervised budget.

The held-out jobs (seeds 201/202/203 and the 900 left/right/repeat branches) are identical to
earlier trials, so evaluations stay comparable; only the training set grows."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time


def child(root, output, episodes, steps):
    from capture import collect
    from data import sha
    start = time.monotonic()
    receipt = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
               'kind': 'libre-quake-dataset-only', 'trainEpisodes': episodes, 'trainSteps': steps,
               'sourceSHA256': {p.name: sha(p) for p in Path(__file__).parent.glob('*.py')},
               'phoneUsed': False, 'liveTelegram': False, 'gtaData': False}
    try:
        manifest = collect(root, output/'data', episodes, steps)
        receipt['dataManifestSHA256'] = sha(output/'data/manifest.json')
        receipt['segments'] = len(manifest['episodes'])
        for split in ('train', 'test'):
            receipt[f'{split}Transitions'] = sum(r['steps'] for r in manifest['episodes'] if r['split'] == split)
        receipt['levelChanges'] = sum(len(c['levelChanges']) for c in manifest['captures'])
        receipt['droppedSegments'] = sum(len(c['droppedSegments']) for c in manifest['captures'])
        receipt['counterfactual'] = manifest['counterfactual']
        receipt['status'] = 'DATASET_COMPLETE'
    except BaseException as e:
        receipt['failure'] = type(e).__name__+': '+str(e); raise
    finally:
        receipt['wallSeconds'] = time.monotonic()-start
        (output/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--episodes', type=int, default=200); p.add_argument('--steps', type=int, default=150)
    p.add_argument('--child', action='store_true')
    a = p.parse_args(); output = a.output.resolve()
    if a.child:
        import signal
        def stop(signum, frame): raise SystemExit('Supervisor budget stop (SIGTERM)')
        signal.signal(signal.SIGTERM, stop)
        child(a.source_root.resolve(), output, a.episodes, a.steps); return
    output.mkdir(parents=True, exist_ok=False)
    from bounded import supervise
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--source-root', str(a.source_root.resolve()),
               '--output', str(output), '--episodes', str(a.episodes), '--steps', str(a.steps), '--child']
    result = supervise(command, output)
    if result['returnCode'] != 0: raise RuntimeError('Dataset child failed; inspect child.stderr and receipt.json')
    print(json.dumps(result))


if __name__ == '__main__': main()
