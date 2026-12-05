#!/usr/bin/env python3
"""Exercise original reader code with isolated, owned data and bounded x86 state.

This is not a modified game run. Original instructions stay RX and byte-identical.
The controlled fixture inputs live outside the game image. No API calls are used.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import unicorn as uc
from unicorn import x86_const as x

ROOT=Path(__file__).resolve().parents[1]
BASE=0x140000000
DATA=0x50000000
STATE=0x60000000
STACK=0x70000000
RETURN=0x7ffd00000008


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def encoded(value):
    data=bytearray()
    while value>=128:data.append((value&127)|128);value>>=7
    data.append(value);return bytes(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();prepared=args.observation/'prepared'
    receipt=json.loads((args.observation/'receipt.json').read_text());m=json.loads((prepared/'manifest.json').read_text())
    image=(prepared/'PreparedImage.bin').read_bytes()
    if receipt['gameSHA256']!='e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7' or hashlib.sha256(image).hexdigest()!=m['binaryAssets']['PreparedImage.bin']:raise ValueError('Original prepared image identity required')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    source=Path(__file__);(out/source.name).write_bytes(source.read_bytes())
    package=Path(uc.__file__).parent
    proof={'status':'INCOMPLETE','sourceSHA256':sha(source),'engine':'Unicorn','engineVersion':uc.__version__,
        'emulatorLibrarySHA256':sha(package/'lib/libunicorn.2.dylib'),
        'observationReceiptSHA256':sha(args.observation/'receipt.json'),'gameSHA256':receipt['gameSHA256'],
        'originalCodeUnchanged':True,'originalGameRun':False,'phoneUsed':False,'gameplayQualified':False,'cases':[]}
    def exercise(name,ranges,size,pad=0,requests=1,invalid_source=False,readonly_output=False):
        engine=uc.Uc(uc.UC_ARCH_X86,uc.UC_MODE_64)
        engine.mem_map(BASE,(len(image)+4095)&~4095,uc.UC_PROT_READ|uc.UC_PROT_EXEC);engine.mem_write(BASE,image)
        engine.mem_map(DATA,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
        engine.mem_map(STATE,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
        engine.mem_map(STACK,65536,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
        previous=0;table=bytearray();offsets=[];joined=bytearray()
        for index,data in enumerate(ranges):
            offset=32+index*64;offsets.append(offset);engine.mem_write(DATA+offset,data);joined.extend(data)
            table.extend(encoded(offset-previous));table.extend(encoded(len(data)));previous=offset+len(data)
        table.extend(encoded((0xffffffff-previous)&0xffffffff))
        first_header=len(encoded(offsets[0]))+len(encoded(len(ranges[0])))
        engine.mem_write(STATE+0x100,bytes(table));engine.mem_write(STATE+8,struct.pack('<Q',STATE+0x100+first_header))
        engine.mem_write(STATE+16,struct.pack('<II',offsets[0],len(ranges[0])));engine.mem_write(STATE+32,b'\0'*4)
        operations=0;fault=None;outputs=[];invalid=[]
        def code(cpu,address,length,user):
            nonlocal operations
            if operations>=20000:raise RuntimeError('Reader instruction limit')
            if address<BASE or address-BASE+length>len(image):raise RuntimeError('Reader escaped original image')
            if bytes(cpu.mem_read(address,length))!=image[address-BASE:address-BASE+length]:raise RuntimeError('Original code changed')
            operations+=1
        def memory(cpu,kind,address,bytes_,value,user):
            invalid.append({'kind':kind,'address':hex(address),'bytes':bytes_});return False
        engine.hook_add(uc.UC_HOOK_CODE,code);engine.hook_add(uc.UC_HOOK_MEM_INVALID,memory)
        if readonly_output:engine.mem_map(0x61000000,4096,uc.UC_PROT_READ)
        for request in range(requests):
            output=0x61000000 if readonly_output else STATE+64
            engine.mem_write(output,b'\xa5'*max(size,4))
            rsp=STACK+0xff08
            for register,value in [(x.UC_X86_REG_RSP,rsp),(x.UC_X86_REG_RBP,0),(x.UC_X86_REG_RCX,0x51000000 if invalid_source else DATA),
                (x.UC_X86_REG_RDX,STATE+8),(x.UC_X86_REG_R8,STATE+16),(x.UC_X86_REG_R9,output),(x.UC_X86_REG_EFLAGS,0x202)]:engine.reg_write(register,value)
            engine.mem_write(rsp,struct.pack('<Q',RETURN));engine.mem_write(rsp+40,struct.pack('<Q',size))
            engine.mem_write(rsp+48,struct.pack('<Q',STATE+32));engine.mem_write(rsp+56,struct.pack('<Q',pad))
            try:engine.emu_start(BASE+0x3a8cc9b,RETURN,timeout=1000000,count=20000)
            except uc.UcError as error:fault=str(error)
            outputs.append({'output':bytes(engine.mem_read(output,max(size,4))).hex(),
                'descriptor':list(struct.unpack('<II',engine.mem_read(STATE+16,8))),
                'consumed':struct.unpack('<I',engine.mem_read(STATE+32,4))[0],
                'cursor':hex(struct.unpack('<Q',engine.mem_read(STATE+8,8))[0]),'returned':engine.reg_read(x.UC_X86_REG_RIP)==RETURN})
            if fault:break
        engine.mem_unmap(BASE,(len(image)+4095)&~4095)
        result={'name':name,'inputRanges':[bytes(v).hex() for v in ranges],'requestBytes':size,'padArgument':pad,
        'requests':requests,'originalX86Instructions':operations,'outputs':outputs,'fault':fault,'invalidAccesses':invalid}
        proof['cases'].append(result)
        return result
    try:
        exercise('within-range',[b'ABCDEFGH'],4)
        exercise('exact-range',[b'ABCD'],4,requests=2)
        exercise('cross-two',[b'AB',b'CDEFG'],4)
        exercise('cross-many',[b'A',b'B',b'C',b'DEF'],4)
        exercise('tail-one-no-pad',[b'ABCDE'],4,requests=3)
        exercise('tail-one-pad',[b'ABCDE'],4,pad=1,requests=3)
        exercise('tail-three',[b'ABC'],4,requests=2)
        exercise('zero-request',[b'ABC'],0)
        exercise('bad-source',[b'ABCD'],4,invalid_source=True)
        exercise('readonly-output',[b'ABCD'],4,readonly_output=True)
        by_name={c['name']:c for c in proof['cases']}
        for name in ['within-range','cross-two','cross-many']:
            case=by_name[name];assert case['outputs'][0]['output']=='41424344' and case['outputs'][0]['returned'] and not case['fault']
        for name in ['exact-range','tail-one-no-pad','tail-one-pad','tail-three']:
            case=by_name[name];last=case['outputs'][-2]
            assert last['returned'] and last['descriptor'][0]==0xffffffff
            assert case['fault'] and not case['outputs'][-1]['returned'] # Deliberate extra read after sentinel.
        assert by_name['tail-one-no-pad']['outputs'][1]['output']=='45000000'
        assert by_name['tail-one-pad']['outputs'][1]['output']=='45000000'
        assert by_name['tail-three']['outputs'][0]['output']=='41424300'
        assert by_name['zero-request']['outputs'][0]['output']=='a5a5a5a5' and by_name['zero-request']['outputs'][0]['consumed']==0
        for name in ['bad-source','readonly-output']:
            assert by_name[name]['fault'] and not by_name[name]['outputs'][0]['returned'] and by_name[name]['outputs'][0]['output']=='a5a5a5a5'
        proof['status']='ORIGINAL_READER_TAIL_CROSSING_SENTINEL_AND_INVALID_INPUT_VERIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:(out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({'status':proof['status'],'cases':proof['cases']}))


if __name__=='__main__':main()
