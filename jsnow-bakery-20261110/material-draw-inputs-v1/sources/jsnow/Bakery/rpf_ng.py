# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline RPF7 NG decoding; caller supplies all material, none is embedded.

Cipher layout: Neodymium's MIT-licensed GTACrypto.cs. Mask/random-stream
behavior checked against the public-domain rpf-archive-rs implementation.
External compatibility data is an explicit research input, not app content.
Material remains in memory and must never be printed or serialized to logs.
"""
import ctypes
import hashlib
import re
import struct
import zlib

KEY_BYTES = 101 * 272
TABLE_BYTES = 17 * 16 * 1024
MATERIAL_BYTES = KEY_BYTES + TABLE_BYTES + 256
REFERENCE_SHA256 = "0417c3efb9882d588bf1702567cec9828658d44265f691179517de4491847f6e"
FINGERPRINT_SET_SHA256 = "ba394aa22d54cea0038edb4253310861dcb61a59d0c43efe3d3be29fc09f4838"
MASK = (1 << 32) - 1


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def primary_fingerprints(reference):
    require(isinstance(reference, bytes) and hashlib.sha256(reference).hexdigest() == REFERENCE_SHA256,
            "ng-primary-profile-identity")
    text = reference.decode("utf-8-sig")
    facts = {}
    for symbol, count in (("PC_NG_KEY_HASHES", 101), ("PC_NG_DECRYPT_TABLE_HASHES", 272)):
        part = text.split(symbol + " =", 1)[1].split("};", 1)[0]
        rows = [bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", row))
                for row in re.findall(r"new byte\[\]\s*\{([^}]+)\}", part)]
        require(len(rows) == count and all(len(row) == 20 for row in rows), "ng-primary-profile-count")
        facts[symbol] = tuple(rows)
    for symbol in ("PC_AES_KEY_HASH", "PC_LUT_HASH"):
        part = text.split(symbol + " =", 1)[1].split(";", 1)[0]
        row = bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", part))
        require(len(row) == 20, "ng-primary-single-fingerprint")
        facts[symbol] = row
    return facts


def joaat_bytes(data):
    value = 0
    for byte in data:
        value = (value + byte) & MASK
        value = (value + (value << 10)) & MASK
        value ^= value >> 6
    value = (value + (value << 3)) & MASK
    value ^= value >> 11
    return (value + (value << 15)) & MASK


class _LegacyRandom:
    """The seeded subtractive .NET Framework byte stream used by the wrapper."""
    def __init__(self, seed):
        require(type(seed) is int and -(1 << 31) <= seed < (1 << 31), "ng-random-seed")
        subtraction = (1 << 31) - 1 if seed == -(1 << 31) else abs(seed)
        array = [0] * 56
        def signed(value):
            return ((value + (1 << 31)) & MASK) - (1 << 31)
        mj, mk = signed(161803398 - subtraction), 1
        array[55] = mj
        for i in range(1, 55):
            index = (21 * i) % 55
            array[index] = mk
            mk = signed(mj - mk)
            if mk < 0:
                mk = signed(mk + 2147483647)
            mj = array[index]
        for _ in range(4):
            for i in range(1, 56):
                array[i] = signed(array[i] - array[1 + (i + 30) % 55])
                if array[i] < 0:
                    array[i] = signed(array[i] + 2147483647)
        self._array, self._a, self._b = array, 0, 21

    def next_byte(self):
        a, b = self._a + 1, self._b + 1
        if a >= 56:
            a = 1
        if b >= 56:
            b = 1
        result = self._array[a] - self._array[b]
        if result == 2147483647:
            result -= 1
        if result < 0:
            result += 2147483647
        self._array[a], self._a, self._b = result, a, b
        return result % 256


def _aes_ecb_decode(data, key):
    require(isinstance(data, bytes) and isinstance(key, bytes) and len(key) == 32, "ng-aes-input")
    size = len(data) // 16 * 16
    if not size:
        return data
    library = ctypes.CDLL("/usr/lib/system/libcommonCrypto.dylib")
    call = library.CCCrypt
    call.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                     ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                     ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    call.restype = ctypes.c_int32
    key_buffer, input_buffer = ctypes.create_string_buffer(key), ctypes.create_string_buffer(data[:size])
    output, moved = ctypes.create_string_buffer(size), ctypes.c_size_t(0)
    # Apple CommonCrypto: decrypt, AES, ECB, no padding; partial tail is unchanged.
    status = call(1, 0, 2, key_buffer, 32, None, input_buffer, size, output, size, ctypes.byref(moved))
    require(status == 0 and moved.value == size, "ng-aes-transform")
    return output.raw[:size] + data[size:]


class NGMaterial:
    __slots__ = ("_keys", "_tables", "_lookup", "profile", "provenance")

    def __init__(self, expanded_keys, tables, lookup, facts):
        public_facts = (b"".join(facts["PC_NG_KEY_HASHES"]) + b"".join(facts["PC_NG_DECRYPT_TABLE_HASHES"])
                        + facts["PC_AES_KEY_HASH"] + facts["PC_LUT_HASH"])
        require(hashlib.sha256(public_facts).hexdigest() == FINGERPRINT_SET_SHA256, "ng-public-profile-identity")
        require(isinstance(expanded_keys, bytes) and len(expanded_keys) == KEY_BYTES
                and isinstance(tables, bytes) and len(tables) == TABLE_BYTES
                and isinstance(lookup, bytes) and len(lookup) == 256, "ng-material-size")
        for data, width, field in ((expanded_keys, 272, "PC_NG_KEY_HASHES"),
                                   (tables, 1024, "PC_NG_DECRYPT_TABLE_HASHES")):
            require(len(facts[field]) == len(data) // width, "ng-material-profile-count")
            for i, expected in enumerate(facts[field]):
                require(hashlib.sha1(data[i * width:(i + 1) * width]).digest() == expected,
                        "ng-material-fingerprint")
        require(hashlib.sha1(lookup).digest() == facts["PC_LUT_HASH"], "ng-lookup-fingerprint")
        self._keys = tuple(struct.unpack_from("<68I", expanded_keys, i * 272) for i in range(101))
        self._tables = struct.unpack("<69632I", tables)
        self._lookup = lookup
        self.profile = "gta-pc-ng-101x17-primary-fingerprints-v1"
        self.provenance = None

    def name_hash(self, name):
        require(isinstance(name, str) and name and len(name) <= 255
                and not any(c in name for c in "/\\\0"), "ng-basename")
        encoded = name.encode("latin-1", errors="strict")
        value = 0
        for byte in encoded:
            temp = ((self._lookup[byte] + value) * 1025) & MASK
            value = temp ^ (temp >> 6)
        temp = (9 * value) & MASK
        return (32769 * ((temp >> 11) ^ temp)) & MASK

    def key_index(self, name, file_bytes):
        require(type(file_bytes) is int and 0 <= file_bytes <= MASK, "ng-file-length")
        return ((self.name_hash(name) + file_bytes + 61) & MASK) % 101

    def decrypt(self, data, name, file_bytes):
        require(isinstance(data, bytes) and len(data) <= 2 * 1_048_576, "ng-data-bound")
        key = self._keys[self.key_index(name, file_bytes)]
        straight = ((0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11), (12, 13, 14, 15))
        mixed = ((0, 7, 10, 13), (1, 4, 11, 14), (2, 5, 8, 15), (3, 6, 9, 12))
        output = bytearray(data)
        for start in range(0, len(data) // 16 * 16, 16):
            block = data[start:start + 16]
            for round_ in range(17):
                words = []
                for word, columns in enumerate(straight if round_ in (0, 1, 16) else mixed):
                    value = key[round_ * 4 + word]
                    for column in columns:
                        value ^= self._tables[round_ * 4096 + column * 256 + block[column]]
                    words.append(value)
                block = struct.pack("<4I", *words)
            output[start:start + 16] = block
        return bytes(output)


def material_from_owned_executable(executable, expected_sha256, aes_offset, lookup_offset,
                                   encrypted_reference, expected_reference_sha256, fingerprints):
    """Explicit research loader. Verifies original identity and every material slot.

    The external wrapper supplies NG format constants; the owned executable
    supplies its AES key and lookup table. This does not derive absent tables
    from the AES key alone and does not authorize redistributing the wrapper.
    """
    require(isinstance(executable, bytes) and len(executable) <= 128 * 1_048_576
            and hashlib.sha256(executable).hexdigest() == expected_sha256, "ng-owned-executable-identity")
    require(type(aes_offset) is int and 0 <= aes_offset <= len(executable) - 32
            and type(lookup_offset) is int and 0 <= lookup_offset <= len(executable) - 256, "ng-owned-material-range")
    key, lookup = executable[aes_offset:aes_offset + 32], executable[lookup_offset:lookup_offset + 256]
    require(hashlib.sha1(key).digest() == fingerprints["PC_AES_KEY_HASH"]
            and hashlib.sha1(lookup).digest() == fingerprints["PC_LUT_HASH"], "ng-owned-material-fingerprint")
    require(isinstance(encrypted_reference, bytes) and 16 <= len(encrypted_reference) <= 1_048_576
            and hashlib.sha256(encrypted_reference).hexdigest() == expected_reference_sha256, "ng-external-reference-identity")
    seed = joaat_bytes(key)
    if seed >= (1 << 31):
        seed -= 1 << 32
    random = _LegacyRandom(seed)
    masked = bytearray(encrypted_reference)
    for _ in range(4):
        for i in range(len(masked)):
            masked[i] = (masked[i] - random.next_byte()) & 255
    decoded = _aes_ecb_decode(bytes(masked), key)
    inflater = zlib.decompressobj(-15)
    try:
        body = inflater.decompress(decoded, MATERIAL_BYTES + 257)
    except zlib.error as error:
        raise ValueError("ng-external-reference-decompression") from error
    require(inflater.eof and not inflater.unconsumed_tail and MATERIAL_BYTES <= len(body) <= MATERIAL_BYTES + 256,
            "ng-external-reference-size")
    require(body[KEY_BYTES + TABLE_BYTES:KEY_BYTES + TABLE_BYTES + 256] == lookup,
            "ng-wrapper-owned-lookup-mismatch")
    material = NGMaterial(body[:KEY_BYTES], body[KEY_BYTES:KEY_BYTES + TABLE_BYTES], lookup, fingerprints)
    material.provenance = {"ownedExecutableSHA256": expected_sha256,
                           "externalEncryptedReferenceSHA256": expected_reference_sha256,
                           "fingerprintReferenceSHA256": REFERENCE_SHA256,
                           "researchOnly": True, "appBundled": False}
    return material
