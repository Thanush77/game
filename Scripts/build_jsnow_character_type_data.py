#!/usr/bin/env python3
"""Prepare a bounded immutable CT_CTYPE1 data subset from pinned NLS facts.

No Wine execution implementation is copied. Retain data/source provenance and
LGPL2.1-or-later notice with distribution, as for the existing casing data.
"""
import argparse,hashlib,json
from pathlib import Path
from inspect_jsnow_character_types import inspect,SOURCE
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def generate(reference):
    assert reference['status']=='PINNED_NLS_CHARACTER_TYPE_REFERENCE_ONLY_NOT_RUNTIME'
    mapping_path=ROOT/'Reports/local/jsnow-gta-intake-20261109/windows1252-mapping-reference-v1/receipt.json'
    mapping=json.loads(mapping_path.read_bytes());assert reference['mappingReceiptSHA256']==sha(mapping_path)
    words=bytes.fromhex(mapping['utf16LEHex']);assert hashlib.sha256(words).hexdigest()==mapping['utf16LESHA256']
    table,_=inspect(SOURCE.read_bytes());rows=reference['windows1252Words']
    assert [r['byte']for r in rows]==list(range(256))
    assert [r['word']for r in rows]==[int.from_bytes(words[i:i+2],'little')for i in range(0,512,2)]
    assert len(rows)==256 and len({r['word']for r in rows})==256
    for row in rows:assert table[row['word']][0]==row['ctype1'] and 0<=row['ctype1']<=0x3ff
    text='/* Immutable pinned NLS character-type data. See ThirdParty/licenses/jsnow-character-types/NOTICE.md. */\n'
    text+='static const struct { uint16_t word,flags; } jn_type1_words[256]={\n'
    for row in sorted(rows,key=lambda r:r['word']):text+='    {0x%04x,0x%04x},\n'%(row['word'],row['ctype1'])
    text+='};\n';return text

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['reference','output','receipt']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();reference=json.loads(a.reference.read_bytes());text=generate(reference)
    with a.output.open('x')as f:f.write(text)
    r=dict(status='PINNED_CTYPE1_SUBSET_GENERATED_NOT_GAMEPLAY',referenceSHA256=sha(a.reference),nlsSHA256=sha(SOURCE),generatedSHA256=sha(a.output),sourceSHA256=sha(Path(__file__)),rows=256,runtimeExecuted=False,windowsApiOracleExecuted=False)
    with a.receipt.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rows=256)))
if __name__=='__main__':main()
