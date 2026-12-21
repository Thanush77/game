"""Additional build-time native instruction emission for ordinary PE startup."""
from CompileBlocks import C, address as operand_address
from PrepareVectorInstructions import vector_instruction
from PrepareFloatingInstructions import floating_instruction

SPECIAL_HELPERS = r'''
#include "PreparedFloatingPoint.h"
#include "PreparedAddressSpace.h"
static inline __attribute__((unused)) uint64_t prepared_read(const uint8_t *memory,unsigned bytes) {
    uint64_t value=0;memcpy(&value,memory,bytes);return value;
}
static inline __attribute__((unused)) void prepared_write(uint8_t *memory,uint64_t value,unsigned bytes) {
    memcpy(memory,&value,bytes);
}
static inline __attribute__((unused)) uint64_t prepared_alu(JNPreparedCPU *cpu,unsigned operation,uint64_t left,uint64_t right,unsigned bytes) {
    if(bytes==8)return alu64(cpu,operation,left,right);
    if(bytes==4)return alu32(cpu,operation,(uint32_t)left,(uint32_t)right);
    unsigned bits=bytes*8;uint64_t mask=(UINT64_C(1)<<bits)-1;
    left&=mask;right&=mask;uint64_t value=0,wide=0;unsigned carry=0,overflow=0,auxiliary=0;
    switch(operation) {
    case 0:case 2:wide=left+right+(operation==2 && (cpu->flags&1));value=wide&mask;
        carry=(unsigned)(wide>>bits);overflow=(unsigned)(((value^left)&(value^right))>>(bits-1))&1;
        auxiliary=(unsigned)((left^right^value)>>4)&1;break;
    case 3:case 5:case 7:wide=right+(operation==3 && (cpu->flags&1));value=(left-wide)&mask;
        carry=left<wide;overflow=(unsigned)(((left^right)&(left^value))>>(bits-1))&1;
        auxiliary=(unsigned)((left^right^value)>>4)&1;break;
    case 1:value=left|right;break;case 4:value=left&right;break;case 6:value=left^right;break;
    }
    cpu->flags=(cpu->flags&~0x8d5U)|carry|((!__builtin_parity((unsigned)(value&255)))<<2)|
        (auxiliary<<4)|((value==0)<<6)|(((value>>(bits-1))&1)<<7)|(overflow<<11);
    return value;
}
static inline __attribute__((unused)) int prepared_shift(JNPreparedCPU *cpu,unsigned operation,uint64_t value,unsigned count,unsigned bytes,uint64_t *output) {
    unsigned bits=bytes*8;uint64_t mask=bytes==8 ? UINT64_MAX:(UINT64_C(1)<<bits)-1;
    value&=mask;count&=bytes==8 ? 63:31;if(!count) { *output=value;return 1; }
    uint64_t result=0;unsigned carry=0,overflow=0;
    if(operation<=1) {
        if(count>=bits)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
        result=operation==0 ? ((value<<count)|(value>>(bits-count)))&mask : ((value>>count)|(value<<(bits-count)))&mask;
        carry=operation==0 ? (unsigned)(result&1):(unsigned)((result>>(bits-1))&1);
        overflow=operation==0 ? (unsigned)((result>>(bits-1))&1)^carry : (unsigned)(((result>>(bits-1))^(result>>(bits-2)))&1);
        cpu->flags=(cpu->flags&~1U)|carry;
        if(count==1)cpu->flags=(cpu->flags&~0x800U)|(overflow<<11);
    } else {
        if(operation!=4 && operation!=5 && operation!=6 && operation!=7)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
        unsigned sign=(unsigned)(value>>(bits-1));
        if(operation==4 || operation==6) {
            carry=count<=bits ? (unsigned)((value>>(bits-count))&1):0;result=count<bits ? (value<<count)&mask:0;
            overflow=(unsigned)(result>>(bits-1))^carry;
        } else if(operation==5) {
            carry=count<=bits ? (unsigned)((value>>(count-1))&1):0;result=count<bits ? value>>count:0;overflow=sign;
        } else {
            carry=count<bits ? (unsigned)((value>>(count-1))&1):sign;
            result=count>=bits ? (sign ? mask:0) : (value>>count)|(sign ? (mask<<(bits-count))&mask:0);overflow=0;
        }
        cpu->flags=(cpu->flags&~0xc5U)|carry|((!__builtin_parity((unsigned)(result&255)))<<2)|((result==0)<<6)|((unsigned)(result>>(bits-1))<<7);
        if(count==1)cpu->flags=(cpu->flags&~0x800U)|(overflow<<11);
    }
    *output=result;return 1;
}
'''


