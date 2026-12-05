"""Collect actual LibreQuake images/actions using an existing sealed local engine."""
import argparse
import ctypes as C
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

from data import DT, WIDTH, HEIGHT, sha, validate_episode, write_arrays, load_episode

PAKS = {'pak0.pak': '08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382',
        'pak1.pak': '0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54'}
LIB = 'Reports/local/jsnow-phase0-20261109/native-comparison-v1/native/libjsnow_title.dylib'
CONTENT = 'ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1'


def controls(seed, steps, branch='random'):
    if not 8 <= steps <= 1024 or branch not in ('random', 'left', 'right'): raise ValueError('Capture policy')
    rng = np.random.default_rng(seed)
    a = np.zeros((steps, 7), np.float32); a[:, 6] = DT
    if branch != 'random': a[3:, 2] = -.25 if branch == 'left' else .25
    else:
        for i in range(3, steps, 12):
            a[i:i+12, :4] = [rng.choice([-.3, 0, .3]), rng.choice([-.6, -.3, 0, .3]),
                             rng.choice([-.3, -.15, 0, .15, .3]), 0]
            a[i:i+12, 4] = rng.random() < .2
            a[i:i+12, 5] = rng.random() < .1
    return a


def check_split_groups(records):
    sets = {name: {r['resetGroup'] for r in records if r['split'] == name} for name in ('train', 'test')}
    if sets['train'] & sets['test']: raise ValueError('Reset group crosses dataset split')


class Snapshot(C.Structure):
    _fields_ = [(n, C.c_uint64) for n in ('steps', 'frames', 'duplicate_frames', 'audio_frames', 'nonzero_audio_samples')] + [
        (n, C.c_uint32) for n in ('width', 'height', 'active', 'connected')] + [
        ('server_time', C.c_double), ('origin', C.c_float*3), ('angles', C.c_float*3),
        ('health', C.c_float), ('map', C.c_char*64)]


START_MAP = 'start'
SOURCE_GEOMETRY = (320, 200)
MIN_SEGMENT_TRANSITIONS = 8         # validate_episode needs at least nine frames.
MAX_SIGNON_OBSERVATIONS = 40        # Two seconds of 20-Hz observations; seed 202 needed one.


def validate_scene(s):
    if not s.active or s.connected != 4 or not s.map or (s.width, s.height) != SOURCE_GEOMETRY:
        raise ValueError('Source scene is not active at the expected geometry')


def scene_dict(s):
    return {'active': int(s.active), 'connected': int(s.connected), 'map': s.map.decode(errors='replace'),
            'width': int(s.width), 'height': int(s.height), 'time': float(s.server_time), 'steps': int(s.steps),
            'frameCount': int(s.frames), 'origin': [float(x) for x in s.origin],
            'angles': [float(x) for x in s.angles], 'health': float(s.health)}


def _require_live_level(current):
    if (current['width'], current['height']) != SOURCE_GEOMETRY:
        raise ValueError('Source geometry changed: '+json.dumps(current))
    if not current['active'] or not current['map'] or not 0 <= current['connected'] <= 4:
        raise ValueError('Source server inactive, unnamed or unknown sign-on state: '+json.dumps(current))


def classify_observation(previous, current):
    """previous is the last admitted fully connected scene. Returns 'continue' or 'level-change'.

    A level change is an engine-reported new map or a restarted server clock (same-map reload).
    Its sign-on observations are not training frames. Anything else that is not fully connected
    (inactive, unnamed, wrong geometry, a drop in sign-on without a level change) is rejected."""
    _require_live_level(current)
    if current['map'] != previous['map'] or current['time'] < previous['time']: return 'level-change'
    if current['connected'] != 4: raise ValueError('Source sign-on dropped without a level change: '+json.dumps(current))
    return 'continue'


