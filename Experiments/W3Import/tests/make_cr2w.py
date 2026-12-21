"""A small CR2W file laid out as w3_cr2w.h describes (for the reader's own tests; real game files will be the real test)."""
import struct, sys, zlib
names = ['', 'CMesh', 'autoHideDistance', 'Float', 'isStatic', 'Bool', 'materials', 'array:2,0,handle:IMaterial']
strings = b''; offs = []
for n in names: offs.append(len(strings)); strings += n.encode() + b'\0'
imports = [('engine\\materials\\graph\\pbr_std.w2mg', 'CMaterialGraph')]
for p, c in imports:
    if c not in names: names.append(c); offs.append(len(strings)); strings += c.encode() + b'\0'
ioffs = []
for p, c in imports: ioffs.append(len(strings)); strings += p.encode() + b'\0'
def prop(name, typ, value): return struct.pack('<HHI', names.index(name), names.index(typ), len(value) + 4) + value
data = b'\0' + prop('autoHideDistance', 'Float', struct.pack('<f', 120.0)) + prop('isStatic', 'Bool', b'\1') + prop('materials', 'array:2,0,handle:IMaterial', struct.pack('<Ii', 1, -1)) + b'\0\0' + b'COOKEDDATA'
head_size = 4 + 36 + 120
o_str = head_size; o_names = o_str + len(strings); o_imp = o_names + 8 * len(names); o_exp = o_imp + 8 * len(imports); o_data = o_exp + 24
tables = [(o_str, len(strings)), (o_names, len(names)), (o_imp, len(imports)), (0, 0), (o_exp, 1), (0, 0), (0, 0), (0, 0), (0, 0), (0, 0)]
body = strings + b''.join(struct.pack('<II', o, zlib.crc32(n.encode())) for o, n in zip(offs, names)) + b''.join(struct.pack('<IHH', io, names.index(c), 0) for io, (p, c) in zip(ioffs, imports))
body += struct.pack('<HHIIIII', names.index('CMesh'), 8192, 0, len(data), o_data, 0, zlib.crc32(data)) + data
hdr = struct.pack('<IIQIIIII', 163, 0, 0, 0, head_size + len(body), 0, 0, 1)
out = b'CR2W' + hdr + b''.join(struct.pack('<III', o, c, 0) for o, c in tables) + body
open(sys.argv[1], 'wb').write(out); print(len(out), 'bytes')
