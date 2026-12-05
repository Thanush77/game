"""Exact captured SQRTPS register form, using integer binary32 square root.

Intel SQRTPS/default nearest-even masked subset only. Positive finite normal
inputs and signed zero are accepted. Every other input/control is an explicit
unsupported stop before destination/MXCSR publication. No host floating point,
runtime decoding, changed core, or general SSE square-root support is implied.
"""


def floating(operation, address):
    del address
    required = dict(opcode=0x151, kind=0, width=4, length=3, bytes='0f51c8',
                    registerOperand=True, address64=True, reg=1, rm=0,
                    operand16=0, repeat=0, segment=0, locked=0, rex=0, rexW=0)
    if any(operation.get(key) != value for key, value in required.items()):
        return None
    return r'''    if((cpu->mxcsr&~63U)!=0x1f80U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    uint32_t source[4],output[4],exceptions=0;
    memcpy(source,cpu->xmm[0],sizeof(source));
    for(unsigned lane=0;lane<4;lane++) {
        uint32_t word=source[lane],magnitude=word&0x7fffffffU;
        if(!magnitude) { output[lane]=word;continue; }
        unsigned exponent=(word>>23)&255U;
        if((word>>31) || !exponent || exponent==255U)
            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
        int power=(int)exponent-127;
        uint32_t significand=0x800000U|(word&0x7fffffU);
        if(power%2) { significand<<=1;power--; }
        /* N has at most 48 bits. Restoring integer square root yields q and
         * r=N-q*q in exactly 24 steps, without floating-point instructions.
         * sqrt(N) exceeds q+1/2 iff integer r>q; no integer N is a tie. */
        uint64_t residual=(uint64_t)significand<<23,root=0,bit=UINT64_C(1)<<46;
        for(unsigned step=0;step<24;step++,bit>>=2) {
            uint64_t trial=root+bit;
            if(residual>=trial) { residual-=trial;root=(root>>1)+bit; }
            else root>>=1;
        }
        if(residual)exceptions|=32U;
        if(residual>root)root++;
        unsigned result_exponent=(unsigned)(power/2+127);
        if(root==UINT64_C(0x1000000)) { root>>=1;result_exponent++; }
        output[lane]=(result_exponent<<23)|((uint32_t)root&0x7fffffU);
    }
    memcpy(cpu->xmm[1],output,sizeof(output));
    cpu->mxcsr|=exceptions;'''.splitlines()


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
