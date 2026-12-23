#!/usr/bin/env python3
"""Generate bounded immutable locale-query fields, retaining upstream data notices."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
INSPECTOR=ROOT/'Scripts/inspect_jsnow_locale_info_data.py'
PIN='0f64da9de92fafacec94fd23f79cf5cc6b09e3329fe4b332570207dcb967e63d'
TEXT=('canonicalName','parent','isoLanguage','isoCountry','englishLanguage','nativeLanguage',
      'englishCountry','nativeCountry','englishDisplay','nativeDisplay','abbreviatedLanguage',
      'abbreviatedCountry','decimal','thousands','currency','positiveSign','negativeSign','scripts','listSeparator')
NUMBER=('rawLanguage','rawDefaultLanguage','rawCountry','rawAnsiCodePage','rawOemCodePage',
        'rawMacCodePage','rawEbcdicCodePage','rawDigits','rawCurrencyDigits','rawMeasure',
        'rawLeadingZero','rawInotneutral','rawFirstDayOfWeek','rawFirstWeekOfYear','rawReadingLayout','rawGeoId')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    assert hashlib.sha256(INSPECTOR.read_bytes()).hexdigest()==PIN
    with tempfile.TemporaryDirectory(prefix='jsnow-locale-info-',dir=ROOT/'Reports/local') as t:
        inv=Path(t)/'inventory.json';subprocess.run([sys.executable,INSPECTOR,'--output',inv],check=True,capture_output=True,text=True)
        data=json.loads(inv.read_text())
    assert data['localeRows']==987
    pool=[];offsets={};largest=0
    def text(s):
        nonlocal largest
        if s not in offsets:
            offsets[s]=len(pool);b=s.encode('utf-16le');units=[int.from_bytes(b[i:i+2],'little') for i in range(0,len(b),2)]+[0]
            largest=max(largest,len(units));pool.extend(units)
        return offsets[s]
    rows=[]
    for r in data['records']:
        numbers=[r[k] for k in NUMBER]
        # Explicit consumer transformations; raw pack fields are NOT API values.
        if not r['rawInotneutral']:numbers[0]=r['rawDefaultLanguage']
        numbers[11]=int(not r['rawInotneutral'])
        numbers[12]=(r['rawFirstDayOfWeek']+6)%7
        for i in (3,4,5):
            if numbers[i]==65001:numbers[i]=i-3 # Unicode-only CP_ACP/OEMCP/MACCP = 0/1/2
        signature=bytes.fromhex(r['rawFontSignatureHex']);assert len(signature)==32
        words=[int.from_bytes(signature[i:i+2],'little') for i in range(0,32,2)]
        rows.append('    {{'+','.join(str(text(r[k])) for k in TEXT)+'},{'+','.join(str(n) for n in numbers)+'},{'+','.join(hex(w) for w in words)+'}},')
    assert largest<=512
    lines=['/* Generated immutable Wine/CLDR/Unicode-derived data. Retain jsnow-locale-info NOTICE. */',
           'static const uint16_t jnli_pool[] = {']
    lines += ['    '+','.join(hex(v) for v in pool[i:i+18])+',' for i in range(0,len(pool),18)]
    lines += ['};','static const struct jnli_record jnli_records[] = {',*rows,'};','']
    with a.output.open('x') as f:f.write('\n'.join(lines))
    print(json.dumps({'localeRows':len(rows),'textFields':len(TEXT),'numericFields':len(NUMBER),'fontBytes':32,
                     'largestTextUnitsIncludingNUL':largest,'sourceSHA256':data['sourceSHA256'],'inspectorSHA256':PIN,
                     'neutralLanguageUsesDefault':True,'firstDayMondayZero':True,'unicodeOnlyCodePagesUseSentinels':True}))
if __name__=='__main__':main()
