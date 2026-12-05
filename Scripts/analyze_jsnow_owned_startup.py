#!/usr/bin/env python3
"""Analyze sealed startup observations without executing or modifying a game."""
import argparse
from collections import Counter,deque
import csv
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while b:=f.read(1048576):h.update(b)
    return h.hexdigest()


def load(folder):
    receipt=json.loads((folder/'receipt.json').read_text())
    if receipt['status']!='ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or receipt.get('failure'):raise ValueError('Incomplete observation')
    for name,digest in receipt['sourceSHA256'].items():
        if sha(folder/'sources'/name)!=digest:raise ValueError('Archived source changed: '+name)
    if sha(folder/'prepared/manifest.json')!=receipt['manifestSHA256']:raise ValueError('Manifest changed')
    manifest=json.loads((folder/'prepared/manifest.json').read_text())
    for name,digest in {**manifest['translationUnits'],**manifest['binaryAssets']}.items():
        if sha(folder/'prepared'/name)!=digest:raise ValueError('Prepared asset changed: '+name)
    for name,key in [('owned-startup','hostSHA256'),('libOwnedStartup-ios.a','iosArchiveSHA256'),('decode-pe','decoderSHA256')]:
        if sha(folder/name)!=receipt[key]:raise ValueError('Observation binary changed: '+name)
    return receipt,manifest


