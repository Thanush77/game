"""Narrow legacy UNPCKLPS XMM2,m128 RIP-relative offline emission.

This source is not admission of a game site. A preparation builder must pass
an explicit address set. The first accepted subset requires aligned, fully
readable m128; no claim is made about a CPU's optional low-64-bit-only fetch.
Intel SDM volume 2B, UNPCKLPS, printed pages 4-738 through 4-742.
"""


def emit(operation, address):
    if (operation.get('opcode') != 0x114 or operation.get('registerOperand')
            or not operation.get('ripRelative') or operation.get('address64') is not True
            or operation.get('length') != 7 or operation.get('reg') != 2
            or operation.get('rm') != 5
            or any(operation.get(k, 0) for k in
                   ('segment', 'locked', 'repeat', 'operand16', 'rex', 'rexW'))):
        return None
    try:
        encoded = bytes.fromhex(operation.get('bytes', ''))
    except (TypeError, ValueError):
        return None
    if len(encoded) != 7 or encoded[:3] != b'\x0f\x14\x15':
        return None
    displacement = int.from_bytes(encoded[3:], 'little', signed=True)
    if operation.get('displacement') != displacement:
        return None
    effective = (address + 7 + displacement) & ((1 << 64) - 1)
    return [
        f'    const uint64_t unpack_address=UINT64_C(0x{effective:x});',
        '    if(unpack_address&15U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);',
        '    const uint8_t *unpack_source=jn_prepared_memory(cpu,unpack_address,16,0);',
        '    if(!unpack_source)return 0;',
        '    uint8_t unpacked_low[16];',
        '    memcpy(unpacked_low,cpu->xmm[2],4);',
        '    memcpy(unpacked_low+4,unpack_source,4);',
        '    memcpy(unpacked_low+8,cpu->xmm[2]+4,4);',
        '    memcpy(unpacked_low+12,unpack_source+4,4);',
        '    memcpy(cpu->xmm[2],unpacked_low,16);',
    ]


def install(module, admitted_addresses):
    """Extend only an explicit set; retain every previous emitter decision."""
    admitted_addresses = frozenset(admitted_addresses)
    previous = module.vector_instruction

    def extended(operation, address):
        prior = previous(operation, address)
        if prior is not None:
            return prior
        return emit(operation, address) if address in admitted_addresses else None

    module.vector_instruction = extended
    return previous
