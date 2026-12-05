"""Bounded offline DIR64 data relocation; never image admission or execution.

The preferred PE/raw bytes remain immutable. Only a separate returned image is
changed, after the complete relocation set and all sites have been validated.
The compiler/loader must separately qualify code preparation and image placement.
"""
import hashlib
from pathlib import Path
import re
import struct

MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_RELOCATIONS = 4096
MAX_DIRECTORY_BYTES = 65536
PAGE = 4096
LOW_BASE, HIGH_BASE = 0x100000000, 0x1000000000
ROOT = Path(__file__).resolve().parents[2]


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _overlap(first, length, other, other_length):
    return first < other + other_length and other < first + length


def _reserved_ranges():
    source = (ROOT/'jsnow/Windows/PreparedAddressSpace.h').read_text()
    values = {name:int(value,16) for name,value in re.findall(
        r'#define JN_PREPARED_(\w+) UINT64_C\((0x[0-9a-fA-F]+)\)',source)}
    result = []
    for name in ('STACK','THREAD','HEAP','VM','GRAPHICS_OBJECT','GRAPHICS_MAP','CALLBACK'):
        _require(name+'_BASE' in values and name+'_BYTES' in values,'Missing reserved address layout')
        start, size = values[name+'_BASE'], values[name+'_BYTES']
        _require(size > 0 and start + size <= 1 << 64,'Invalid reserved address layout')
        result.append((name,start,size))
    return result


def _original_mapping(pe):
    raw = pe.raw
    _require(type(raw) is bytes and 256 <= len(raw) <= MAX_IMAGE_BYTES and raw[:2] == b'MZ',
             'Bound original small PE bytes required')
    nt = struct.unpack_from('<I',raw,0x3c)[0]
    _require(64 <= nt <= len(raw)-264 and raw[nt:nt+4] == b'PE\0\0','Invalid original PE header')
    machine,count,_,_,_,optional_bytes,characteristics = struct.unpack_from('<HHIIIHH',raw,nt+4)
    optional = nt+24
    _require(machine == 0x8664 and characteristics & 0x2000 and not characteristics & 1,
             'Relocatable AMD64 DLL required; RELOCS_STRIPPED is unsupported')
    _require(1 <= count <= 96 and optional_bytes >= 240 and
             optional + optional_bytes + count*40 <= len(raw),'Invalid original section table')
    _require(struct.unpack_from('<H',raw,optional)[0] == 0x20b,'PE32+ required')
    preferred = struct.unpack_from('<Q',raw,optional+24)[0]
    size,headers = struct.unpack_from('<II',raw,optional+56)
    _require(LOW_BASE <= preferred < HIGH_BASE and 4096 <= size <= MAX_IMAGE_BYTES and 256 <= headers <= min(size,len(raw)) and
             not preferred & (PAGE-1) and preferred+size <= 1 << 64,'Invalid preferred image extent')
    image = bytearray(size);image[:headers] = raw[:headers]
    sections = [dict(rva=0,size=headers,permissions=1)]
    raw_ranges = [(0,headers)]
    for index in range(count):
        at = optional+optional_bytes+index*40
        virtual,rva,disk_bytes,disk = struct.unpack_from('<IIII',raw,at+8)
        flags = struct.unpack_from('<I',raw,at+36)[0]
        extent = max(virtual,disk_bytes)
        permissions = (1 if flags & 0x40000000 else 0) | (2 if flags & 0x80000000 else 0) | (4 if flags & 0x20000000 else 0)
        _require(extent and rva <= size and extent <= size-rva and disk <= len(raw) and disk_bytes <= len(raw)-disk,
                 'Invalid preferred section extent')
        _require(permissions & 6 != 6 and not any(_overlap(rva,extent,s['rva'],s['size']) for s in sections),
                 'Overlapping or writable executable section')
        _require(not disk_bytes or not any(_overlap(disk,disk_bytes,a,b-a) for a,b in raw_ranges),
                 'Overlapping original section file bytes')
        sections.append(dict(rva=rva,size=extent,permissions=permissions))
        image[rva:rva+disk_bytes] = raw[disk:disk+disk_bytes]
        if disk_bytes:raw_ranges.append((disk,disk+disk_bytes))
    _require(pe.base == preferred and pe.sections == sections and pe.image == image,
             'Parsed PE differs from its complete original preferred mapping')
    directories = struct.unpack_from('<I',raw,optional+108)[0]
    _require(directories <= 16 and 112+directories*8 <= optional_bytes,'Invalid original data directories')
    expected = {}
    for index in range(directories):
        rva,length = struct.unpack_from('<II',raw,optional+112+index*8)
        if (rva or length) and index != 4:expected[index] = (rva,length)
    _require(pe.directories == expected,'Changed parsed data directory metadata')
    return image,preferred,headers


