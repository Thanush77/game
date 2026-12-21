"""One tool for a HALLOW game, from a 3D level to a checked app (9 Dec 2026).

  python3 hallow_game.py prepare AREA OUT GAME [--rays 64] [--part I/N] [--half]
      scene_bake import -> surface_bake tiles -> light (resumable) -> check -> stream (split light) -> phone-check -> verify.
      Stops at the first failure with the reason. The picture gate: meanLitMAE <= 6.0 (8-bit levels) in check and phone-check.
      --half: indirect light at half resolution (8 -> 2 bytes a texel); needs "atlasPadding": 4 or more in area.json.
      Writes OUT/prepare-report.json.
  python3 hallow_game.py install OUT/GAME.stream [--replace]
      copies the game into the app (Experiments/JSNOWCells/Data/games), with actors.pga and skins.pgs, points
      Data/launch-args.txt at it (other options kept), then runs preflight.
  python3 hallow_game.py preflight
      what a Run in Xcode needs, checked before it: every shipped game against its manifest, the launch game present and
      complete, the Swift sources assembled, free disk, open build lanes. Exit 1 with the reasons if anything fails.

AREA is a folder with area.gltf/.glb, route.json and optional area.json (Docs/HALLOW-GAME-INTERFACE.md). Turning a
commercial game's files into an AREA needs its rights holder's permission (Docs/HANDOFF-20261209.md section 2).
"""
import hashlib, json, math, os, re, shutil, struct, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; APP = ROOT/'Experiments'/'JSNOWCells'; DATA = APP/'Data'
GATE = 6.0


class PreparationError(RuntimeError):
    pass


def fail(msg):
    raise PreparationError(msg)


def checkpoint(report):
    """Keep the last completed operation and the failure, even when a gate stops us."""
    path = Path(report['reportPath'])
    temporary = path.with_suffix('.json.tmp')
    with temporary.open('w') as handle:
        json.dump(report, handle, indent=1, allow_nan=False)
        handle.write('\n')
    os.replace(temporary, path)


def source_binding(area, rays, half):
    """An old bake must not be reused for changed geometry, settings or tools."""
    def digest(path):
        h = hashlib.sha256()
        with path.open('rb') as handle:
            for block in iter(lambda: handle.read(1 << 20), b''): h.update(block)
        return h.hexdigest()
    files = {}
    for path in sorted(area.rglob('*')):
        if path.is_symlink(): fail(f'scene source contains a symlink: {path}')
        if path.is_file(): files[str(path.relative_to(area))] = digest(path)
    llvm = os.environ.get('DRJIT_LIBLLVM_PATH')
    if llvm and not Path(llvm).is_file(): fail('DRJIT_LIBLLVM_PATH names a missing library')
    return {'schema': 1, 'area': str(area), 'files': files, 'rays': int(rays), 'half': bool(half),
            'llvm': {'path': str(Path(llvm).resolve()), 'sha256': digest(Path(llvm))} if llvm else None,
            'tools': {p.name: digest(p) for p in sorted(HERE.glob('*.py'))}}


def run(step, args, report):
    t = time.time(); print(f'== {step}: python3 {" ".join(map(str, args))}', flush=True)
    p = subprocess.run([sys.executable] + [str(a) for a in args], cwd=HERE, capture_output=True, text=True)
    report['steps'].append({'step': step, 'seconds': round(time.time() - t, 1), 'ok': p.returncode == 0,
                            'exitCode': p.returncode, 'outputTail': (p.stderr or p.stdout)[-3000:]})
    checkpoint(report)
    if p.returncode != 0: fail(f'{step} exited {p.returncode}\n' + (p.stderr or p.stdout)[-3000:])
    return p.stdout


def gate(step, out, report):
    lines = [l for l in out.strip().splitlines() if l.startswith('{')]
    if not lines: fail(f'{step} printed no result')
    def reject_constant(value): fail(f'{step} has non-finite JSON value {value}')
    r = json.loads(lines[-1], parse_constant=reject_constant)
    if not isinstance(r, dict): fail(f'{step} printed no measurement object')
    v = r.get('meanLitMAE')
    # Reject non-finite numbers before writing strict JSON or comparing a threshold:
    # NaN > 6 is false and previously could pass this gate.
    values = (v, r.get('meanMAE'), r.get('worstMAE'))
    if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in values):
        fail(f'{step} has missing, negative or non-finite picture measurements')
    report[step] = r
    checkpoint(report)
    print(f'   {step}: meanLitMAE {v} worst {r.get("worstMAE")} (gate {GATE})')
    if type(r.get('litViews')) is not int or r['litViews'] < 1 or r.get('pass') is not True:
        fail(f'{step} did not pass with a measured lit view')
    if v > GATE or r['meanMAE'] > GATE:
        fail(f'{step} picture error is over the gate {GATE}: the scene is not ready')


