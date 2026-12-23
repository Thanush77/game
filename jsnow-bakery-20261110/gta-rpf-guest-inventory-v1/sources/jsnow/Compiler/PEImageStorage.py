"""Exact binary image embedding for larger prepared PEs; no executable patching."""
import hashlib


def binary_image_storage(output, original, image):
    assets={}
    assembly=['#ifdef __APPLE__', '.section __TEXT,__const', '#define SYMBOL(name) _##name',
              '#else', '.section .rodata', '#define SYMBOL(name) name', '#endif']
    for symbol,name,data in [('jn_prepared_original','PreparedOriginal.bin',original),
                             ('jn_prepared_image','PreparedImage.bin',image)]:
        (output/name).write_bytes(data)
        assets[name]=hashlib.sha256(data).hexdigest()
        assembly += ['.balign 16',f'.globl SYMBOL({symbol})',f'SYMBOL({symbol}):',f'.incbin "{name}"']
    assembly += ['#ifndef __APPLE__','.section .note.GNU-stack,"",@progbits','#endif']
    return '\n'.join(assembly)+'\n',assets
