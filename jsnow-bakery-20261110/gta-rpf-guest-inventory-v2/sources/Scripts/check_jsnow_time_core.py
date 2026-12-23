#!/usr/bin/env python3
"""Qualify bounded time formatting separately from guest adaptation."""
import argparse
from datetime import time as datetime_time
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
    names = ['Scripts/check_jsnow_time_core.py', 'Scripts/build_jsnow_time_data.py',
             'Scripts/inspect_jsnow_datetime_data.py', 'Tests/PreparedTimeChecks.c', 'Tests/PreparedTimeUnit.c', 'Tests/PreparedDateUnit.c',
             'jsnow/Windows/PreparedTime.h', 'jsnow/Windows/PreparedTime.inc', 'jsnow/Windows/PreparedTimeData.inc',
             'jsnow/Windows/PreparedDate.h', 'jsnow/Windows/PreparedDate.inc', 'jsnow/Windows/PreparedDateData.inc',
             'ThirdParty/licenses/jsnow-time/NOTICE.md', 'ThirdParty/downloads/madeira/wine/nls/locale.nls',
             'ThirdParty/downloads/madeira/wine/dlls/kernelbase/locale.c',
             'ThirdParty/downloads/madeira/wine/dlls/kernel32/tests/locale.c',
             'ThirdParty/downloads/madeira/wine/include/winternl.h', 'ThirdParty/downloads/madeira/wine/tools/make_unicode',
             'ThirdParty/downloads/madeira/wine/COPYING.LIB']
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'commands': [], 'checks': [],
             'windowsOracleExecuted': False, 'guestAdapterQualified': False, 'newExportPublished': False,
             'phoneUsed': False, 'gameplayQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW TIME CORE sole sequential lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command));proof['commands'].append(command)
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        (out / (label + '.log')).write_text(r.stdout + r.stderr);r.check_returncode();return r.stdout

    try:
        for name in names:
            p = out / 'sources' / name;p.parent.mkdir(parents=True, exist_ok=True);p.write_bytes((ROOT / name).read_bytes())
        generated = out / 'regenerated.inc'
        proof['dataModel'] = json.loads(run(['python3', ROOT / 'Scripts/build_jsnow_time_data.py', '--output', generated], 'regenerate'))
        assert generated.read_bytes() == (ROOT / 'jsnow/Windows/PreparedTimeData.inc').read_bytes()
        lines=['struct time_case { uint16_t hour,minute,second;const uint16_t *iso,*twelve; };',
               'static const struct time_case time_oracle[] = {']
        for seconds in range(86400):
            h,rest=divmod(seconds,3600);m,sec=divmod(rest,60)
            iso=datetime_time(h,m,sec).isoformat(timespec='seconds')
            twelve=f'{h%12 or 12:02d}:{m:02d}:{sec:02d} '+('AM' if h<12 else 'PM')
            lines.append(f'    {{{h},{m},{sec},u"{iso}",u"{twelve}"}},')
        lines+=['};','struct marker_case { unsigned row;const uint16_t *am,*pm; };','static const struct marker_case marker_oracle[] = {']
        inventory=out/'time-inventory.json'
        run(['python3',ROOT/'Scripts/inspect_jsnow_datetime_data.py','--output',inventory],'inspect')
        raw=json.loads(inventory.read_text())
        def literal(text):
            b=text.encode('utf-16le');return '(const uint16_t[]){'+','.join(hex(int.from_bytes(b[i:i+2],'little')) for i in range(0,len(b),2))+',0}'
        for r in raw['records']:
            lines.append('    {%d,%s,%s},'%(r['row'],literal(r['am']),literal(r['pm'])))
        (out/'TimeOracle.h').write_text('\n'.join(lines+['};','']))
        proof['pythonDatetimeSeconds']=86400;proof['localeMarkerRows']=len(raw['records'])
        for level in ('O1','O3'):
            binary=out/('time-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',out,
                 ROOT/'Tests/PreparedTimeUnit.c',ROOT/'Tests/PreparedDateUnit.c',ROOT/'Tests/PreparedTimeChecks.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result['independentAllSeconds']==86400 and result['allLocaleMarkerRows']==987
            proof['checks'].append({'optimization':level,**result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
             '-isysroot',sdk,'-c',ROOT/'Tests/PreparedTimeUnit.c','-o',out/'time-arm64.o'],'arm64')
        proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='BOUNDED_PINNED_TIME_FORMATTING_VERIFIED_NOT_GUEST_API_OR_WINDOWS_OR_GTA_QUALIFICATION'
    except BaseException as e:
        proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW TIME CORE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'checks':len(proof['checks'])}))


if __name__=='__main__':main()
