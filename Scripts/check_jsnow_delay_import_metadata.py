#!/usr/bin/env python3
"""Pure owned-PE qualification of opt-in delay metadata, never DLL execution."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
SOURCES = ['Scripts/check_jsnow_delay_import_metadata.py',
    'Scripts/generate_aot_block_replay.py', 'jsnow/Windows/PreparedAddressSpace.h',
    *['jsnow/Compiler/' + name for name in ('PreparePE.py', 'PEDelayImports.py',
        'CompileBlocks.py', 'PrepareInstructions.py', 'PrepareVectorInstructions.py',
        'PrepareFloatingInstructions.py', 'PEMetadata.py', 'PEImageStorage.py',
        'PartitionPrepared.py', 'PreparedUnits.py')]]
BASE_ADDRESS = 0x180000000
DIRECTORY, LIBRARY, INT, IAT = 0x2300, 0x2400, 0x2440, 0x2480
BIAT, UIAT, HINT_NAME, MODULE = 0x24c0, 0x24e0, 0x2500, 0x3f00
DATA_RVA, DATA_OFFSET, DATA_RAW_BYTES = 0x2000, 0x400, 0x1800


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rva_offset(rva):
    if 0x1000 <= rva < 0x1200:
        return 0x200 + rva - 0x1000
    if DATA_RVA <= rva < DATA_RVA + DATA_RAW_BYTES:
        return DATA_OFFSET + rva - DATA_RVA
    raise ValueError('Owned fixture RVA is not backed by initialized file bytes')


def owned_pe(*, delay=True, unload=True, virtual_handle=True):
    """Construct PE32+ bytes independently of the production PE parser."""
    raw = bytearray(DATA_OFFSET + DATA_RAW_BYTES)
    raw[:2] = b'MZ'; struct.pack_into('<I', raw, 0x3c, 0x80)
    raw[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<HHIIIHH', raw, 0x84, 0x8664, 2, 0, 0, 0, 240, 0x2022)
    optional = 0x98
    struct.pack_into('<H', raw, optional, 0x20b)
    struct.pack_into('<I', raw, optional + 16, 0x1000)
    struct.pack_into('<Q', raw, optional + 24, BASE_ADDRESS)
    struct.pack_into('<II', raw, optional + 32, 0x1000, 0x200)
    struct.pack_into('<II', raw, optional + 56, 0x4000, 0x200)
    struct.pack_into('<I', raw, optional + 108, 16)
    for index, (name, virtual, rva, size, offset, flags) in enumerate((
        (b'.text', 0x200, 0x1000, 0x200, 0x200, 0x60000020),
        (b'.data', 0x2000, DATA_RVA, DATA_RAW_BYTES, DATA_OFFSET, 0xc0000040))):
        section = optional + 240 + index * 40
        raw[section:section+8] = name.ljust(8, b'\0')
        struct.pack_into('<IIII', raw, section+8, virtual, rva, size, offset)
        struct.pack_into('<I', raw, section+36, flags)

    def put(rva, data):
        offset = rva_offset(rva); raw[offset:offset+len(data)] = data
    def pack(rva, fmt, *values):
        put(rva, struct.pack(fmt, *values))
    for address in (0x1000, 0x1010, 0x1020):
        put(address, b'\xc3')
    # An ordinary static import remains a distinct, untouched import.
    struct.pack_into('<II', raw, optional + 112 + 8, 0x2000, 40)
    pack(0x2000, '<5I', 0x2080, 0, 0, 0x2050, 0x20a0)
    put(0x2050, b'KERNEL32.dll\0')
    pack(0x2080, '<QQ', 0x20c0, 0); pack(0x20a0, '<QQ', 0x20c0, 0)
    put(0x20c0, b'\0\0ExitProcess\0')
    # One real-format code export, without executing any instruction.
    struct.pack_into('<II', raw, optional + 112, 0x2100, 0x100)
    pack(0x2100, '<IIHHIIIIIII', 0, 0, 0, 0, 0x2140, 1, 1, 1, 0x2160, 0x2170, 0x2180)
    put(0x2140, b'owned-delay.dll\0'); pack(0x2160, '<I', 0x1000)
    pack(0x2170, '<I', 0x2190); pack(0x2180, '<H', 0)
    put(0x2190, b'OwnedDelayEntry\0')
    if delay:
        struct.pack_into('<II', raw, optional + 112 + 13*8, DIRECTORY, 64)
        pack(DIRECTORY, '<8I', 1, LIBRARY, MODULE if virtual_handle else 0x2540,
             IAT, INT, BIAT, UIAT if unload else 0, 0)
        put(LIBRARY, b'owned-service.dll\0')
        pack(INT, '<QQQ', HINT_NAME, (1 << 63) | 7, 0)
        pointers = (BASE_ADDRESS + 0x1010, BASE_ADDRESS + 0x1020, 0)
        pack(IAT, '<QQQ', *pointers)
        # These opaque bound values deliberately do not point inside this PE.
        pack(BIAT, '<QQQ', 0x7fff12345678, 0xfedcba9876543210, 0)
        pack(UIAT, '<QQQ', *pointers)
        put(HINT_NAME, b'\x34\x12OwnedProc\0')
    return bytes(raw)


def symbol_limit_pe(last_count):
    """Seventeen descriptors exercise the independent total-symbol bound."""
    raw=bytearray(owned_pe())
    raw.extend(bytes(0x20400-len(raw)))
    struct.pack_into('<I',raw,0x98+56,0x22000)
    # Grow only the owned data section's initialized and virtual extents.
    struct.pack_into('<IIII',raw,0x98+240+40+8,0x20000,DATA_RVA,0x20000,DATA_OFFSET)
    directory=0x3000
    struct.pack_into('<II',raw,0x98+112+13*8,directory,18*32)
    cursor=0
    for index,count in enumerate([255]*16+[last_count]):
        name,handle=0x4000+index*8,0x4200+index*8
        names,addresses=0x5000+cursor*8,0x15000+cursor*8
        offset=lambda rva:DATA_OFFSET+rva-DATA_RVA
        struct.pack_into('<8I',raw,offset(directory)+index*32,1,name,handle,addresses,names,0,0,0)
        raw[offset(name):offset(name)+8]=('d%02d.dll'%index).encode()+b'\0'
        struct.pack_into('<Q',raw,offset(handle),0)
        for number in range(count):
            struct.pack_into('<Q',raw,offset(names)+number*8,(1<<63)|7)
            struct.pack_into('<Q',raw,offset(addresses)+number*8,BASE_ADDRESS+0x1010)
        struct.pack_into('<Q',raw,offset(names)+count*8,0)
        struct.pack_into('<Q',raw,offset(addresses)+count*8,0)
        cursor+=count+1
    return bytes(raw)


def rx_metadata_pe():
    """Put read-only delay metadata in RX, preserving RW IAT/handle state."""
    raw=bytearray(owned_pe())
    struct.pack_into('<II',raw,0x98+112+13*8,0x1080,64)
    struct.pack_into('<8I',raw,rva_offset(0x1080),1,0x10c0,MODULE,IAT,0x10d8,BIAT,UIAT,0)
    raw[rva_offset(0x10c0):rva_offset(0x10c0)+18]=b'owned-service.dll\0'
    struct.pack_into('<QQQ',raw,rva_offset(0x10d8),0x10f0,(1<<63)|7,0)
    raw[rva_offset(0x10f0):rva_offset(0x10f0)+12]=b'\x34\x12OwnedProc\0'
    return bytes(raw)


def chained_unwind_pe(*, delay=False, nodes=None, cached_prefix=False):
    """Owned structural x64 unwind data; no exception handling is performed."""
    raw=bytearray(owned_pe(delay=delay))
    if nodes is None:
        # Primary RUNTIME_FUNCTION followed by its chained fragment. Both have
        # zero frame/allocation fields and empty unwind-code arrays.
        struct.pack_into('<II',raw,0x98+112+3*8,0x2600,24)
        struct.pack_into('<III',raw,rva_offset(0x2600),0x1000,0x1001,0x2700)
        struct.pack_into('<III',raw,rva_offset(0x260c),0x1010,0x1011,0x2720)
        raw[rva_offset(0x2700):rva_offset(0x2700)+4]=b'\x01\0\0\0'
        raw[rva_offset(0x2720):rva_offset(0x2720)+4]=b'\x21\0\0\0'
        struct.pack_into('<III',raw,rva_offset(0x2724),0x1000,0x1001,0x2700)
    else:
        # Synthetic metadata graphs exercise recursive depth, independently of
        # instruction discovery or unwind-opcode execution.
        struct.pack_into('<II',raw,0x98+112+3*8,0x2600,24 if cached_prefix else 12)
        struct.pack_into('<III',raw,rva_offset(0x2600),0x1000,0x1001,0x2800)
        for index in range(nodes):
            address=0x2800+index*16
            raw[rva_offset(address):rva_offset(address)+4]=bytes([0x21 if index+1<nodes else 1,0,0,0])
            if index+1<nodes:
                struct.pack_into('<III',raw,rva_offset(address+4),0x1000,0x1001,address+16)
        if cached_prefix:
            prefix=0x2800+nodes*16
            struct.pack_into('<III',raw,rva_offset(0x260c),0x1010,0x1011,prefix)
            raw[rva_offset(prefix):rva_offset(prefix)+4]=b'\x21\0\0\0'
            struct.pack_into('<III',raw,rva_offset(prefix+4),0x1000,0x1001,0x2800)
    return bytes(raw)


def unwind_function_limit_pe(count):
    """Construct sorted, disjoint one-byte owned RET function extents."""
    old=owned_pe(delay=False)
    raw=bytearray(0x6200)
    raw[:0x200]=old[:0x200]
    raw[0x200:0x200+count]=b'\xc3'*count
    raw[0x1200:0x1200+DATA_RAW_BYTES]=old[DATA_OFFSET:]
    struct.pack_into('<I',raw,0x98+56,0x7000)
    struct.pack_into('<IIII',raw,0x98+240+8,0x1000,0x1000,0x1000,0x200)
    struct.pack_into('<IIII',raw,0x98+240+40+8,0x5000,DATA_RVA,0x5000,0x1200)
    struct.pack_into('<II',raw,0x98+112+3*8,0x3000,count*12)
    data_offset=lambda rva:0x1200+rva-DATA_RVA
    raw[data_offset(0x2700):data_offset(0x2700)+4]=b'\x01\0\0\0'
    for index in range(count):
        struct.pack_into('<III',raw,data_offset(0x3000)+index*12,0x1000+index,0x1001+index,0x2700)
    return bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if output.parent != BASE.resolve() or output.exists():
        raise ValueError('Fresh direct child of the bounded intake Reports directory required')
    before_sources = {name: sha(ROOT/name) for name in SOURCES}
    output.mkdir()
    report = dict(schema='jsnow.delay-import-metadata-qualification/1', status='INCOMPLETE',
        sourceSHA256=before_sources, checks=[], rejectedControls=[],
        ownedPEOnly=True, decoderExecuted=False, compilerExecuted=False,
        originalGameExecuted=False, originalDLLExecuted=False, phoneUsed=False,
        runtimeChanged=False, runtimeDelayLoadingImplemented=False,
        actualMiddlewarePrepared=False, gameplayQualified=False,
        positivePreparationPerformed=False, instructionEffectsQualified=False)
    try:
        sys.path.insert(0, str(ROOT/'jsnow/Compiler'))
        import PreparePE as production
        from PEDelayImports import delay_import_metadata

        def check(label, condition):
            if not condition:
                raise AssertionError(label)
            report['checks'].append(label)
        def rejects(label, action):
            try:
                action()
            except (ValueError, UnicodeError, struct.error):
                report['rejectedControls'].append(label)
            else:
                raise AssertionError('Invalid metadata accepted: ' + label)
        def parse(raw, **kwargs):
            return production.PE(raw, backend_imports=True, allow_exports=True,
                preserve_delay_import_metadata=True, **kwargs)
        raw = owned_pe(); (output/'owned-delay.dll').write_bytes(raw)
        pe = parse(raw)
        metadata, ranges = delay_import_metadata(pe)
        # The integrated PE already protects these ranges. Calling the pure
        # parser again must still work because it performs only data reads.
        check('production-PE-uses-exact-parser-result', pe.delay_imports == metadata and pe.delay_import_data_ranges == ranges)
        check('named-and-ordinal-symbols', metadata['descriptors'][0]['symbols'] == [dict(name='OwnedProc', hint=0x1234), dict(ordinal=7)])
        check('original-in-image-thunks-retained', metadata['descriptors'][0]['initialThunkVAs'] == [BASE_ADDRESS+0x1010, BASE_ADDRESS+0x1020])
        check('opaque-external-bound-addresses-retained', metadata['descriptors'][0]['optionalTableSHA256']['bound-table'] ==
              hashlib.sha256(struct.pack('<QQQ',0x7fff12345678,0xfedcba9876543210,0)).hexdigest())
        check('mapped-virtual-zero-fill-module-handle', pe.read(MODULE,8,3) == bytes(8) and MODULE >= DATA_RVA+DATA_RAW_BYTES)
        expected_image=bytearray(0x4000)
        expected_image[:0x200]=raw[:0x200]
        expected_image[0x1000:0x1200]=raw[0x200:0x400]
        expected_image[DATA_RVA:DATA_RVA+DATA_RAW_BYTES]=raw[DATA_OFFSET:]
        check('raw-and-entire-mapped-image-preserved',pe.raw==raw and pe.image==expected_image)
        old_imports = deepcopy(pe.imports); old_image = bytes(pe.image); old_roots = set(pe.code_roots)
        old_metadata, old_ranges = deepcopy(metadata), list(ranges)
        delay_import_metadata(pe)
        check('repeat-parser-has-no-image-import-root-or-metadata-effects',
            pe.imports == old_imports and bytes(pe.image) == old_image and pe.code_roots == old_roots and pe.delay_imports == old_metadata and pe.delay_import_data_ranges == old_ranges)
        check('ordinary-imports-exclude-delay-slots', list(pe.imports) == [0x20a0] and pe.imports[0x20a0]['name'] == 'ExitProcess')
        check('runtime-resolution-and-code-admission-false', metadata['runtimeResolutionImplemented'] is False and metadata['thunkCodeAdmitted'] is False)
        check('protected-ranges-sorted-and-disjoint', ranges == sorted(ranges) and all(a[1] <= b[0] for a,b in zip(ranges,ranges[1:])))
        for first,last in ranges:
            rejects('integrated-protected-data-execute-'+hex(first), lambda first=first: pe.read(first,1,5))
        rx_raw=rx_metadata_pe();rx=parse(rx_raw)
        without_directory=bytearray(rx_raw)
        struct.pack_into('<II',without_directory,0x98+112+13*8,0,0)
        permissions_only=production.PE(bytes(without_directory),True,allow_exports=True)
        rx_ranges=[(a,b) for a,b in rx.delay_import_data_ranges if 0x1000<=a<0x1200]
        check('four-RX-metadata-ranges-have-executable-section-permissions',len(rx_ranges)==4 and
            all(permissions_only.read(a,b-a,5)==rx.read(a,b-a) for a,b in rx_ranges))
        for a,b in rx_ranges:
            rejects('RX-metadata-instruction-fetch-rejected-'+hex(a),lambda a=a:rx.read(a,1,5))
        check('RX-preceding-byte-was-executable',permissions_only.read(0x107f,2,5)==rx.read(0x107f,2))
        rejects('instruction-span-crossing-RX-metadata-rejected',lambda:rx.read(0x107f,2,5))
        check('actual-owned-code-and-thunks-remain-executable',all(rx.read(at,1,5)==b'\xc3' for at in (0x1000,0x1010,0x1020)))
        changed=bytearray(rx_raw);struct.pack_into('<I',changed,rva_offset(0x2160),0x1080)
        rejects('integrated-exported-code-aliases-RX-delay-metadata',lambda:parse(bytes(changed)))
        changed=bytearray(rx_raw)
        struct.pack_into('<II',changed,0x98+112+9*8,0x2560,40)
        struct.pack_into('<QQQQII',changed,rva_offset(0x2560),BASE_ADDRESS+0x25d0,BASE_ADDRESS+0x25d0,BASE_ADDRESS+0x25a0,BASE_ADDRESS+0x25b0,0,0)
        struct.pack_into('<QQ',changed,rva_offset(0x25b0),BASE_ADDRESS+0x1080,0)
        rejects('integrated-TLS-callback-aliases-RX-delay-metadata',lambda:parse(bytes(changed)))
        for label, candidate in (('without-optional-unload',owned_pe(unload=False)),
                                  ('initialized-module-handle',owned_pe(virtual_handle=False))):
            other = parse(candidate)
            check(label, other.delay_imports['symbolCount'] == 2 and other.raw == candidate)
        # Exactly 256 thunk slots means at most 255 symbols plus the NUL.
        changed=bytearray(raw)
        struct.pack_into('<8I',changed,rva_offset(DIRECTORY),1,LIBRARY,MODULE,0x2e00,0x2600,0,0,0)
        for index in range(255):
            struct.pack_into('<Q',changed,rva_offset(0x2600)+index*8,(1<<63)|7)
            struct.pack_into('<Q',changed,rva_offset(0x2e00)+index*8,BASE_ADDRESS+0x1010)
        struct.pack_into('<Q',changed,rva_offset(0x2600)+255*8,0)
        struct.pack_into('<Q',changed,rva_offset(0x2e00)+255*8,0)
        check('255-symbols-and-terminal-slot-accepted',parse(bytes(changed)).delay_imports['symbolCount']==255)
        struct.pack_into('<Q',changed,rva_offset(0x2600)+255*8,(1<<63)|7)
        rejects('256-symbols-without-bounded-terminal-slot',lambda:parse(bytes(changed)))
        # The descriptor bound also counts its terminator, admitting 31 DLLs.
        changed=bytearray(raw)
        struct.pack_into('<II',changed,0x98+112+13*8,DIRECTORY,32*32)
        changed[rva_offset(DIRECTORY):rva_offset(DIRECTORY)+32*32]=bytes(32*32)
        for index in range(31):
            name, handle, names, addresses=0x2700+index*8,0x2800+index*8,0x2900+index*16,0x2b00+index*16
            struct.pack_into('<8I',changed,rva_offset(DIRECTORY)+index*32,1,name,handle,addresses,names,0,0,0)
            changed[rva_offset(name):rva_offset(name)+8]=('d%02d.dll'%index).encode()+b'\0'
            struct.pack_into('<Q',changed,rva_offset(handle),0)
            struct.pack_into('<QQ',changed,rva_offset(names),(1<<63)|7,0)
            struct.pack_into('<QQ',changed,rva_offset(addresses),BASE_ADDRESS+0x1010,0)
        check('31-descriptors-and-terminal-slot-accepted',len(parse(bytes(changed)).delay_imports['descriptors'])==31)
        index=31
        name,handle,names,addresses=0x27f8,0x28f8,0x2af0,0x2cf0
        struct.pack_into('<8I',changed,rva_offset(DIRECTORY)+index*32,1,name,handle,addresses,names,0,0,0)
        changed[rva_offset(name):rva_offset(name)+8]=b'd31.dll\0'
        struct.pack_into('<Q',changed,rva_offset(handle),0)
        struct.pack_into('<QQ',changed,rva_offset(names),(1<<63)|7,0)
        struct.pack_into('<QQ',changed,rva_offset(addresses),BASE_ADDRESS+0x1010,0)
        rejects('32-valid-descriptors-leave-no-terminal-slot',lambda:parse(bytes(changed)))
        check('4096-total-symbols-accepted',parse(symbol_limit_pe(16)).delay_imports['symbolCount']==4096)
        rejects('4097-total-symbols-rejected',lambda:parse(symbol_limit_pe(17)))
        changed=bytearray(raw)
        changed[rva_offset(HINT_NAME+2):rva_offset(HINT_NAME+2)+128]=b'A'*127+b'\0'
        check('127-byte-symbol-plus-NUL-accepted',parse(bytes(changed)).delay_imports['descriptors'][0]['symbols'][0]['name']=='A'*127)
        plain = owned_pe(delay=False)
        default = production.PE(plain,backend_imports=True,allow_exports=True)
        opted = parse(plain)
        check('no-directory-means-no-metadata', delay_import_metadata(default) == (None,[]) and opted.delay_imports is None and opted.delay_import_data_ranges == [])
        check('default-no-delay-image-and-imports-unchanged', default.raw == opted.raw == plain and default.image == opted.image and default.imports == opted.imports and default.code_roots == opted.code_roots)
        rejects('directory13-default-rejected', lambda: production.PE(raw,True,allow_exports=True))
        for value in (None,0,1,'true',[]):
            rejects('strict-PE-boolean-'+repr(value),lambda value=value: production.PE(raw,True,allow_exports=True,preserve_delay_import_metadata=value))
        rejects('PE-requires-backend-imports',lambda:production.PE(raw,allow_exports=True,preserve_delay_import_metadata=True))
        rejects('PE-requires-export-profile',lambda:production.PE(raw,True,preserve_delay_import_metadata=True))
        rejects('PE-rejects-large-profile',lambda:production.PE(raw,True,True,True,preserve_delay_import_metadata=True))
        executable = bytearray(raw);struct.pack_into('<H',executable,0x84+18,0x22)
        rejects('PE-requires-DLL',lambda:parse(bytes(executable)))

        def mutation(label, rva, fmt, value):
            changed = bytearray(raw);struct.pack_into(fmt,changed,rva_offset(rva),value)
            rejects(label,lambda:parse(bytes(changed)))
        for label,field,value in (
            ('VA-descriptor',0,0),('reserved-attributes',0,3),
            ('missing-library',4,0),('missing-module',8,0),('missing-IAT',12,0),('missing-INT',16,0),
            ('unaligned-module',8,MODULE+1),('unmapped-module',8,0x5000),
            ('unmapped-IAT',12,0x4000),('unmapped-INT',16,0x4000),('unmapped-BIAT',20,0x4000),('unmapped-UIAT',24,0x4000),
            ('IAT-INT-alias',12,INT),('BIAT-IAT-alias',20,IAT),('UIAT-BIAT-alias',24,BIAT),
            ('library-directory-alias',4,DIRECTORY),('module-static-IAT-alias',8,0x20a0),
            ('INT-static-IAT-alias',16,0x20a0),('delay-export-directory-alias',12,0x2100)):
            mutation(label,DIRECTORY+field,'<I',value)
        changed=bytearray(owned_pe(virtual_handle=False));struct.pack_into('<Q',changed,rva_offset(0x2540),1)
        rejects('nonzero-module-handle',lambda:parse(bytes(changed)))
        for label,value in (('zero-ordinal',1<<63),('reserved-ordinal-bits',(1<<63)|(1<<16)|7),
                            ('non-RVA-named-thunk',1<<40),('empty-name-table',0)):
            mutation(label,INT,'<Q',value)
        mutation('IAT-terminator',IAT+16,'<Q',1)
        mutation('BIAT-terminator',BIAT+16,'<Q',1)
        mutation('UIAT-terminator',UIAT+16,'<Q',1)
        mutation('unload-not-copy-of-original',UIAT,'<Q',BASE_ADDRESS+0x1020)
        mutation('outside-image-thunk',IAT,'<Q',0x7fff00000000)
        mutation('nonexecutable-thunk',IAT,'<Q',BASE_ADDRESS+LIBRARY)
        mutation('null-initial-thunk',IAT,'<Q',0)
        mutation('name-aliases-library',INT,'<Q',LIBRARY-2)
        mutation('name-aliases-static-IAT',INT,'<Q',0x20a0)
        for label,rva,value in (('empty-library',LIBRARY,b'\0'),('invalid-library',LIBRARY,b'../bad.dll\0'),
            ('nonascii-library',LIBRARY,b'\xff\0'),('empty-symbol',HINT_NAME+2,b'\0'),
            ('nonascii-symbol',HINT_NAME+2,b'\xff\0'),('unterminated-symbol',HINT_NAME+2,b'A'*128),
            ('unterminated-library',LIBRARY,b'A'*128)):
            changed=bytearray(raw);offset=rva_offset(rva);changed[offset:offset+len(value)]=value
            rejects(label,lambda changed=changed:parse(bytes(changed)))
        for label,start,size in (('short-directory',DIRECTORY,32),('unaligned-directory-size',DIRECTORY,63),
                                ('overlarge-directory',DIRECTORY,1056),('unmapped-directory',0x4000,64)):
            changed=bytearray(raw);struct.pack_into('<II',changed,0x98+112+13*8,start,size)
            rejects(label,lambda changed=changed:parse(bytes(changed)))
        changed=bytearray(raw);changed[rva_offset(DIRECTORY)+32:rva_offset(DIRECTORY)+64]=bytes([1])*32
        rejects('missing-descriptor-terminator',lambda:parse(bytes(changed)))
        changed=bytearray(raw);changed[rva_offset(DIRECTORY):rva_offset(DIRECTORY)+64]=bytes(64)
        rejects('empty-present-descriptor-set',lambda:parse(bytes(changed)))
        changed=bytearray(raw);struct.pack_into('<II',changed,0x98+112+13*8,DIRECTORY,96)
        changed[rva_offset(DIRECTORY)+64]=1
        rejects('nonzero-after-descriptor-terminator',lambda:parse(bytes(changed)))
        # A second complete descriptor may not reuse the first library/tables.
        changed=bytearray(raw);struct.pack_into('<II',changed,0x98+112+13*8,DIRECTORY,96)
        changed[rva_offset(DIRECTORY)+32:rva_offset(DIRECTORY)+64]=raw[rva_offset(DIRECTORY):rva_offset(DIRECTORY)+32]
        rejects('duplicate-descriptor-library',lambda:parse(bytes(changed)))
        bad=deepcopy(pe);struct.pack_into('<Q',bad.image,UIAT,BASE_ADDRESS+0x1020)
        prior_state=(bytes(bad.image),bad.raw,deepcopy(bad.imports),set(bad.code_roots),deepcopy(bad.delay_imports),list(bad.delay_import_data_ranges))
        rejects('late-unload-copy-rejection',lambda:delay_import_metadata(bad))
        check('late-failure-preserves-entire-parser-input-state',prior_state==
            (bytes(bad.image),bad.raw,bad.imports,bad.code_roots,bad.delay_imports,bad.delay_import_data_ranges))
        for label,attribute in (('entry-aliases-delay-data','entry'),('export-aliases-delay-data','exports'),('TLS-callback-aliases-delay-data','tls')):
            bad=deepcopy(pe)
            if attribute=='entry':bad.entry=MODULE
            elif attribute=='exports':bad.exports['entries'][0]['rva']=MODULE
            else:bad.tls['callbacks']=[BASE_ADDRESS+MODULE]
            rejects(label,lambda bad=bad:delay_import_metadata(bad))

        class NoSourceReads:
            def read_bytes(self):
                raise AssertionError('Invalid preparation option read its source')
        fresh = output/'must-not-be-created'
        # No positive decoder substitute: any attempt to decode is a failure.
        with patch.object(production,'decode_program',side_effect=AssertionError('Decoder must never run')):
            for label,opts in (
                ('prepare-requires-partial',dict(backend_imports=True,allow_exports=True)),
                ('prepare-requires-backend-imports',dict(partial=True,allow_exports=True)),
                ('prepare-requires-export-profile',dict(partial=True,backend_imports=True)),
                ('prepare-rejects-large-profile',dict(partial=True,backend_imports=True,allow_exports=True,large_image=True))):
                rejects(label,lambda opts=opts:production.prepare(NoSourceReads(),Path('unused-decoder'),fresh,preserve_delay_import_metadata=True,**opts))
            for value in (None,0,1,'true',[]):
                rejects('strict-prepare-boolean-'+repr(value),lambda value=value:production.prepare(NoSourceReads(),Path('unused-decoder'),fresh,preserve_delay_import_metadata=value))

        def chain_parse(value, **options):
            return production.PE(value,backend_imports=True,allow_exports=True,
                preserve_chained_unwind_metadata=True,**options)
        chain_raw=chained_unwind_pe()
        (output/'owned-chained-unwind.dll').write_bytes(chain_raw)
        chain=chain_parse(chain_raw)
        check('chained-metadata-independent-of-delay-option',chain.delay_imports is None and
            chain.unwind_metadata['runtimeFunctionCount']==2 and chain.unwind_metadata['validatedRecordCount']==2 and
            chain.unwind_metadata['chainedRecordCount']==1 and chain.unwind_metadata['maximumChainDepth']==32 and
            chain.unwind_metadata['maximumRuntimeFunctions']==1024 and chain.unwind_metadata['exceptionDispatchImplemented'] is False)
        expected_chain=bytearray(0x4000)
        expected_chain[:0x200]=chain_raw[:0x200]
        expected_chain[0x1000:0x1200]=chain_raw[0x200:0x400]
        expected_chain[DATA_RVA:DATA_RVA+DATA_RAW_BYTES]=chain_raw[DATA_OFFSET:]
        check('chained-raw-image-imports-and-code-roots-preserved',chain.raw==chain_raw and chain.image==expected_chain and
            chain.imports==default.imports and chain.code_roots==default.code_roots and chain.maximum_unwind_functions==1024)
        check('both-metadata-options-coexist-without-resolution',parse(chained_unwind_pe(delay=True),
            preserve_chained_unwind_metadata=True).unwind_metadata['chainedRecordCount']==1)
        check('no-unwind-directory-means-no-summary',chain_parse(plain).unwind_metadata is None)
        rejects('chained-default-rejected',lambda:production.PE(chain_raw,True,allow_exports=True))
        rejects('delay-option-does-not-admit-chain',lambda:parse(chain_raw))
        for value in (None,0,1,'true',[]):
            rejects('strict-chain-PE-boolean-'+repr(value),lambda value=value:production.PE(chain_raw,True,allow_exports=True,preserve_chained_unwind_metadata=value))
        rejects('chain-PE-requires-backend-imports',lambda:production.PE(chain_raw,allow_exports=True,preserve_chained_unwind_metadata=True))
        rejects('chain-PE-requires-export-profile',lambda:production.PE(chain_raw,True,preserve_chained_unwind_metadata=True))
        rejects('chain-PE-rejects-large-profile',lambda:production.PE(chain_raw,True,True,True,preserve_chained_unwind_metadata=True))
        changed=bytearray(chain_raw);struct.pack_into('<H',changed,0x84+18,0x22)
        rejects('chain-PE-requires-DLL',lambda:chain_parse(bytes(changed)))
        def chain_mutation(label,rva,fmt,value):
            changed=bytearray(chain_raw);struct.pack_into(fmt,changed,rva_offset(rva),value)
            rejects(label,lambda:chain_parse(bytes(changed)))
        for label,rva,fmt,value in (
            ('chain-self-cycle',0x272c,'<I',0x2720),
            ('chain-misaligned-child',0x272c,'<I',0x2701),
            ('chain-unmapped-child',0x272c,'<I',0x4000),
            ('chain-misaligned-root',0x2608,'<I',0x2701),
            ('chain-EHANDLER-forbidden',0x2720,'<B',0x29),
            ('chain-UHANDLER-forbidden',0x2720,'<B',0x31),
            ('chain-reserved-flags',0x2720,'<B',0x61),
            ('chain-unsupported-version',0x2720,'<B',0x22),
            ('chain-empty-function',0x2728,'<I',0x1000),
            ('chain-backwards-function',0x2728,'<I',0x0fff),
            ('chain-function-nonexecutable',0x2724,'<I',0x2500),
            ('chain-root-function-nonexecutable',0x2600,'<I',0x2500),
            ('chain-overlapping-pdata-extents',0x260c,'<I',0x1000)):
            chain_mutation(label,rva,fmt,value)
        # Coordinate both bounds so permission failures are not merely invalid
        # begin/end failures. The chain still points at a structurally valid row.
        changed=bytearray(chain_raw);struct.pack_into('<II',changed,rva_offset(0x2724),0x2500,0x2501)
        rejects('chain-child-range-requires-execute-permission',lambda:chain_parse(bytes(changed)))
        changed=bytearray(chain_raw);struct.pack_into('<II',changed,rva_offset(0x2600),0x2500,0x2501)
        rejects('chain-pdata-range-requires-execute-permission',lambda:chain_parse(bytes(changed)))
        changed=bytearray(chain_raw);changed.extend(bytes(0x800))
        struct.pack_into('<I',changed,0x98+240+40+16,0x2000)
        struct.pack_into('<III',changed,rva_offset(0x2724),0x1000,0x1001,0x3ffc)
        # The final header is complete and valid, but its required chained
        # RUNTIME_FUNCTION would start exactly beyond the mapped image.
        struct.pack_into('<I',changed,DATA_OFFSET+0x3ffc-DATA_RVA,0x21)
        rejects('chain-truncated-final-RUNTIME_FUNCTION',lambda:chain_parse(bytes(changed)))
        depth32=chain_parse(chained_unwind_pe(nodes=32))
        check('32-record-chain-accepted',depth32.unwind_metadata['validatedRecordCount']==32)
        rejects('33-record-chain-rejected',lambda:chain_parse(chained_unwind_pe(nodes=33)))
        rejects('cached-32-record-suffix-plus-parent-rejected',lambda:chain_parse(chained_unwind_pe(nodes=32,cached_prefix=True)))
        check('1024-runtime-functions-accepted',chain_parse(unwind_function_limit_pe(1024)).unwind_metadata['runtimeFunctionCount']==1024)
        rejects('1025-runtime-functions-rejected',lambda:chain_parse(unwind_function_limit_pe(1025)))
        rejected_copy=deepcopy(chain)
        struct.pack_into('<I',rejected_copy.image,0x272c,0x2720)
        previous_state=(bytes(rejected_copy.image),deepcopy(rejected_copy.unwind_metadata),deepcopy(rejected_copy.imports),set(rejected_copy.code_roots))
        rejects('repeat-chain-parse-cycle-rejected',rejected_copy.read_unwind_metadata)
        check('failed-chain-validation-preserves-input-and-summary',previous_state==
            (bytes(rejected_copy.image),rejected_copy.unwind_metadata,rejected_copy.imports,rejected_copy.code_roots))
        with patch.object(production,'decode_program',side_effect=AssertionError('Decoder must never run')):
            for label,opts in (
                ('chain-prepare-requires-partial',dict(backend_imports=True,allow_exports=True)),
                ('chain-prepare-requires-backend-imports',dict(partial=True,allow_exports=True)),
                ('chain-prepare-requires-export-profile',dict(partial=True,backend_imports=True)),
                ('chain-prepare-rejects-large-profile',dict(partial=True,backend_imports=True,allow_exports=True,large_image=True))):
                rejects(label,lambda opts=opts:production.prepare(NoSourceReads(),Path('unused-decoder'),fresh,preserve_chained_unwind_metadata=True,**opts))
            for value in (None,0,1,'true',[]):
                rejects('strict-chain-prepare-boolean-'+repr(value),lambda value=value:production.prepare(NoSourceReads(),Path('unused-decoder'),fresh,preserve_chained_unwind_metadata=value))
        check('precondition-rejections-create-no-output',not fresh.exists())
        for name,digest in before_sources.items():
            check('source-unchanged-'+name,sha(ROOT/name)==digest)
        stage=output/'sources'
        for name in SOURCES:
            target=stage/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        report.update(status='OWNED_DELAY_IMPORT_METADATA_DEFAULTS_BOUNDS_AND_BYTE_PRESERVATION_CHECKED_NOT_RUNTIME_LOADING',
            metadata=metadata,protectedRanges=ranges,ownedInputSHA256=hashlib.sha256(raw).hexdigest(),
            chainedUnwindMetadataChecked=True,unwindMetadata=chain.unwind_metadata,
            unwindOperationsExecuted=False,exceptionDispatchImplemented=False,
            chainedUnwindOptionIndependentOfDelayOption=True,
            unwindSpecification='https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64',
            checkCount=len(report['checks']),rejectedControlCount=len(report['rejectedControls']),
            sourceAfterSHA256={name:sha(ROOT/name) for name in SOURCES})
        if report['sourceAfterSHA256'] != before_sources:
            raise AssertionError('Source changed while qualifying metadata')
        report['artifactSHA256']={str(path.relative_to(output)):sha(path) for path in output.rglob('*') if path.is_file()}
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        (output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('status','checkCount','rejectedControlCount')}))


if __name__ == '__main__':
    main()
