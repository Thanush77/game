#!/usr/bin/env python3
"""Prepare a closed, bounded AMD64 Windows PE as native C before app signing.

The bounded subset supports integer code, checked calls and Windows imports.
Graphics services require an explicitly supplied native backend. Unsupported
reachable code fails preparation; no interpreter is linked or substituted.
This is not yet arbitrary-game or upload integration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import re
import select
from bisect import bisect_right

from CompileBlocks import C, HELPERS64, address as operand_address, compile_block, is_branch, legacy
from PrepareInstructions import special_instruction, SPECIAL_HELPERS
from PEMetadata import resource_metadata,load_configuration,export_metadata
from PartitionPrepared import partition_dispatch
from PreparedUnits import translation_units
from PEImageStorage import binary_image_storage

ROOT = Path(__file__).resolve().parents[2]
SERVICES = {"GetStdHandle": 1, "WriteFile": 2, "ExitProcess": 3, "Sleep": 4,
            "GetAsyncKeyState": 5, "D3D11CreateDevice": 100}
LIBRARY_SERVICES = {"kernel32.dll": {"GetStdHandle", "WriteFile", "ExitProcess", "Sleep"},
                    "user32.dll": {"GetAsyncKeyState"}, "d3d11.dll": {"D3D11CreateDevice"}}


def reserved_address_ranges():
    source=(ROOT / "jsnow/Windows/PreparedAddressSpace.h").read_text()
    values={name:int(value,16) for name,value in re.findall(r"#define JN_PREPARED_(\w+) UINT64_C\((0x[0-9a-fA-F]+)\)",source)}
    ranges=[]
    for name in ("STACK","THREAD","HEAP","GRAPHICS_OBJECT","GRAPHICS_MAP","CALLBACK"):
        first,size=values[name+"_BASE"],values[name+"_BYTES"]
        if not size or first+size>1<<47 or any(first<other+length and other<first+size for _,other,length in ranges):
            raise ValueError("Invalid/overlapping runtime address layout")
        ranges.append((name,first,size))
    return ranges


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PE:
    def __init__(self, raw, backend_imports=False, large_image=False, allow_exports=False):
        self.raw = raw
        self.backend_imports = backend_imports
        self.large_image=large_image
        self.maximum_image_bytes=(128 if large_image else 16)*1024*1024
        self.maximum_unwind_functions=131072 if large_image else 1024
        self.maximum_relocations=262144 if large_image else 4096
        if not 256 <= len(raw) <= self.maximum_image_bytes or raw[:2] != b"MZ":
            raise ValueError("Bounded DOS/PE input required")
        offset = struct.unpack_from("<I", raw, 0x3c)[0]
        if offset < 64 or offset + 264 > len(raw) or raw[offset:offset + 4] != b"PE\0\0":
            raise ValueError("Invalid PE headers")
        machine, count, _, _, _, optional_size, characteristics = struct.unpack_from("<HHIIIHH", raw, offset + 4)
        self.is_dll = bool(characteristics & 0x2000)
        optional = offset + 24
        if machine != 0x8664 or not 1 <= count <= 96 or optional_size < 240 or optional + optional_size + count * 40 > len(raw):
            raise ValueError("Bounded AMD64 PE32+ required")
        if struct.unpack_from("<H", raw, optional)[0] != 0x20b:
            raise ValueError("PE32+ required")
        self.entry = struct.unpack_from("<I", raw, optional + 16)[0]
        self.base = struct.unpack_from("<Q", raw, optional + 24)[0]
        image_size, headers = struct.unpack_from("<II", raw, optional + 56)
        if not 4096 <= image_size <= self.maximum_image_bytes or not 256 <= headers <= min(len(raw), image_size):
            raise ValueError("Invalid image extent")
        if self.base + image_size > (1 << 63) or self.base & 4095:
            raise ValueError("Invalid virtual image base")
        for name,start,length in reserved_address_ranges():
            if self.base<start+length and start<self.base+image_size:
                raise ValueError("Image overlaps reserved runtime region: " + name)
        self.image = bytearray(image_size)
        self.image[:headers] = raw[:headers]
        self.sections = [{"rva": 0, "size": headers, "permissions": 1}]
        raw_ranges = [(0, headers)]
        for index in range(count):
            section = optional + optional_size + index * 40
            virtual, rva, disk_size, disk = struct.unpack_from("<IIII", raw, section + 8)
            flags = struct.unpack_from("<I", raw, section + 36)[0]
            size = max(virtual, disk_size)
            permissions = (1 if flags & 0x40000000 else 0) | (2 if flags & 0x80000000 else 0) | (4 if flags & 0x20000000 else 0)
            if not size or rva > image_size or size > image_size - rva or disk_size > len(raw) or disk > len(raw) - disk_size:
                raise ValueError("Invalid section extent")
            if permissions & 6 == 6:
                raise ValueError("Writable executable sections require another backend")
            if any(rva < item["rva"] + item["size"] and item["rva"] < rva + size for item in self.sections):
                raise ValueError("Overlapping image sections")
            if disk_size and any(disk < end and start < disk + disk_size for start, end in raw_ranges):
                raise ValueError("Overlapping raw sections")
            raw_ranges.append((disk, disk + disk_size))
            self.sections.append({"rva": rva, "size": size, "permissions": permissions})
            self.image[rva:rva + disk_size] = raw[disk:disk + disk_size]
        directories = struct.unpack_from("<I", raw, optional + 108)[0]
        if directories > 16 or 112 + directories * 8 > optional_size:
            raise ValueError("Invalid directory count")
        self.directories = {}
        self.certificates=[]
        for index in range(directories):
            rva, size = struct.unpack_from("<II", raw, optional + 112 + index * 8)
            if not rva and not size:
                continue
            if index==4:
                # Unlike all the RVA directories, the security directory uses
                # a FILE offset. Preserve its bytes; do not map/strip a signature
                # or imply that parsing a certificate verifies its trust.
                if rva & 7 or not size or rva>len(raw) or size>len(raw)-rva or any(rva<end and first<rva+size for first,end in raw_ranges):
                    raise ValueError("Invalid/aliased certificate file extent")
                position=0
                while position<size:
                    if size-position<8 or len(self.certificates)>=32:
                        raise ValueError("Truncated/overlarge certificate table")
                    length,revision,kind=struct.unpack_from("<IHH",raw,rva+position)
                    aligned=(length+7)&~7
                    if length<8 or aligned>size-position or revision not in (0x100,0x200) or kind not in (1,2):
                        raise ValueError("Invalid certificate record")
                    self.certificates.append({"fileOffset":rva+position,"bytes":length,"revision":revision,"type":kind,
                        "SHA256":hashlib.sha256(raw[rva+position:rva+position+length]).hexdigest(),"signatureVerified":False})
                    position+=aligned
                continue
            if index not in (1, 2, 3, 5, 6, 9, 10, 12) and not (index == 0 and allow_exports):
                raise ValueError(f"PE directory {index} is outside the prepared subset")
            self.read(rva, size)
            self.directories[index] = (rva, size)
        self.read(self.entry, 1, 5)
        self.read_unwind_metadata()
        self.code_roots = set()
        self.read_relocations()
        self.resources=resource_metadata(self)
        self.load_configuration=load_configuration(self)
        self.read_tls()
        self.imports = self.read_imports()
        # Some real linkers place IAT DATA in an RX section. Runtime image
        # initialization already patches import cells with memcpy; it never
        # executes these image bytes. Exclude the cells (and null terminators)
        # from native instruction discovery instead of rejecting the whole PE.
        self.import_data_ranges.sort()
        self.import_data_starts=[first for first,_ in self.import_data_ranges]
        for index,(first,last) in enumerate(self.import_data_ranges):
            if index and first<self.import_data_ranges[index-1][1]:
                raise ValueError("Overlapping import tables/terminators")
        self.exports = export_metadata(self)
        if self.exports:
            self.code_roots.update(item["rva"] for item in self.exports["entries"] if item["kind"] == "code")
        self.read(self.entry,1,5)
        for root in tuple(self.code_roots):
            try:self.read(root,1,5)
            except ValueError:self.code_roots.remove(root)

    def read(self, rva, size, permissions=1):
        if rva < 0 or size < 0 or not any(item["permissions"] & permissions == permissions and
                item["rva"] <= rva and rva + size <= item["rva"] + item["size"] for item in self.sections):
            raise ValueError("PE range/permission check failed")
        if permissions & 4 and size and hasattr(self,"import_data_starts"):
            index=bisect_right(self.import_data_starts,rva+size-1)-1
            if index>=0 and self.import_data_ranges[index][1]>rva:
                raise ValueError("Import data is not executable code")
        if permissions & 4 and size and any(rva < last and first < rva + size for first, last in getattr(self, "export_data_ranges", ())):
            raise ValueError("Export metadata is not executable code")
        return bytes(self.image[rva:rva + size])

    def string(self, rva):
        encoded = bytearray()
        for offset in range(4096 if self.large_image else 128):
            value = self.read(rva + offset, 1)[0]
            if not value:
                return encoded.decode("ascii")
            encoded.append(value)
        raise ValueError("Unterminated import name")

    def read_unwind_metadata(self):
        if 3 not in self.directories:
            return
        start, size = self.directories[3]
        if size % 12 or size > self.maximum_unwind_functions * 12:
            raise ValueError("Invalid bounded unwind directory")
        validated=set()
        def validate_unwind(unwind,active):
            if unwind in active or len(active)>=32:
                raise ValueError("Cyclic/deep chained unwind")
            if unwind in validated:
                return
            header=self.read(unwind,4);flags=header[0]>>3
            if header[0]&7!=1 or flags & ~7 or (flags & 4 and flags & 3):
                raise ValueError("Unsupported unwind version/flags")
            extent=(4+header[2]*2+3)&~3
            self.read(unwind,extent)
            if flags & 4:
                if not self.large_image:
                    raise ValueError("Chained unwind requires large-image metadata support")
                begin,end,child=struct.unpack("<III",self.read(unwind+extent,12))
                if end<=begin or child & 3:
                    raise ValueError("Invalid chained unwind function")
                self.read(begin,end-begin,5)
                validate_unwind(child,active|{unwind})
            elif flags:
                handler=struct.unpack("<I",self.read(unwind+extent,4))[0]
                self.read(handler,1,5)
            validated.add(unwind)
        previous_end = 0
        for offset in range(0, size, 12):
            begin, end, unwind = struct.unpack("<III", self.read(start + offset, 12))
            if begin < previous_end or end <= begin or unwind & 3:
                raise ValueError("Invalid unwind function extent")
            self.read(begin, end - begin, 5)
            validate_unwind(unwind,set())
            previous_end = end

    def read_relocations(self):
        self.relocations = []
        if 5 not in self.directories:
            return
        start, size = self.directories[5]
        offset, occupied = 0, set()
        while offset < size:
            if size - offset < 8:
                raise ValueError("Truncated relocation block")
            page, extent = struct.unpack("<II", self.read(start + offset, 8))
            if page & 4095 or extent < 8 or extent & 1 or extent > size - offset:
                raise ValueError("Invalid relocation block extent")
            for entry in range(8, extent, 2):
                value = struct.unpack("<H", self.read(start + offset + entry, 2))[0]
                if value >> 12 == 0:
                    continue
                target = page + (value & 4095)
                if value >> 12 != 10 or len(self.relocations) >= self.maximum_relocations or any(first in occupied for first in range(target-7,target+8)):
                    raise ValueError("Unsupported/overlapping relocation")
                pointer = struct.unpack("<Q", self.read(target, 8))[0]
                if target < start + size and start < target + 8:
                    raise ValueError("Relocation aliases its directory")
                occupied.add(target)
                self.relocations.append(target)
                try:
                    self.read(pointer - self.base, 1, 5)
                except ValueError:
                    pass
                else:
                    self.code_roots.add(pointer - self.base)
            offset += extent

    def read_tls(self):
        self.tls = {"templateRVA": 0, "bytes": 0, "zeros": 0, "indexRVA": 0, "callbacks": [], "alignment":16,"callbackRVA":0}
        if 9 not in self.directories:
            return
        start, size = self.directories[9]
        if size != 40:
            raise ValueError("PE32+ TLS directory must contain40bytes")
        first, end, index, callbacks, zeros, flags = struct.unpack("<QQQQII", self.read(start, 40))
        if end < first or end - first + zeros > 65536 or flags & ~0xf00000 or (flags >> 20) > 13:
            raise ValueError("Invalid bounded TLS template/alignment")
        if end > first:
            self.read(first - self.base, end - first)
        self.read(index - self.base, 4, 3)
        self.tls.update(templateRVA=first - self.base if end > first else 0, bytes=end - first, zeros=zeros, indexRVA=index - self.base,
                        alignment=1<<((flags>>20)-1) if flags>>20 else 16,callbackRVA=callbacks-self.base if callbacks else 0)
        if callbacks:
            for position in range(65):
                target = struct.unpack("<Q", self.read(callbacks - self.base + position * 8, 8))[0]
                if not target:
                    break
                if position == 64:
                    raise ValueError("Too many TLS callbacks")
                self.read(target - self.base, 1, 5)
                self.tls["callbacks"].append(target)
                self.code_roots.add(target - self.base)
            else:
                raise ValueError("Unterminated TLS callbacks")

    def read_imports(self):
        if 1 not in self.directories:
            raise ValueError("A Windows import directory is required")
        start, size = self.directories[1]
        imports = {}
        self.import_data_ranges=[]
        terminated = False
        for offset in range(0, min(size, (256 if self.large_image else 32)*20) - 19, 20):
            descriptor = struct.unpack("<IIIII", self.read(start + offset, 20))
            if not any(descriptor):
                terminated = True
                break
            lookup, _, _, library, iat = descriptor
            library_name = self.string(library).lower()
            if (not self.backend_imports and library_name not in LIBRARY_SERVICES) or not iat or not library_name.endswith(".dll"):
                raise ValueError("Unsupported named Windows library")
            lookup = lookup or iat
            for index in range(256):
                name = struct.unpack("<Q", self.read(lookup + index * 8, 8))[0]
                if not name:
                    self.read(iat+index*8,8)
                    self.import_data_ranges.append((iat,iat+(index+1)*8))
                    break
                ordinal=None
                if name>>63:
                    if not self.large_image or not self.backend_imports or name & 0x7fffffffffff0000:
                        raise ValueError("Unsupported/malformed ordinal import")
                    ordinal=name & 0xffff
                    # Retain identity for a future module resolver. Existing
                    # runtime backends cannot resolve these and must stop.
                    function="#"+str(ordinal)
                else:
                    if name > 0x7fffffff:
                        raise ValueError("Invalid import-name RVA")
                    function = self.string(name + 2)
                slot = iat + index * 8
                self.read(slot, 8)
                known = function in LIBRARY_SERVICES.get(library_name, set())
                if (not known and not self.backend_imports) or any(first in imports for first in range(slot-7,slot+8)) or (not self.large_image and any(item["permissions"] & 4 and
                        slot < item["rva"] + item["size"] and item["rva"] < slot + 8 for item in self.sections)):
                    raise ValueError("Unsupported/aliased executable import slot")
                imports[slot] = {"name": function, "library": library_name, "function": SERVICES[function] if known else 4096 + len(imports)}
                if ordinal is not None:imports[slot]["ordinal"]=ordinal
            else:
                raise ValueError("Unterminated import lookup")
        if not terminated or not imports:
            raise ValueError("Unterminated/empty import directory")
        return imports


def relative_switch_bound(operations,occupied,table_address,index_register):
    """Recognize a checked, contiguous CMP/JA[/MOV]/LEA switch prefix.

    An executable-looking offset is not evidence of another table entry.
    Leave other table shapes unresolved rather than scan adjacent data.
    Runtime dispatch still checks every actual indirect target.
    """
    def previous(end):
        start=occupied.get(end-1)
        operation=operations.get(start)
        return (start,operation) if operation and start+operation["length"]==end else (None,None)
    branch_address,branch=previous(table_address)
    loaded=None
    source_register=index_register
    copy_width=None
    if branch and branch["opcode"] in (0x89,0x8b) and branch["registerOperand"] and branch["width"] in (4,8):
        destination=branch["rm"] if branch["opcode"]==0x89 else branch["reg"]
        if destination!=index_register:
            return None
        source_register=branch["reg"] if branch["opcode"]==0x89 else branch["rm"]
        copy_width=branch["width"]
        branch_address,branch=previous(branch_address)
    if copy_width is None and branch and branch["opcode"]==0x8b and not branch["registerOperand"] and branch["reg"]==index_register:
        loaded=branch
        branch_address,branch=previous(branch_address)
    if not branch or branch["opcode"] not in (0x77,0x187):
        return None
    _,comparison=previous(branch_address)
    if not comparison or comparison["opcode"] not in (0x81,0x83) or comparison["alu"]!=7 or comparison["width"] not in (4,8):
        return None
    if copy_width is not None and copy_width!=comparison["width"]:
        return None
    if loaded:
        fields=("base","index","scale","displacement","ripRelative","segment","width")
        if comparison["registerOperand"] or any(comparison[key]!=loaded[key] for key in fields) or comparison["ripRelative"]:
            return None
    elif not comparison["registerOperand"] or comparison["rm"]!=source_register:
        return None
    count=comparison["immediate"]+1
    return count if 1<=count<=256 else None


def decode_program(pe, decoder, partial=False,maximum_instructions=8192,entry_startup=False):
    # One checked host decoder process, rather than launching a process for
    # every instruction in a C++ game. Each request remains independently
    # decoded, length-bounded and timed; no guest instructions execute here.
    process=subprocess.Popen([str(decoder),"--stream"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL,text=True,bufsize=1)
    def decode_one(data):
        process.stdin.write(data.hex()+"\n");process.stdin.flush()
        ready,_,_=select.select([process.stdout],[],[],5)
        if not ready:
            raise ValueError("Instruction decoder response timeout")
        line=process.stdout.readline(8192)
        if not line.endswith("\n"):
            raise ValueError("Truncated/overlarge instruction decoder response")
        return json.loads(line)["operations"]
    try:
        roots={target-pe.base for target in pe.tls["callbacks"]} if entry_startup else pe.code_roots
        # Do not decode unrelated old bytes beyond a new code version's view.
        # Retain the original graph, then explicitly stop at new uncovered edges.
        # Such stops still use original-byte/execute guards; they grant no code.
        windows=getattr(pe,"execution_windows",[])
        original_addresses=None
        if windows:
            pe.execution_windows=[]
            try:
                original_addresses=set(_decode_program(pe,decode_one,partial,maximum_instructions,roots))
            finally:
                pe.execution_windows=windows
        result=_decode_program(pe,decode_one,partial,maximum_instructions,roots,original_addresses)
        process.stdin.close()
        if process.wait(timeout=5):
            raise ValueError("Instruction decoder failed")
        return result
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill();process.wait()
        if not process.stdin.closed:process.stdin.close()
        process.stdout.close()


def _decode_program(pe, decode_one, partial,maximum_instructions,roots=None,original_addresses=None):
    roots=pe.code_roots if roots is None else roots
    operations, occupied, pending = {}, {}, [pe.entry, *sorted(roots)]
    origins={root:"metadata" for root in roots}
    origins[pe.entry]="entry"
    while pending:
        address = pending.pop()
        if address in operations:
            continue
        if len(operations) >= maximum_instructions:
            raise ValueError("Reachable code exceeds M3 limit")
        data = bytearray()
        version=next((w for w in getattr(pe,"execution_windows",[]) if w["rva"]<=address<w["rva"]+len(w["data"])),None)
        if original_addresses is not None and not version and address not in original_addresses:
            if not partial:
                raise ValueError(f"Code version needs a bounded view at RVA {address:x}")
            if address in occupied:
                raise ValueError("Uncovered code-version edge overlaps another instruction")
            original=pe.read(address,1,5)
            occupied[address]=address
            operations[address]={"opcode":0,"kind":0,"length":1,"bytes":original.hex(),
                "control":"unsupported","successors":[],"codeWindowRequired":True}
            continue
        for offset in range(15):
            try:
                original_byte=pe.read(address + offset, 1, 5)
            except ValueError:
                break
            if version:
                index=address+offset-version["rva"]
                if index>=len(version["data"]):break
                data.extend(version["data"][index:index+1])
            else:
                data.extend(original_byte)
        # Probe a short version window with padding so the decoder can report
        # the required extent without terminating its stream on a truncated
        # prefix. Padding is never emitted, loaded or accepted as guest bytes.
        result = decode_one(data+bytes(15-len(data)) if version and len(data)<15 else data)
        if version and partial and (len(result)!=1 or not result[0]["length"] or result[0]["length"]>len(data)):
            # The remaining window may be only a prefix of an instruction.
            # This is a guarded explicit stop, never a guessed instruction.
            for byte in range(address,address+len(data)):
                if byte in occupied:raise ValueError("Overlapping code-version boundary")
                occupied[byte]=address
            operations[address]={"opcode":0,"kind":0,"length":len(data),"bytes":bytes(data).hex(),
                "control":"unsupported","successors":[],"guardExpectedBytes":bytes(data).hex(),
                "codeWindowBoundary":True,"codeWindowSHA256":version["sha256"]}
            continue
        if len(result) != 1:
            raise ValueError("One independently decoded instruction required")
        operation = result[0]
        length = operation["length"]
        if not length or length > len(data):
            raise ValueError(f"Invalid instruction extent at RVA {address:x}")
        for byte in range(address, address + length):
            if byte in occupied:
                prior=occupied[byte]
                raise ValueError(f"Overlapping instruction boundaries at RVA {address:x} "
                                 f"({bytes(data[:length]).hex()}) and RVA {prior:x} "
                                 f"({operations.get(prior,{}).get('bytes','pending')}), "
                                 f"discovered by {origins.get(address)} / {origins.get(prior)}")
            occupied[byte] = address
        operation["bytes"] = bytes(data[:length]).hex()
        if version:
            operation["guardExpectedBytes"]=operation["bytes"]
            operation["codeWindowSHA256"]=version["sha256"]
        following = address + length
        special = special_instruction(operation, pe.base + address)
        if special is not None:
            operation["special"] = special
            operation["successors"] = [following]
        elif is_repeat_near_return(operation):
            # Reuse the checked ordinary near-return lowering. The prefix is
            # admitted only for this exact independently qualified byte form.
            operation["allowed"] = True
            operation["control"] = "return"
            operation["successors"] = []
        elif not operation["allowed"]:
            if not partial:
                raise ValueError(f"Unsupported instruction prefix at RVA {address:x}: {operation['bytes']}")
            operation["control"] = "unsupported"
            operation["successors"] = []
        elif operation["opcode"] == 0xff and operation["alu"] == 2 and operation["ripRelative"] and following + operation["displacement"] in pe.imports:
            slot = following + operation["displacement"]
            operation["importSlot"] = slot
            operation["successors"] = [] if pe.imports[slot]["function"] == 3 else [following]
        elif operation["opcode"] == 0xff and operation["alu"] == 2:
            operation["control"] = "indirect-call"
            operation["successors"] = [following]
        elif operation["opcode"] == 0xff and operation["alu"] == 4 and operation["ripRelative"]:
            slot = following + operation["displacement"]
            if slot not in pe.imports:
                if not partial:
                    raise ValueError("Indirect tail JMP requires an identified import slot")
                operation["control"] = "unsupported"
            else:
                operation["control"] = "import-tail"
                operation["importSlot"] = slot
            operation["successors"] = []
        elif operation["opcode"] == 0xff and operation["alu"] == 4:
            operation["control"] = "indirect-jump"
            operation["successors"] = []
            previous = operations.get(occupied.get(address - 1))
            load = operations.get(occupied.get(address - previous["length"] - 1)) if previous else None
            table = operations.get(occupied.get(address - previous["length"] - load["length"] - 1)) if load else None
            if previous and load and table and previous["opcode"] == 0x01 and previous["registerOperand"] and load["opcode"] == 0x63 and load["scale"] == 2 and table["kind"] == 12 and table["ripRelative"] and previous["rm"] == load["reg"] == operation["rm"] and previous["reg"] == load["base"] == table["reg"]:
                table_rva = occupied[address - previous["length"] - load["length"] - 1] + table["length"] + table["displacement"]
                targets = []
                table_address=occupied[address - previous["length"] - load["length"] - 1]
                count=relative_switch_bound(operations,occupied,table_address,load["index"])
                operation["switchTableRVA"]=table_rva
                operation["switchEntryCount"]=count
                if count is not None:
                    for index in range(count):
                        target = table_rva + struct.unpack("<i", pe.read(table_rva + index * 4, 4))[0]
                        pe.read(target, 1, 5)
                        targets.append(target)
                operation["switchTargets"] = sorted(set(targets))
                for target in operation["switchTargets"]:
                    origins.setdefault(target,f"switch at {address:x}, table {table_rva:x}")
                pending.extend(operation["switchTargets"])
        elif operation["opcode"] == 0xe8:
            operation["control"] = "call"
            operation["callTarget"] = following + operation["displacement"]
            operation["successors"] = [operation["callTarget"], following]
        elif operation["opcode"] == 0xc3:
            operation["control"] = "return"
            operation["successors"] = []
        elif 0x50 <= operation["opcode"] <= 0x5f:
            operation["control"] = "pop" if operation["opcode"] >= 0x58 else "push"
            if operation["control"] == "pop" and operation["reg"] == 4:
                raise ValueError("POP RSP requires another stack operation")
            operation["successors"] = [following]
        elif is_branch(operation):
            operation["successors"] = [following + operation["displacement"]]
            if operation["opcode"] not in (0xe9, 0xeb):
                operation["successors"].append(following)
        else:
            try:
                compile_block({"address": pe.base + address, "code": operation["bytes"], "operations": [operation]}, "validate", 1)
            except ValueError as error:
                if not partial:
                    raise ValueError(f"Unsupported instruction at RVA {address:x}: {operation['bytes']}: {error}") from error
                operation["control"] = "unsupported"
            operation["successors"] = [] if operation.get("control") == "unsupported" else [following]
        if operation["kind"] == 12 and operation["ripRelative"]:
            candidate = following + operation["displacement"]
            try:
                pe.read(candidate, 1, 5)
            except ValueError:
                pass
            else:
                operation["addressTakenTarget"] = candidate
                origins.setdefault(candidate,f"address taken at {address:x}")
                pending.append(candidate)
        operations[address] = operation
        for target in operation["successors"]:
            origins.setdefault(target,f"successor of {address:x}")
        pending.extend(operation["successors"])
    return operations


def array(name, data):
    lines = [f"const uint8_t {name}[]={{"]
    lines.extend(",".join(str(value) for value in data[offset:offset + 32]) + "," for offset in range(0, len(data), 32))
    return "\n".join(lines + ["};"])


def is_repeat_near_return(operation):
    """The exact observed legacy F3 C3 near return; other prefixes stay stops."""
    return (operation.get("bytes")=="f3c3" and operation.get("length")==2 and
        operation.get("opcode")==0xc3 and operation.get("repeat")==3 and
        not operation.get("locked") and not operation.get("segment") and
        not operation.get("operand16") and not operation.get("rex") and
        not operation.get("rexW") and operation.get("address64") is True)


def prepare(source, decoder, output, backend_imports=False, partial=False,maximum_instructions=8192,large_image=False,entry_startup=False,execution_windows=None,allow_exports=False,program_namespace=None):
    if output.exists():
        raise ValueError("Fresh preparation directory required")
    if not 1<=maximum_instructions<=65536:
        raise ValueError("Bounded static instruction limit required")
    if entry_startup and not partial:
        raise ValueError("Entry-startup discovery requires explicit partial preparation; not a complete game program")
    pe = PE(source.read_bytes(), backend_imports,large_image,allow_exports)
    if program_namespace is not None and (not re.fullmatch(r'jn_[a-z][a-z0-9_]{0,39}', program_namespace) or program_namespace=='jn_prepared' or large_image or not pe.is_dll or not pe.exports):
        raise ValueError("Namespaced auxiliary DLL with exports and C image storage required")
    pe.execution_windows=[]
    if execution_windows is not None and (not isinstance(execution_windows,(list,tuple)) or len(execution_windows)>64):
        raise ValueError("At most64 bounded code windows required")
    for item in execution_windows or []:
        if not isinstance(item,dict) or set(item)!={"rva","hex","provenanceSHA256"} or type(item["rva"]) is not int:
            raise ValueError("Bounded code window with provenance required")
        rva=item["rva"]
        if not isinstance(item["hex"],str) or not re.fullmatch(r"[0-9a-f]+",item["hex"]) or len(item["hex"])%2:
            raise ValueError("Canonical code window bytes required")
        data=bytes.fromhex(item["hex"])
        if not 1<=len(data)<=4096 or not isinstance(item["provenanceSHA256"],str) or not re.fullmatch(r"[0-9a-f]{64}",item["provenanceSHA256"]):
            raise ValueError("Bounded code window/provenance required")
        pe.read(rva,len(data),5)
        if any(rva<w["rva"]+len(w["data"]) and w["rva"]<rva+len(data) for w in pe.execution_windows):
            raise ValueError("Overlapping code windows")
        pe.execution_windows.append({"rva":rva,"data":data,"sha256":hashlib.sha256(data).hexdigest(),"provenanceSHA256":item["provenanceSHA256"]})
    if sum(len(w["data"]) for w in pe.execution_windows)>65536:
        raise ValueError("Code windows exceed preparation bound")
    operations = decode_program(pe, decoder, partial,maximum_instructions,entry_startup)
    helpers = legacy.HELPERS[legacy.HELPERS.index("static inline __attribute__((always_inline)) uint32_t flags32"):]
    helpers = helpers.replace("PCAotReplayState", "JNPreparedCPU").replace("static inline", "static inline __attribute__((unused))")
    wide = HELPERS64.replace("PCAotReplayState", "JNPreparedCPU")
    declarations = ['#include "PreparedPE.h"', '#include <string.h>',
        'static inline __attribute__((unused)) uint32_t read32(const uint8_t *ptr) { uint32_t value;memcpy(&value,ptr,4);return value; }',
        'static inline __attribute__((unused)) uint64_t read64(const uint8_t *ptr) { uint64_t value;memcpy(&value,ptr,8);return value; }',
        'static inline __attribute__((unused)) void write32(uint8_t *ptr,uint32_t value) { memcpy(ptr,&value,4); }',
        'static inline __attribute__((unused)) void write64(uint8_t *ptr,uint64_t value) { memcpy(ptr,&value,8); }',
        'static inline int separate_view(const JNPreparedCPU *state,const uint8_t *ptr,unsigned bytes) { (void)state;(void)ptr;return !bytes; }',
        'static inline __attribute__((unused)) uint8_t *memory(JNPreparedCPU *state,uint64_t address,unsigned bytes,int write) { return jn_prepared_memory(state,address,bytes,write); }',
        helpers, wide, SPECIAL_HELPERS]
    body = ["int jn_prepared_execute(JNPreparedCPU *cpu) {", "prepared_dispatch:", "    if(jn_prepared_has_exited(cpu))return 1;", "    if(jn_prepared_dispatch_transfer(cpu))return 2;", "    switch(cpu->ip) {",
            "    case UINT64_C(0x7ffd00000000):",
            "    case UINT64_C(0x7ffd00000010):",
            "    case UINT64_C(0x7ffd00000018):",
            "    case UINT64_C(0x7ffd00000008):if(!jn_prepared_finish_gate(cpu))return 0;goto prepared_dispatch;"]
    body += [f"    case {C(pe.base + address)}:goto prepared_{address:x};" for address in sorted(operations)]
    body += ["    default:return 0;", "    }"]
    for address, operation in sorted(operations.items()):
        label = f"prepared_{address:x}"
        body += [label + ": {", "    if(!jn_prepared_budget(cpu,1))return 0;"]
        if "guardExpectedBytes" in operation:
            expected=bytes.fromhex(operation["guardExpectedBytes"])
            body += ["    static const uint8_t expected[]={"+','.join(map(str,expected))+"};",
                f"    if(!jn_prepared_instruction_guard_expected(cpu,{C(pe.base+address)},{operation['length']},expected))return 0;"]
        else:
            body += [f"    if(!jn_prepared_instruction_guard(cpu,{C(pe.base+address)},{operation['length']}))return 0;"]
        control = operation.get("control")
        if control == "unsupported":
            body += ["    return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);"]
        elif "special" in operation:
            body += operation["special"]
            body += ["    if(!jn_prepared_account(cpu,1))return 0;", f"    cpu->ip={C(pe.base + address + operation['length'])};"]
        elif control == "call":
            body += [f"    if(!jn_prepared_stack_call(cpu,{C(pe.base + operation['callTarget'])},{C(pe.base + address + operation['length'])}))return 0;",
                     "    if(!jn_prepared_account(cpu,1))return 0;",
                     f"    goto prepared_{operation['callTarget']:x};"]
        elif control in ("indirect-call", "indirect-jump"):
            if operation["registerOperand"]:
                body.append(f"    uint64_t target=cpu->reg[{operation['rm']}];")
            else:
                expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(pe.base + address))
                body += [f"    uint8_t *slot=jn_prepared_memory(cpu,{expression},8,0);",
                         "    if(!slot)return 0;",
                         "    uint64_t target=0;memcpy(&target,slot,8);"]
            if control == "indirect-jump":
                body += ["    if(!jn_prepared_indirect_jump(cpu,target) || !jn_prepared_account(cpu,1))return 0;", "    goto prepared_dispatch;"]
            else:
                body += [f"    int dispatch=jn_prepared_indirect_call(cpu,target,{C(pe.base + address + operation['length'])});",
                         "    if(!dispatch || !jn_prepared_account(cpu,1))return 0;",
                         "    if(dispatch==3)return 1;",
                         "    if(dispatch==1)goto prepared_indirect;"]
        elif control == "return":
            body += ["    if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;", "    goto prepared_dispatch;"]
        elif control == "import-tail":
            body += [f"    int dispatch=jn_prepared_import_tail_call(cpu,{C(pe.base + operation['importSlot'])});",
                     "    if(!dispatch || !jn_prepared_account(cpu,1))return 0;",
                     "    if(dispatch==3)return 1;", "    goto prepared_dispatch;"]
        elif control in ("push", "pop"):
            argument = f"cpu->reg[{operation['reg']}]" if control == "push" else str(operation["reg"])
            body += [f"    if(!jn_prepared_stack_{control}(cpu,{argument}) || !jn_prepared_account(cpu,1))return 0;",
                     f"    cpu->ip={C(pe.base + address + operation['length'])};"]
        elif "importSlot" in operation:
            slot = operation["importSlot"]
            body += [f"    if(!jn_prepared_import_call(cpu,{C(pe.base + slot)},{C(pe.base + address + operation['length'])}))return 0;",
                     "    if(!jn_prepared_account(cpu,1))return 0;"]
            if pe.imports[slot]["function"] == 3:
                body.append("    return 1;")
            else:
                body.append("    goto prepared_dispatch;")
        else:
            block = {"address": pe.base + address, "code": operation["bytes"], "operations": [operation]}
            compiled = compile_block(block, label, 1)
            compiled = compiled[:compiled.index(f"static unsigned batch_{label}(")].replace("PCAotReplayState", "JNPreparedCPU")
            compiled = compiled.split("static inline __attribute__((always_inline)) int fixed_", 1)[0]
            if partial:
                compiled = compiled.replace("static inline __attribute__((always_inline)) int block_", "static __attribute__((noinline)) int block_")
            declarations.append(compiled)
            body += [f"    int accepted=block_{label}(cpu);",
                     "    if(!jn_prepared_account(cpu,cpu->completed) || !accepted)return 0;"]
        for target in operation["successors"]:
            body.append(f"    if(cpu->ip=={C(pe.base + target)})goto prepared_{target:x};")
        body += ["    return 0;", "}"]
    # An imported prepared DLL function returns through the real guest stack.
    # Native API gates used to complete synchronously, masking these missing
    # call fall-through sites. Tail imports still reuse their caller's return.
    return_sites = sorted({pe.base + address + operation["length"] for address, operation in operations.items()
        if operation.get("control") in ("call", "indirect-call") or
           ("importSlot" in operation and operation.get("control") != "import-tail")})
    if any(operation.get("control") == "indirect-call" for operation in operations.values()):
        body += ["prepared_indirect:", "    if(jn_prepared_dispatch_transfer(cpu))return 2;", "    switch(cpu->ip) {"]
        body += [f"    case {C(pe.base + address)}:goto prepared_{address:x};" for address in sorted(operations)]
        body += ["    default:return 0;", "    }"]
    body.append("}")
    body,native_groups=partition_dispatch(body,operations,pe.base)
    metadata = ([] if large_image else [array("jn_prepared_original", pe.raw), array("jn_prepared_image", pe.image)]) + [
        f"const uint32_t jn_prepared_guard_version={2 if pe.execution_windows else 1};",
        f"const size_t jn_prepared_original_size={len(pe.raw)},jn_prepared_image_size={len(pe.image)};",
        f"const uint64_t jn_prepared_base={C(pe.base)},jn_prepared_entry={C(pe.base + pe.entry)};",
        'const char jn_prepared_input_sha256[]="' + sha(source) + '";',
        'const JNPreparedSection jn_prepared_sections[]={' + ','.join('{%d,%d,%d}' % (item['rva'], item['size'], item['permissions']) for item in pe.sections) + '};',
        f"const size_t jn_prepared_section_count={len(pe.sections)};",
        'const JNPreparedImport jn_prepared_imports[]={' + ','.join('{%d,%d,%s,%s}' % (slot, item['function'], json.dumps(item['library']), json.dumps(item['name'])) for slot, item in sorted(pe.imports.items())) + '};',
        f"const size_t jn_prepared_import_count={len(pe.imports)};"]
    metadata += ['const uint64_t jn_prepared_return_sites[]={' + ','.join(C(address) for address in return_sites or [0]) + '};',
                 f'const size_t jn_prepared_return_site_count={len(return_sites)};',
                 'const uint64_t jn_prepared_code_targets[]={' + ','.join(C(pe.base + address) for address in sorted(operations)) + '};',
                 f'const size_t jn_prepared_code_target_count={len(operations)};']
    metadata += [f'const uint32_t jn_prepared_tls_template={pe.tls["templateRVA"]},jn_prepared_tls_bytes={pe.tls["bytes"]},jn_prepared_tls_zeros={pe.tls["zeros"]},jn_prepared_tls_index={pe.tls["indexRVA"]};',
                 'const uint64_t jn_prepared_tls_callbacks[]={' + ','.join(C(target) for target in pe.tls['callbacks'] or [0]) + '};',
                 f'const size_t jn_prepared_tls_callback_count={len(pe.tls["callbacks"])};']
    resources=[item for item in pe.resources if isinstance(item["type"],int) and isinstance(item["identifier"],int)]
    metadata += ['const JNPreparedResource jn_prepared_resources[]={' + ','.join('{%d,%d,%d,%d,%d}' % (item['type'],item['identifier'],item['language'],item['rva'],item['bytes']) for item in resources or [dict(type=0,identifier=0,language=0,rva=0,bytes=0)]) + '};',
                 f'const size_t jn_prepared_resource_count={len(resources)};']
    output.mkdir(parents=True)
    if partial:
        # Diagnostic partial programs keep per-instruction native functions.
        # Do not force expansion of flag/memory helpers into every function;
        # that exhausts compiler memory on large C++ inputs even at -O0.
        declarations=[value.replace("__attribute__((always_inline))","") for value in declarations]
    generated = output / "PreparedProgram.c"
    generated.write_text("\n".join(declarations + body + metadata) + "\n")
    units=translation_units(declarations,body,metadata,operations,native_groups)
    binary_assets={}
    if large_image:
        # Native assembler embeds exact bytes without generating/compiling
        # hundreds of MB of C integer tokens. No game code or DRM is patched.
        if not units:
            units["PreparedProgram.c"]=generated.read_text()
        units["PreparedImage.S"],binary_assets=binary_image_storage(output,pe.raw,pe.image)
    for name,contents in units.items():
        (output / name).write_text(contents)
    if program_namespace:
        # Rename compiler-owned globals/functions only. Runtime guard/memory/API
        # helpers retain their shared process-aware implementations. Each native
        # translation remains immutable and bound to its exact original image.
        globals_to_rename=['original','image','guard_version','original_size','image_size','base','entry','input_sha256',
            'sections','section_count','imports','import_count','return_sites','return_site_count','code_targets','code_target_count',
            'tls_template','tls_bytes','tls_zeros','tls_index','tls_callbacks','tls_callback_count','resources','resource_count','execute']
        def namespace(text):
            for symbol in globals_to_rename:
                text=re.sub(r'\bjn_prepared_'+symbol+r'\b',program_namespace+'_'+symbol,text)
            return re.sub(r'\bprepared_group_(\d+)\b',program_namespace+r'_group_\1',text)
        export_rows=[]
        for item in pe.exports['entries']:
            kind={'hole':0,'code':1,'data':2,'forwarder':3}[item['kind']]
            for name in item['names'] or [None]:
                export_rows.append('{%d,%d,%d,%s}'%(item['rva'],item['ordinal'],kind,json.dumps(name)if name else 'NULL'))
        ns=program_namespace
        prelude='#include "PreparedPE.h"\nextern const uint64_t '+ns+'_code_targets[];\nextern const size_t '+ns+'_code_target_count;\n'
        descriptor='\nconst JNPreparedExport '+ns+'_exports[]={'+','.join(export_rows)+'};\n'
        descriptor+='const JNPreparedImageProgram '+ns+'_program={2,%d,%d,%s,%s_original,%s_image,%d,%d,%s,%s,\n'%(2 if pe.execution_windows else 1,bool(pe.tls['indexRVA'] or pe.tls['callbacks'] or pe.tls['bytes'] or pe.tls['zeros']),json.dumps(pe.exports['module']),ns,ns,len(pe.raw),len(pe.image),C(pe.base),C(pe.base+pe.entry))
        descriptor+='%s_sections,%d,%s_imports,%d,%s_return_sites,%d,%s_code_targets,%d,%s_exports,%d,%s_execute,\n'%(ns,len(pe.sections),ns,len(pe.imports),ns,len(return_sites),ns,len(operations),ns,len(export_rows),ns)
        descriptor+='{%d,%d,%d,%d,%d,%d,%s_tls_callbacks,%d}};\n'%(pe.tls['templateRVA'],pe.tls['bytes'],pe.tls['zeros'],pe.tls['indexRVA'],pe.tls['alignment'],pe.tls['callbackRVA'],ns,len(pe.tls['callbacks']))
        generated.write_text(prelude+namespace(generated.read_text())+descriptor)
        for name in units:
            text=prelude+namespace((output/name).read_text())
            if name=='PreparedEntry.c' or (len(units)==1 and name=='PreparedProgram.c'):text+=descriptor
            (output/name).write_text(text)
        (output/'PreparedProgram.h').write_text('#include "PreparedPE.h"\nextern const JNPreparedImageProgram '+ns+'_program;\n')
    tracked = [Path(__file__), Path(__file__).with_name("CompileBlocks.py"),
               Path(__file__).with_name("DecodeBlocks.c"), Path(__file__).with_name("PrepareInstructions.py"), Path(__file__).with_name("PrepareVectorInstructions.py"), Path(__file__).with_name("PrepareFloatingInstructions.py"), ROOT / "jsnow/Windows/PreparedFloatingPoint.h", Path(__file__).with_name("PEMetadata.py"), Path(__file__).with_name("PEImageStorage.py"), Path(__file__).with_name("PartitionPrepared.py"), Path(__file__).with_name("PreparedUnits.py"), ROOT / "Scripts/generate_aot_block_replay.py",
               ROOT / "jsnow/Windows/PreparedPE.c", ROOT / "jsnow/Windows/PreparedPE.h", ROOT / "jsnow/Windows/PreparedImageLifecycle.inc", ROOT / "jsnow/Windows/PreparedImageNamespace.inc", ROOT / "jsnow/Windows/PreparedSimpleCallbacks.inc", ROOT / "jsnow/Windows/PreparedAddressSpace.h",ROOT / "jsnow/Windows/PreparedCallbacks.h"]
    manifest = {"schema": "jsnow.prepared-pe/1", "scope": "Bounded Windows PE preparation; not general game preparation",
        "inputSHA256": sha(source), "inputBytes": len(pe.raw), "imageBytes": len(pe.image),
        "largeImageProfile":large_image,"maximumImageBytes":pe.maximum_image_bytes,
        "staticRootPolicy":"entry-and-TLS-only" if entry_startup else "entry-and-metadata",
        "entryStartupOnly":entry_startup,"metadataRootCandidates":len(pe.code_roots),
        "imageStorage":"binary-incbin" if large_image else "c-arrays","binaryAssets":binary_assets,
        "certificates":pe.certificates,"authenticodeTrustVerified":False,
        "entryRVA": pe.entry, "reachableInstructions": len(operations), "imports": pe.imports,
        "imageRole": "dll" if pe.is_dll else "executable", "exportMetadataEnabled": allow_exports, "exports": pe.exports,
        "programNamespace":program_namespace,"fixedPreparedBaseOnly":bool(program_namespace),
        "auxiliaryHeaders":{"PreparedProgram.h":sha(output/'PreparedProgram.h')} if program_namespace else {},
        "directFunctionCalls": sum(operation.get("control") == "call" for operation in operations.values()),
        "indirectFunctionCalls": sum(operation.get("control") == "indirect-call" for operation in operations.values()),
        "returnSites": return_sites,
        "operations": operations, "sourceSHA256": {str(path.relative_to(ROOT)): sha(path) for path in tracked},
        "decoderSHA256": sha(decoder), "generatedSourceSHA256": sha(generated),
        "interpreterFallbackAvailable": False, "runtimeCodeGeneration": False,
        "resumableNativeDispatch": True,"preparedInstructionGuardVersion":2 if pe.execution_windows else 1,
        "newCodeVersionEdgesRequireCoverage":bool(pe.execution_windows),
        "executionCodeWindows":[{"rva":w["rva"],"bytes":len(w["data"]),"sha256":w["sha256"],"provenanceSHA256":w["provenanceSHA256"]} for w in pe.execution_windows],
        "backendNamedImports": backend_imports, "tls": pe.tls,
        "resources":pe.resources,"loadConfiguration":pe.load_configuration,
        "exceptionDispatchImplemented": False,
        "partialPreparation": partial,
        "maximumStaticInstructions":maximum_instructions,
        "nativeBlockCalls": partial,
        "nativeDispatchGroups":native_groups,"maximumInstructionsPerNativeFunction":512,
        "translationUnits":{name:sha(output / name) for name in units},
        "unsupportedInstructions": [{"rva": address, "bytes": operation["bytes"]} for address, operation in sorted(operations.items()) if operation.get("control") == "unsupported"],
        "uploadIntegrated": False, "deviceRun": False, "gameplayQualified": False, "fpsQualified": False}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--decoder", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend-imports", action="store_true")
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--maximum-instructions",type=int,default=8192)
    parser.add_argument("--large-image",action="store_true",help="Bounded128MiB images and exact binary embedding; does not expand execution/API support")
    parser.add_argument("--entry-startup",action="store_true",help="Partial entry/TLS discovery only; unprepared indirect targets still stop")
    parser.add_argument("--export-metadata", action="store_true", help="Bounded export roots/metadata; not a process DLL loader")
    parser.add_argument("--program-namespace",help="Immutable auxiliary DLL descriptor, e.g. jn_leaf; fixed prepared base only")
    args = parser.parse_args()
    manifest = prepare(args.input.resolve(), args.decoder.resolve(), args.output.resolve(), args.backend_imports, args.partial,args.maximum_instructions,args.large_image,args.entry_startup,allow_exports=args.export_metadata,program_namespace=args.program_namespace)
    print(json.dumps({key: manifest[key] for key in ("inputSHA256", "reachableInstructions", "interpreterFallbackAvailable")}))


if __name__ == "__main__":
    main()
