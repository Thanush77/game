"""Offline emission of exact IDIV dword [RBX+36], scoped by title addresses.

The quotient truncates toward zero; the remainder keeps the dividend's sign.
Unsigned magnitudes avoid signed C overflow, including INT64_MIN / -1. A guest
divide exception is an explicit unsupported boundary before outputs change:
this helper does not implement Windows exception delivery. Arithmetic flags
are architecturally undefined and are deterministically retained by the model.
"""


def signed_div32(operation, address):
    del address
    if (operation.get('bytes') != 'f77b24' or operation.get('opcode') != 0xf7
            or operation.get('kind') != 0 or operation.get('alu') != 7
            or operation.get('reg') != 7 or operation.get('rm') != 3
            or operation.get('length') != 3 or operation.get('width') != 4
            or operation.get('registerOperand') is not False
            or operation.get('address64') is not True
            or operation.get('base') != 3 or operation.get('index') != -1
            or operation.get('scale') != 0 or operation.get('ripRelative') is not False
            or operation.get('displacement') != 36 or operation.get('immediate') != 0
            or any(operation.get(key, 0) for key in
                   ('segment', 'locked', 'repeat', 'operand16', 'rex', 'rexW'))):
        return None
    return [
        '    uint64_t signed_div_address=cpu->reg[3]+UINT64_C(36);',
        '    const uint8_t *signed_div_source=jn_prepared_memory(cpu,signed_div_address,4,0);',
        '    if(!signed_div_source)return 0;',
        '    uint32_t signed_divisor;memcpy(&signed_divisor,signed_div_source,4);',
        '    if(!signed_divisor)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);',
        '    uint64_t signed_div_bits=((uint64_t)(uint32_t)cpu->reg[2]<<32)|(uint32_t)cpu->reg[0];',
        '    unsigned signed_div_negative=(unsigned)(signed_div_bits>>63),signed_divisor_negative=signed_divisor>>31;',
        '    uint64_t signed_div_magnitude=signed_div_negative ? (~signed_div_bits+UINT64_C(1)):signed_div_bits;',
        '    uint32_t signed_divisor_magnitude=signed_divisor_negative ? (~signed_divisor+1U):signed_divisor;',
        '    uint64_t signed_div_quotient=signed_div_magnitude/signed_divisor_magnitude;',
        '    unsigned signed_div_quotient_negative=signed_div_negative^signed_divisor_negative;',
        '    uint64_t signed_div_limit=signed_div_quotient_negative ? UINT64_C(0x80000000):UINT64_C(0x7fffffff);',
        '    if(signed_div_quotient>signed_div_limit)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);',
        '    uint32_t signed_div_q=(uint32_t)signed_div_quotient;',
        '    uint32_t signed_div_r=(uint32_t)(signed_div_magnitude%signed_divisor_magnitude);',
        '    cpu->reg[0]=signed_div_quotient_negative ? (~signed_div_q+1U):signed_div_q;',
        '    cpu->reg[2]=signed_div_negative ? (~signed_div_r+1U):signed_div_r;',
    ]


emit = signed_div32


def install(module, admitted_addresses):
    admitted = frozenset(admitted_addresses)
    previous = module.special_instruction

    def extended(operation, address):
        prior = previous(operation, address)
        if prior is not None:
            return prior
        return signed_div32(operation, address) if address in admitted else None

    module.special_instruction = extended
    return previous
