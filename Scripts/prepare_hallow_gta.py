#!/usr/bin/env python3
"""One resumable entry point for currently implemented GTA source preparation.

Reuses verified Telegram ranges and optional hash-bound local archive caches,
decodes accessible definitions, records update conflicts and optionally fetches
the next ranges through installed HALLOW. Does not invent engine behavior,
decrypt protected data, install apps or enable GTA Play. An optional original
scene export can continue through import, lighting, picture checks and stream
packaging in the same invocation. The absent GTA state provider remains an
explicit block on original-title delivery.
"""
import argparse
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from gameplay_sources import parse_gameplay_definition
from rpf_archive import MAX_INPUT, require, stat_identity
from source_preparation import advance_sources
from inspect_hallow_gta_world_ranges import MissingRange, SourceRanges
from run_hallow_gta_source_ranges import DEVICE, MANIFEST


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save_json(path, value):
    raw = (json.dumps(value, separators=(',', ':'), ensure_ascii=False, allow_nan=False) + '\n').encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as handle:
        handle.write(raw)
    return sha(raw)


def read_manifest(path):
    raw = path.read_bytes()
    require(0 < len(raw) <= 1_048_576, 'preparation-manifest-size')
    manifest = json.loads(raw)
    require(type(manifest.get('version')) is int and manifest.get('version') == 1 and manifest.get('game') == 'GTA5'
            and isinstance(manifest.get('files'), list) and 0 < len(manifest['files']) <= 10_000,
            'preparation-manifest-shape')
    names = set()
    for file in manifest['files']:
        path, size = file.get('path'), file.get('size')
        require(isinstance(path, str) and 0 < len(path.encode()) <= 1024
                and '\\' not in path and ':' not in path and not path.startswith('/')
                and all(p not in ('', '.', '..') for p in path.split('/'))
                and all(32 <= ord(c) != 127 for c in path)
                and path.casefold() not in names and type(size) is int and 0 <= size <= MAX_INPUT,
                'preparation-manifest-file')
        names.add(path.casefold())
    return raw, manifest


class SourceCache:
    """Read retained descriptors; game files are never rewritten or mapped RW."""
    def __init__(self, ranges):
        self.ranges = ranges
        self.manifest = ranges.manifest
        self.files = {}
        self.provenance = []

    def add(self, path, file, expected, stack):
        sizes = {f['path']: f['size'] for f in self.manifest['files']}
        require(path in sizes and path not in self.files, 'preparation-cache-source')
        require(len(expected) == 64 and all(c in '0123456789abcdef' for c in expected),
                'preparation-cache-digest')
        fd = os.open(file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        stack.callback(os.close, fd)
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == sizes[path], 'preparation-cache-size')
        digest = hashlib.sha256()
        for offset in range(0, before.st_size, 65_536):
            data = os.pread(fd, min(65_536, before.st_size - offset), offset)
            require(len(data) == min(65_536, before.st_size - offset), 'preparation-cache-short-read')
            digest.update(data)
        require(digest.hexdigest() == expected, 'preparation-cache-hash')
        self.files[path] = (fd, stat_identity(before))
        self.verify()
        # A supplied digest is recorded as supplied; it is not silently upgraded
        # to a full remote-file verification absent from the Telegram manifest.
        self.provenance.append(dict(path=path, bytes=before.st_size, sha256=expected,
                                    digestAuthority='caller-supplied-cache-digest'))

    def verify(self):
        for path, (fd, identity) in self.files.items():
            require(stat_identity(os.fstat(fd)) == identity, 'preparation-cache-changed')
            for offset, data in self.ranges.data.get(path, []):
                require(os.pread(fd, len(data), offset) == data, 'preparation-cache-range-conflict')

    def read(self, path, offset, count):
        if path in self.files:
            fd, identity = self.files[path]
            require(stat_identity(os.fstat(fd)) == identity, 'preparation-cache-changed')
            size = os.fstat(fd).st_size
            require(type(offset) is int and type(count) is int and 0 <= offset <= size
                    and 0 <= count <= size - offset, 'preparation-cache-read')
            data = os.pread(fd, count, offset)
            require(len(data) == count, 'preparation-cache-short-read')
            return data
        return self.ranges.read(path, offset, count)


