"""Emit bounded native SSE floating-point operations; no runtime decoding."""
from CompileBlocks import C, address as operand_address


def floating_instruction(operation, address):
    if not operation.get("address64", True) or operation["segment"] or operation["locked"]:
        return None
    opcode, repeat, prefix = operation["opcode"], operation["repeat"], operation["operand16"]
    register = operation["reg"]
    scalar = repeat in (2, 3) and not prefix
    width = 8 if repeat == 2 or prefix else 4
    binary = {0x158: 0, 0x15c: 1, 0x159: 2, 0x15e: 3, 0x15d: 4, 0x15f: 5}
    conversion = scalar and opcode in (0x12a, 0x12c, 0x15a)
    compare = not repeat and opcode in (0x12e, 0x12f)
    predicate = opcode==0x1c2 and (scalar or not repeat) and operation["immediate"]<=7
    if not (opcode in binary and (scalar or not repeat) or conversion or compare or predicate):
        return None
    lanes = 1 if scalar or compare or conversion else 16 // width
    operand_width = (8 if operation["rexW"] else 4) if opcode == 0x12a else lanes * width
    lines = []
    if operation["registerOperand"]:
        operand = f"cpu->xmm[{operation['rm']}]"
        integer = f"cpu->reg[{operation['rm']}]"
    else:
        expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(address))
        lines += [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{operand_width},0);", "    if(!operand)return 0;"]
        operand = "operand"
        integer = "integer_operand"
        if opcode == 0x12a:
            lines += ["    uint64_t integer_operand=0;", f"    memcpy(&integer_operand,operand,{operand_width});"]
    if opcode in binary:
        call = f"jn_fp_binary(cpu,{binary[opcode]},{width},{lanes},cpu->xmm[{register}],{operand})"
    elif opcode == 0x12a:
        call = f"jn_fp_from_int(cpu,{width},{operand_width},cpu->xmm[{register}],{integer})"
    elif opcode == 0x12c:
        call = f"jn_fp_to_int(cpu,{width},{8 if operation['rexW'] else 4},&cpu->reg[{register}],{operand})"
    elif opcode == 0x15a:
        call = f"jn_fp_convert(cpu,{width},cpu->xmm[{register}],{operand})"
    elif predicate:
        call = f"jn_fp_predicate(cpu,{width},{lanes},{operation['immediate']},cpu->xmm[{register}],{operand})"
    else:
        call = f"jn_fp_compare(cpu,{width},cpu->xmm[{register}],{operand})"
    return lines + [f"    if(!{call})return 0;"]