def _load_config_fields(pe):
    """Return only the six documented, already parsed VA-bearing fields."""
    if 10 not in pe.directories:
        _require(pe.load_configuration is None,'Load configuration has no original directory')
        return {}
    start,extent = pe.directories[10]
    config = pe.load_configuration
    _require(isinstance(config,dict),'Known parsed load configuration required')
    size = struct.unpack('<I',pe.read(start,4))[0]
    _require(96 <= size <= min(extent,320) and config['bytes'] == size,'Changed load configuration size')
    data = pe.read(start,size)
    value = lambda offset:struct.unpack_from('<Q',data,offset)[0]
    cookie = value(88)
    _require(config['securityCookie'] == cookie and config['nativeTargetValidation'] is True,
             'Changed parsed security cookie metadata')
    flags = struct.unpack_from('<I',data,144)[0] if size >= 148 else 0
    _require(config['guardFlags'] == flags and not flags & 0x00800000,'XFG-enabled/changed load configuration is unsupported')
    allowed = {start+88:cookie} if cookie else {}
    guards = []
    if size >= 148:
        for offset in (112,120):
            cell = value(offset)
            if cell:
                target = struct.unpack('<Q',pe.read(cell-pe.base,8))[0]
                pe.read(target-pe.base,1,5)
                guards.append(dict(cell=cell,target=target));allowed[start+offset] = cell
    _require(config['guardPointers'] == guards,'Changed classic guard metadata')
    xfg = config.get('xfgFallbackMetadata')
    fields = ((280,'GuardXFGCheckFunctionPointer'),(288,'GuardXFGDispatchFunctionPointer'),
              (296,'GuardXFGTableDispatchFunctionPointer'))
    active = [(offset,name,value(offset)) for offset,name in fields if size >= offset+8 and value(offset)]
    if active:
        _require(isinstance(xfg,dict) and xfg.get('postParseAliasesValidated') is True and
                 xfg.get('schema') == 'jsnow.disabled-xfg-fallback-metadata/1' and
                 xfg.get('XFGEnabled') is False and xfg['directoryRVA'] == start and
                 xfg['directoryBytes'] == extent and xfg['declaredBytes'] == size and
                 xfg['directorySHA256'] == hashlib.sha256(pe.read(start,extent)).hexdigest(),
                 'Known finalized disabled-XFG metadata required')
        expected = []
        for offset,name,cell in active:
            rva = cell-pe.base
            target = struct.unpack('<Q',pe.read(rva,8))[0]
            pe.read(target-pe.base,1,5)
            expected.append(dict(field=name,fieldOffset=offset,cell=cell,cellRVA=rva,target=target,
                targetRVA=target-pe.base,initialCellHex=pe.read(rva,8).hex()))
            allowed[start+offset] = cell
        _require(xfg['pointers'] == expected,'Changed parsed XFG fallback fields/cells')
    return allowed


def _unwind_ranges(pe):
    if 3 not in pe.directories:return []
    start,size = pe.directories[3]
    _require(size % 12 == 0 and size <= 1024*12,'Invalid bounded unwind directory')
    seen = set();result = []
    def visit(rva,active):
        _require(rva not in active and len(active) < 32 and not rva & 3,'Invalid chained unwind metadata')
        if rva in seen:return
        _require(len(seen) < 32768,'Overlarge unwind metadata graph')
        header = pe.read(rva,4);version,flags = header[0]&7,header[0]>>3
        _require(version == 1 or (version == 2 and getattr(pe,'preserve_v2_unwind_metadata',False)),
                 'Unknown unwind metadata version')
        _require(not flags & ~7 and not (flags & 4 and flags & 3),'Invalid unwind metadata flags')
        extent = (4+header[2]*2+3)&~3
        if flags & 4:
            begin,end,child = struct.unpack('<III',pe.read(rva+extent,12))
            _require(end > begin,'Invalid chained function extent')
            pe.read(begin,end-begin,5);visit(child,active|{rva});extent += 12
        elif flags:extent += 4
        pe.read(rva,extent);result.append((rva,rva+extent));seen.add(rva)
    for offset in range(0,size,12):
        _,_,unwind = struct.unpack('<III',pe.read(start+offset,12));visit(unwind,set())
    return result


