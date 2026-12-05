"""Narrow, bit-preserving legacy UNPCKHPS register translation.

Only unprefixed 0F15 /r with two low-bank XMM registers is newly supported.
Memory, extended-register, address-size and repeat/segment/lock forms remain
with the prior emitter. This is an offline compiler addition, not a runtime.
"""


def emit(operation, address):
    del address
    if (operation.get('opcode')!=0x115 or not operation.get('registerOperand')
            or not operation.get('address64',True)
            or any(operation.get(k,0)for k in ('segment','locked','repeat','operand16','rex','rexW'))):
        return None
    dst,src=operation['reg'],operation['rm']
    if not(0<=dst<8 and 0<=src<8):return None
    if operation.get('length')!=3 or operation.get('bytes')!=bytes((15,21,192+dst*8+src)).hex():return None
    # Copy into a temporary before touching the destination: source==destination
    # must duplicate each original high lane, not read a lane already overwritten.
    return ['    uint8_t unpacked_high[16];',
            f'    memcpy(unpacked_high,cpu->xmm[{dst}]+8,4);',
            f'    memcpy(unpacked_high+4,cpu->xmm[{src}]+8,4);',
            f'    memcpy(unpacked_high+8,cpu->xmm[{dst}]+12,4);',
            f'    memcpy(unpacked_high+12,cpu->xmm[{src}]+12,4);',
            f'    memcpy(cpu->xmm[{dst}],unpacked_high,16);']


def install(module, admitted_addresses=None):
    prior=module.vector_instruction
    def extended(operation,address):
        previous=prior(operation,address)
        if previous is not None:return previous
        if admitted_addresses is not None and address not in admitted_addresses:return None
        return emit(operation,address)
    module.vector_instruction=extended
    return prior
