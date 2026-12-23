#!/usr/bin/env python3
"""Read-only raw fields for a possible GetLocaleInfoEx requirement.

An inventory of exact pinned data, not API result selection or Windows behavior.
In particular raw language IDs, UI-localized names and user preferences must
not be inferred from these fields without a separately qualified adapter.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
WINE=ROOT/'ThirdParty/downloads/madeira/wine'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    source=WINE/'nls/locale.nls'
    assert sha(source)=='868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115'
    data=source.read_bytes()

    def field(at,code='I'):
        n=struct.calcsize('<'+code)
        if at<0 or at>len(data)-n:raise ValueError('Field outside pinned pack')
        return struct.unpack_from('<'+code,data,at)[0]

    header=field(16)
    assert field(header+8)==7 and field(header+12)==0x5344534e
    count,stride=field(header+32,'H'),field(header+34,'H')
    rows=header+field(header+36);strings=header+field(header+64)
    assert count==987 and stride==0x148 and rows+count*stride<=len(data)

    def units(index,terminated=True):
        at=strings+index*2;n=field(at,'H')
        if at+2+(n+int(terminated))*2>len(data):raise ValueError('Invalid length extent')
        if terminated and field(at+2+n*2,'H'):raise ValueError('Text lacks terminal NUL')
        return list(struct.unpack_from('<'+str(n)+'H',data,at+2))

    def text(index):return b''.join(c.to_bytes(2,'little') for c in units(index)).decode('utf-16le',errors='strict')

    numeric={
        'rawLanguage':0x08,'rawDefaultLanguage':0x6c,'rawCountry':0x1e,
        'rawAnsiCodePage':0x6e,'rawOemCodePage':0x70,'rawMacCodePage':0x72,
        'rawEbcdicCodePage':0x74,'rawDigits':0x0c,'rawCurrencyDigits':0x10,
        'rawMeasure':0x20,'rawLeadingZero':0x16,'rawInotneutral':0x18,
        'rawFirstDayOfWeek':0x1a,'rawFirstWeekOfYear':0x1c,'rawReadingLayout':0xe2,
    }
    texts={
        'canonicalName':0,'parent':0xb8,'isoLanguage':0x84,'isoCountry':0x9c,
        'englishLanguage':0x88,'nativeLanguage':0x8c,'englishCountry':0x90,
        'nativeCountry':0x94,'englishDisplay':0xec,'nativeDisplay':0xf0,
        'abbreviatedLanguage':0x80,'abbreviatedCountry':0x98,'decimal':0x30,
        'thousands':0x34,'currency':0x38,'positiveSign':0x44,'negativeSign':0x48,
        'scripts':0x12c,'sortLocale':0x124,'listSeparator':0x2c,
    }
    records=[]
    for i in range(count):
        at=rows+i*stride;r={'row':i}
        r.update({n:field(at+offset,'H') for n,offset in numeric.items()})
        r['rawGeoId']=field(at+0x134)
        r.update({n:text(field(at+offset)) for n,offset in texts.items()})
        signature=units(field(at+0xac),terminated=False)
        if len(signature)!=16:raise ValueError('Font-signature size differs from retained LOCALESIGNATURE layout')
        r['rawFontSignatureHex']=b''.join(c.to_bytes(2,'little') for c in signature).hex()
        records.append(r)
    sources=[source,WINE/'include/winternl.h',WINE/'dlls/kernelbase/locale.c',
             WINE/'dlls/kernel32/tests/locale.c',WINE/'tools/make_unicode',WINE/'COPYING.LIB']
    result={'status':'RAW_PINNED_LOCALE_INFO_FIELDS_INVENTORIED_NOT_API_OR_WINDOWS_OR_GTA_QUALIFICATION',
            'inspectorSHA256':sha(Path(__file__)),'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in sources},
            'localeRows':len(records),'numericFieldsPerRow':len(numeric)+1,'textFieldsPerRow':len(texts),
            'fontSignatureBytes':32,'binaryFontSignatureHasNoRequiredTerminator':True,
            'rawAnsiCodePageCounts':dict(Counter(str(r['rawAnsiCodePage']) for r in records)),
            'rawNeutralRowsWithDifferentDefaultLanguage':sum(r['rawInotneutral']==0 and r['rawLanguage']!=r['rawDefaultLanguage'] for r in records),
            'records':records,'newExportPublished':False,'apiSelectionImplemented':False,
            'userPreferencesQualified':False,'uiLocalizedNamesQualified':False,
            'windowsOracleExecuted':False,'phoneUsed':False,'gameplayQualified':False}
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local')
    with out.open('x') as f:f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('records','sourceSHA256')}))


if __name__=='__main__':main()
