"""Offline emission of bare DIV ECX/EBP, scoped by admitted code addresses.

This is a source-preparation extension, not an interpreter or a game result.
The reached insertion routine and its captured rehash helper use these forms.
Their actual execution must be observed separately from this instruction proof.
"""


def unsigned_div32(operation, address):
    del address
    register = operation.get('rm')
    if (operation.get('opcode') != 0xf7 or operation.get('alu') != 6 or operation.get('width') != 4
            or not operation.get('registerOperand') or register not in (1, 5)
            or operation.get('reg') != 6 or operation.get('length') != 2
            or operation.get('bytes') != bytes((0xf7, 0xf0+register)).hex() or not operation.get('address64', True)
            or any(operation.get(k, 0) for k in ('segment', 'locked', 'repeat', 'operand16', 'rex', 'rexW'))):
        return None
    # Intel DIV r/m32 divides unsigned EDX:EAX by the DWORD operand. The
    # quotient must fit EAX; writing EAX/EDX zero-extends the full registers.
    # Preserve architecturally undefined arithmetic flags, as existing DIV
    # forms do. Guest #DE delivery is not implemented: stop before mutation.
    return [
        f'    uint32_t divisor=(uint32_t)cpu->reg[{register}],high=(uint32_t)cpu->reg[2],low=(uint32_t)cpu->reg[0];',
        '    if(!divisor || high>=divisor)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);',
        '    uint64_t dividend=((uint64_t)high<<32)|low;',
        '    uint32_t quotient=(uint32_t)(dividend/divisor),remainder=(uint32_t)(dividend%divisor);',
        '    cpu->reg[0]=quotient;cpu->reg[2]=remainder;',
    ]


def install(module, admitted_addresses):
    previous = module.special_instruction
    admitted = frozenset(admitted_addresses)

    def dispatch(operation, address):
        prior = previous(operation, address)
        if prior is not None:
            return prior
        if address not in admitted:
            return None
        return unsigned_div32(operation, address)

    module.special_instruction = dispatch
    return previous
