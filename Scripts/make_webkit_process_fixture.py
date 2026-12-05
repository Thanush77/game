#!/usr/bin/env python3
"""Authored PE checks original Wine identity APIs and guest process parameters."""
import struct
from make_jit_free_module_fixtures import Code, image


def fixture():
    code=Code(0x1000);code.emit('48 83 ec 28');failures=[]
    for i,value in enumerate([1001,1002]):
        code.rip('ff 15',0x3060+8*i);code.emit('3d');code.bytes.extend(struct.pack('<I',value))
        failures.append(code.jump('0f 85'))
    code.rip('ff 15',0x3070)
    code.emit('48 83 f8 ff');failures.append(code.jump('0f 85'))
    code.emit('65 48 8b 04 25 60 00 00 00 48 8b 40 20 48 8b 40 78')
    code.emit('48 85 c0');failures.append(code.jump('0f 84'))
    code.emit('81 38 43 00 3a 00');failures.append(code.jump('0f 85'))
    code.emit('31 c0 48 83 c4 28 c3')
    for position in failures:code.patch(position)
    code.emit('b8 01 00 00 00 48 83 c4 28 c3')
    return image('process.exe',False,0x1000,
        ('kernel32.dll',['GetCurrentProcessId','GetCurrentThreadId','GetCurrentProcess']),[],[(0x1000,code.bytes)])


def lifecycle_fixtures():
    # TLS callback advances state first; DllMain verifies it on both attach
    # and detach. All observations come from executed x64, not JS event logs.
    callback=Code(0x1100);callback.rip('ff 05',0x2000);callback.emit('c3')
    entry=Code(0x1000);entry.emit('83 fa 01');attach=entry.jump('0f 84')
    entry.rip('83 3d',0x2000,b'\x03');bad=entry.jump('0f 85')
    entry.rip('c7 05',0x2000,struct.pack('<I',4));entry.emit('b8 01 00 00 00 c3')
    entry.patch(attach);entry.rip('83 3d',0x2000,b'\x01');bad_attach=entry.jump('0f 85')
    entry.rip('c7 05',0x2000,struct.pack('<I',2));entry.emit('b8 01 00 00 00 c3')
    entry.patch(bad);entry.patch(bad_attach);entry.emit('31 c0 c3')
    value=Code(0x1180);value.rip('8b 05',0x2000);value.emit('c3')
    dll=bytearray(image('lifecycle.dll',True,0x1000,None,[(1,['State'],0x1180)],
        [(0x1000,entry.bytes),(0x1100,callback.bytes),(0x1180,value.bytes)]))
    struct.pack_into('<II',dll,0x98+112+9*8,0x2100,40)
    struct.pack_into('<QQQQII',dll,0x900,0,0,0x140002040,0x140002050,8,0)
    struct.pack_into('<Q',dll,0x850,0x140001100)
    struct.pack_into('<II',dll,0x1000,0x2000,16)
    struct.pack_into('<4H',dll,0x1008,0xa110,0xa118,0xa050,0)
    struct.pack_into('<I',dll,0x98+116+5*8,16)
    main=Code(0x1000);main.emit('48 83 ec 28');main.rip('ff 15',0x3060)
    main.emit('83 f8 02');fail=main.jump('0f 85');main.emit('31 c0 48 83 c4 28 c3')
    main.patch(fail);main.emit('b8 01 00 00 00 48 83 c4 28 c3')
    return {'lifecycle.dll':bytes(dll),'lifecycle.exe':image('lifecycle.exe',False,0x1000,
        ('lifecycle.dll',['State']),[],[(0x1000,main.bytes)])}


def heap_fixture():
    # Exercise the actual Wine heap, including resize/copy/zero-fill/free.
    # The coordinator creates it through unmodified RtlCreateHeap and publishes
    # PEB.ProcessHeap before this original guest entry point runs.
    code=Code(0x1000);code.emit('53 56 48 83 ec 28');failures=[]
    code.emit('65 48 8b 04 25 60 00 00 00 48 8b 58 30 48 85 db');failures.append(code.jump('0f 84'))
    code.emit('48 89 d9 ba 08 00 00 00 41 b8 40 00 00 00');code.rip('ff 15',0x3060)
    code.emit('48 85 c0');failures.append(code.jump('0f 84'));code.emit('48 89 c6')
    for offset in [0,8,16,24,32,40,48,56]:
        code.emit('48 83 7e');code.bytes.extend(bytes([offset,0]));failures.append(code.jump('0f 85'))
    code.emit('48 b8');code.bytes.extend(struct.pack('<Q',0x1122334455667788));code.emit('48 89 06')
    code.emit('48 89 d9 31 d2 49 89 f0');code.rip('ff 15',0x3068);code.emit('48 83 f8 40');failures.append(code.jump('0f 85'))
    code.emit('48 89 d9 ba 08 00 00 00 49 89 f0 41 b9 00 01 00 00');code.rip('ff 15',0x3070)
    code.emit('48 85 c0');failures.append(code.jump('0f 84'));code.emit('48 89 c6 48 b8');code.bytes.extend(struct.pack('<Q',0x1122334455667788))
    code.emit('48 39 06');failures.append(code.jump('0f 85'))
    for offset in [64,248]:
        code.emit('48 83 be');code.bytes.extend(struct.pack('<I',offset));code.emit('00');failures.append(code.jump('0f 85'))
    code.emit('48 89 d9 31 d2 49 89 f0');code.rip('ff 15',0x3068);code.emit('48 3d 00 01 00 00');failures.append(code.jump('0f 85'))
    code.emit('48 89 d9 31 d2 49 89 f0');code.rip('ff 15',0x3078);code.emit('a8 ff');failures.append(code.jump('0f 84'))
    code.emit('31 c0 48 83 c4 28 5e 5b c3')
    for position in failures:code.patch(position)
    code.emit('b8 01 00 00 00 48 83 c4 28 5e 5b c3')
    data=bytearray(image('heap.exe',False,0x1000,None,[],[(0x1000,code.bytes)]))
    struct.pack_into('<II',data,0x98+120,0x3000,40)
    struct.pack_into('<IIIII',data,0xa00,0x3028,0,0,0x3090,0x3060)
    data[0xa90:0xa9a]=b'ntdll.dll\0';cursor=0x30b0
    for i,symbol in enumerate(['RtlAllocateHeap','RtlSizeHeap','RtlReAllocateHeap','RtlFreeHeap']):
        text=b'\0\0'+symbol.encode()+b'\0';raw=0xa00+cursor-0x3000;data[raw:raw+len(text)]=text
        struct.pack_into('<Q',data,0xa28+i*8,cursor);struct.pack_into('<Q',data,0xa60+i*8,cursor)
        cursor=(cursor+len(text)+1)&~1
    assert cursor<=0x3200
    return bytes(data)
