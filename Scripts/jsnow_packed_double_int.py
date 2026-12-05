"""Two exact captured packed binary64/integer conversions, offline emission.

Intel SDM Volume 2A, CVTTPD2DQ and CVTDQ2PD; Volume 1, 11.5.2.2 and
Table E-13. Integer arithmetic avoids host rounding, exceptions and C floating
casts. Admit no memory/register/prefix variant beyond the two exact byte forms.
The retained masked/default guest control subset is explicit, not an assertion
that these are the original game's independently observed MXCSR controls.
"""


def floating(operation, address):
    del address
    if (operation.get('opcode') != 0x1e6 or not operation.get('registerOperand')
            or operation.get('address64') is not True or operation.get('length') != 4
            or any(operation.get(key, 0) for key in ('segment', 'locked', 'rex', 'rexW'))):
        return None
    if (operation.get('bytes') == '660fe6c2' and operation.get('operand16') == 1
            and not operation.get('repeat') and operation.get('reg') == 0 and operation.get('rm') == 2):
        return r'''    if((cpu->mxcsr&~63U)!=0x1f80U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    uint64_t doubles[2];uint32_t integers[4]={0,0,0,0},exceptions=0;
    memcpy(doubles,cpu->xmm[2],sizeof(doubles));
    for(unsigned lane=0;lane<2;lane++) {
        uint64_t bits=doubles[lane],fraction=bits&UINT64_C(0xfffffffffffff);
        unsigned sign=(unsigned)(bits>>63),exponent=(unsigned)((bits>>52)&2047U);
        if(exponent>1054U) { integers[lane]=0x80000000U;exceptions|=1U;continue; }
        if(exponent<1023U) {
            integers[lane]=0;if(bits&UINT64_C(0x7fffffffffffffff))exceptions|=32U;continue;
        }
        unsigned shift=1075U-exponent;
        uint64_t significand=UINT64_C(0x10000000000000)|fraction;
        uint64_t magnitude=significand>>shift;
        uint64_t limit=sign ? UINT64_C(0x80000000):UINT64_C(0x7fffffff);
        if(magnitude>limit) { integers[lane]=0x80000000U;exceptions|=1U;continue; }
        if(significand&((UINT64_C(1)<<shift)-1U))exceptions|=32U;
        uint32_t word=(uint32_t)magnitude;
        integers[lane]=sign ? (~word+1U):word;
    }
    memcpy(cpu->xmm[0],integers,sizeof(integers));
    cpu->mxcsr|=exceptions;'''.splitlines()
    if (operation.get('bytes') == 'f30fe6d0' and not operation.get('operand16')
            and operation.get('repeat') == 3 and operation.get('reg') == 2 and operation.get('rm') == 0):
        return r'''    if((cpu->mxcsr&~63U)!=0x1f80U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    uint32_t integers[2];uint64_t doubles[2];
    memcpy(integers,cpu->xmm[0],sizeof(integers));
    for(unsigned lane=0;lane<2;lane++) {
        unsigned sign=integers[lane]>>31;
        uint32_t magnitude=sign ? (~integers[lane]+1U):integers[lane];
        if(!magnitude) { doubles[lane]=0;continue; }
        unsigned exponent=0;
        for(uint32_t bits=magnitude;bits>1;bits>>=1)exponent++;
        uint64_t significand=(uint64_t)magnitude<<(52U-exponent);
        doubles[lane]=((uint64_t)sign<<63)|((uint64_t)(exponent+1023U)<<52)|
            (significand&UINT64_C(0xfffffffffffff));
    }
    memcpy(cpu->xmm[2],doubles,sizeof(doubles));'''.splitlines()
    return None


emit = floating


def install(module, admitted_addresses=None):
    previous = module.floating_instruction

    def extended(operation, address):
        prior = previous(operation, address)
        if prior is not None:
            return prior
        if admitted_addresses is not None and address not in admitted_addresses:
            return None
        return floating(operation, address)

    module.floating_instruction = extended
    return previous
