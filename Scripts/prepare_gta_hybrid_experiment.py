#!/usr/bin/env python3
"""Stage unchanged Windows GTA startup inputs for an isolated interpreter test.

Only root executables/libraries/configuration are copied. Large game assets are
not staged; this input set can diagnose startup, never qualify playable GTA.
"""
import argparse
import hashlib
import json
import shutil
import struct
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'PCGameRuntime/Fixtures/jit-free-wine-d3d'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def pe_imports(path):
    """Read import library names without loading or executing the PE."""
    data = path.read_bytes()
    if len(data) < 64 or data[:2] != b'MZ':
        raise ValueError('Not a PE: ' + path.name)
    pe = struct.unpack_from('<I', data, 60)[0]
    if pe > len(data) - 24 or data[pe:pe + 4] != b'PE\0\0':
        raise ValueError('Invalid PE: ' + path.name)
    machine, sections = struct.unpack_from('<HH', data, pe + 4)
    optional_size = struct.unpack_from('<H', data, pe + 20)[0]
    optional = pe + 24
    if machine != 0x8664 or optional_size < 128 or optional + optional_size > len(data):
        raise ValueError('Expected AMD64 PE: ' + path.name)
    if struct.unpack_from('<H', data, optional)[0] != 0x20b:
        raise ValueError('Expected PE32+: ' + path.name)
    section_table = optional + optional_size
    if sections > 96 or section_table + sections * 40 > len(data):
        raise ValueError('Invalid sections: ' + path.name)
    ranges = []
    for index in range(sections):
        offset = section_table + index * 40
        virtual_size, rva, raw_size, raw = struct.unpack_from('<IIII', data, offset + 8)
        if raw > len(data) or raw_size > len(data) - raw:
            raise ValueError('Invalid raw range: ' + path.name)
        ranges.append((rva, raw_size, raw))

    def file_offset(rva, count):
        for base, length, raw in ranges:
            if rva >= base and count <= length and rva - base <= length - count:
                return raw + rva - base
        raise ValueError('Unbacked directory: ' + path.name)

    # ARM64EC uses an AMD64 machine header too. Keep its code out of Blink.
    load_config_rva, load_config_size = struct.unpack_from('<II', data, optional + 112 + 10 * 8)
    if load_config_rva and load_config_size >= 208:
        cfg = file_offset(load_config_rva, 208)
        if struct.unpack_from('<Q', data, cfg + 200)[0]:
            raise ValueError('ARM64EC/CHPE image is not AMD64 code: ' + path.name)
    import_rva, import_size = struct.unpack_from('<II', data, optional + 120)
    names = []
    if import_rva:
        for index in range(min(import_size // 20 + 1, 4096)):
            offset = file_offset(import_rva + index * 20, 20)
            entry = struct.unpack_from('<IIIII', data, offset)
            if not any(entry):
                break
            begin = file_offset(entry[3], 1)
            end = data.find(b'\0', begin, min(begin + 256, len(data)))
            if end < 0:
                raise ValueError('Invalid import name: ' + path.name)
            name = data[begin:end].decode('ascii')
            if '/' in name or '\\' in name:
                raise ValueError('Unexpected import path: ' + path.name)
            names.append(name)
        else:
            raise ValueError('Unterminated import table: ' + path.name)
    return names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--extra-wine-build', type=Path,
                        help='Include additional genuine pure-AMD64 Wine PE libraries from a separate build.')
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise RuntimeError('Use a new output directory to preserve prior evidence')
    expected = json.loads((FIXTURE / 'expected.json').read_text())
    for name, sha in expected['sha256'].items():
        if digest(FIXTURE / name) != sha:
            raise RuntimeError('Original Wine/DXMT fixture changed: ' + name)
    out.mkdir(parents=True)
    combined = out / 'root'
    shutil.copytree(FIXTURE / 'windows', combined / 'windows')
    shutil.copy2(FIXTURE / 'apiset.bin', combined / 'apiset.bin')
    extra_libraries = {}
    if args.extra_wine_build:
        for path in sorted((args.extra_wine_build.resolve() / 'dlls').glob('*/x86_64-windows/*.dll')):
            pe_imports(path)  # Includes explicit ARM64EC/CHPE rejection.
            destination = combined / 'windows/system32' / path.name
            # Preserve the reviewed core/DXMT closure. Add only missing names.
            if not destination.exists():
                shutil.copy2(path, destination)
                extra_libraries[path.name] = {'sha256': digest(path), 'sourcePath': str(path)}
    game = combined / 'game'
    game.mkdir()
    member_prefix = 'GTA V LITE V13.2 OptiJuegos/gta_data/'
    files = {}
    with zipfile.ZipFile(args.archive) as archive:
        members = [info for info in archive.infolist()
                   if info.filename.startswith(member_prefix)
                   and '/' not in info.filename[len(member_prefix):]
                   and info.filename[len(member_prefix):]]
        names = set()
        for info in members:
            name = info.filename[len(member_prefix):]
            if name.lower() in names:
                raise RuntimeError('Duplicate case-insensitive root filename')
            names.add(name.lower())
            if Path(name).suffix.lower() not in ('.exe', '.dll', '.asi', '.txt', '.lol'):
                continue
            if '\\' in name or name in ('.', '..') or info.file_size > 128 * 1024 * 1024:
                raise RuntimeError('Unexpected startup input member')
            destination = game / name
            with archive.open(info) as source, destination.open('xb') as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
            if destination.stat().st_size != info.file_size:
                raise RuntimeError('Short archive extraction')
            files['game/' + name] = {'sha256': digest(destination), 'bytes': info.file_size,
                                     'archiveMember': info.filename, 'zipCRC32': info.CRC}
    main_exe = game / 'GTA5.exe'
    imports = pe_imports(main_exe)
    libraries = {p.name.lower(): p for folder in (combined / 'windows/system32', game)
                 for p in folder.iterdir() if p.suffix.lower() == '.dll'}
    # Check built-in pure x64 identity separately; copied game DLLs retain their
    # original bytes and are decoded/validated by the real PE loader at runtime.
    for path in (combined / 'windows/system32').glob('*.dll'):
        pe_imports(path)
    missing = [name for name in imports if name.lower() not in libraries]
    all_hashes = {str(p.relative_to(combined)): digest(p)
                  for p in sorted(combined.rglob('*')) if p.is_file()}
    manifest = {'schemaVersion': 1, 'status': 'UNCHANGED_STARTUP_INPUTS_STAGED',
                'scope': 'Partial real Windows GTA loader experiment; no full asset set',
                'recordedAt': datetime.now(timezone.utc).isoformat(),
                'mainRelativePath': 'game/GTA5.exe', 'gameExecutableSHA256': digest(main_exe),
                'gameInputs': files, 'inputSHA256': all_hashes,
                'staticImportLibraries': imports, 'missingStaticImportLibraries': missing,
                'additionalWineLibraries': extra_libraries,
                'windowsLibraries': sorted(p.name for p in (combined / 'windows/system32').glob('*.dll')),
                'gameFilesModified': False, 'completeGameAssetsPresent': False,
                'gtaGameplayTested': False, 'standaloneGta60SecondsQualified': False}
    (out / 'inputs.json').write_text(json.dumps(manifest, indent=2) + '\n')
    shutil.copy2(out / 'inputs.json', combined / 'startup-inputs.json')
    print(json.dumps({'status': manifest['status'], 'mainSHA256': manifest['gameExecutableSHA256'],
                      'stagedGameFiles': len(files), 'missingStaticImportLibraries': missing,
                      'inputRoot': str(combined)}))


if __name__ == '__main__':
    main()
