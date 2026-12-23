"""Checked build-time moves and logical operations for the guest XMM bank."""
from CompileBlocks import C, address as operand_address


def vector_instruction(operation, address):
    if not operation.get("address64", True) or operation["segment"] or operation["locked"]:
        return None
    opcode, repeat, prefix = operation["opcode"], operation["repeat"], operation["operand16"]
    register = operation["reg"]
    if prefix and not repeat and opcode in (0x16e, 0x17e):
        width = 8 if operation["rexW"] else 4
        load = opcode == 0x16e
        lines = []
        if operation["registerOperand"]:
            if load:
                lines += [f"    memset(cpu->xmm[{register}],0,16);", f"    memcpy(cpu->xmm[{register}],&cpu->reg[{operation['rm']}],{width});"]
            else:
                lines += [f"    cpu->reg[{operation['rm']}]=0;", f"    memcpy(&cpu->reg[{operation['rm']}],cpu->xmm[{register}],{width});"]
        else:
            expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(address))
            lines += [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},{int(not load)});", "    if(!operand)return 0;"]
            if load:
                lines += [f"    memset(cpu->xmm[{register}],0,16);", f"    memcpy(cpu->xmm[{register}],operand,{width});"]
            else:
                lines += [f"    memcpy(operand,cpu->xmm[{register}],{width});"]
        return lines
    if prefix and not repeat and opcode in (0x114, 0x160, 0x161, 0x162, 0x16c):
        width = {0x160:1,0x161:2,0x162:4}.get(opcode,8)
        if operation["registerOperand"]:
            operand = f"cpu->xmm[{operation['rm']}]"
            lines = []
        else:
            expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(address))
            lines = [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},16,0);", "    if(!operand)return 0;"]
            operand = "operand"
        return lines + ["    uint8_t result[16];", f"    for(unsigned lane=0;lane<{8 // width};lane++) {{",
            f"        memcpy(result+lane*{2 * width},cpu->xmm[{register}]+lane*{width},{width});",
            f"        memcpy(result+lane*{2 * width}+{width},{operand}+lane*{width},{width});", "    }",
            f"    memcpy(cpu->xmm[{register}],result,16);"]
    # 66 0F10/11 is MOVUPD: an unaligned full128-bit move, just like
    # MOVUPS for this bit-preserving operation. It is not a scalar move.
    if opcode in (0x128, 0x129) and not repeat or opcode in (0x110, 0x111) and (not prefix or not repeat) or opcode in (0x16f, 0x17f) and (prefix and not repeat or repeat == 3 and not prefix):
        load = opcode in (0x128, 0x110, 0x16f)
        scalar = opcode in (0x110, 0x111) and repeat in (2, 3)
        width = 8 if scalar and repeat == 2 else 4 if scalar else 16
        lines = []
        if operation["registerOperand"]:
            operand = f"cpu->xmm[{operation['rm']}]"
        else:
            expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(address))
            if opcode in (0x128, 0x129) or opcode in (0x16f, 0x17f) and prefix:
                lines += [f"    if(({expression})&15)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,{expression});"]
            lines += [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},{int(not load)});", "    if(!operand)return 0;"]
            operand = "operand"
        if load:
            lines += [f"    memmove(cpu->xmm[{register}],{operand},{width});"]
            if scalar and not operation["registerOperand"]:
                lines += [f"    memset(cpu->xmm[{register}]+{width},0,{16-width});"]
        else:
            lines += [f"    memmove({operand},cpu->xmm[{register}],{width});"]
        return lines
    if opcode==0x17e and repeat==3 and not prefix:
        if operation["registerOperand"]:
            operand=f"cpu->xmm[{operation['rm']}]";lines=[]
        else:
            expression=operand_address(operation,0).replace("s->","cpu->").replace("start",C(address))
            lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},8,0);","    if(!operand)return 0;"];operand="operand"
        return lines+[f"    memmove(cpu->xmm[{register}],{operand},8);",f"    memset(cpu->xmm[{register}]+8,0,8);"]
    if opcode in (0x112,0x113,0x116,0x117) and not repeat:
        load=opcode in (0x112,0x116);high=opcode in (0x116,0x117)
        if operation["registerOperand"]:
            if prefix or not load:return None
            source_offset=0 if high else 8;destination_offset=8 if high else 0
            return [f"    memmove(cpu->xmm[{register}]+{destination_offset},cpu->xmm[{operation['rm']}]+{source_offset},8);"]
        expression=operand_address(operation,0).replace("s->","cpu->").replace("start",C(address))
        lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},8,{int(not load)});","    if(!operand)return 0;"]
        return lines+[f"    memcpy(cpu->xmm[{register}]+{8 if high else 0},operand,8);" if load else f"    memcpy(operand,cpu->xmm[{register}]+{8 if high else 0},8);"]
    if opcode==0x1d4 and prefix and not repeat:
        if operation["registerOperand"]:
            operand=f"cpu->xmm[{operation['rm']}]";lines=[]
        else:
            expression=operand_address(operation,0).replace("s->","cpu->").replace("start",C(address))
            lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},16,0);","    if(!operand)return 0;"];operand="operand"
        return lines+["    for(unsigned lane=0;lane<2;lane++) { uint64_t a,b;",
            f"        memcpy(&a,cpu->xmm[{register}]+lane*8,8);memcpy(&b,{operand}+lane*8,8);a+=b;memcpy(cpu->xmm[{register}]+lane*8,&a,8);", "    }"]
    if (opcode==0x170 and (prefix and not repeat or not prefix and repeat in (2,3))) or (opcode==0x1c6 and not repeat):
        if operation["registerOperand"]:
            operand=f"cpu->xmm[{operation['rm']}]";lines=[]
        else:
            expression=operand_address(operation,0).replace("s->","cpu->").replace("start",C(address))
            lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},16,0);","    if(!operand)return 0;"];operand="operand"
        immediate=operation["immediate"]&255
        lines += ["    uint8_t shuffled[16];"]
        if opcode==0x170 and repeat:
            offset=8 if repeat==3 else 0
            lines += [f"    memcpy(shuffled,{operand},16);"]
            lines += [f"    memcpy(shuffled+{offset+lane*2},{operand}+{offset+((immediate>>(lane*2))&3)*2},2);" for lane in range(4)]
        elif opcode==0x170:
            lines += [f"    memcpy(shuffled+{lane*4},{operand}+{((immediate>>(lane*2))&3)*4},4);" for lane in range(4)]
        elif prefix:
            lines += [f"    memcpy(shuffled,cpu->xmm[{register}]+{(immediate&1)*8},8);",
                      f"    memcpy(shuffled+8,{operand}+{((immediate>>1)&1)*8},8);"]
        else:
            lines += [f"    memcpy(shuffled+{lane*4},{f'cpu->xmm[{register}]' if lane<2 else operand}+{((immediate>>(lane*2))&3)*4},4);" for lane in range(4)]
        return lines+[f"    memcpy(cpu->xmm[{register}],shuffled,16);"]
    logical={0x154:"&",0x155:"and-not",0x156:"|",0x157:"^",0x1db:"&",0x1df:"and-not",0x1eb:"|",0x1ef:"^"}
    if opcode in logical and not repeat and (opcode<0x1db or prefix):
        if operation["registerOperand"]:
            operand = f"cpu->xmm[{operation['rm']}]"
            lines = []
        else:
            expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(address))
            lines = [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},16,0);", "    if(!operand)return 0;"]
            operand = "operand"
        expression=f"(~cpu->xmm[{register}][lane])&{operand}[lane]" if logical[opcode]=="and-not" else f"cpu->xmm[{register}][lane]{logical[opcode]}{operand}[lane]"
        return lines + [f"    for(unsigned lane=0;lane<16;lane++)cpu->xmm[{register}][lane]=(uint8_t)({expression});"]
    return None
