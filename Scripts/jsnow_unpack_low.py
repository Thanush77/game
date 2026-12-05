"""Narrow, bit-preserving legacy UNPCKLPS register translation.

Only unprefixed 0F14 /r with two low-bank XMM registers is newly supported.
Memory, extended-register, address-size and repeat/segment/lock forms remain
with the prior emitter. This is an offline compiler addition, not a runtime.
"""


def emit(operation, address):
    del address
    if (operation.get('opcode')!=0x114 or not operation.get('registerOperand')
            or not operation.get('address64',True)
            or any(operation.get(k,0)for k in ('segment','locked','repeat','operand16','rex','rexW'))):
        return None
    dst,src=operation['reg'],operation['rm']
    if not(0<=dst<8 and 0<=src<8):return None
    if operation.get('length')!=3 or operation.get('bytes')!=bytes((15,20,192+dst*8+src)).hex():return None
    # Copy into a temporary before touching the destination: source==destination
    # must duplicate each original low lane, not read a lane already overwritten.
    return ['    uint8_t unpacked_low[16];',
            f'    memcpy(unpacked_low,cpu->xmm[{dst}],4);',
            f'    memcpy(unpacked_low+4,cpu->xmm[{src}],4);',
            f'    memcpy(unpacked_low+8,cpu->xmm[{dst}]+4,4);',
            f'    memcpy(unpacked_low+12,cpu->xmm[{src}]+4,4);',
            f'    memcpy(cpu->xmm[{dst}],unpacked_low,16);']


def install(module):
    prior=module.vector_instruction
    def extended(operation,address):
        previous=prior(operation,address)
        return previous if previous is not None else emit(operation,address)
    module.vector_instruction=extended
    return prior
