"""Test vectors for w3_bundle.cpp: synthetic POTATO70 bundles holding the same files under every compression the game uses.
Usage: make_bundles.py OUT_DIR DOBOZ_COMPRESSOR   (the compressor is the reference Doboz library's, built for the test only)"""
import os, struct, subprocess, sys, tempfile, zlib, random
import lz4.block, snappy

def doboz(data, tool):
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'in'), os.path.join(t, 'out'); open(a, 'wb').write(data); subprocess.check_call([tool, a, b]); return open(b, 'rb').read()

def samples():
    rng = random.Random(7)
    text = (b'CR2W' + b'the quick brown fox jumps over the lazy dog ' * 800)
    noise = bytes(rng.getrandbits(8) for _ in range(70_000))
    mixed = bytearray()
    for i in range(300): mixed += struct.pack('<fff', i * 0.5, -i, 3.25) + bytes([i % 7]) * (i % 37)
    return {'environment\\textures\\big_text.xbm': text, 'characters\\models\\noise.w2mesh': noise, 'levels\\novigrad\\mixed.w2l': bytes(mixed), 'empty\\zero.bin': b''}

def bundle(files, codec, tool):
    names = list(files); toc = bytearray(); body = bytearray(); data_start = 0x20 + 0x140 * len(names)
    offset = (data_start + 4095) // 4096 * 4096; blobs = []
    for n in names:
        raw = files[n]
        z = {0: lambda d: d, 1: zlib.compress, 2: snappy.compress, 3: lambda d: doboz(d, tool) if d else d,
             4: lambda d: lz4.block.compress(d, store_size=False), 5: lambda d: lz4.block.compress(d, mode='high_compression', store_size=False)}[codec](raw)
        c = codec if raw else 0
        if not raw: z = b''                                        # an empty file is stored, whatever the bundle's codec
        e = n.encode('latin-1').ljust(256, b'\0') + bytes(16) + struct.pack('<IIIIII', 0, len(raw), len(z), offset, 0, 0) + bytes(16) + struct.pack('<II', zlib.crc32(raw), c)
        assert len(e) == 0x140; toc += e; blobs.append((offset, z)); offset = (offset + len(z) + 4095) // 4096 * 4096
    out = bytearray(b'POTATO70' + struct.pack('<III', offset, 0, len(toc)) + bytes(12) + toc)
    for o, z in blobs: out += bytes(o - len(out)); out += z
    return bytes(out)

if __name__ == '__main__':
    out, tool = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); files = samples()
    for codec in range(6): open(os.path.join(out, f'codec{codec}.bundle'), 'wb').write(bundle(files, codec, tool))
    for n, d in files.items(): open(os.path.join(out, n.replace('\\', '_')), 'wb').write(d)
    print('wrote 6 bundles and', len(files), 'reference files to', out)