def segment_stream(initial, observations):
    """Split one reset's observations into continuous same-level segments.

    initial = (scene, frame) after the reset; observations = [(action, scene, frame)] where scene/frame
    are the result of applying action. Returns (segments, levelChanges, droppedSegments)."""
    first_scene, first_frame = initial
    _require_live_level(first_scene)
    if first_scene['connected'] != 4 or first_scene['map'] != START_MAP:
        raise ValueError('Reset did not reach the fully connected start level: '+json.dumps(first_scene))
    def new_segment(scene, frame, first_action):
        return {'map': scene['map'], 'firstAction': first_action, 'frames': [frame], 'actions': [], 'scenes': [scene]}
    closed, events = [], []
    current, previous, loading = new_segment(first_scene, first_frame, 0), first_scene, None
    for i, (action, scene, frame) in enumerate(observations):
        if loading is None:
            if classify_observation(previous, scene) == 'continue':
                current['frames'].append(frame); current['actions'].append(action); current['scenes'].append(scene)
                previous = scene; continue
            closed.append(current); current = None
            loading = {'afterAction': i, 'fromMap': previous['map'], 'toMap': scene['map'],
                       'observedSignon': scene['connected'], 'engineStep': scene['steps'],
                       'serverTime': [previous['time'], scene['time']], 'resumedAtAction': None,
                       'skippedSignonObservations': 0}
            events.append(loading)
        else:
            _require_live_level(scene)
            if scene['map'] != loading['toMap']:
                raise ValueError('Level changed again during sign-on: '+json.dumps(scene))
        if scene['connected'] == 4:
            # First fully connected observation of the new level starts the next segment. The action that
            # produced it spans the load, so the segment's first transition is the following action.
            loading['resumedAtAction'] = i
            current, previous, loading = new_segment(scene, frame, i+1), scene, None
        else:
            loading['skippedSignonObservations'] += 1
            if loading['skippedSignonObservations'] > MAX_SIGNON_OBSERVATIONS:
                raise ValueError('Source sign-on did not complete: '+json.dumps(scene))
    if current is not None: closed.append(current)
    segments, dropped = [], []
    for s in closed:
        if len(s['actions']) >= MIN_SEGMENT_TRANSITIONS: segments.append(s)
        else: dropped.append({'map': s['map'], 'firstAction': s['firstAction'], 'transitions': len(s['actions']),
                              'reason': f'fewer than {MIN_SEGMENT_TRANSITIONS} transitions'})
    return segments, events, dropped


