#!/usr/bin/env python3
"""Build bounded Mac BC decoder and its sanitizer control on the sole lane."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    processes = subprocess.check_output(['ps', '-Ao', 'comm'], text=True)
    if any(Path(p.strip()).name in {'clang', 'swiftc', 'swift-frontend', 'xcodebuild', 'make', 'cmake', 'ld'} for p in processes.splitlines()):
        raise SystemExit('Build lane occupied; check Reports/local/wine-pipeline.log')
    vendor = ROOT / 'ThirdParty/Compat/bcdec'
    provenance = json.loads((vendor / 'provenance.json').read_text())
    for name, expected in provenance['files'].items():
        if hashlib.sha256((vendor / name).read_bytes()).hexdigest() != expected:
            raise SystemExit('Upstream checksum mismatch: ' + name)
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT / 'jsnow/Bakery/BCDecode.c', vendor / 'bcdec.h', vendor / 'LICENSE',
               vendor / 'provenance.json', Path(__file__).resolve()]
    receipt = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
               'sourceSHA256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
               'commands': [], 'phoneUsed': False, 'gameExecuted': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as log: log.write('\nJSNOW DDS DECODER sole sequential clang lane ' + out.name + '\n')
    try:
        for name, flags in [('bcdecode', ['-O2']), ('bcdecode-asan', ['-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])]:
            cmd = ['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror', *flags,
                   '-I', str(vendor), str(sources[0]), '-o', str(out / name)]
            receipt['commands'].append(cmd)
            with (out / (name + '.stdout')).open('w') as so, (out / (name + '.stderr')).open('w') as se:
                subprocess.run(cmd, cwd=ROOT, stdout=so, stderr=se, timeout=90, check=True)
        receipt['binarySHA256'] = {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in ('bcdecode', 'bcdecode-asan')}
        receipt['status'] = 'MAC_DECODER_BUILT_NOT_TEXTURE_OR_GAMEPLAY_QUALIFICATION'
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        with lane.open('a') as log: log.write('JSNOW DDS DECODER DONE ' + receipt['status'] + ' lane released\n')
    print(json.dumps({'status': receipt['status'], 'output': str(out)}))


if __name__ == '__main__': main()
