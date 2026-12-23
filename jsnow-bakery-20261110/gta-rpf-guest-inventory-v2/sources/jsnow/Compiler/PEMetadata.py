"""Bounded validation of PE resources and load-configuration metadata."""
import struct


def export_metadata(pe):
    """Describe bounded exports, without resolving forwarders or data as code.

    Export names index the address table through WORD ordinals. Multiple names
    may refer to one slot; zero address slots are holes. Forwarder strings live
    inside the export directory, unlike ordinary code/data RVAs.
    """
    if 0 not in pe.directories:
        return None
    start, size = pe.directories[0]
    if size < 40:
        raise ValueError("Truncated export directory")
    fields = struct.unpack("<IIHHIIIIIII", pe.read(start, 40))
    flags, _, _, _, dll, base, count, names, addresses, pointers, ordinals = fields
    if flags or not 1 <= count <= 4096 or names > 4096 or base + count > 1 << 32:
        raise ValueError("Unsupported export flags/count/ordinal extent")
    ranges = [(start, start + size)]

    def table(rva, length):
        if not rva:
            raise ValueError("Missing export table")
        data = pe.read(rva, length)
        ranges.append((rva, rva + length))
        return data

    def string(rva, end=None):
        if not rva:
            raise ValueError("Missing export string")
        raw = bytearray()
        for index in range(512):
            if end is not None and rva + index >= end:
                break
            value = pe.read(rva + index, 1)[0]
            if not value:
                if not raw:
                    raise ValueError("Empty export string")
                ranges.append((rva, rva + index + 1))
                return raw.decode("ascii", errors="strict")
            raw.append(value)
        raise ValueError("Unterminated/overlarge export string")

    targets = struct.unpack("<" + "I" * count, table(addresses, count * 4))
    labels = [[] for _ in targets]
    if names:
        name_table = table(pointers, names * 4)
        ordinal_table = table(ordinals, names * 2)
        previous = None
        for index in range(names):
            slot = struct.unpack_from("<H", ordinal_table, index * 2)[0]
            if slot >= count:
                raise ValueError("Export ordinal outside address table")
            name = string(struct.unpack_from("<I", name_table, index * 4)[0])
            if previous is not None and name <= previous:
                raise ValueError("Unsorted/duplicate export name")
            labels[slot].append(name)
            previous = name
    records = []
    module = string(dll)
    for slot, target in enumerate(targets):
        item = {"ordinal": base + slot, "names": labels[slot], "rva": target}
        if not target:
            if labels[slot]:
                raise ValueError("Named export refers to empty slot")
            item["kind"] = "hole"
        elif start <= target < start + size:
            forwarder = string(target, start + size)
            library, dot, symbol = forwarder.rpartition(".")
            if not dot or not library or not symbol or (symbol.startswith("#") and
                    (not symbol[1:].isascii() or not symbol[1:].isdigit() or not 1 <= int(symbol[1:]) <= 65535)):
                raise ValueError("Invalid export forwarder")
            item.update(kind="forwarder", forwarder=forwarder)
        else:
            pe.read(target, 1)
            try:
                pe.read(target, 1, 5)
            except ValueError:
                item["kind"] = "data"
            else:
                item["kind"] = "code"
        records.append(item)
    # Even an RX export table/string is metadata, never an instruction root.
    for item in records:
        if item["kind"] == "code" and any(first <= item["rva"] < last for first, last in ranges):
            raise ValueError("Export code aliases export metadata")
    pe.export_data_ranges = ranges
    return {"module": module, "ordinalBase": base, "entries": records,
            "forwardersResolved": False, "dataExportsCallable": False}


def resource_metadata(pe):
    records=[]
    if 2 not in pe.directories:
        return records
    start,size=pe.directories[2]
    visited=set()

    def read(offset,length):
        if offset<0 or length>size or offset>size-length:
            raise ValueError("Resource metadata outside directory extent")
        return pe.read(start+offset,length)

    def name(value):
        if not value & 0x80000000:
            return value
        offset=value & 0x7fffffff
        length=struct.unpack("<H",read(offset,2))[0]
        if not length or length>256:
            raise ValueError("Invalid resource name extent")
        return read(offset+2,length*2).decode("utf-16-le",errors="strict")

    def directory(offset,keys):
        if offset in visited or len(visited)>=2048 or len(keys)>2:
            raise ValueError("Cyclic/overlarge resource directory")
        visited.add(offset)
        header=read(offset,16)
        named,numbered=struct.unpack_from("<HH",header,12)
        if named+numbered>512:
            raise ValueError("Too many resource directory entries")
        entries=read(offset+16,(named+numbered)*8)
        seen=set()
        for index in range(named+numbered):
            label,target=struct.unpack_from("<II",entries,index*8)
            identifier=name(label)
            if identifier in seen or (index<named)!=bool(label & 0x80000000):
                raise ValueError("Aliased/misordered resource identifier")
            seen.add(identifier)
            path=keys+[identifier]
            if target & 0x80000000:
                directory(target & 0x7fffffff,path)
            else:
                if len(path)!=3 or not isinstance(path[2],int) or path[2]>65535:
                    raise ValueError("Unsupported resource hierarchy")
                rva,length,codepage,reserved=struct.unpack("<IIII",read(target,16))
                if reserved or not length or length>16*1024*1024 or len(records)>=2048:
                    raise ValueError("Invalid resource data entry")
                pe.read(rva,length)
                records.append({"type":path[0],"identifier":path[1],"language":path[2],"rva":rva,"bytes":length,"codepage":codepage})
    directory(0,[])
    return records


def load_configuration(pe):
    if 10 not in pe.directories:
        return None
    start,extent=pe.directories[10]
    size=struct.unpack("<I",pe.read(start,4))[0]
    if size<96 or size>extent or size>320:
        raise ValueError("Unsupported load configuration size")
    data=pe.read(start,size)
    cookie=struct.unpack_from("<Q",data,88)[0]
    if cookie:
        pe.read(cookie-pe.base,8,3)
    guards=[]
    if size>=148:
        check,dispatch,table,count=struct.unpack_from("<QQQQ",data,112)
        flags=struct.unpack_from("<I",data,144)[0]
        if flags & ~0x100 or table or count:
            raise ValueError("Load configuration requires additional CFG table support")
        for cell in (check,dispatch):
            if cell:
                target=struct.unpack("<Q",pe.read(cell-pe.base,8))[0]
                pe.read(target-pe.base,1,5)
                pe.code_roots.add(target-pe.base)
                guards.append({"cell":cell,"target":target})
    else:
        flags=0
    for offset in (96,104,160,168,176,184,192,200,208,216,224,232,248,256,264,272,280,288,296,304):
        if size>=offset+8 and struct.unpack_from("<Q",data,offset)[0]:
            raise ValueError("Unsupported active load configuration field")
    return {"bytes":size,"securityCookie":cookie,"guardFlags":flags,"guardPointers":guards,
            "nativeTargetValidation":True}
