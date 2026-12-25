"""Joins the app's Swift sources as assemble_sources.py does (without Import.swift, whose C headers are not in this repository), compiles them for
the iPhone (no link) and writes the errors with the names and lines of the real files. usage: check.py OUT.txt"""
import re, subprocess, sys
from pathlib import Path
here = Path(__file__).resolve().parent; cells = here.parent; root = cells.parent.parent; src = cells / 'Sources'
order = re.search(r"order = \[(.*?)\]", (cells / 'assemble_sources.py').read_text(), re.S).group(1)
names = re.findall(r"'(\w+)'", order); skip = {'Import'}
gone = set(re.findall(r'^\s*(?:final |public |private |fileprivate )*(?:class|struct|enum|protocol|func)\s+(\w+)', (src / 'Import.swift').read_text(), re.M))
whole = b''; starts = []
for n in names:
    if n in skip: continue
    starts.append((whole.count(b'\n') + 1, n)); whole += (src / (n + '.swift')).read_bytes()
out = Path('/tmp/CellsCheck.swift'); out.write_bytes(whole)
cmd = ['xcrun', '-sdk', 'iphoneos', 'swiftc', '-c', '-Onone', '-swift-version', '5', '-target', 'arm64-apple-ios18.0', '-parse-as-library', '-module-name', 'JSNOWCells',
       '-import-objc-header', str(here / 'Bridge.h'), '-I', str(here / 'tdlib')]
for d in (root / 'jsnow/Phase0', root / 'Experiments/JSNOWNeuralWorld', root / 'Experiments/ProvingGround/sim', here / 'tdlib'): cmd += ['-Xcc', '-I' + str(d)]
r = subprocess.run(cmd + [str(out), '-o', '/tmp/check.o'], capture_output=True, text=True)
def real(line):
    line = int(line); s, n = [q for q in starts if q[0] <= line][-1]; return f'{n}.swift:{line - s + 1}'
errors, passed, seen, others = [], [], set(), []
lines = r.stderr.split('\n')
for i, l in enumerate(lines):
    m = re.match(r'.*CellsCheck\.swift:(\d+):(\d+): (error|note|warning): (.*)', l)
    if not m:
        if 'error:' in l and not l.lstrip().startswith('|') and '`-' not in l: others.append(l)
        continue
    if m.group(3) == 'warning': continue
    t = f'{real(m.group(1))}:{m.group(2)} {m.group(3)}: {m.group(4)}'
    if t in seen: continue
    seen.add(t)
    if m.group(3) == 'error': (passed if any(re.search(r"'%s'" % g, m.group(4)) for g in gone) else errors).append(t)
    elif errors and len(errors) < 60: errors.append('    ' + t)
bad = [e for e in errors if ': error:' in e or ' error: ' in e]
text = ('SWIFT OK' if not bad and not others and (r.returncode == 0 or passed) else f'SWIFT FAILED, {len(bad) + len(others)} errors') + f' ({len(whole.splitlines())} lines; {len(passed)} errors are only Import.swift being left out)\n'
text += '\n'.join(errors[:200] + others[:20]) + '\n'
# Rate.swift and the smear's shaders, run on this machine's own chip (Metal's own checks on)
try:
    pb = re.search(r'static let source = """\n(.*?)"""', (src / 'Playback.swift').read_text(), re.S).group(1).replace('\\\\', '\\'); Path('/tmp/pb.metal').write_text(pb); Path('/tmp/main.swift').write_text((here / 'rate_test.swift').read_text())
    c = subprocess.run(['xcrun', '-sdk', 'macosx', 'swiftc', '-O', str(src / 'Rate.swift'), '/tmp/main.swift', '-o', '/tmp/rate_test'], capture_output=True, text=True); import os
    t = subprocess.run(['/tmp/rate_test', '/tmp/pb.metal'], capture_output=True, text=True, timeout=300, env={**os.environ, 'MTL_DEBUG_LAYER': '1'}) if c.returncode == 0 else c
    text += '--- Rate\n' + (t.stdout[-6000:] + '\n' + t.stderr[-3000:]).strip() + '\n'
except Exception as x: text += f'--- Rate: {x}\n'
Path(sys.argv[1]).write_text(text); print(text[:6000]); sys.exit(1 if bad or others else 0)
