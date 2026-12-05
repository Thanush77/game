// SPDX-License-Identifier: GPL-2.0-or-later
// Signed native register handlers. Uses the existing exact flag policy;
// changes only the hot instruction representation, never guest semantics.
static inline __attribute__((always_inline)) int jsnow_execute_ir(struct Machine *restrict m,
    const JSnowIROperation *restrict op,LazyFlags *restrict lazy) {
    unsigned form=op->form;
    uint8_t *destination=(uint8_t *)m+op->destination;
    const uint8_t *source=(op->flags&JSNOW_IR_IMMEDIATE) ?
        (const uint8_t *)&op->value : (const uint8_t *)m+op->source;
    if(form>=FORM_ALU64 && form<FORM_ALU32+9) {
        bool wide=form<FORM_ALU32;unsigned alu=form-(wide ? FORM_ALU64 : FORM_ALU32);
        uint64_t x=wide ? Read64(destination) : Read32(destination);
        uint64_t y=wide ? Read64(source) : Read32(source),z;
        if(alu==2 || alu==3) {
            jsnow_ir_flags_write(m,lazy);
            z=wide ? integer_alu64(m,alu,x,y) : integer_alu32(m,alu,(uint32_t)x,(uint32_t)y);
        } else {
            switch(alu) {
            case 0:z=x+y;break;case 1:z=x|y;break;case 4:case 8:z=x&y;break;
            case 5:case 7:z=x-y;break;case 6:z=x^y;break;default:return 0;
            }
            if(!wide)z=(uint32_t)z;
            *lazy=(LazyFlags){x,y,z,(alu+1)|(wide ? LAZY_WIDE : 0)};
        }
        if(alu!=7 && alu!=8)Write64(destination,z);
        return 1;
    }
    switch(form) {
    case FORM_MOV64:Write64(destination,Read64(source));return 1;
    case FORM_MOV32:Write64(destination,Read32(source));return 1;
    case FORM_MOV_BYTE:*destination=*source;return 1;
    case FORM_MOVZX_BYTE:Write64(destination,*source);return 1;
    case FORM_MOVSX_BYTE64:Write64(destination,(uint64_t)(int64_t)(int8_t)*source);return 1;
    case FORM_MOVSX_BYTE32:Write64(destination,(uint32_t)(int32_t)(int8_t)*source);return 1;
    case FORM_MOVZX_WORD:Write64(destination,Read16(source));return 1;
    case FORM_MOVSXD:Write64(destination,(uint64_t)(int64_t)(int32_t)Read32(source));return 1;
    case FORM_INC64:case FORM_DEC64:case FORM_INC32:case FORM_DEC32: {
        uint32_t carry=jsnow_ir_carry(m,lazy);
        bool wide=form==FORM_INC64 || form==FORM_DEC64;
        unsigned alu=form==FORM_DEC64 || form==FORM_DEC32 ? 5 : 0;
        uint64_t x=wide ? Read64(destination) : Read32(destination),value=alu ? x-1 : x+1;
        if(!wide)value=(uint32_t)value;
        *lazy=(LazyFlags){x,1,value,(alu+1)|(wide ? LAZY_WIDE : 0)|LAZY_CF_OVERRIDE|(carry ? LAZY_CF_SET : 0)};
        Write64(destination,value);return 1;
    }
    case FORM_SHL32:case FORM_SHR32:case FORM_SAR32: {
        uint32_t x=Read32(destination),y=op->flags&JSNOW_IR_IMMEDIATE ? (uint32_t)op->value : m->cl;
        y&=31;uint32_t z=x;
        if(y) {
            z=form==FORM_SHR32 ? x>>y : form==FORM_SAR32 ? (uint32_t)((int32_t)x>>y) : x<<y;
            *lazy=(LazyFlags){x,y,z,LAZY_SHIFT+1+form-FORM_SHL32};
        }
        Write64(destination,z);return 1;
    }
    case FORM_SHL64:case FORM_SHR64:case FORM_SAR64: {
        uint64_t x=Read64(destination),y=op->flags&JSNOW_IR_IMMEDIATE ? op->value : m->cl;
        y&=63;uint64_t z=x;
        if(y) {
            z=form==FORM_SHR64 ? x>>y : form==FORM_SAR64 ? (uint64_t)((int64_t)x>>y) : x<<y;
            *lazy=(LazyFlags){x,y,z,LAZY_SHIFT|LAZY_WIDE|(1+form-FORM_SHL64)};
        }
        Write64(destination,z);return 1;
    }
    case FORM_JMP:m->ip=op->value;return 2;
    default:break;
    }
    if(form>=FORM_JCC && form<FORM_JCC+16) {
        unsigned cc=form-FORM_JCC;int taken=lazy->op ? jsnow_ir_condition(lazy,cc) : -1;
        if(taken<0) {
            jsnow_ir_flags_write(m,lazy);uint32_t f=m->flags;
            switch(cc) {
            case 0:taken=!!(f&OF);break;case 1:taken=!(f&OF);break;
            case 2:taken=!!(f&CF);break;case 3:taken=!(f&CF);break;
            case 4:taken=!!(f&ZF);break;case 5:taken=!(f&ZF);break;
            case 6:taken=((f>>6)|f)&1;break;case 7:taken=((~f>>6)&~f)&1;break;
            case 8:taken=!!(f&SF);break;case 9:taken=!(f&SF);break;
            case 12:taken=(int8_t)(f^(f>>4))<0;break;case 13:taken=(int8_t)(~(f^(f>>4)))<0;break;
            case 14:taken=(int8_t)((f^(f>>4))|(f<<1))<0;break;
            case 15:taken=(int8_t)(~(f^(f>>4))&~(f<<1))<0;break;
            default:return 0;
            }
        }
        if(taken) { m->ip=op->value;return 2; }return 1;
    }
    return 0;
}