class DocumentCacheError(RuntimeError):
    pass


class Documents:
    def __init__(self, workspace, recipe):
        self.folder = workspace / 'documents'
        self.folder.mkdir(mode=0o700, exist_ok=True)
        self.recipe = recipe
        self.new = self.reused = 0

    def decode(self, raw):
        key = sha(raw) + '-' + self.recipe
        output, seal = self.folder / (key + '.json'), self.folder / (key + '.sha256')
        if output.exists() or seal.exists():
            try:
                require(output.is_file() and seal.is_file() and not output.is_symlink()
                        and not seal.is_symlink(), 'preparation-document-cache-incomplete')
                require(output.stat().st_size <= 256 * 1_048_576 and seal.stat().st_size == 64,
                        'preparation-document-cache-size')
                data = output.read_bytes()
                require(sha(data) == seal.read_text(), 'preparation-document-cache-hash')
                result = json.loads(data)
                require(result.get('sourceSHA256') == sha(raw), 'preparation-document-source')
            except (OSError, ValueError) as error:
                raise DocumentCacheError(str(error)) from error
            self.reused += 1
        else:
            result = parse_gameplay_definition(raw)
            digest = save_json(output, result)
            fd = os.open(seal, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as handle:
                handle.write(digest)
            self.new += 1
        return dict(file='documents/' + output.name, sha256=sha(output.read_bytes()),
                    sourceSHA256=sha(raw), format=result['format'],
                    decodeComplete=result.get('decodeComplete', True), engineSemanticsImplemented=False)


@contextmanager
def device_lane():
    with (ROOT / 'Reports/local/hallow-preparation-device.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        log = ROOT / 'Reports/local/wine-pipeline.log'
        def note(action):
            with log.open('a') as handle:
                handle.write(f'{datetime.now(timezone.utc).isoformat()} CODEX {action} iPhone lane: '
                             'automatic bounded GTA source preparation; no installation or gameplay\n')
        note('CLAIM')
        try:
            yield
        finally:
            note('RELEASE')


def prepare_scene(workspace, area=None, python=None, rays=None, llvm=None):
    """Continue implemented scene work, without substituting generic GTA rules."""
    config_path = workspace / 'scene-inputs.json'
    if config_path.exists():
        require(config_path.is_file() and not config_path.is_symlink()
                and config_path.stat().st_size <= 16_384, 'preparation-scene-inputs')
        config = json.loads(config_path.read_text())
        require(not any(x is not None for x in (area, python, rays, llvm)),
                'preparation-scene-already-configured-use-resume')
    elif area is None:
        require(python is None and rays is None and llvm is None, 'preparation-scene-area-required')
        return dict(status='SCENE_NOT_SELECTED')
    else:
        area = area.resolve()
        require(area.is_dir() and area != workspace and area not in workspace.parents
                and workspace not in area.parents, 'preparation-scene-source-location')
        config = dict(area=str(area), python=str((python or Path(sys.executable)).absolute()),
                      rays=rays if rays is not None else 64, game='gta-scene-diagnostic',
                      llvm=str(llvm.resolve()) if llvm is not None else os.environ.get('DRJIT_LIBLLVM_PATH'))
        require(type(config['rays']) is int and 1 <= config['rays'] <= 4096, 'preparation-scene-rays')
        require(config['llvm'] is None or Path(config['llvm']).is_file(), 'preparation-llvm-library-missing')
        save_json(config_path, config)
    out = workspace / 'scene'
    # These are sequential operations on the sole local build lane. Other
    # repository tools still need to honor wine-pipeline.log as AGENTS.md requires.
    with (ROOT / 'Reports/local/hallow-preparation-build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        processes = subprocess.run(['ps', '-axo', 'comm='], capture_output=True, text=True, check=True)
        busy = {'xcodebuild', 'make', 'cmake', 'clang', 'clang++', 'cc1', 'cc1plus', 'ld'}
        require(not any(Path(p.strip()).name in busy for p in processes.stdout.splitlines()),
                'preparation-build-lane-busy')
        log = ROOT / 'Reports/local/wine-pipeline.log'
        def note(action):
            with log.open('a') as handle:
                handle.write(f'{datetime.now(timezone.utc).isoformat()} CODEX {action} build lane: '
                             'unified source and static-scene preparation; no GTA gameplay\n')
        command = [config['python'], str(ROOT / 'Experiments/ProvingGround/world/hallow_game.py'),
                   'prepare', config['area'], str(out), config['game'], '--rays', str(config['rays'])]
        report = out / 'prepare-report.json'
        before = sha(report.read_bytes()) if report.is_file() else None
        note('CLAIM')
        try:
            attempt = 1
            while (workspace / f'scene-attempt-{attempt:04d}.log').exists(): attempt += 1
            logfile = workspace / f'scene-attempt-{attempt:04d}.log'
            fd = os.open(logfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as handle:
                print('Preparing the selected static scene; log: ' + str(logfile), flush=True)
                try:
                    environment = os.environ.copy()
                    if config.get('llvm'): environment['DRJIT_LIBLLVM_PATH'] = config['llvm']
                    else: environment.pop('DRJIT_LIBLLVM_PATH', None)
                    process = run_scene_process(command, handle, env=environment)
                    result = dict(status='SCENE_PREPARATION_FINISHED' if process.returncode == 0
                                  else 'SCENE_PREPARATION_FAILED', exitCode=process.returncode)
                except subprocess.TimeoutExpired:
                    result = dict(status='SCENE_PREPARATION_TIME_LIMIT')
                except OSError as error:
                    result = dict(status='SCENE_PREPARATION_FAILED', error=str(error))
            result['log'] = str(logfile.relative_to(workspace))
            if report.is_file():
                digest = sha(report.read_bytes())
                result.update(report=str(report.relative_to(workspace)), reportSHA256=digest,
                              reportChangedThisAttempt=digest != before)
            if result['status'] == 'SCENE_PREPARATION_FINISHED':
                measured = json.loads(report.read_text()) if report.is_file() else {}
                if measured.get('status') != 'SCENE_PACKAGE_PREPARED':
                    result.update(status='SCENE_PREPARATION_FAILED', error='missing completed scene report')
            result.update(gameplayQualified=False, phoneRun=False)
            return result
        finally:
            note('RELEASE')


def run_scene_process(command, output, timeout=3600, env=None):
    # Kill only this invocation's process group on timeout/interruption, including
    # the bakery's children, before releasing the shared build lane.
    process = subprocess.Popen(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT,
                               start_new_session=True, env=env)
    try:
        process.wait(timeout=timeout)
    except BaseException:
        try: os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        process.wait()
        raise
    return process


def workflow_result(workspace, source_pass, scene):
    """Persist the actual stopping point, including missing implementations."""
    source = json.loads((source_pass / 'result.json').read_text())
    result = dict(schema=1, status='GTA_GAMEPLAY_PROVIDER_REQUIRED',
                  source=dict(report=str((source_pass / 'result.json').relative_to(workspace)),
                              sha256=sha((source_pass / 'result.json').read_bytes()),
                              status=source['status'], nextRangeCount=len(source['nextRanges'])),
                  scene=scene, gameplayQualified=False, phoneRun=False,
                  gameplayProvider=dict(status='MISSING_IMPLEMENTATION',
                      required=['original movement and vehicle behavior', 'collision and world interaction',
                                'characters, animation, NPC behavior and combat', 'persistent game state']),
                  delivery=dict(status='BLOCKED_NO_QUALIFIED_GTA_PROVIDER'),
                  nextAction='Implement and validate the original free-roam provider; a static scene package cannot supply it.')
    if scene['status'] in ('SCENE_PREPARATION_FAILED', 'SCENE_PREPARATION_TIME_LIMIT'):
        result['status'] = scene['status']
    path = workspace / 'workflow-result.json'
    temporary = workspace / '.workflow-result.tmp'
    # The workspace lock serializes this replace; earlier immutable pass reports
    # and scene-attempt logs are retained.
    if temporary.exists(): temporary.unlink()
    save_json(temporary, result)
    os.replace(temporary, path)
    print(json.dumps(dict(workflowReport=str(path.relative_to(ROOT)), status=result['status'],
                         gameplayQualified=False, phoneRun=False)), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--workspace', type=Path, required=True, help='Private resumable directory in Reports/local')
    parser.add_argument('--resume', action='store_true', help='Reload the original source settings from this workspace')
    parser.add_argument('--source', type=Path, action='append', default=[], help='Verified range receipt directory')
    parser.add_argument('--archive', action='append', help='Manifest archive path; default base definitions and updates')
    parser.add_argument('--nested', action='store_true', help='Also traverse nested archives; default defers them explicitly')
    parser.add_argument('--cached-archive', nargs=3, action='append', default=[], metavar=('PATH', 'FILE', 'SHA256'))
    parser.add_argument('--fetch', action='store_true', help='Read missing ranges through installed HALLOW; no uploads')
    parser.add_argument('--rounds', type=int, default=8, help='Maximum automatic source passes in this invocation')
    parser.add_argument('--download-mib', type=int, default=32, help='Maximum newly requested MiB in this invocation')
    parser.add_argument('--device', default=DEVICE)
    parser.add_argument('--scene-area', type=Path, help='Optional glTF/route export; continues through the existing static-scene bakery')
    parser.add_argument('--bake-python', type=Path, help='Python with existing bakery dependencies; stored with the scene settings')
    parser.add_argument('--scene-rays', type=int, help='Lighting samples, default 64; never a performance qualification')
    parser.add_argument('--bake-llvm', type=Path, help='Existing libLLVM dylib for the local lighting baker; stored for resume')
    args = parser.parse_args()
    require(1 <= args.rounds <= 32 and 0 <= args.download_mib <= 256, 'preparation-invocation-limit')
    workspace = args.workspace.absolute()
    require(not workspace.is_symlink(), 'preparation-workspace-symlink')
    workspace = workspace.resolve(); workspace.relative_to(ROOT / 'Reports/local')
    require(workspace != ROOT / 'Reports/local', 'preparation-workspace-root')
    if args.resume:
        require(not (args.manifest or args.source or args.archive or args.cached_archive or args.nested),
                'preparation-resume-input-overrides')
        config_path = workspace / 'inputs.json'
        require(config_path.is_file() and not config_path.is_symlink()
                and config_path.stat().st_size <= 1_048_576, 'preparation-resume-inputs')
        config = json.loads(config_path.read_text())
        args.manifest = Path(config['manifest'])
        args.source = [Path(p) for p in config['sources']]
        args.cached_archive = config['cachedArchives']
        args.archive = config['archives']
        args.nested = config['nested']
    args.manifest = args.manifest or MANIFEST
    raw, manifest = read_manifest(args.manifest)
    manifest_sha = sha(raw)
    paths = args.archive or [f['path'] for f in manifest['files']
                            if f['path'] in ('common.rpf', 'x64a.rpf', 'update/update.rpf', 'update/update2.rpf')]
    require(paths and len(paths) == len(set(paths)) and all(p in {f['path'] for f in manifest['files']} for p in paths),
            'preparation-source-selection')
    code_paths = [Path(__file__), ROOT / 'jsnow/Bakery/source_preparation.py',
                  ROOT / 'jsnow/Bakery/gameplay_sources.py', ROOT / 'jsnow/Bakery/pso_definition.py',
                  ROOT / 'jsnow/Bakery/rpf_archive.py', ROOT / 'Scripts/inspect_hallow_gta_world_ranges.py',
                  ROOT / 'Scripts/run_hallow_gta_source_ranges.py']
    code = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in code_paths}
    recipe = sha(json.dumps(code, sort_keys=True).encode())
    binding = dict(schema=1, manifestSHA256=manifest_sha, archives=paths, traverseNested=args.nested)
    inputs = dict(manifest=str(args.manifest.resolve()), sources=[str(p.resolve()) for p in args.source],
                  cachedArchives=[[path, str(Path(file).absolute()), expected]
                                  for path, file, expected in args.cached_archive],
                  archives=paths, nested=args.nested)
    source = SourceRanges(manifest)
    # Reject invalid receipts or cached originals before creating an output.
    for folder in args.source:
        source.add(folder, manifest_sha)
    with ExitStack() as stack:
        cache = SourceCache(source)
        for path, file, expected in args.cached_archive:
            cache.add(path, Path(file), expected, stack)
        workspace.mkdir(parents=True, exist_ok=True, mode=0o700); workspace.chmod(0o700)
        with (workspace / '.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if (workspace / 'binding.json').exists():
                require(json.loads((workspace / 'binding.json').read_text()) == binding,
                        'preparation-workspace-binding')
            else:
                save_json(workspace / 'binding.json', binding)
            if (workspace / 'inputs.json').exists():
                require(json.loads((workspace / 'inputs.json').read_text()) == inputs,
                        'preparation-input-settings-changed')
            else:
                save_json(workspace / 'inputs.json', inputs)
            # Completed fetches are replayed only through their full receipt and
            # byte checks. Interrupted fetch directories are not success receipts.
            for folder in sorted(workspace.glob('fetch-*')):
                receipt = folder / 'receipt.json'
                if receipt.is_file() and json.loads(receipt.read_text()).get('status') == 'NEW_HALLOW_TELEGRAM_GTA_SOURCE_RANGES_RECOVERED':
                    source.add(folder, manifest_sha)
            docs = Documents(workspace, recipe)
            requested = 0
            for _ in range(args.rounds):
                number = len(list(workspace.glob('pass-*'))) + 1
                out = workspace / f'pass-{number:04d}'; out.mkdir(mode=0o700)
                result = advance_sources(cache, paths, MissingRange, decode=docs.decode,
                                         traverse_nested=args.nested)
                cache.verify()
                result.update(manifestSHA256=manifest_sha, codeSHA256=code,
                              sourceReceipts=source.receipts, localCaches=cache.provenance,
                              newDecodedDocuments=docs.new, reusedDecodedDocuments=docs.reused,
                              phoneUsed=requested > 0, liveTelegram=requested > 0,
                              originalFilesUnchanged=True, fps120Qualified=False,
                              phone20PercentQualified=False, fiveHourHeatQualified=False,
                              unselectedArchives=[f['path'] for f in manifest['files']
                                                  if f['path'].endswith('.rpf') and f['path'] not in paths])
                save_json(out / 'result.json', result)
                save_json(out / 'next-ranges.json', result['nextRanges'])
                print(json.dumps(dict(passDirectory=str(out.relative_to(ROOT)), status=result['status'],
                      definitions=result['counts'], nextRanges=len(result['nextRanges']),
                      nextBytes=result['nextBytes'], versionConflicts=len(result['versionConflicts']),
                      gameRulesReady=False, gameplayQualified=False)), flush=True)
                if not args.fetch or not result['nextRanges']:
                    break
                if requested + result['nextBytes'] > args.download_mib * 1_048_576:
                    print('Download limit reached; resume with the same workspace.', flush=True)
                    break
                fetch_number = len(list(workspace.glob('fetch-*'))) + 1
                fetched = workspace / f'fetch-{fetch_number:04d}'
                with device_lane():
                    subprocess.run([sys.executable, str(ROOT / 'Scripts/run_hallow_gta_source_ranges.py'),
                        '--manifest', str(args.manifest.resolve()), '--ranges', str(out / 'next-ranges.json'),
                        '--output', str(fetched), '--device', args.device], check=True)
                source.add(fetched, manifest_sha)
                requested += result['nextBytes']
            # A final fetch is intentionally followed by a later invocation if
            # the pass bound was reached; an unprocessed fetch is never called ready.
            cache.verify()
            scene = prepare_scene(workspace, args.scene_area, args.bake_python, args.scene_rays, args.bake_llvm)
            workflow_result(workspace, out, scene)
            # Source-only success retains the existing CLI contract. Requesting
            # the fuller workflow exits 2 until there is actual qualified gameplay.
            if scene['status'] != 'SCENE_NOT_SELECTED':
                return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
