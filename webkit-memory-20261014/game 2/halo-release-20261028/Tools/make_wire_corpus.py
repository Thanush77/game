"""Build packets and known-payload expectations, then run the Python assembler.

Payload equality is checked before emitting the corpus; Swift must match both
known payload identities and Python statistics. No rendered/game frames.
"""
import base64,hashlib,json,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from halo_stream import protocol as P

def main(destination):
    cases=[]
    def record(name,packets,known,expected_count):
        r=P.Reassembler();frames=[]
        for packet in packets:
            done=r.add(packet)
            if done:
                fid,data,cap,key=done
                if fid not in known or data!=known[fid]:raise AssertionError('Python payload mismatch '+name)
                frames.append({'frameID':fid,'sha256':hashlib.sha256(data).hexdigest(),'captureNs':cap,'isKey':key})
        if len(frames)!=expected_count:raise AssertionError('Missing/unexpected frame '+name)
        cases.append({'name':name,'packets':[base64.b64encode(p).decode() for p in packets],'expected':frames,'stats':r.stats})
    for length in [0,1,500,1180,1181,5907,11855,24500]:
        raw=bytes((i*31)%256 for i in range(length));data=P.fragment(9,raw,77,False)
        parity=P.fec_packets(9,[p[P.VHDR.size:] for p in data],77,len(raw))
        record(f'clean-{length}',data+parity,{9:raw},1)
        record(f'early-parity-{length}',parity+[p for i,p in enumerate(data) if i%7!=0],{9:raw},1)
        record(f'late-parity-{length}',[p for i,p in enumerate(data) if i%7!=0]+parity,{9:raw},1)
        for seed in range(4):
            sequence=[p for i,p in enumerate(data) if i%7!=0]+parity
            random.Random(seed).shuffle(sequence);record(f'shuffled-{length}-{seed}',sequence,{9:raw},1)
    raw=bytes((i*17)%251 for i in range(7080));data=P.fragment(9,raw,77,True)
    parity=P.fec_packets(9,[p[P.VHDR.size:] for p in data],77,len(raw))
    record('two-losses-one-group',parity+[p for i,p in enumerate(data) if i not in [1,3]],{},0)
    record('duplicates',data[:1]*3+data[1:]+parity,{9:raw},1)
    wrong=bytearray(data[0]);wrong[20]^=1
    mismatch=bytearray(data[1]);mismatch[19]^=1
    record('metadata-and-payload-conflicts',[data[0],bytes(wrong),bytes(mismatch),*data[1:]],{9:raw},1)
    sequence=[];known={}
    for fid in [0xFFFFFFFE,0xFFFFFFFF,0,1]:
        known[fid]=bytes([fid%251])*30;sequence+=P.fragment(fid,known[fid],77,False)
    record('rollover',sequence+sequence[:1],known,4)
    record('incomplete-storm',[P.fragment(fid,b'x'*2360,77,False)[0] for fid in range(120)],{},0)
    rng=random.Random(817);malformed=[]
    for _ in range(5000):
        size=rng.randrange(0,1300);packet=bytearray(rng.randbytes(size))
        if size>=4:packet[:2]=bytes([P.MAGIC,rng.choice([P.T_VIDEO,P.T_FEC])])
        malformed.append(bytes(packet))
    record('malformed-storm',malformed,{},0)
    Path(destination).write_text(json.dumps({'cases':cases},separators=(',',':'))+'\n')
    print(json.dumps({'cases':len(cases),'packets':sum(len(v['packets']) for v in cases),'expectedFrames':sum(len(v['expected']) for v in cases)}))

if __name__=='__main__':main(sys.argv[1])
