// SPDX-License-Identifier: GPL-2.0-or-later
// Keep extended IR flags out of the ordinary interpreter's hot handlers.
static inline __attribute__((always_inline)) void jsnow_ir_flags_write(struct Machine *m,LazyFlags *lazy) {
    unsigned op=lazy->op;
    if(op&LAZY_CF_OVERRIDE) {
        uint32_t carry=op&LAZY_CF_SET ? CF : 0;
        lazy->op=op&~(LAZY_CF_OVERRIDE|LAZY_CF_SET);
        lazy_flags_write(m,lazy);m->flags=(m->flags&~CF)|carry;return;
    }
    if(!(op&LAZY_SHIFT)) { lazy_flags_write(m,lazy);return; }
    unsigned kind=(op&15)-1;uint64_t x=lazy->x,y=lazy->y;
    if(op&LAZY_WIDE) {
        if(kind==0)(void)Shl64(m,x,y);else if(kind==1)(void)Shr64(m,x,y);else (void)Sar64(m,x,y);
    } else {
        if(kind==0)(void)Shl32(m,x,y);else if(kind==1)(void)Shr32(m,x,y);else (void)Sar32(m,x,y);
    }
    lazy->op=0;
}
static inline __attribute__((always_inline)) int jsnow_ir_condition(const LazyFlags *lazy,unsigned code) {
    if(lazy->op&LAZY_CF_OVERRIDE) {
        bool zero=lazy->z==0,negative=lazy->op&LAZY_WIDE ? (int64_t)lazy->z<0 : (int32_t)lazy->z<0;
        switch(code) {
        case 4:return zero;case 5:return !zero;case 8:return negative;case 9:return !negative;
        default:return -1;
        }
    }
    return lazy->op&LAZY_SHIFT ? -1 : lazy_condition(lazy,code);
}
// Obtain only the carry needed by INC/DEC, leaving other unused flags as data.
static inline __attribute__((always_inline)) uint32_t jsnow_ir_carry(const struct Machine *m,const LazyFlags *lazy) {
    unsigned op=lazy->op;if(!op)return !!(m->flags&CF);
    if(op&LAZY_CF_OVERRIDE)return !!(op&LAZY_CF_SET);
    if(op&LAZY_SHIFT) {
        unsigned kind=(op&15)-1,bits=op&LAZY_WIDE ? 64 : 32;
        return (uint32_t)((lazy->x>>(kind==0 ? bits-(unsigned)lazy->y : (unsigned)lazy->y-1))&1);
    }
    unsigned alu=(op&15)-1;
    if(alu==0)return (op&LAZY_WIDE) ? lazy->z<lazy->y : (uint32_t)lazy->z<(uint32_t)lazy->x;
    if(alu==5 || alu==7)return (op&LAZY_WIDE) ? lazy->x<lazy->z : (uint32_t)lazy->x<(uint32_t)lazy->y;
    return 0;
}