def prepare(area, out, game, rays='64', part='0/1', half=False):
    area, out = Path(area).resolve(), Path(out).resolve()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', game): fail('invalid scene package name')
    if area == out or area in out.parents or out in area.parents: fail('source and output must be separate directories')
    if not (area/'route.json').is_file() or not (list(area.glob('*.gltf')) + list(area.glob('*.glb'))):
        fail(f'{area} needs a .gltf/.glb and route.json')
    if not 1 <= int(rays) <= 4096: fail('rays must be between 1 and 4096')
    try: index, total = map(int, part.split('/'))
    except ValueError: fail('part must be I/N')
    if not 0 <= index < total <= 256: fail('invalid partition')
    binding = source_binding(area, rays, half)
    bound = out/'prepare-inputs.json'
    if bound.exists():
        if json.loads(bound.read_text()) != binding:
            fail('scene inputs or bake tools changed; select a fresh output directory')
    elif out.exists() and any(out.iterdir()):
        fail('existing bake has no input binding; select a fresh output directory')
    out.mkdir(parents=True, exist_ok=True)
    if not bound.exists():
        temporary = bound.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(binding, indent=1) + '\n')
        os.replace(temporary, bound)
    report = {'area': str(area), 'game': game, 'started': time.strftime('%Y-%m-%d %H:%M:%S'),
              'reportPath': str(out/'prepare-report.json'), 'steps': [], 'status': 'PREPARING_SCENE',
              'gameplayQualified': False, 'phoneRun': False,
              'comparisonScope': 'offline scene and phone-shader formula; not original-title equivalence'}
    checkpoint(report)
    try:
        _prepare(area, out, game, rays, part, half, report)
        if source_binding(area, rays, half) != binding: fail('scene inputs changed during preparation')
    except (Exception, KeyboardInterrupt) as error:
        report.update(status='SCENE_PREPARATION_FAILED', error=str(error) or type(error).__name__)
        checkpoint(report)
        raise
    checkpoint(report)
    return report


def _prepare(area, out, game, rays, part, half, report):
    missing = []
    for m in ('mitsuba', 'drjit', 'xatlas', 'pyoidn', 'scipy', 'numpy', 'PIL'):
        try: __import__(m)
        except Exception: missing.append(m)
    if missing: fail(f'the bake needs Python modules that are missing here: {", ".join(missing)} (pip install mitsuba drjit xatlas pyoidn scipy numpy pillow)')
    if not (out/'world.json').exists(): run('import', ['scene_bake.py', 'import', area, out], report)
    if not (out/'surface'/'tiles.json').exists(): run('tiles', ['surface_bake.py', 'tiles', out], report)
    run('light', ['surface_bake.py', 'light', out, '--rays', rays, '--part', part], report)
    if part != '0/1':
        report['status'] = 'LIGHT_PART_FINISHED'
        print(f'part {part} lit; run prepare again with --part 0/1 on one machine once every part is in OUT/surface')
        return
    gate('check', run('check', ['surface_bake.py', 'check', out, '--views', '6'], report), report)
    run('stream', ['surface_bake.py', 'stream', out, game, '--light', 'split-half' if half else 'split'], report)
    gate('phone-check', run('phone-check', ['surface_bake.py', 'phone-check', out, game], report), report)
    import compact_light as CL
    if CL.verify([out/f'{game}.stream']): fail('the finished game does not match its own manifest')
    report['bytes'] = sum(p.stat().st_size for p in (out/f'{game}.stream').rglob('*') if p.is_file())
    report['status'] = 'SCENE_PACKAGE_PREPARED'
    print(f'SCENE PREPARED: {out}/{game}.stream ({report["bytes"] / 1e6:.1f} MB). This does not qualify original-title gameplay.')


