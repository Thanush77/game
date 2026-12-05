#!/usr/bin/env python3
"""Read-only analysis of this owned title's compressed image-range summation.

No state injection, integrity-check skipping, code patching or extra execution.
The independent CPU reference is conditioned on JSNOW's loader/API outcomes.
"""
import argparse
import bisect
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
GAME_SHA='e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'
BASE=0x140000000
TABLE=0x3774000


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def varint(data,position):
    value=0
    for shift in range(0,35,7):
        if position>=len(data):raise ValueError('Truncated descriptor')
        byte=data[position];position+=1
        value=(value+((byte&127)<<(shift&31)))&0xffffffff
        if byte<128:return value,position
    # Analysis profile cap, not a claim that the guest rejects longer encodings.
    raise ValueError('Outside bounded five-byte descriptor profile')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation',type=Path,required=True)
    parser.add_argument('--cpu-reference',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    observation=args.observation.resolve();prepared=observation/'prepared'
    r=json.loads((observation/'receipt.json').read_text());m=json.loads((prepared/'manifest.json').read_text())
    reference=json.loads((args.cpu_reference/'receipt.json').read_text())
    if r['status']!='ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or r['gameSHA256']!=GAME_SHA or m['inputSHA256']!=GAME_SHA:raise ValueError('Exact completed owned-title observation required')
    if reference['status']!='CONDITIONED_CPU_SNAPSHOTS_MATCH_NOT_WINDOWS_OR_GAMEPLAY' or reference['gameSHA256']!=GAME_SHA:raise ValueError('Matching conditioned CPU evidence required')
    if sha(prepared/'manifest.json')!=r['manifestSHA256']:raise ValueError('Manifest changed')
    for name,digest in {**m['translationUnits'],**m['binaryAssets']}.items():
        if sha(prepared/name)!=digest:raise ValueError('Prepared asset changed: '+name)
    if r['watchedImageRVA']!=0x3bc39b2:raise ValueError('Direct JSNOW accumulator watch required')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    source=Path(__file__);(out/'analyzer.py').write_bytes(source.read_bytes())
    image=(prepared/'PreparedImage.bin').read_bytes();operations={int(k):v for k,v in m['operations'].items()}
    checks=0
    for encoded,want in [(b'\0',0),(b'\x7f',127),(b'\x80\x01',128),(b'\xff\xff\xff\xff\x0f',0xffffffff)]:
        value,end=varint(encoded,0);assert value==want and end==len(encoded);checks+=1
    for encoded in [b'',b'\x80',b'\x80'*5]:
        try:varint(encoded,0)
        except ValueError:checks+=1
        else:raise AssertionError('Malformed analysis input admitted')
    # Independently disassemble the exact original parser and relevant caller
    # blocks. No linear sweep across unknown data or unsupported encodings.
    todo=[0x3333967];parser_ops=set()
    while todo:
        address=todo.pop()
        if address in parser_ops:continue
        op=operations[address];parser_ops.add(address);todo.extend(op['successors'])
    if len(parser_ops)!=81:raise ValueError('Parser graph changed; re-investigate')
    selected=parser_ops|{a for a in operations if 0x3880020<=a<=0x388005f or 0x33b9d31<=a<=0x33b9d46 or 0x3491abc<=a<=0x3491ac1}
    selected|={0x387fa35}
    groups=[]
    for address in sorted(selected):
        op=operations[address]
        if image[address:address+op['length']].hex()!=op['bytes']:raise ValueError('Original instruction identity mismatch')
        if groups and address==groups[-1][1]:groups[-1][1]=address+op['length']
        else:groups.append([address,address+op['length']])
    objdump=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/llvm-objdump'
    disassembly=[];commands=[]
    for start,end in groups:
        command=[str(objdump),'--disassemble','--start-address='+hex(BASE+start),'--stop-address='+hex(BASE+end),str(prepared/'PreparedOriginal.bin')]
        commands.append(command);p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=15);p.check_returncode();disassembly.append(p.stdout)
    (out/'original-parser-and-caller.asm').write_text('\n'.join(disassembly))
    position=TABLE;offset=length=0;segments=[];prefixes=[0]
    while position<len(image):
        gap,position=varint(image,position);previous=offset+length;offset=(previous+gap)&0xffffffff
        if offset==0xffffffff:break
        length,position=varint(image,position)
        if not length or offset<previous or offset+length>len(image):raise ValueError('Outside ordered nonempty range profile')
        segments.append((offset,length,position));prefixes.append(prefixes[-1]+length)
    else:raise ValueError('No termination descriptor')
    starts=[s[0] for s in segments]
    def overlaps(address,bytes_):
        index=max(0,bisect.bisect_right(starts,address)-1)
        return any(address<start+count and start<address+bytes_ for start,count,_ in segments[index:index+3])
    if overlaps(0x3bc39b2,4) or overlaps(m['tls']['indexRVA'],4) or any(overlaps(int(rva),8) for rva in m['imports']):raise ValueError('Mutable loader/accumulator bytes included; immutable-stream model invalid')
    final=r['result']['sliceSamples'][-1];stack=final['stackMemory'];first=int(stack['address'],16);data=bytes.fromhex(stack['hex'])
    def read(address,bytes_):
        offset=address-first
        if not stack['readable'] or offset<0 or offset+bytes_>len(data):raise ValueError('Missing final-frame evidence')
        return int.from_bytes(data[offset:offset+bytes_],'little')
    descriptor=read(0x7000fdec,4);count=read(0x7000fdf0,4);consumed=read(0x7000fe04,4);cursor=read(0x7000fe10,8)
    matches=[i for i,s in enumerate(segments) if s==(descriptor,count,cursor-BASE)]
    if len(matches)!=1 or not 0<=consumed<=count:raise ValueError('Snapshot does not match descriptor stream')
    index=matches[0];prefix=prefixes[index]+consumed
    if prefix%4:raise ValueError('This checkpoint is not at a completed word boundary')
    stream=b''.join(image[a:a+n] for a,n,_ in segments[:index])+image[descriptor:descriptor+consumed]
    assert len(stream)==prefix
    total=sum(word[0] for word in struct.iter_unpack('<I',stream))&0xffffffff
    watch=final['imageProbes'][7]
    if not watch['readable'] or int(watch['address'],16)!=BASE+0x3bc39b2:raise ValueError('Missing live accumulator')
    actual=int.from_bytes(bytes.fromhex(watch['hex'])[:4],'little');cpu=reference['result']['loopObservation']
    if actual!=total or cpu['accumulator']!=total:raise ValueError('Summation mismatch; investigate before runtime changes')
    last_word=struct.unpack_from('<I',stream,len(stream)-4)[0]
    if read(0x7000fe08,4)!=last_word or cpu['lastWord']!=last_word:raise ValueError('Output word mismatch')
    if cpu['descriptorOffset']!=descriptor or cpu['descriptorBytes']!=count or cpu['segmentConsumed']!=consumed or int(cpu['descriptorCursor'],16)!=cursor:raise ValueError('CPU reference frame differs')
    # Fourteen instructions through CALL, one JMP after return, six caller
    # accumulator/test instructions. Count original decoded boundaries directly.
    def count_path(start,end):
        n=0
        while start<end:n+=1;start+=operations[start]['length']
        if start!=end:raise ValueError('Caller boundaries differ')
        return n
    per_word=count_path(0x3880020,0x3880064)+count_path(0x33b9d31,0x33b9d4c)
    if per_word!=21:raise ValueError('Caller instruction lower bound changed')
    complete=b''.join(image[a:a+n] for a,n,_ in segments)
    complete+=b'\0'*((-len(complete))%4)
    full_sum=sum(value[0] for value in struct.iter_unpack('<I',complete))&0xffffffff
    comparison=struct.unpack_from('<I',image,0x352739b)[0]
    report={'status':'ORIGINAL_RANGE_STREAM_PREFIX_SUM_MATCHES_JSNOW_AND_CONDITIONED_CPU',
        'analysisSourceSHA256':sha(source),'observationReceiptSHA256':sha(observation/'receipt.json'),
        'cpuReferenceReceiptSHA256':sha(args.cpu_reference/'receipt.json'),'gameSHA256':GAME_SHA,
        'objdumpSHA256':sha(objdump),'disassemblySHA256':sha(out/'original-parser-and-caller.asm'),'disassemblyCommands':commands,
        'analysisParserChecks':checks,'parserStaticInstructions':len(parser_ops),
        'tableRVA':hex(TABLE),'tableEndRVA':hex(position),'encodedBytes':position-TABLE,
        'tableSHA256':hashlib.sha256(image[TABLE:position]).hexdigest(),
        'segments':len(segments),'selectedBytes':prefixes[-1],'firstRanges':segments[:4],'lastRanges':segments[-4:],
        'termination':'decoded start wraps to 0xffffffff; original caller tests that sentinel',
        'mutableLoaderAndAccumulatorBytesExcluded':True,
        'offlineWholeScan':{'sum':hex(full_sum),'originalComparisonValue':hex(comparison),'valuesMatch':full_sum==comparison,
            'guestScanCompleted':False,'resultInjected':False,'comparisonInstructionAddress':'0x14354c60c'},
        'checkpoint':{'descriptorIndexZeroBased':index,'descriptorOffset':hex(descriptor),'descriptorBytes':count,
            'consumedInDescriptor':consumed,'descriptorCursor':hex(cursor),'selectedBytesConsumed':prefix,
            'completedWords':prefix//4,'lastWord':hex(last_word),'offlineSum':hex(total),'jsnowSum':hex(actual),'conditionedCPUSum':hex(cpu['accumulator'])},
        'workBounds':{'completeFourByteWords':prefixes[-1]//4,'tailBytes':prefixes[-1]%4,
            'originalCallerInstructionsPerFullWord':per_word,'callerOnlyInstructionLowerBound':per_word*(prefixes[-1]//4),
            'existingInstructionCeiling':r['result']['instructionCeiling'],'wholePassFitsExistingCeiling':per_word*(prefixes[-1]//4)<=r['result']['instructionCeiling']},
        'caveats':['Prefix agreement is not a full Windows loader/API oracle.','Whole-pass completion, final partial-word handling and following behavior were not executed here.',
            'No precomputed checksum was injected into guest state; original loop/bytes/guards/budgets unchanged.'],
        'phoneUsed':False,'startupAdvanced':False,'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    (out/'analysis.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','segments','selectedBytes','checkpoint','workBounds']}))


if __name__=='__main__':main()