def relocate_data_pointers(pe, load_base):
    """Return ``(new_bytearray, metadata)`` for an explicit nonzero placement.

    Only small parsed DLLs without TLS/delay imports are supported. No original
    bytes, preferred headers, roots or parsed metadata objects are mutated.
    Other image placements and runtime descriptor admission remain caller work.
    """
    _require(type(load_base) is int and LOW_BASE <= load_base < HIGH_BASE and not load_base & (PAGE-1),
             'Explicit page-aligned fixed DLL load base in [4GiB,64GiB) required')
    _require(pe.is_dll is True and pe.backend_imports is True and pe.large_image is False and
             isinstance(pe.exports,dict) and pe.exports.get('entries'),'Parsed small exported DLL required')
    _require(9 not in pe.directories and 13 not in pe.directories and not getattr(pe,'delay_imports',None) and
             not any(pe.tls[name] for name in ('bytes','zeros','indexRVA','callbacks','callbackRVA')),
             'TLS and delay imports are outside the data relocation subset')
    source,preferred,headers = _original_mapping(pe)
    mapped_bytes = (len(source)+PAGE-1)&~(PAGE-1)
    _require(load_base != preferred and load_base+mapped_bytes <= HIGH_BASE,
             'Nonzero bounded fixed relocation delta required')
    _require(preferred+mapped_bytes <= 1 << 64 and not _overlap(load_base,mapped_bytes,preferred,mapped_bytes),
             'Preferred and relocated image spans must be disjoint')
    for _,base,length in _reserved_ranges():
        _require(not _overlap(load_base,mapped_bytes,base,length),'Relocated image overlaps a runtime reservation')
    _require(5 in pe.directories,'Nonzero placement requires a relocation directory')
    start,size = pe.directories[5]
    _require(8 <= size <= MAX_DIRECTORY_BYTES,'Bounded nonempty relocation directory required')
    directory = pe.read(start,size)
    sites = [];offset = 0
    while offset < size:
        _require(size-offset >= 8 and offset % 4 == 0,'Truncated/misaligned relocation block')
        page,extent = struct.unpack_from('<II',directory,offset)
        _require(not page & (PAGE-1) and extent >= 8 and not extent & 3 and extent <= size-offset,
                 'Invalid relocation block extent/page')
        for entry in range(8,extent,2):
            value = struct.unpack_from('<H',directory,offset+entry)[0]
            kind = value>>12
            if kind == 0:continue
            _require(kind == 10 and len(sites) < MAX_RELOCATIONS,'Only at most4096 DIR64 cells are supported')
            sites.append(page+(value&4095))
        offset += extent
    ordered = sorted(sites)
    _require(ordered,'At least one DIR64 record is required')
    _require(all(b-a >= 8 for a,b in zip(ordered,ordered[1:])),'Duplicate/overlapping DIR64 sites')
    _require(type(pe.relocations) is list and sorted(pe.relocations) == ordered,'Parsed relocation set differs from its complete original table')
    allowed_config = _load_config_fields(pe)
    forbidden = [(rva,rva+length) for index,(rva,length) in pe.directories.items() if index != 10]
    forbidden += list(pe.import_data_ranges)+list(pe.export_data_ranges)+_unwind_ranges(pe)
    forbidden += [(slot,slot+8) for slot in pe.imports]
    records = []
    for rva in ordered:
        _require(rva >= headers and any(s['permissions']&1 and not s['permissions']&4 and
                 s['rva'] <= rva and rva+8 <= s['rva']+s['size'] for s in pe.sections),
                 'DIR64 site must be wholly readable non-executable section data')
        first_page,last_page = rva&~(PAGE-1),(rva+7)&~(PAGE-1)
        _require(not any(s['permissions']&4 and _overlap(first_page,last_page-first_page+PAGE,s['rva'],s['size'])
                         for s in pe.sections),'DIR64 site shares an executable page')
        _require(not any(_overlap(rva,8,a,b-a) for a,b in forbidden),'DIR64 site aliases protected metadata/import data')
        if 10 in pe.directories:
            config_start,config_size = pe.directories[10]
            if _overlap(rva,8,config_start,config_size):
                _require(rva in allowed_config,'DIR64 load-config site is not a supported exact VA field')
        before = struct.unpack('<Q',pe.read(rva,8))[0]
        _require(preferred <= before < preferred+len(source),'Original DIR64 pointer is outside the preferred image')
        pe.read(before-preferred,1)
        if rva in allowed_config:
            _require(before == allowed_config[rva],'Changed parsed load-config VA field')
        after = load_base+(before-preferred)
        _require(0 <= after < 1 << 64,'Relocated DIR64 value overflows UINT64')
        records.append(dict(rva=rva,before=before,after=after))
    # All rejection paths above are read-only. Commit only to this private copy.
    result = bytearray(source)
    for record in records:struct.pack_into('<Q',result,record['rva'],record['after'])
    return result,dict(schema='jsnow.offline-data-dir64-relocation/1',preferredBase=preferred,
        loadBase=load_base,delta=load_base-preferred,imageBytes=len(source),mappedImageBytes=mapped_bytes,
        records=records,maximumRelocations=MAX_RELOCATIONS,maximumRelocationDirectoryBytes=MAX_DIRECTORY_BYTES,
        originalSHA256=hashlib.sha256(pe.raw).hexdigest(),preferredImageSHA256=hashlib.sha256(source).hexdigest(),
        relocatedImageSHA256=hashlib.sha256(result).hexdigest(),
        relocationDirectorySHA256=hashlib.sha256(directory).hexdigest(),
        originalHeaderBytesPreserved=result[:headers] == source[:headers],
        originalPEUnchanged=True,otherImagePlacementsValidated=False,
        runtimeAdmissionImplemented=False,codeExecuted=False)
