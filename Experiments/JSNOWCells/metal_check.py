"""Compiles every Metal shader written inside the app's Swift sources (they are built at run time on the phone, so Xcode never
sees them): each multi-line string that includes <metal_stdlib> goes through `xcrun -sdk iphoneos metal`. Exit 1 on any error."""
import pathlib, re, subprocess, sys, tempfile
src = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent / 'Sources')
bad = 0; n = 0
for f in sorted(src.glob('*.swift')):
    if f.name == 'CellsApp.swift': continue
    text = f.read_text()
    for k, m in enumerate(re.finditer(r'"""\n(.*?)"""', text, re.S)):
        body = m.group(1)
        if '#include <metal_stdlib>' not in body: continue
        body = body.replace('\\\\', '\\'); n += 1
        with tempfile.NamedTemporaryFile('w', suffix='.metal', delete=False) as t: t.write(body); name = t.name
        r = subprocess.run(['xcrun', '-sdk', 'iphoneos', 'metal', '-std=ios-metal3.0', '-c', name, '-o', '/dev/null'], capture_output=True, text=True)
        line0 = text[:m.start()].count('\n') + 2
        if r.returncode != 0:
            bad += 1; print(f'{f.name} shader {k} (from line {line0}): FAILED'); print(r.stderr[-4000:])
        else: print(f'{f.name} shader {k} (from line {line0}): ok' + (' (warnings)' if 'warning' in r.stderr else ''))
print(f'{n} shaders, {bad} failed'); sys.exit(1 if bad else 0)