def register_read(number, width, operation):
    if width == 1 and not operation["rex"] and 4 <= number <= 7:
        return f"((cpu->reg[{number - 4}]>>8)&255)"
    return f"(uint{width * 8}_t)cpu->reg[{number}]"


def register_write(number, width, value, operation):
    if width == 1 and not operation["rex"] and 4 <= number <= 7:
        return f"cpu->reg[{number - 4}]=(cpu->reg[{number - 4}]&~UINT64_C(0xff00))|(((uint64_t)({value})&255)<<8);"
    if width < 4:
        return f"cpu->reg[{number}]=(cpu->reg[{number}]&~{C((1 << (width * 8)) - 1)})|(uint{width * 8}_t)({value});"
    return f"cpu->reg[{number}]=(uint{width * 8}_t)({value});"


def effective_address(operation, address):
    expression = operand_address(operation, 0).replace("s->", "cpu->").replace("start", C(address))
    return expression + ("+cpu->gs_base" if operation["segment"] == 6 else "")


def special_instruction(operation, address):
    opcode, width = operation["opcode"], operation["width"]
    if not operation.get("address64", True):
        return None
    raw = bytes.fromhex(operation["bytes"])
    if raw == b"\x0f\xa2":
        return ["    if(!jn_prepared_cpuid(cpu))return 0;"]
    if raw == b"\x0f\x01\xd0":
        return ["    if(!jn_prepared_xgetbv(cpu))return 0;"]
    if opcode in (0x68,0x6a) and not operation["operand16"] and not operation["locked"] and not operation["repeat"] and not operation["segment"]:
        # Long-mode PUSH imm8/imm32 sign-extends to the64-bit stack slot.
        # Decoder width describes the immediate, not the stack write size.
        bits=8 if opcode==0x6a else 32
        immediate=operation["immediate"] & ((1<<bits)-1)
        if immediate & (1<<(bits-1)):immediate-=1<<bits
        return [f"    if(!jn_prepared_stack_push(cpu,{C(immediate)}))return 0;"]
    if (len(raw)==8 and raw[:4]==b"\xf0\x0f\xc1\x1d" and opcode==0x1c1 and width==4
            and operation["length"]==8 and operation["locked"]==1 and not operation["registerOperand"]
            and operation["reg"]==3 and operation["ripRelative"] and operation["base"]==-1
            and operation["index"]==-1 and not operation["repeat"] and not operation["segment"]
            and not operation["operand16"] and not operation["rex"]):
        # Original Bink worker setup: LOCK XADD dword [RIP+disp32],EBX.
        # Only this canonical encoding is added. Keep the existing private,
        # aligned operand subset and all read/write/page/object checks. The
        # namespace pass binds image bounds to the actual auxiliary image.
        displacement=int.from_bytes(raw[4:],"little",signed=True)
        if displacement!=operation["displacement"] or not 0<=address+8+displacement<1<<64:
            return None
        return [f"    uint64_t atomic_address={C(address+8+displacement)};",
                "    if((atomic_address&3) || !((atomic_address>=JN_PREPARED_HEAP_BASE && atomic_address<=JN_PREPARED_HEAP_BASE+JN_PREPARED_HEAP_BYTES-4) ||",
                "       (atomic_address>=JN_PREPARED_STACK_BASE && atomic_address<=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-4) ||",
                "       (atomic_address>=jn_prepared_base && atomic_address<=jn_prepared_base+jn_prepared_image_size-4)))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,atomic_address);",
                "    uint8_t *source=jn_prepared_memory(cpu,atomic_address,4,0);",
                "    if(!source)return 0;",
                "    uint8_t *destination=jn_prepared_memory(cpu,atomic_address,4,1);",
                "    if(!destination)return 0;",
                "    if(source!=destination || ((uintptr_t)destination&3))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,atomic_address);",
                "    uint32_t addend=(uint32_t)cpu->reg[3];",
                "    uint32_t previous=__atomic_fetch_add((uint32_t *)(void *)destination,addend,__ATOMIC_SEQ_CST);",
                "    (void)prepared_alu(cpu,0,previous,addend,4);",
                "    cpu->reg[3]=previous;"]
    if (raw in (b"\xf0\x0f\xc1\x01",b"\xf0\x0f\xc1\x02") and opcode==0x1c1 and width==4
            and operation["locked"]==1 and not operation["registerOperand"]
            and operation["reg"]==0 and operation["base"] in (1,2) and raw[3]==operation["base"] and operation["index"]==-1
            and not operation["displacement"] and not operation["repeat"]
            and not operation["segment"] and not operation["operand16"] and not operation["rex"]):
        # Exact reached LOCK XADD dword [RCX/RDX],EAX. Private image/stack/heap only;
        # require aligned data for native ARM64 atomic support. Other encodings,
        # unaligned x86 atomics and external/backend-shared mappings stay stops.
        # Read/write permissions and object bounds are checked before mutation.
        return [f"    uint64_t atomic_address=cpu->reg[{operation['base']}];",
                "    if((atomic_address&3) || !((atomic_address>=JN_PREPARED_HEAP_BASE && atomic_address<=JN_PREPARED_HEAP_BASE+JN_PREPARED_HEAP_BYTES-4) ||",
                "       (atomic_address>=JN_PREPARED_STACK_BASE && atomic_address<=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-4) ||",
                "       (atomic_address>=jn_prepared_base && atomic_address<=jn_prepared_base+jn_prepared_image_size-4)))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,atomic_address);",
                "    uint8_t *source=jn_prepared_memory(cpu,atomic_address,4,0);",
                "    if(!source)return 0;",
                "    uint8_t *destination=jn_prepared_memory(cpu,atomic_address,4,1);",
                "    if(!destination)return 0;",
                "    if(source!=destination || ((uintptr_t)destination&3))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,atomic_address);",
                "    uint32_t addend=(uint32_t)cpu->reg[0];",
                "    uint32_t previous=__atomic_fetch_add((uint32_t *)(void *)destination,addend,__ATOMIC_SEQ_CST);",
                "    (void)prepared_alu(cpu,0,previous,addend,4);",
                "    cpu->reg[0]=previous;"]
    if raw in (b"\xf8",b"\xf9",b"\xf5"):
        return [{0xf8:"    cpu->flags&=~1U;",0xf9:"    cpu->flags|=1U;",0xf5:"    cpu->flags^=1U;"}[raw[0]]]
    if 0xb0<=opcode<=0xbf and width in (1,2) and not operation["locked"] and not operation["repeat"] and not operation["segment"]:
        return ["    "+register_write(operation["reg"],width,C(operation["immediate"]),operation)]
    if raw == b"\xdb\xe3":
        return ["    cpu->x87_control=0x37f;"]
    vector = vector_instruction(operation, address)
    if vector is not None:
        return vector
    floating = floating_instruction(operation, address)
    if floating is not None:
        return floating
    if opcode==0x1bc and operation["repeat"] in (0,3) and not operation["segment"] and not operation["locked"]:
        width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
        if operation["registerOperand"]:
            lines=[];operand=f"(uint{width*8}_t)cpu->reg[{operation['rm']}]"
        else:
            expression=effective_address(operation,address)
            lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},0);","    if(!operand)return 0;"]
            operand=f"prepared_read(operand,{width})"
        lines += [f"    uint64_t source={operand};",f"    unsigned count=source ? (unsigned)__builtin_ctzll(source):{width*8};"]
        if operation["repeat"]==3:
            lines += ["    cpu->flags=(cpu->flags&~0x41U)|(!source)|((count==0)<<6);","    "+register_write(operation["reg"],width,"count",operation)]
        else:
            lines += ["    cpu->flags=(cpu->flags&~0x40U)|((source==0)<<6);","    if(source) { "+register_write(operation["reg"],width,"count",operation)+" }"]
        return lines
    if (opcode==0x1bd and width==8 and operation["rexW"] and operation["registerOperand"]
            and not operation["operand16"] and not operation["locked"] and not operation["repeat"]
            and not operation["segment"] and len(raw)==4 and raw[0] in (0x48,0x49,0x4c,0x4d)):
        # Bare BSR r64,r64. ZF is the only defined arithmetic flag. Preserve
        # the other flag bits and (undefined on zero) destination as an explicit
        # model choice. Never call clz(0); snapshot before a register alias write.
        return [f"    uint64_t source=cpu->reg[{operation['rm']}];",
                "    cpu->flags=(cpu->flags&~0x40U)|((source==0)<<6);",
                f"    if(source)cpu->reg[{operation['reg']}]=63U-(unsigned)__builtin_clzll(source);"]
    if operation["repeat"] == 3 and not operation["segment"] and not operation["locked"] and opcode in (0xaa, 0xab, 0xa4, 0xa5):
        width = 1 if opcode in (0xaa, 0xa4) else width
        lines = [f"    if(cpu->reg[1]>{16 * 1024 * 1024 // width})return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);",
                 "    while(cpu->reg[1]) {",
                 f"        uint8_t *destination=jn_prepared_memory(cpu,cpu->reg[7],{width},1);",
                 "        if(!destination)return 0;"]
        if opcode in (0xa4, 0xa5):
            lines += [f"        uint8_t *source=jn_prepared_memory(cpu,cpu->reg[6],{width},0);",
                      "        if(!source)return 0;", f"        memmove(destination,source,{width});",
                      f"        cpu->reg[6]+=(cpu->flags&1024) ? -UINT64_C({width}) : UINT64_C({width});"]
        else:
            lines += [f"        prepared_write(destination,cpu->reg[0],{width});"]
        return lines + [f"        cpu->reg[7]+=(cpu->flags&1024) ? -UINT64_C({width}) : UINT64_C({width});", "        cpu->reg[1]--;", "    }"]
    if operation["repeat"] or operation["segment"] not in (0, 6):
        return None
    if not operation["segment"] and not operation["locked"]:
        if opcode in (0x1a4,0x1a5,0x1ac,0x1ad):
            width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
            if width==2:return None
            if operation["registerOperand"]:
                lines=[];operand=register_read(operation["rm"],width,operation)
            else:
                expression=effective_address(operation,address)
                lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},1);","    if(!operand)return 0;"];operand=f"prepared_read(operand,{width})"
            count=C(operation["immediate"]) if opcode in (0x1a4,0x1ac) else "cpu->reg[1]"
            left=opcode in (0x1a4,0x1a5);bits=width*8
            lines += [f"    unsigned count=(unsigned)({count})&{bits-1};", "    if(count) {",
                      f"        uint{bits}_t previous=(uint{bits}_t)({operand}),source=(uint{bits}_t)cpu->reg[{operation['reg']}];",
                      f"        uint{bits}_t result=(previous{'<<' if left else '>>'}count)|(source{'>>' if left else '<<'}({bits}-count));",
                      f"        unsigned carry=(unsigned)((previous>>({bits}-count))&1);" if left else "        unsigned carry=(unsigned)((previous>>(count-1))&1);",
                      f"        unsigned overflow=(unsigned)((result^previous)>>{bits-1});",
                      f"        cpu->flags=(cpu->flags&~0xc5U)|carry|((!__builtin_parity(result&255))<<2)|((result==0)<<6)|((unsigned)(result>>{bits-1})<<7);",
                      "        if(count==1)cpu->flags=(cpu->flags&~0x800U)|(overflow<<11);"]
            lines += ["        "+register_write(operation["rm"],width,"result",operation)] if operation["registerOperand"] else [f"        prepared_write(operand,result,{width});"]
            return lines+["    }"]
        if opcode==0x1ba and operation["registerOperand"] and 4<=operation["alu"]<=7:
            width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
            bit=operation["immediate"]&(width*8-1);mask=C(1<<bit)
            lines=[f"    cpu->flags=(cpu->flags&~1U)|((cpu->reg[{operation['rm']}]>>{bit})&1);"]
            if operation["alu"]!=4:
                expression=f"cpu->reg[{operation['rm']}]"+{5:f"|{mask}",6:f"&~{mask}",7:f"^{mask}"}[operation["alu"]]
                lines += ["    "+register_write(operation["rm"],width,expression,operation)]
            return lines
        if opcode==0x1ba and not operation["registerOperand"] and operation["alu"]==4:
            # BT memory, imm8 reads a single operand-sized word. High immediate
            # bits are ignored, rather than advancing through a bit string.
            # Memory mutation forms and register-index bit strings stay stops.
            width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
            bit=operation["immediate"]&(width*8-1)
            expression=effective_address(operation,address)
            return [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},0);",
                    "    if(!operand)return 0;",
                    f"    cpu->flags=(cpu->flags&~1U)|((prepared_read(operand,{width})>>{bit})&1);"]
        if opcode==0x1ba and not operation["registerOperand"] and operation["alu"]==5:
            # Unlocked BTS memory, imm8. Resolve the entire writable operand
            # before publishing flags or memory. High immediate bits are
            # ignored, as for BT; this is not a register-index bit string.
            # CF receives the old bit, ZF is unchanged. Preserve the undefined
            # OF/SF/AF/PF bits as an explicit deterministic model choice.
            # LOCK, segment/repeat/address-size variants stay explicit stops.
            width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
            bit=operation["immediate"]&(width*8-1)
            expression=effective_address(operation,address)
            return [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},1);",
                    "    if(!operand)return 0;",
                    f"    uint64_t previous=prepared_read(operand,{width});",
                    f"    prepared_write(operand,previous|{C(1<<bit)},{width});",
                    f"    cpu->flags=(cpu->flags&~1U)|((previous>>{bit})&1);"]
        if opcode==0x1ba and not operation["registerOperand"] and operation["alu"]==6:
            # Unlocked BTR memory, imm8. As with BTS, check the whole writable
            # operand first. CF receives its old bit; ZF remains unchanged and
            # undefined arithmetic flags are retained by explicit model policy.
            # The neighboring register-index and LOCK forms remain unsupported.
            width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
            bit=operation["immediate"]&(width*8-1)
            expression=effective_address(operation,address)
            return [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},1);",
                    "    if(!operand)return 0;",
                    f"    uint64_t previous=prepared_read(operand,{width});",
                    f"    prepared_write(operand,previous&~{C(1<<bit)},{width});",
                    f"    cpu->flags=(cpu->flags&~1U)|((previous>>{bit})&1);"]
        if opcode in (0xc0,0xc1,0xd0,0xd1,0xd2,0xd3) and operation["alu"] in (0,1,4,5,6,7):
            width=1 if opcode in (0xc0,0xd0,0xd2) else 8 if operation["rexW"] else 2 if operation["operand16"] else 4
            if operation["registerOperand"]:
                lines=[];operand=register_read(operation["rm"],width,operation)
            else:
                expression=effective_address(operation,address)
                lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},1);","    if(!operand)return 0;"]
                operand=f"prepared_read(operand,{width})"
            count=C(operation["immediate"]) if opcode in (0xc0,0xc1) else "1" if opcode in (0xd0,0xd1) else "(unsigned)(cpu->reg[1]&255)"
            lines += ["    uint64_t shifted;",f"    if(!prepared_shift(cpu,{operation['alu']},{operand},{count},{width},&shifted))return 0;"]
            lines += ["    "+register_write(operation["rm"],width,"shifted",operation)] if operation["registerOperand"] else [f"    prepared_write(operand,shifted,{width});"]
            return lines
        if (opcode==0xf7 and operation["alu"]==6 and width==8 and operation["rexW"]
                and not operation["operand16"] and not operation["registerOperand"]
                and len(raw)==7 and raw[:3]==b"\x48\xf7\xb3"
                and operation["base"]==3 and operation["index"]==-1 and not operation["ripRelative"]):
            # Reached bare DIV qword [RBX+disp32]. Resolve the entire checked
            # read before publishing either output. Read-only and unaligned
            # operands are allowed; permissions/object bounds remain enforced.
            # As for register DIV, #DE delivery is unimplemented: stop before
            # mutation on zero/overflow, retaining architecturally undefined flags.
            expression=effective_address(operation,address)
            return [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},8,0);",
                    "    if(!operand)return 0;",
                    "    uint64_t divisor=prepared_read(operand,8),high=cpu->reg[2],low=cpu->reg[0];",
                    "    if(!divisor || high>=divisor)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);",
                    "    __uint128_t dividend=((__uint128_t)high<<64)|low;",
                    "    uint64_t quotient=(uint64_t)(dividend/divisor),remainder=(uint64_t)(dividend%divisor);",
                    "    cpu->reg[0]=quotient;cpu->reg[2]=remainder;"]
        if (opcode==0xf7 and operation["alu"]==6 and width==8 and operation["rexW"]
                and not operation["operand16"] and operation["registerOperand"] and len(raw)==3):
            # DIV r64: snapshot aliases before RAX/RDX publication. A high
            # dividend word >= divisor means the quotient cannot fit in RAX.
            # Guest #DE delivery is not implemented; reject before mutation.
            # Arithmetic flags are architecturally undefined; retain them.
            return [f"    uint64_t divisor=cpu->reg[{operation['rm']}],high=cpu->reg[2],low=cpu->reg[0];",
                    "    if(!divisor || high>=divisor)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);",
                    "    __uint128_t dividend=((__uint128_t)high<<64)|low;",
                    "    uint64_t quotient=(uint64_t)(dividend/divisor),remainder=(uint64_t)(dividend%divisor);",
                    "    cpu->reg[0]=quotient;cpu->reg[2]=remainder;"]
        if (opcode==0xf7 and operation["alu"]==7 and width==4 and operation["registerOperand"]
                and not operation["operand16"] and not operation["rexW"]
                and (len(raw)==2 or (len(raw)==3 and raw[0]==0x41))):
            # Bare IDIV r32: signed EDX:EAX / signed DWORD. Use arithmetic
            # construction of the signed dividend rather than an out-of-range
            # unsigned cast or signed shift. INT64_MIN/-1 is checked before C
            # division, then range-check the quotient before publishing either
            # register. Guest #DE delivery remains an explicit pre-mutation stop.
            return [f"    uint32_t divisor_bits=(uint32_t)cpu->reg[{operation['rm']}];",
                    "    int64_t divisor=(int64_t)(divisor_bits&UINT32_C(0x7fffffff))-(int64_t)(divisor_bits>>31)*INT64_C(2147483648);",
                    "    uint32_t high_bits=(uint32_t)cpu->reg[2];",
                    "    int64_t high=(int64_t)(high_bits&UINT32_C(0x7fffffff))-(int64_t)(high_bits>>31)*INT64_C(2147483648);",
                    "    int64_t dividend=high*INT64_C(4294967296)+(uint32_t)cpu->reg[0];",
                    "    if(!divisor || (dividend==(-INT64_C(9223372036854775807)-1) && divisor==-1))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);",
                    "    int64_t quotient=dividend/divisor;",
                    "    if(quotient<(-INT64_C(2147483647)-1) || quotient>INT64_C(2147483647))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);",
                    "    int64_t remainder=dividend%divisor;",
                    "    cpu->reg[0]=(uint32_t)quotient;cpu->reg[2]=(uint32_t)remainder;"]
        if opcode==0xf7 and operation["alu"] in (4,5) and width in (4,8):
            if operation["registerOperand"]:
                lines=[];operand=f"(uint{width*8}_t)cpu->reg[{operation['rm']}]"
            else:
                expression=effective_address(operation,address)
                lines=[f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},0);","    if(!operand)return 0;"];operand=f"prepared_read(operand,{width})"
            if operation["alu"]==4:
                lines += [f"    __uint128_t product=(__uint128_t)(uint{width*8}_t)cpu->reg[0]*(uint{width*8}_t)({operand});",f"    unsigned overflow=(product>>{width*8})!=0;"]
            else:
                lines += [f"    __int128 signed_product=(__int128)(int{width*8}_t)cpu->reg[0]*(int{width*8}_t)({operand});",
                          "    __uint128_t product=(__uint128_t)signed_product;",f"    unsigned overflow=signed_product!=(__int128)(int{width*8}_t)signed_product;"]
            return lines+[f"    cpu->reg[0]=(uint{width*8}_t)product;cpu->reg[2]=(uint{width*8}_t)(product>>{width*8});", "    cpu->flags=(cpu->flags&~0x801U)|overflow|(overflow<<11);"]
        if opcode in (0xa8,0xa9):
            return [f"    (void)prepared_alu(cpu,4,cpu->reg[0],{C(operation['immediate'])},{width});"]
        if opcode == 0x98:
            source_width = 4 if operation["rexW"] else 1 if operation["operand16"] else 2
            destination_width = source_width * 2
            return ["    " + register_write(0, destination_width, f"(int64_t)(int{source_width * 8}_t)cpu->reg[0]", operation)]
        if opcode == 0x99:
            value = f"(cpu->reg[0]>>{width * 8 - 1})&1 ? {C((1 << (width * 8)) - 1)} : 0"
            return ["    " + register_write(2, width, value, operation)]
        if opcode <= 0x3d and opcode & 7 in (4, 5):
            alu = (opcode >> 3) & 7
            expression = f"prepared_alu(cpu,{alu},cpu->reg[0],{C(operation['immediate'])},{width})"
            return [f"    (void){expression};"] if alu == 7 else ["    " + register_write(0, width, expression, operation)]
    move = opcode in (0x88, 0x89, 0x8a, 0x8b, 0xc6, 0xc7)
    extend = opcode in (0x63, 0x1b6, 0x1b7, 0x1be, 0x1bf)
    set_condition = 0x190 <= opcode <= 0x19f
    compare_exchange = opcode == 0x1b1
    exchange = opcode == 0x87
    unary = opcode in (0xf6, 0xf7) and operation["alu"] in (0, 2, 3)
    increment = opcode in (0xfe,0xff) and operation["alu"]<=1 and width in (1,2,4,8)
    multiply = opcode in (0x69, 0x6b, 0x1af)
    bit_test = opcode == 0x1a3
    narrow_alu = width in (1, 2) and (opcode <= 0x3b and opcode & 7 in (0, 1, 2, 3) or opcode in (0x80, 0x81, 0x83, 0x84, 0x85))
    if operation["locked"] and not compare_exchange and not exchange and not (increment and not operation["registerOperand"]):
        return None
    if operation["segment"] and (not move or operation["registerOperand"]):
        return None
    if move and (width not in (1, 2, 4, 8) or opcode in (0xc6, 0xc7) and operation["alu"]):
        return None
    if not (move and (width < 4 or operation["segment"]) or extend or set_condition or compare_exchange or exchange or narrow_alu or unary or increment or multiply or bit_test):
        return None
    if compare_exchange or exchange:
        if width not in (4, 8):
            return None
    if set_condition:
        width = 1
    source_width = 4 if opcode == 0x63 else 1 if opcode in (0x1b6, 0x1be) else 2 if extend else width
    destination_width = 8 if operation["rexW"] else 2 if operation["operand16"] else 4
    to_register = extend or multiply or move and opcode in (0x8a, 0x8b) or narrow_alu and opcode <= 0x3b and bool(opcode & 2)
    test = narrow_alu and (opcode in (0x84, 0x85) or opcode <= 0x3b and (opcode >> 3) & 7 == 7 or opcode in (0x80, 0x81, 0x83) and operation["alu"] == 7)
    test = test or unary and operation["alu"] == 0
    write_memory = not to_register and not test
    if bit_test and not operation["registerOperand"]:
        return None
    lines = []
    if operation["registerOperand"]:
        operand = register_read(operation["rm"], source_width, operation)
    else:
        expression = effective_address(operation, address)
        if operation["locked"] and increment:
            # This runtime has one guest thread per private address space. Reject
            # externally backed GPU memory rather than claiming a shared atomic.
            lines += [f"    uint64_t atomic_address={expression};",
                f"    if(!((atomic_address>=JN_PREPARED_HEAP_BASE && atomic_address<=JN_PREPARED_HEAP_BASE+JN_PREPARED_HEAP_BYTES-{source_width}) ||",
                f"         (atomic_address>=JN_PREPARED_STACK_BASE && atomic_address<=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-{source_width}) ||",
                f"         (atomic_address>=jn_prepared_base && atomic_address<=jn_prepared_base+jn_prepared_image_size-{source_width})))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,atomic_address);"]
        lines += [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{source_width},{int(write_memory)});",
                  "    if(!operand)return 0;"]
        operand = f"prepared_read(operand,{source_width})"

    def store(value):
        if to_register:
            return register_write(operation["reg"], destination_width if extend else width, value, operation)
        if operation["registerOperand"]:
            return register_write(operation["rm"], width, value, operation)
        return f"prepared_write(operand,({value}),{width});"

    if bit_test:
        lines += [f"    cpu->flags=(cpu->flags&~1U)|(({operand}>>(cpu->reg[{operation['reg']}]&{width * 8 - 1}))&1);"]
    elif multiply:
        left = register_read(operation["reg"], width, operation) if opcode == 0x1af else C(operation["immediate"])
        lines += [f"    __int128 product=(__int128)(int{width * 8}_t)({left})*(int{width * 8}_t)({operand});",
                  "    " + store("product"),
                  f"    unsigned overflow=product!=(__int128)(int{width * 8}_t)product;",
                  "    cpu->flags=(cpu->flags&~0x801U)|overflow|(overflow<<11);"]
    elif extend:
        cast = f"int{source_width * 8}_t" if opcode in (0x63, 0x1be, 0x1bf) else f"uint{source_width * 8}_t"
        lines += ["    " + store(f"(int64_t)({cast})({operand})")]
    elif set_condition:
        lines += ["    " + store(f"condition(cpu->flags,{opcode & 15})")]
    elif compare_exchange:
        lines += [f"    uint64_t previous={operand};",
                  f"    (void)prepared_alu(cpu,7,cpu->reg[0],previous,{width});",
                  "    if(cpu->flags&64) { " + store(register_read(operation["reg"], width, operation)) + " }",
                  "    else { " + register_write(0, width, "previous", operation) + " }"]
    elif exchange:
        lines += [f"    uint64_t previous={operand};",
                  "    " + store(register_read(operation["reg"], width, operation)),
                  "    " + register_write(operation["reg"], width, "previous", operation)]
    elif move:
        value = C(operation["immediate"]) if opcode in (0xc6, 0xc7) else operand if to_register else register_read(operation["reg"], width, operation)
        lines += ["    " + store(value)]
    elif increment:
        lines += ["    unsigned saved_carry=cpu->flags&1;",
                  f"    uint64_t changed=prepared_alu(cpu,{5 if operation['alu'] else 0},{operand},1,{width});",
                  "    cpu->flags=(cpu->flags&~1U)|saved_carry;","    "+store("changed")]
    elif unary:
        if operation["alu"] == 0:
            lines += [f"    (void)prepared_alu(cpu,4,{operand},{C(operation['immediate'])},{width});"]
        else:
            value = f"~({operand})" if operation["alu"] == 2 else f"prepared_alu(cpu,5,0,{operand},{width})"
            lines += ["    " + store(value)]
    else:
        left = register_read(operation["reg"], width, operation) if to_register else operand
        right = C(operation["immediate"]) if opcode in (0x80, 0x81, 0x83) else operand if to_register else register_read(operation["reg"], width, operation)
        alu = 4 if opcode in (0x84, 0x85) else operation["alu"] if opcode in (0x80, 0x81, 0x83) else (opcode >> 3) & 7
        value = f"prepared_alu(cpu,{alu},{left},{right},{width})"
        lines += [f"    (void){value};" if test else "    " + store(value)]
    return lines
