#!/usr/bin/env python3
"""Immutable time pictures/markers from the pinned retained Wine/CLDR pack."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
INSPECTOR=ROOT/'Scripts/inspect_jsnow_datetime_data.py'
PIN='acf2a2d3e6b46d7c468196115caffcc4719da5069ad653fec9a658730d88cf60'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    assert hashlib.sha256(INSPECTOR.read_bytes()).hexdigest()==PIN
    with tempfile.TemporaryDirectory(prefix='jsnow-time-data-',dir=ROOT/'Reports/local') as t:
        inv=Path(t)/'inventory.json';subprocess.run([sys.executable,INSPECTOR,'--output',inv],capture_output=True,text=True,check=True);d=json.loads(inv.read_text())
    assert d['localeRows']==987
    pool=[];offsets={}
    def text(s):
        if s not in offsets:
            offsets[s]=len(pool);raw=s.encode('utf-16le');pool.extend(int.from_bytes(raw[i:i+2],'little') for i in range(0,len(raw),2));pool.append(0)
        return offsets[s]
    records=[]
    for r in d['records']:
        assert r['row']==len(records) and r['times'] and r['am'] and r['pm']
        records.append('    {'+','.join(str(text(v)) for v in (r['times'][0],r['am'],r['pm']))+'},')
    lines=['/* Generated time metadata; retain Wine/CLDR/Unicode provenance and jsnow-time NOTICE. */','static const uint16_t jnt_pool[] = {']
    lines += ['    '+','.join(hex(v) for v in pool[i:i+18])+',' for i in range(0,len(pool),18)]
    lines += ['};','static const struct jnt_locale_record jnt_records[] = {',*records,'};','']
    with a.output.open('x') as f:f.write('\n'.join(lines))
    print(json.dumps({'rows':len(records),'poolUnits':len(pool),'inspectorSHA256':PIN,'sourceSHA256':d['sourceSHA256'],'newLocaleNameTable':False}))
if __name__=='__main__':main()
