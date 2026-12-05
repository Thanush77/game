#!/usr/bin/env python3
"""Original x64 PE: relocated static TLS, callback initialization, NT clocks."""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x140000000


def fixture():
    data = bytearray(0x1000)
    def u16(o,v): struct.pack_into('<H',data,o,v)
    def u32(o,v): struct.pack_into('<I',data,o,v)
    def u64(o,v): struct.pack_into('<Q',data,o,v)
    data[:2]=b'MZ';u32(0x3c,0x80);data[0x80:0x84]=b'PE\0\0'
    struct.pack_into('<HHIIIHH',data,0x84,0x8664,5,0,0,0,240,0x0022)
    o=0x98
    u16(o,0x20b);u32(o+4,0x400);u32(o+8,0x800)
    u32(o+16,0x1000);u32(o+20,0x1000);u64(o+24,BASE)
    u32(o+32,0x1000);u32(o+36,0x200);u16(o+40,6);u16(o+48,6)
    u32(o+56,0x6000);u32(o+60,0x400);u16(o+68,3)
    u64(o+72,0x100000);u64(o+80,0x1000);u64(o+88,0x100000);u64(o+96,0x1000)
    u32(o+108,16)
    u32(o+120,0x3000);u32(o+124,40)
    u32(o+112+5*8,0x5000);u32(o+116+5*8,20)
    u32(o+112+9*8,0x4000);u32(o+116+9*8,40)
    u32(o+112+12*8,0x3060);u32(o+116+12*8,24)
    for i,(name,rva,size,raw,flags) in enumerate([
        (b'.text',0x1000,0x400,0x400,0x60000020),
        (b'.data',0x2000,0x200,0x800,0xc0000040),
        (b'.idata',0x3000,0x200,0xa00,0xc0000040),
        (b'.tls',0x4000,0x200,0xc00,0x40000040),
        (b'.reloc',0x5000,0x200,0xe00,0x42000040),
    ]):struct.pack_into('<8sIIIIIIHHI',data,o+240+i*40,name,size,rva,size,raw,0,0,0,0,flags)
    struct.pack_into('<IIIII',data,0xa00,0x3040,0,0,0x3090,0x3060)
    data[0xa90:0xa9a]=b'ntdll.dll\0'
    for i,(name,rva) in enumerate([('NtQueryPerformanceCounter',0x30b0),('NtQuerySystemTime',0x30e0)]):
        u64(0xa40+i*8,rva);u64(0xa60+i*8,rva)
        raw=0xa00+rva-0x3000
        symbol=b'\0\0'+name.encode()+b'\0';data[raw:raw+len(symbol)]=symbol
    struct.pack_into('<QQQQII',data,0xc00,BASE+0x4100,BASE+0x4110,BASE+0x2040,BASE+0x4040,16,0x00500000)
    u64(0xc40,BASE+0x1100);u64(0xc48,0)
    u64(0xd00,7);u64(0xd08,0x5566778899aabbcc)
    struct.pack_into('<II6H',data,0xe00,0x4000,20,0xa000,0xa008,0xa010,0xa018,0xa040,0)

    def code_at(rva,build):
        code=bytearray();jumps=[]
        def emit(h):code.extend(bytes.fromhex(h))
        def rip(h,target):
            emit(h);code.extend(struct.pack('<i',target-(rva+len(code)+4)))
        def jne():
            emit('0f 85');jumps.append(len(code));code.extend(b'\0'*4)
        def tls_pointer():
            emit('65 48 8b 04 25 58 00 00 00') # rax=gs:[TEB TLS vector]
            rip('8b 0d',0x2040)               # ecx=image's static TLS index
            emit('48 8b 04 c8')               # rax=TLS vector[index]
        build(code,emit,rip,jne,tls_pointer)
        # Every failure returns one through the same balanced call frame.
        failure=len(code);emit('b8 01 00 00 00 48 83 c4 28 c3')
        for p in jumps:struct.pack_into('<i',code,p,failure-(p+4))
        offset=0x400+rva-0x1000
        data[offset:offset+len(code)]=code
        return len(code)

    def entry(code,emit,rip,jne,tls_pointer):
        emit('48 83 ec 28');tls_pointer()
        emit('83 38 2a');jne()                 # callback changed TLS 7 -> 42
        emit('83 78 10 08');jne()              # callback changed zero-filled tail
        emit('48 8b 10');rip('48 89 15',0x2028)
        emit('48 8b 50 10');rip('48 89 15',0x2030)
        emit('48 8b 50 08');rip('48 89 15',0x2038)
        rip('48 8d 0d',0x2018);rip('ff 15',0x3068)
        emit('85 c0');jne()
        rip('48 8d 0d',0x2010);emit('31 d2');rip('ff 15',0x3060)
        emit('85 c0');jne()
        rip('48 8d 0d',0x2020);rip('ff 15',0x3068)
        emit('48 83 c4 28 c3')
    def callback(code,emit,rip,jne,tls_pointer):
        emit('48 83 ec 28')
        def je():
            emit('0f 84');p=len(code);code.extend(b'\0'*4);return p
        def patch(p,target):struct.pack_into('<i',code,p,target-(p+4))
        emit('83 fa 01');process_attach=je()
        emit('83 fa 02');thread_attach=je()
        emit('83 fa 00');process_detach=je()
        emit('83 fa 03');jne()
        detach=len(code);patch(process_detach,detach)
        rip('89 15',0x2068);rip('ff 05',0x206c)
        tls_pointer();emit('48 8b 10');rip('48 89 15',0x2070)
        emit('31 c0 48 83 c4 28 c3')
        attach=len(code);patch(process_attach,attach);patch(thread_attach,attach)
        rip('48 89 0d',0x2048);rip('89 15',0x2050);rip('4c 89 05',0x2060)
        rip('ff 05',0x2054)
        tls_pointer()
        emit('83 38 07');jne()                 # each thread starts from pristine template
        emit('83 78 10 00');jne()              # zero-fill initialized before callback
        rip('c7 05',0x2058)                    # separate encoding includes trailing imm32
        # Adjust RIP displacement because C7's immediate follows it.
        p=len(code)-4;struct.pack_into('<i',code,p,0x2058-(0x1100+len(code)+4))
        emit('01 00 00 00')
        emit('83 00 23 c7 40 10 08 00 00 00')  # add [TLS],35; store zero-fill test value
        rip('48 8d 0d',0x2000);rip('48 8d 15',0x2008);rip('ff 15',0x3060)
        emit('48 83 c4 28 c3')
    entry_bytes=code_at(0x1000,entry)
    callback_bytes=code_at(0x1100,callback)
    assert entry_bytes<0x100 and callback_bytes<0x100
    return bytes(data),entry_bytes,callback_bytes


if __name__=='__main__':
    binary,entry_bytes,callback_bytes=fixture()
    folder=ROOT/'PCGameRuntime/Fixtures'
    (folder/'jit-free-tls-x64.exe').write_bytes(binary)
    record={'schemaVersion':1,'sha256':hashlib.sha256(binary).hexdigest(),
            'scope':'Original static TLS/callback/relocation and NT-clock fixture only',
            'imageBase':BASE,'imageSize':0x6000,'entryRVA':0x1000,'tlsCallbackRVA':0x1100,
            'templateRVA':0x4100,'templateBytes':16,'zeroFillBytes':16,'indexRVA':0x2040,
            'relocationEntries':5,'tlsValueAfterCallback':42,'counterCalls':2,'systemTimeCalls':2,
            'entryBytes':entry_bytes,'callbackBytes':callback_bytes,'detachCallbacks':1}
    (folder/'jit-free-tls-x64.expected.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2))
