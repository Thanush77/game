#!/usr/bin/env python3
"""Read pinned character-type data; no runtime implementation or game execution.

Two bounded traversals agree for all BMP code units. This is a versioned Wine
NLS reference, not an executed Windows API oracle. Unknown source data rejects.
"""
import argparse,hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'ThirdParty/downloads/madeira/wine/nls/sortdefault.nls'
EXPECTED='2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inspect(data):
    assert hashlib.sha256(data).hexdigest()==EXPECTED
    offsets=struct.unpack_from('<4I',data);start,end=offsets[2:4]
    assert offsets==(16,1497104,1537144,1546976)
    length,table_bytes=struct.unpack_from('<2H',data,start)
    assert length==9828 and table_bytes==884 and (table_bytes-2)%6==0
    count=(table_bytes-2)//6;idx=start+table_bytes+2
    assert start+4+count*6==idx and idx+512<=start+length<=end
    def u16(at,low,high):
        assert low<=at<=high-2
        return struct.unpack_from('<H',data,at)[0]
    def flag(slot):
        assert 0<=slot<count
        return struct.unpack_from('<3H',data,start+4+6*slot)
    scalar=[]
    for ch in range(65536):
        middle=idx+u16(idx+2*(ch>>8),idx,idx+512)
        leaf=idx+u16(middle+2*((ch>>4)&15),idx,start+length)
        at=leaf+(ch&15);assert idx<=at<start+length
        scalar.append(flag(data[at]))
    expanded=[]
    for page in range(256):
        middle=idx+u16(idx+page*2,idx,idx+512)
        assert idx<=middle<=start+length-32
        row=struct.unpack_from('<16H',data,middle)
        for displacement in row:
            begin=idx+displacement;assert idx<=begin<=start+length-16
            expanded.extend(flag(slot)for slot in data[begin:begin+16])
    assert expanded==scalar
    assert scalar[0][0]==0x220 and scalar[9][0]==0x268 and scalar[10][0]==0x228
    assert scalar[32][0]==0x248 and scalar[ord('0')][0]==0x284
    assert scalar[ord('A')][0]==0x381 and scalar[ord('a')][0]==0x382
    return scalar,dict(sectionStart=start,sectionEnd=end,declaredBytes=length,recordCount=count,indexStart=idx)
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--mapping',type=Path,required=True);a.add_argument('--output',type=Path,required=True);o=a.parse_args()
    mapping=json.loads(o.mapping.read_bytes());words=bytes.fromhex(mapping['utf16LEHex'])
    assert hashlib.sha256(words).hexdigest()==mapping['utf16LESHA256'] and len(words)==512
    data=SOURCE.read_bytes();table,bounds=inspect(data)
    selected=[dict(byte=i,word=w,ctype1=table[w][0])for i,w in enumerate(struct.unpack('<256H',words))]
    rejected=[]
    for name,at in [('unreviewedHeader',0),('changedClassification',bounds['sectionStart']+4),('changedIndex',bounds['indexStart'])]:
        changed=bytearray(data);changed[at]^=1
        try:inspect(changed)
        except AssertionError:rejected.append(name)
        else:raise AssertionError(name)
    r=dict(status='PINNED_NLS_CHARACTER_TYPE_REFERENCE_ONLY_NOT_RUNTIME',sourcePath=str(SOURCE.relative_to(ROOT)),sourceSHA256=sha(SOURCE),sourceBounds=bounds,
        mappingReceiptSHA256=sha(o.mapping),allBmpEntriesCompared=65536,ctype1BmpSHA256=hashlib.sha256(b''.join(v[0].to_bytes(2,'little')for v in table)).hexdigest(),
        windows1252Words=selected,changedSourcesRejected=rejected,gameExecuted=False,runtimeChanged=False,windowsApiOracleExecuted=False,
        sourceFilesSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__)),
            'ThirdParty/downloads/madeira/wine/dlls/kernelbase/locale.c':sha(ROOT/'ThirdParty/downloads/madeira/wine/dlls/kernelbase/locale.c'),
            'ThirdParty/downloads/madeira/wine/tools/winedump/nls.c':sha(ROOT/'ThirdParty/downloads/madeira/wine/tools/winedump/nls.c')},
        references=['https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-getstringtypew','https://gitlab.winehq.org/wine/wine/-/blob/master/dlls/kernelbase/locale.c'])
    with o.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],bmpEntries=65536,selectedWords=len(selected))))
if __name__=='__main__':main()