def child(root, output, seed, steps, branch):
    output.mkdir(exist_ok=False); (output/'saves').mkdir()
    lib = C.CDLL(str(root/LIB))
    lib.jn_title_open.argtypes = [C.c_char_p, C.c_char_p, C.c_uint]
    lib.jn_title_step.argtypes = [C.c_uint16, C.c_int16, C.c_int16, C.c_int16, C.c_int16]
    lib.jn_title_command.argtypes = [C.c_char_p]
    lib.jn_title_snapshot.argtypes = [C.POINTER(Snapshot)]
    lib.jn_title_pixels.restype = C.POINTER(C.c_uint16)
    lib.jn_title_error.restype = C.c_char_p
    def check(value):
        if value != 0: raise RuntimeError((lib.jn_title_error() or b'Capture failed').decode(errors='replace'))
    # Set the original engine's C PRNG in this fresh process; no game bytes are changed.
    C.CDLL(None).srand(C.c_uint(seed))
    check(lib.jn_title_open(str(root/CONTENT/'pak0.pak').encode(), str(output/'saves').encode(), 120))
    check(lib.jn_title_command(b'stopdemo\nmap start'))
    def advance(action):
        axes = [int(round(float(x)*32767)) for x in action[:4]]
        buttons = (1 << 13 if action[4] else 0) | (1 if action[5] else 0)
        for _ in range(6): check(lib.jn_title_step(buttons, *axes))
    idle = np.array([0, 0, 0, 0, 0, 0, DT], np.float32)
    for _ in range(30): advance(idle)
    # Different initial trajectories, rather than adjacent frames, define each split group.
    prefix = controls(seed+10000, 24)
    for action in prefix: advance(action)
    def observe():
        s = Snapshot(); check(lib.jn_title_snapshot(C.byref(s))); scene = scene_dict(s)
        if (s.width, s.height) != SOURCE_GEOMETRY: return scene, None  # Rejected by classification.
        raw = np.ctypeslib.as_array(lib.jn_title_pixels(), shape=(s.width*s.height,)).reshape(s.height, s.width).copy()
        rgb = np.stack([(raw >> 11)*255//31, ((raw >> 5)&63)*255//63, (raw&31)*255//31], -1).astype(np.uint8)
        return scene, np.asarray(Image.fromarray(rgb).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR))
    initial = observe()
    actions = controls(seed, steps, branch); stream = []
    for action in actions:
        advance(action); stream.append((action, *observe()))
    check(lib.jn_title_close())
    segments, events, dropped = segment_stream(initial, stream)
    listed = []
    for n, s in enumerate(segments):
        images, acts = np.stack(s['frames']), np.stack(s['actions']).astype(np.float32)
        validate_episode(images, acts)
        name = f'segment-{n:03d}'
        write_arrays(output/f'{name}.npz', {'frames': images, 'actions': acts})
        (output/f'{name}.snapshots.json').write_text(json.dumps(s['scenes'])+'\n')
        listed.append({'path': f'{name}.npz', 'snapshots': f'{name}.snapshots.json', 'map': s['map'],
                       'firstAction': s['firstAction'], 'transitions': len(acts)})
    (output/'metadata.json').write_text(json.dumps({'seed': seed, 'branch': branch, 'plannedSteps': steps,
        'sourceHz': 120, 'observationHz': 20, 'sourceFrameSize': list(SOURCE_GEOMETRY), 'outputFrameSize': [WIDTH, HEIGHT],
        'reset': 'fresh process, seeded C rand, map start, fixed warmup, seed-specific input prefix',
        'resetLimit': 'Repeat equality is observed output/state evidence, not a full engine-memory snapshot.',
        'segments': listed, 'levelChanges': events, 'droppedSegments': dropped,
        'levelChangeRule': ('A new map or restarted server clock closes the segment; sign-on observations are '
                            'skipped; the next segment starts at the first fully connected frame and its first '
                            'transition is the following action. Load-spanning actions are not training data.')},
        indent=2)+'\n')


def collect(root, output, train_episodes=24, train_steps=120):
    root, output = root.resolve(), output.resolve(); output.mkdir(exist_ok=False)
    library = root/LIB
    prior = json.loads((library.parent/'receipt.json').read_text())
    if sha(library) != prior['librarySHA256']: raise ValueError('Source engine seal changed')
    for file, expected in PAKS.items():
        if sha(root/CONTENT/file) != expected: raise ValueError('Original content hash changed')
    records, captures = [], []
    # Declared before capture: three held-out random resets and one same-seed paired branch, repeated.
    if not 1 <= train_episodes <= 200 or not 16 <= train_steps <= 1024:
        raise ValueError('Training capture bound (seeds must stay below held-out seed 201)')
    jobs = [(i+1, train_steps, 'random', 'train') for i in range(train_episodes)] + [
        (201, 603, 'random', 'test'), (202, 603, 'random', 'test'), (203, 603, 'random', 'test'),
        (900, 603, 'left', 'test'), (900, 603, 'right', 'test'), (900, 603, 'left', 'test')]
    for n, (seed, steps, branch, split) in enumerate(jobs):
        target = output/f'episode-{n:03d}'
        cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--child', '--source-root', str(root),
               '--output', str(target), '--seed', str(seed), '--steps', str(steps), '--branch', branch]
        subprocess.run(cmd, check=True, timeout=60, stdout=subprocess.DEVNULL)
        meta = json.loads((target/'metadata.json').read_text())
        if not meta['segments']: raise ValueError(f'Capture {n} produced no usable segment')
        captures.append({'capture': n, 'seed': seed, 'branch': branch, 'split': split, 'plannedSteps': steps,
                         'segments': len(meta['segments']), 'levelChanges': meta['levelChanges'],
                         'droppedSegments': meta['droppedSegments'], 'metadataSHA256': sha(target/'metadata.json')})
        for k, s in enumerate(meta['segments']):
            path = target/s['path']
            records.append({'path': str(path.relative_to(output)), 'sha256': sha(path),
                'snapshotsSHA256': sha(target/s['snapshots']), 'resetGroup': f'original-reset-seed-{seed}',
                'capture': n, 'segment': k, 'seed': seed, 'branch': branch, 'split': split,
                'steps': s['transitions'], 'firstAction': s['firstAction'], 'maps': [s['map']]})
        print(json.dumps({'captureEpisode': n, 'split': split, 'segments': len(meta['segments']),
                          'levelChanges': len(meta['levelChanges'])}), flush=True)
    check_split_groups(records)
    def paired(n):
        segs = [r for r in records if r['capture'] == n]
        if len(segs) != 1 or segs[0]['steps'] != jobs[n][1] or captures[n]['levelChanges']:
            raise ValueError('Controlled branch crossed a level change or lost transitions')
        return segs[0]
    left, right, repeat = paired(len(jobs)-3), paired(len(jobs)-2), paired(len(jobs)-1)
    lf, _ = load_episode(output/left['path'], left['sha256'])
    rf, _ = load_episode(output/right['path'], right['sha256'])
    pf, _ = load_episode(output/repeat['path'], repeat['sha256'])
    snapshots = lambda r: json.loads((output/r['path']).with_suffix('.snapshots.json').read_text())
    lstate, rstate, pstate = snapshots(left), snapshots(right), snapshots(repeat)
    identical_prefix = np.array_equal(lf[:4], rf[:4]) and lstate[:4] == rstate[:4]
    repeated = np.array_equal(lf, pf) and lstate == pstate
    if not identical_prefix or not repeated: raise ValueError('Controlled source branch/reset failed')
    manifest = {'schemaVersion': 2, 'game': 'LibreQuake v0.09-beta', 'kind': 'real-game-images-with-synchronized-actions',
                'sourceEngineSHA256': sha(library), 'originalAssetSHA256': PAKS, 'episodes': records,
                'captures': captures, 'unit': 'episodes are continuous same-level segments of one reset capture',
                'counterfactual': {'identicalInitialContext': identical_prefix, 'wholeRepeatMatches': repeated,
                                   'leftPath': left['path'], 'rightPath': right['path']},
                'phoneUsed': False, 'liveTelegram': False, 'neuralGameplayQualified': False}
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return manifest


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--child', action='store_true'); p.add_argument('--seed', type=int, default=1)
    p.add_argument('--steps', type=int, default=120); p.add_argument('--branch', default='random')
    a = p.parse_args()
    if a.child: child(a.source_root, a.output, a.seed, a.steps, a.branch)
    else: collect(a.source_root, a.output)
