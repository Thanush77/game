"""Exact original CVTDQ2PS XMM0,XMM0 under the retained guest MXCSR contract.

This offline emission uses integer arithmetic, stages all four lanes and does
not touch the host floating-point environment. Other encodings/control modes
remain with the previous emitter or explicit unsupported stops.
"""


def emit(operation, address):
    del address
    if (operation.get('opcode') != 0x15b or not operation.get('registerOperand')
            or not operation.get('address64', True)
            or any(operation.get(k, 0) for k in ('segment', 'locked', 'repeat', 'operand16', 'rex', 'rexW'))
            or operation.get('reg') != 0 or operation.get('rm') != 0
            or operation.get('length') != 3 or operation.get('bytes') != '0f5bc0'):
        return None
    return r'''    if((cpu->mxcsr&~63U)!=0x1f80U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    uint32_t integers[4],singles[4],precision=0;
    memcpy(integers,cpu->xmm[0],sizeof(integers));
    for(unsigned lane=0;lane<4;lane++) {
        uint32_t sign=integers[lane]>>31;
        uint32_t magnitude=sign ? (~integers[lane]+1U):integers[lane];
        if(!magnitude) { singles[lane]=0;continue; }
        unsigned exponent=0;
        for(uint32_t bits=magnitude;bits>1;bits>>=1)exponent++;
        uint32_t significand;
        if(exponent<=23)significand=magnitude<<(23-exponent);
        else {
            unsigned shift=exponent-23;
            significand=magnitude>>shift;
            uint32_t remainder=magnitude&((1U<<shift)-1U),half=1U<<(shift-1);
            if(remainder)precision=32U;
            if(remainder>half || (remainder==half && (significand&1U))) {
                significand++;
                if(significand==0x1000000U) { significand>>=1;exponent++; }
            }
        }
        singles[lane]=(sign<<31)|((exponent+127U)<<23)|(significand&0x7fffffU);
    }
    memcpy(cpu->xmm[0],singles,sizeof(singles));
    cpu->mxcsr|=precision;'''.splitlines()


def install(module, admitted_addresses=None):
    prior = module.floating_instruction
    def extended(operation, address):
        previous = prior(operation, address)
        if previous is not None: return previous
        if admitted_addresses is not None and address not in admitted_addresses: return None
        return emit(operation, address)
    module.floating_instruction = extended
    return prior
