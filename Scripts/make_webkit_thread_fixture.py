#!/usr/bin/env python3
"""Authored PE exercises original Wine NT thread/event exports and private TLS."""
import struct
from make_jit_free_module_fixtures import Code,image


def fixture(suspended=False,explicit_exit=False,deadlock=False,callbacks=False,api='nt'):
    if api not in ['nt','rtl','win32']:raise ValueError('Unknown thread API')
    symbols=['NtCreateEvent','NtCreateThreadEx','NtSetEvent','NtWaitForSingleObject',
             'NtClose','NtDelayExecution','NtResumeThread','NtTerminateThread','NtYieldExecution']
    if api=='rtl':symbols.append('RtlCreateUserThread')
    offsets={name:0x3100+i*8 for i,name in enumerate(symbols)}
    win=['CreateEventW','CreateThread','SetEvent','WaitForSingleObject','CloseHandle','Sleep',
         'ResumeThread','GetExitCodeThread','GetThreadId','GetProcessIdOfThread','GetCurrentThreadStackLimits'] if api=='win32' else []
    offsets.update({name:0x3160+i*8 for i,name in enumerate(win)})
    c=Code(0x1000);c.emit('53 48 83 ec 60');bad=[]
    def check():c.emit('85 c0');bad.append(c.jump('0f 85'))
    def success():c.emit('48 85 c0');bad.append(c.jump('0f 84'))
    def value(at,v):c.emit('48 c7 44 24');c.bytes.append(at);c.bytes.extend(struct.pack('<i',v))
    def pointer(at,rva):c.rip('48 8d 05',rva);c.emit('48 89 44 24');c.bytes.append(at)
    def call(name):c.rip('ff 15',offsets[name])
    # Parent TLS and nonvolatile/SIMD state must survive a different thread.
    c.emit('65 48 8b 04 25 58 00 00 00 48 8b 00 48 c7 00 37 00 00 00')
    c.emit('65 c7 04 25 68 00 00 00 7a 00 00 00 48 bb');c.bytes.extend(struct.pack('<Q',0x123456789abcdef0))
    c.rip('66 0f 6f 05' if api=='nt' else '66 0f 6f 35',0x20c0)
    if api=='win32':
        c.emit('31 c9 31 d2 45 31 c0 45 31 c9');call('CreateEventW');success();c.rip('48 89 05',0x2000)
        # CreateEventW sets LastError even on success; seed the private thread
        # witness after that documented wrapper behavior.
        c.emit('65 c7 04 25 68 00 00 00 7a 00 00 00')
        c.emit('31 c9 31 d2');c.rip('4c 8d 05',0x1280);c.rip('4c 8d 0d',0x2010)
        value(0x20,4 if suspended else 0);pointer(0x28,0x2030)
        call('CreateThread');success();c.rip('48 89 05',0x2008)
        c.rip('81 3d',0x2030,struct.pack('<I',1003));bad.append(c.jump('0f 85'))
        for name,expected in [('GetThreadId',1003),('GetProcessIdOfThread',1001)]:
            c.rip('48 8b 0d',0x2008);call(name);c.emit('3d');c.bytes.extend(struct.pack('<I',expected));bad.append(c.jump('0f 85'))
    else:
        c.rip('48 8d 0d',0x2000);c.emit('ba 03 00 1f 00 45 31 c0 41 b9 01 00 00 00');value(0x20,0)
        call('NtCreateEvent');check()
        if api=='rtl':
            c.emit('48 c7 c1 ff ff ff ff 31 d2 41 b8');c.bytes.extend(struct.pack('<I',int(suspended)));c.emit('45 31 c9')
            value(0x20,0);value(0x28,0);pointer(0x30,0x1280);pointer(0x38,0x2010);pointer(0x40,0x2008);pointer(0x48,0x2030)
            call('RtlCreateUserThread');check()
            for at,expected in [(0x2030,1001),(0x2038,1003)]:
                c.rip('48 81 3d',at,struct.pack('<I',expected));bad.append(c.jump('0f 85'))
        else:
            c.rip('48 8d 0d',0x2008);c.emit('ba ff ff 1f 00 45 31 c0 49 c7 c1 ff ff ff ff')
            pointer(0x20,0x1280);pointer(0x28,0x2010);value(0x30,int(suspended))
            for at in [0x38,0x40,0x48,0x50]:value(at,0)
            call('NtCreateThreadEx');check()
    if suspended:
        if api=='win32':
            c.rip('48 8b 0d',0x2008);c.rip('48 8d 15',0x2034);call('GetExitCodeThread');success()
            c.rip('81 3d',0x2034,struct.pack('<I',259));bad.append(c.jump('0f 85'))
            c.rip('48 8b 0d',0x2008);call('ResumeThread');c.emit('83 f8 01');bad.append(c.jump('0f 85'))
        else:
            c.rip('48 8b 0d',0x2008);c.rip('48 8d 15',0x2020);call('NtResumeThread');check()
            c.rip('83 3d',0x2020,b'\x01');bad.append(c.jump('0f 85'))
    call('NtYieldExecution');check()
    if not deadlock:
        c.rip('48 8b 0d',0x2000);c.emit('31 d2');call('SetEvent' if api=='win32' else 'NtSetEvent');success() if api=='win32' else check()
    c.rip('48 8b 0d',0x2008);c.emit('ba ff ff ff ff' if api=='win32' else '31 d2 45 31 c0')
    call('WaitForSingleObject' if api=='win32' else 'NtWaitForSingleObject');check()
    if api=='win32':
        c.rip('48 8b 0d',0x2008);c.rip('48 8d 15',0x2034);call('GetExitCodeThread');success()
        c.rip('83 3d',0x2034,b'\x2a');bad.append(c.jump('0f 85'))
    c.rip('83 3d',0x2010,b'\x01');bad.append(c.jump('0f 85'))
    c.rip('48 81 3d',0x2018,struct.pack('<I',1003));bad.append(c.jump('0f 85'))
    c.emit('65 81 3c 25 68 00 00 00 7a 00 00 00');bad.append(c.jump('0f 85'))
    c.emit('65 48 8b 04 25 58 00 00 00 48 8b 00 48 83 38 37');bad.append(c.jump('0f 85'))
    c.emit('48 b8');c.bytes.extend(struct.pack('<Q',0x123456789abcdef0));c.emit('48 39 c3');bad.append(c.jump('0f 85'))
    c.rip('f3 0f 7f 05' if api=='nt' else 'f3 0f 7f 35',0x20d0)
    for source,dest in [(0x20c0,0x20d0),(0x20c8,0x20d8)]:
        c.rip('48 8b 05',source);c.rip('48 3b 05',dest);bad.append(c.jump('0f 85'))
    if api=='win32':c.emit('b9 0a 00 00 00');call('Sleep')
    else:c.emit('31 c9');c.rip('48 8d 15',0x2028);call('NtDelayExecution');check()
    for slot in [0x2008,0x2000]:
        c.rip('48 8b 0d',slot);call('CloseHandle' if api=='win32' else 'NtClose');success() if api=='win32' else check()
    c.emit('31 c0 48 83 c4 60 5b c3')
    for p in bad:c.patch(p)
    c.emit('b8 01 00 00 00 48 83 c4 60 5b c3')
    assert len(c.bytes)<=0x280,(api,len(c.bytes))
    w=Code(0x1280);w.emit('53 56 48 83 ec 28 48 89 ce');wb=[]
    w.emit('65 48 8b 04 25 58 00 00 00 48 8b 00 48 83 38 11');wb.append(w.jump('0f 85'))
    w.emit('48 83 78 08 00');wb.append(w.jump('0f 85'));w.emit('48 c7 00 41 00 00 00')
    w.emit('65 c7 04 25 68 00 00 00 de 00 00 00 48 bb ef be 00 00 00 00 00 00')
    w.emit('66 0f ef c0' if api=='nt' else '66 0f ef f6')
    w.rip('48 8b 0d',0x2000);w.emit('ba ff ff ff ff' if api=='win32' else '31 d2 45 31 c0')
    w.rip('ff 15',offsets['WaitForSingleObject' if api=='win32' else 'NtWaitForSingleObject']);w.emit('85 c0');wb.append(w.jump('0f 85'))
    w.emit('65 48 8b 04 25 48 00 00 00');w.rip('48 89 05',0x2018);w.emit('c7 06 01 00 00 00')
    if explicit_exit:
        w.emit('48 c7 c1 fe ff ff ff ba 4d 00 00 00');w.rip('ff 15',offsets['NtTerminateThread']);w.emit('eb fe')
    else:w.emit('b8 2a 00 00 00 48 83 c4 28 5e 5b c3')
    for p in wb:w.patch(p)
    w.emit('b8 02 00 00 00 48 83 c4 28 5e 5b c3')
    code=[(0x1000,c.bytes),(0x1280,w.bytes)]
    if callbacks:
        t=Code(0x13c0);t.emit('83 fa 03');invalid=t.jump('0f 87')
        t.rip('48 8d 05',0x2040);t.emit('ff 04 90 c3');t.patch(invalid);t.emit('0f 0b')
        code.append((0x13c0,t.bytes))
    data=bytearray(image('threads.exe',False,0x1000,None,[],code))
    data[0xc00:0xc00]=bytes(0x400)
    table=0x98+240
    struct.pack_into('<I',data,table+2*40+16,0x600)
    struct.pack_into('<I',data,table+2*40+8,0x600)
    for i in [3,4]:struct.pack_into('<I',data,table+i*40+20,0xc00+(i-3)*0x400+0x400)
    struct.pack_into('<II',data,0x98+120,0x3000,60 if win else 40)
    struct.pack_into('<IIIII',data,0xa00,0x3040,0,0,0x3200,0x3100)
    if win:
        struct.pack_into('<IIIII',data,0xa14,0x30a0,0,0,0x3210,0x3160)
        data[0xc10:0xc1d]=b'kernel32.dll\0'
    data[0xc00:0xc0a]=b'ntdll.dll\0';cursor=0x3220
    for i,symbol in enumerate(symbols):
        text=b'\0\0'+symbol.encode()+b'\0';raw=0xa00+cursor-0x3000;data[raw:raw+len(text)]=text
        struct.pack_into('<Q',data,0xa40+i*8,cursor);struct.pack_into('<Q',data,0xb00+i*8,cursor);cursor=(cursor+len(text)+1)&~1
    for i,symbol in enumerate(win):
        text=b'\0\0'+symbol.encode()+b'\0';raw=0xa00+cursor-0x3000;data[raw:raw+len(text)]=text
        struct.pack_into('<Q',data,0xaa0+i*8,cursor);struct.pack_into('<Q',data,0xb60+i*8,cursor);cursor=(cursor+len(text)+1)&~1
    struct.pack_into('<q',data,0x828,-100000) # A real 10ms relative sleep.
    struct.pack_into('<Q',data,0x860,17)
    data[0x8c0:0x8d0]=bytes(range(16))
    struct.pack_into('<II',data,0x98+112+9*8,0x2100,40)
    struct.pack_into('<QQQQII',data,0x900,0x140002060,0x140002068,0x140002070,0x1400021a0 if callbacks else 0,8,0)
    reloc=[0xa080,0xa100,0xa108,0xa110]
    if callbacks:
        struct.pack_into('<Q',data,0x9a0,0x1400013c0)
        reloc.extend([0xa118,0xa1a0])
    if len(reloc)%2:reloc.append(0)
    length=8+2*len(reloc)
    struct.pack_into('<II',data,0x1400,0x2000,length)
    struct.pack_into('<'+'H'*len(reloc),data,0x1408,*reloc)
    struct.pack_into('<I',data,0x98+116+5*8,length)
    assert cursor<0x3600
    return bytes(data)