def install(src, replace=False):
    src = Path(src).resolve(); game = src.name[:-len('.stream')] if src.name.endswith('.stream') else fail('give a GAME.stream folder')
    import compact_light as CL
    if CL.verify([src]): fail(f'{src} does not match its manifest: not installed')
    dst = DATA/'games'/src.name
    if dst.exists():
        if not replace: fail(f'{dst} exists. A new bake under an old name also needs -reupload once (Telegram is keyed by file name); prefer a new GAME name, or pass --replace')
        aside = DATA/'games-set-aside'/f'{game}-replaced-{time.strftime("%Y%m%d-%H%M%S")}.stream'; shutil.move(str(dst), str(aside)); print(f'old copy kept in {aside}')
    shutil.copytree(src, dst)
    for n in ('actors.pga', 'skins.pgs'):
        if not (dst/n).exists() and (DATA/n).exists(): shutil.copy(DATA/n, dst/n); print(f'added the test population file {n}')
    la = DATA/'launch-args.txt'; args = la.read_text().split() if la.exists() else ['-hallow2', '-autoplay', '-ow']
    if '-game' in args: args[args.index('-game') + 1] = game
    else: args += ['-game', game]
    if replace and '-reupload' not in args: args.append('-reupload'); print('added -reupload (same name, new bytes); take it out after one run')
    la.write_text(' '.join(args) + '\n'); print(f'launch-args.txt: {" ".join(args)}')
    preflight()


def preflight():
    import compact_light as CL
    problems = []; warnings = []
    games = sorted((DATA/'games').glob('*.stream'))
    if CL.verify(games): problems.append('a shipped game does not match its manifest (see above)')
    args = (DATA/'launch-args.txt').read_text().split() if (DATA/'launch-args.txt').exists() else []
    game = args[args.index('-game') + 1] if '-game' in args and args.index('-game') + 1 < len(args) else None
    g = DATA/'games'/f'{game}.stream' if game else None
    if not game: problems.append('launch-args.txt names no -game')
    elif not g.exists(): problems.append(f'launch game {game} is not in Data/games')
    else:
        for n in ('base.jsnw', 'manifest.json', 'openworld.rules', 'actors.pga', 'skins.pgs'):
            if not (g/n).exists(): problems.append(f'{game}: {n} missing')
        try:
            raw = (g/'base.jsnw').read_bytes(); n = struct.unpack('<I', raw[8:12])[0]; sf = json.loads(raw[12:12 + n]).get('surface')
            if sf: print(f'launch game {game}: surface light, {len(sf["tiles"])} tiles, {len(sf["materials"])} materials, light {sf.get("lightFormat", "rgba16f")}, sun {sf.get("sunCode", "reach")}')
            else: print(f'launch game {game}: stored views')
            if '-reupload' in args: warnings.append('-reupload is on: every file goes to Telegram again; remove it after one run')
        except Exception as e: problems.append(f'{game}: base.jsnw unreadable ({e})')
    before = (APP/'Sources'/'CellsApp.swift').read_bytes()
    subprocess.run([sys.executable, str(APP/'assemble_sources.py')], check=True)
    if (APP/'Sources'/'CellsApp.swift').read_bytes() != before: warnings.append('CellsApp.swift was out of date and has been re-assembled')
    free = shutil.disk_usage(ROOT).free / 1e9
    if free < 5: problems.append(f'only {free:.1f} GB free on the disk (Xcode needs room; it filled up on 8 Dec)')
    size = sum(p.stat().st_size for p in DATA.rglob('*') if p.is_file()) / 1e9
    if size > 3: warnings.append(f'Data/ is {size:.1f} GB: the app copies all of it at every install')
    log = ROOT/'Reports'/'local'/'wine-pipeline.log'
    if log.exists():
        open_claims = {}
        for line in log.read_text(errors='replace').splitlines():
            m = re.match(r'(\S+) (\S+) (CLAIM|CONTINUE|RELEASE) (.*?lane)', line)
            if m: key = (m.group(2), m.group(4))
            if m and m.group(3) == 'RELEASE': open_claims.pop(key, None)
            elif m: open_claims[key] = m.group(1)
        for (who, lane), when in open_claims.items(): warnings.append(f'{who} holds "{lane}" since {when} with no RELEASE: check that no xcodebuild is running')
    for w in warnings: print(f'warning: {w}')
    if problems:
        for p in problems: print(f'PROBLEM: {p}')
        sys.exit(1)
    print(f'PREFLIGHT OK: {len(games)} game(s) verified, launch game {game}, {free:.0f} GB free. Ready for Run in Xcode.')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    p = commands.add_parser('prepare')
    for name in ('area', 'out', 'game'): p.add_argument(name)
    p.add_argument('--rays', default='64'); p.add_argument('--part', default='0/1')
    p.add_argument('--half', action='store_true')
    p = commands.add_parser('install'); p.add_argument('src'); p.add_argument('--replace', action='store_true')
    commands.add_parser('preflight')
    args = parser.parse_args()
    try:
        if args.command == 'prepare': prepare(args.area, args.out, args.game, args.rays, args.part, args.half)
        elif args.command == 'install': install(args.src, args.replace)
        else: preflight()
    except (PreparationError, ValueError, OSError) as error:
        print(f'FAILED: {error}', file=sys.stderr)
        sys.exit(1)
