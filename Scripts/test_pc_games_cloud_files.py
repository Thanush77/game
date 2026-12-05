#!/usr/bin/env python3
"""Qualify sparse storage with original byte witnesses; no Telegram account I/O."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=False)
sources = [ROOT / 'RuntimeDeviceProbe/PCGamesCloudFiles.c', ROOT / 'Tests/PCGamesCloudFilesTests.c']
command = ['xcrun', 'clang', '-std=c11', '-D_DARWIN_C_SOURCE=1', '-Wall', '-Wextra', '-Werror',
           '-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
           *map(str, sources), '-o', str(out / 'cloud-files-test')]
(out / 'command.json').write_text(json.dumps(command, indent=2) + '\n')
with (out / 'build.log').open('w') as log:
    subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
result = subprocess.run([str(out / 'cloud-files-test')], text=True, capture_output=True, timeout=60)
(out / 'execution.log').write_text(result.stdout + result.stderr)
if result.returncode:
    raise SystemExit(result.stdout + result.stderr)
report = json.loads(result.stdout)
report.update(addressSanitizer=True, undefinedBehaviorSanitizer=True,
              telegramAuthenticated=False, gameFilesystemIntegrated=False,
              sourceSHA256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
(out / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
