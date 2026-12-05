"""Preserve a bounded PE64 delay-import description without resolving it.

This parser never writes the image, adds ordinary imports or admits thunk code.
Its deliberately small subset uses RVA descriptors, ASCII names, initially
unresolved in-image thunks and a zero module handle. Runtime delay loading is
outside this metadata profile.
"""
import hashlib
import re
import struct


MAX_DESCRIPTOR_SLOTS = 32       # Includes the all-zero descriptor terminator.
MAX_THUNK_SLOTS = 256           # Includes each table's zero terminator.
MAX_TOTAL_SYMBOLS = 4096
MAX_STRING_BYTES = 128          # Includes the terminating NUL.


def delay_import_metadata(pe):
    """Return ``(metadata_or_None, sorted_half_open_protected_RVA_ranges)``.

    Ranges are data even when a PE section is executable. Aliased tables and
    strings are outside this subset, including exact duplicate ranges. Bound
    table values remain opaque; they are never trusted as resolved addresses.
    """
    if 13 not in pe.directories:
        return None, []
    start, size = pe.directories[13]
    if (type(start) is not int or type(size) is not int or not start or
            size < 64 or size % 32 or size > MAX_DESCRIPTOR_SLOTS * 32):
        raise ValueError("Invalid bounded delay-import directory")
    claimed = []
    forbidden = [*getattr(pe, "import_data_ranges", ()),
                 *getattr(pe, "export_data_ranges", ())]
    if 1 in pe.directories:
        rva, length = pe.directories[1]
        forbidden.append((rva, rva + length))

    def read(rva, length, permissions=1):
        if (type(rva) is not int or type(length) is not int or not rva or
                length <= 0 or rva > 0xffffffff or length > 0x100000000-rva):
            raise ValueError("Invalid delay-import RVA extent")
        return pe.read(rva, length, permissions)

    def claim(kind, rva, length, permissions=1):
        data = read(rva, length, permissions)
        last = rva + length
        if any(rva < end and first < last for first, end in forbidden):
            raise ValueError("Delay-import data aliases ordinary import/export metadata")
        if any(rva < end and first < last for first, end, _ in claimed):
            raise ValueError("Overlapping delay-import tables or names")
        claimed.append((rva, last, kind))
        return data

    def ascii_string(rva):
        data = bytearray()
        for offset in range(MAX_STRING_BYTES):
            value = read(rva + offset, 1)[0]
            if not value:
                if not data:
                    raise ValueError("Empty delay-import name")
                return data.decode("ascii"), len(data) + 1
            if not 0x21 <= value <= 0x7e:
                raise ValueError("Non-printable/non-ASCII delay-import name")
            data.append(value)
        raise ValueError("Unterminated/overlarge delay-import name")

    directory = claim("directory", start, size)
    descriptors, modules, total = [], set(), 0
    terminated = False
    for offset in range(0, size, 32):
        fields = struct.unpack_from("<8I", directory, offset)
        if not any(fields):
            if any(directory[offset:]):
                raise ValueError("Nonzero delay-import directory tail")
            terminated = True
            break
        attributes, name_rva, module_rva, iat_rva, int_rva, biat_rva, uiat_rva, timestamp = fields
        if attributes != 1:
            raise ValueError("Only RVA-based delay-import descriptors are supported")
        if any(rva & 7 for rva in (module_rva, iat_rva, int_rva, biat_rva, uiat_rva)):
            raise ValueError("Unaligned PE64 delay-import table/module handle")
        library, length = ascii_string(name_rva)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.[dD][lL][lL]", library):
            raise ValueError("Unsupported delay-import library name")
        if library.lower() in modules:
            raise ValueError("Duplicate delay-import library")
        modules.add(library.lower())
        claim("library-name", name_rva, length)
        module = claim("module-handle", module_rva, 8, 3)
        if any(module):
            raise ValueError("Only an initially null delay-import module handle is supported")
        symbols = []
        for index in range(MAX_THUNK_SLOTS):
            value = struct.unpack("<Q", read(int_rva + index * 8, 8))[0]
            if not value:
                break
            if value & (1 << 63):
                if value & 0x7fffffffffff0000 or not value & 0xffff:
                    raise ValueError("Malformed delay-import ordinal")
                symbols.append({"ordinal": value & 0xffff})
            else:
                if value > 0x7fffffff:
                    raise ValueError("Malformed delay-import hint/name RVA")
                hint = struct.unpack("<H", read(value, 2))[0]
                name, length = ascii_string(value + 2)
                claim("hint-name", value, length + 2)
                symbols.append({"name": name, "hint": hint})
        else:
            raise ValueError("Unterminated/overlarge delay-import name table")
        if not symbols or total + len(symbols) > MAX_TOTAL_SYMBOLS:
            raise ValueError("Empty/overlarge delay-import symbol set")
        total += len(symbols)
        table_bytes = (len(symbols) + 1) * 8
        name_table = claim("name-table", int_rva, table_bytes)
        address_table = claim("address-table", iat_rva, table_bytes, 3)
        addresses = struct.unpack("<" + "Q" * (len(symbols) + 1), address_table)
        if addresses[-1]:
            raise ValueError("Delay-import address table has no matching terminator")
        for target in addresses[:-1]:
            if target < pe.base or target - pe.base > 0xffffffff:
                raise ValueError("Delay-import initial thunk is outside its image")
            pe.read(target - pe.base, 1, 5)
        optional = {}
        for kind, rva in (("bound-table", biat_rva), ("unload-table", uiat_rva)):
            if not rva:
                continue
            data = claim(kind, rva, table_bytes)
            if any(data[-8:]):
                raise ValueError("Delay-import optional table has no matching terminator")
            if kind == "unload-table" and data != address_table:
                raise ValueError("Delay-import unload table differs from the original IAT")
            optional[kind] = hashlib.sha256(data).hexdigest()
        descriptors.append({"descriptorRVA": start + offset, "attributes": attributes,
            "library": library.lower(), "originalLibraryName": library,
            "moduleHandleRVA": module_rva, "initialModuleHandle": 0,
            "iatRVA": iat_rva, "intRVA": int_rva, "boundIATRVA": biat_rva,
            "unloadIATRVA": uiat_rva, "timestamp": timestamp,
            "symbols": symbols, "initialThunkVAs": list(addresses[:-1]),
            "nameTableSHA256": hashlib.sha256(name_table).hexdigest(),
            "addressTableSHA256": hashlib.sha256(address_table).hexdigest(),
            "optionalTableSHA256": optional})
    if not terminated or not descriptors:
        raise ValueError("Unterminated/empty delay-import descriptor set")
    ranges = sorted((first, last) for first, last, _ in claimed)
    # Initial thunk targets must be code rather than one of the data ranges
    # discovered later in this parse. No new code roots are added here.
    for descriptor in descriptors:
        for target in descriptor["initialThunkVAs"]:
            rva = target - pe.base
            if any(first <= rva < last for first, last in ranges):
                raise ValueError("Delay-import thunk aliases delay metadata")
    if any(first <= pe.entry < last for first, last in ranges):
        raise ValueError("PE entry aliases delay-import metadata")
    for callback in getattr(pe, "tls", {}).get("callbacks", ()):
        rva = callback - pe.base
        if any(first <= rva < last for first, last in ranges):
            raise ValueError("TLS callback aliases delay-import metadata")
    for item in (getattr(pe, "exports", None) or {}).get("entries", ()):
        if item["kind"] == "code" and any(first <= item["rva"] < last for first, last in ranges):
            raise ValueError("Code export aliases delay-import metadata")
    return {"schema": "jsnow.preserved-delay-import-metadata/1",
        "directoryRVA": start, "directoryBytes": size,
        "directorySHA256": hashlib.sha256(directory).hexdigest(),
        "descriptors": descriptors, "symbolCount": total,
        "maximumDescriptorSlotsIncludingTerminator": MAX_DESCRIPTOR_SLOTS,
        "maximumThunkSlotsIncludingTerminator": MAX_THUNK_SLOTS,
        "maximumTotalSymbols": MAX_TOTAL_SYMBOLS,
        "originalImageBytesPreserved": True, "ordinaryImportsChanged": False,
        "runtimeResolutionImplemented": False, "thunkCodeAdmitted": False,
        "boundAddressesTrusted": False}, ranges
