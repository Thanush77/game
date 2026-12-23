#!/usr/bin/env python3
"""Qualify bounded Gregorian formatting separately from guest adaptation."""
import argparse
import calendar
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_date_core.py', 'Scripts/build_jsnow_date_data.py',
             'Scripts/inspect_jsnow_datetime_data.py', 'Tests/PreparedDateChecks.c', 'Tests/PreparedDateUnit.c',
             'jsnow/Windows/PreparedDate.h', 'jsnow/Windows/PreparedDate.inc', 'jsnow/Windows/PreparedDateData.inc',
             'ThirdParty/licenses/jsnow-date/NOTICE.md', 'ThirdParty/downloads/madeira/wine/nls/locale.nls',
             'ThirdParty/downloads/madeira/wine/dlls/kernelbase/locale.c',
             'ThirdParty/downloads/madeira/wine/dlls/kernel32/tests/locale.c',
             'ThirdParty/downloads/madeira/wine/include/winternl.h', 'ThirdParty/downloads/madeira/wine/tools/make_unicode',
             'ThirdParty/downloads/madeira/wine/COPYING.LIB']
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'commands': [], 'checks': [],
             'windowsOracleExecuted': False, 'guestAdapterQualified': False, 'newExportPublished': False,
             'phoneUsed': False, 'gameplayQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW DATE CORE sole sequential lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command));proof['commands'].append(command)
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        (out / (label + '.log')).write_text(r.stdout + r.stderr);r.check_returncode();return r.stdout

    try:
        for name in names:
            p = out / 'sources' / name;p.parent.mkdir(parents=True, exist_ok=True);p.write_bytes((ROOT / name).read_bytes())
        generated = out / 'regenerated.inc'
        proof['dataModel'] = json.loads(run(['python3', ROOT / 'Scripts/build_jsnow_date_data.py', '--output', generated], 'regenerate'))
        assert generated.read_bytes() == (ROOT / 'jsnow/Windows/PreparedDateData.inc').read_bytes()
        rng = random.Random(0x44415445)
        dates = [(1601,1,1),(1600,12,31),(1900,2,29),(2000,2,29),(2100,2,29),
                 (30827,12,31),(30828,1,1),(2026,0,1),(2026,13,1),(2026,1,0),(2026,4,31)]
        dates += [(rng.randint(1601,30827),rng.randint(1,12),rng.randint(1,31)) for _ in range(2048)]
        lines = ['struct date_oracle_case { uint16_t year,month,day;unsigned error,weekday;const uint16_t *formatted; };',
                 'static const struct date_oracle_case date_oracle[] = {']
        for y,m,d in dates:
            valid = 1601 <= y <= 30827 and 1 <= m <= 12 and 1 <= d <= calendar.monthrange(y,m)[1]
            weekday = (calendar.weekday(y,m,d)+1)%7 if valid else 0
            lines.append('    {%d,%d,%d,%d,%d,u"%04d-%02d-%02d"},' % (y,m,d,0 if valid else 87,weekday,y,m,d))
        lines += ['};',''];(out/'DateOracle.h').write_text('\n'.join(lines));proof['pythonCalendarCases']=len(dates)
        for level in ('O1','O3'):
            binary=out/('date-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',out,
                 ROOT/'Tests/PreparedDateUnit.c',ROOT/'Tests/PreparedDateChecks.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result['independentGregorianCases']==len(dates)
            proof['checks'].append({'optimization':level,**result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
             '-isysroot',sdk,'-c',ROOT/'Tests/PreparedDateUnit.c','-o',out/'date-arm64.o'],'arm64')
        proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='BOUNDED_PINNED_GREGORIAN_FORMATTING_VERIFIED_NOT_GUEST_API_OR_WINDOWS_OR_GTA_QUALIFICATION'
    except BaseException as e:
        proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW DATE CORE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'checks':len(proof['checks'])}))


if __name__=='__main__':main()