def read(snapshot,address,bytes_):
    w=snapshot['stackMemory'];offset=address-int(w['address'],16);data=bytes.fromhex(w['hex'])
    if not w['readable'] or not 0<=offset<=len(data)-bytes_:return None
    return int.from_bytes(data[offset:offset+bytes_],'little')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--observed',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    base,bm=load(args.baseline.resolve());observed,m=load(args.observed.resolve())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    a,b=base['result'],observed['result'];calls=b.get('apiTrace',[])
    if b.get('apiTraceTruncated',True) or len(calls)!=b['apiCalls']:raise ValueError('Incomplete API trace; cannot claim full coverage')
    api=[]
    for call in calls:
        item=dict(call);name=call['function'];data=bytes.fromhex(call['outputAfter']['hex'])
        item['returnKind']='void' if name=='GetSystemInfo' else 'SIZE_T' if name=='VirtualQuery' else 'BOOL' if name=='VirtualProtect' else 'unclassified'
        item['decodedOutput']=None
        if call['outputAfter']['readable']:
            if name=='VirtualQuery':
                names=['BaseAddress','AllocationBase','AllocationProtect','RegionSize','State','Protect','Type']
                fields=[('Q',0),('Q',8),('I',16),('Q',24),('I',32),('I',36),('I',40)]
                item['decodedOutput']={n:hex(struct.unpack_from('<'+t,data,o)[0]) for n,(t,o) in zip(names,fields)}
            elif name=='VirtualProtect':item['decodedOutput']={'previousProtection':hex(struct.unpack('<I',data)[0])}
            elif name=='GetSystemInfo':
                item['decodedOutput']={n:struct.unpack_from('<'+t,data,o)[0] for n,t,o in [('architecture','H',0),('pageBytes','I',4),('activeMask','Q',24),('processors','I',32),('allocationGranularity','I',40)]}
        api.append(item)
    (out/'api-calls.json').write_text(json.dumps(api,indent=2)+'\n')
    with (out/'api-calls.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['call','ip','function','RCX','RDX','R8','R9','returnKind','RAX_after','lastError','decodedOutput'])
        for c in api:writer.writerow([c['call'],c['ip'],c['function'],*c['arguments'],c['returnKind'],c['raxAfter'],c['lastErrorAfter'],json.dumps(c['decodedOutput'],sort_keys=True)])
    raw=(ROOT/'Reports/local/gta-readiness/GTA5.exe').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base['gameSHA256'] or base['gameSHA256']!=observed['gameSHA256']:raise ValueError('Game identity changed')
    nt=struct.unpack_from('<I',raw,0x3c)[0];optional=nt+24;image_base=struct.unpack_from('<Q',raw,optional+24)[0]
    alignment=struct.unpack_from('<I',raw,optional+32)[0];declared=struct.unpack_from('<I',raw,optional+56)[0]
    final=b['sliceSamples'][-1];registers=[int(v,16) for v in final['registers']];rbp=registers[5]
    subtrahend=read(final,registers[2],4);addend=read(final,registers[0]+4,4)
    target=(int(b['resumeAddress'],16)-image_base);ops={int(k):v for k,v in m['operations'].items()}
    distances={target:0};queue=deque([target])
    while queue:
        address=queue.popleft()
        for t in ops[address]['successors']:
            if t in ops and t not in distances:distances[t]=distances[address]+1;queue.append(t)
    reverse={}
    for address,op in ops.items():
        for t in op['successors']:
            if t in ops:reverse.setdefault(t,[]).append(address)
    returning={target};queue=deque([target])
    while queue:
        for address in reverse.get(queue.popleft(),[]):
            if address not in returning:returning.add(address);queue.append(address)
    component=sorted(returning&distances.keys())
    cursor=[]
    for sample in b['sliceSamples']:
        if int(sample['registers'][5],16)!=rbp:continue
        value=read(sample,rbp+0x20,8)
        if value is not None and image_base<=value<image_base+declared:cursor.append({'instructions':sample['instructions'],'cursor':hex(value)})
    source_delta={n:{'baseline':base['sourceSHA256'].get(n),'observed':observed['sourceSHA256'].get(n)}
        for n in sorted(set(base['sourceSHA256'])|set(observed['sourceSHA256'])) if base['sourceSHA256'].get(n)!=observed['sourceSHA256'].get(n)}
    keys=list(a['sliceSamples'][0]);samples=[{k:s[k] for k in keys} for s in b['sliceSamples']]
    report={'status':'SEALED_STARTUP_INVESTIGATION_NOT_GAMEPLAY',
        'baselineReceiptSHA256':sha(args.baseline/'receipt.json'),'observedReceiptSHA256':sha(args.observed/'receipt.json'),
        'analysisSourceSHA256':sha(Path(__file__)),'gameSHA256':base['gameSHA256'],'sourceDelta':source_delta,
        'runtimeAndCompilerUnchanged':not any(n.startswith('jsnow/') for n in source_delta),
        'comparison':{'baselineInstructions':a['nativeInstructions'],'observedInstructions':b['nativeInstructions'],
            'baselineAPICalls':a['apiCalls'],'observedAPICalls':b['apiCalls'],'sameFinalAddress':a['resumeAddress']==b['resumeAddress'],
            'sameSampledRegisters':a['sliceSamples']==samples,'baselineMemorySnapshotsAvailable':False,
            'sameStaticUnsupportedStops':bm['unsupportedInstructions']==m['unsupportedInstructions']},
        'apiCounts':dict(Counter(c['function'] for c in calls)),
        'finalInstruction':{'address':b['resumeAddress'],'bytes':ops[target]['bytes'],'meaning':'MOV EDX,[RDX]: read32 and zero-extend RDX; flags unchanged',
            'readAddress':hex(registers[2]),'readValue':None if subtrahend is None else hex(subtrahend),
            'followingAddend':None if addend is None else hex(addend),'followingNegAddResult':None if addend is None or subtrahend is None else hex((addend-subtrahend)&0xffffffff)},
        'imageHeader':{'declaredSize':hex(declared),'sectionAlignment':hex(alignment),'declaredSizeAligned':not(declared%alignment),
            'guestPageRoundedBytes':hex((declared+4095)&~4095),'nativeWindowsAcceptanceVerified':False},
        'sampledSameFrameCursors':cursor,
        'finalStaticStrongComponent':{'count':len(component),'addresses':[hex(image_base+n) for n in component]},
        'unsupportedStops':[dict(s,conservativeStaticDistance=distances.get(s['rva'])) for s in m['unsupportedInstructions']],
        'unsupportedPredictionCaveat':'No static path in this partial graph is not proof of unreachability; indirect calls/returns and changed code are incomplete.',
        'phoneUsed':False,'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    (out/'analysis.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','runtimeAndCompilerUnchanged','comparison','apiCounts','finalInstruction','imageHeader']}))


if __name__=='__main__':main()
