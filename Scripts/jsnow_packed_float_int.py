"""Offline emission of the reached CVTTPS2DQ and PSRLDQ register forms.

No host floating point or runtime decoder. Conversion handles every binary32
input under the existing masked/default guest MXCSR contract, including invalid
and inexact sticky flags. Other forms remain with the previous compiler.
"""


def floating(operation, address):
    del address
    if (operation.get('opcode') != 0x15b or operation.get('repeat') != 3
            or not operation.get('registerOperand') or not operation.get('address64', True)
            or any(operation.get(k, 0) for k in ('segment','locked','operand16','rex','rexW'))
            or operation.get('reg') != 1 or operation.get('rm') != 0
            or operation.get('length') != 4 or operation.get('bytes') != 'f30f5bc8'):
        return None
    return r'''    if((cpu->mxcsr&~63U)!=0x1f80U)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
    uint32_t singles[4],integers[4],exceptions=0;
    memcpy(singles,cpu->xmm[0],sizeof(singles));
    for(unsigned lane=0;lane<4;lane++) {
        uint32_t bits=singles[lane],sign=bits>>31,exponent=(bits>>23)&255U,fraction=bits&0x7fffffU;
        if(exponent>158U || (exponent==158U && (!sign || fraction))) {
            integers[lane]=0x80000000U;exceptions|=1U;continue;
        }
        if(exponent<127U) {
            integers[lane]=0;if(bits&0x7fffffffU)exceptions|=32U;continue;
        }
        uint32_t significand=0x800000U|fraction,magnitude;
        if(exponent>=150U)magnitude=significand<<(exponent-150U);
        else {
            unsigned shift=150U-exponent;
            magnitude=significand>>shift;
            if(significand&((1U<<shift)-1U))exceptions|=32U;
        }
        integers[lane]=sign ? (~magnitude+1U):magnitude;
    }
    memcpy(cpu->xmm[1],integers,sizeof(integers));
    cpu->mxcsr|=exceptions;'''.splitlines()


def vector(operation, address):
    del address
    if (operation.get('opcode') != 0x173 or operation.get('operand16') != 1
            or not operation.get('registerOperand') or not operation.get('address64', True)
            or any(operation.get(k, 0) for k in ('segment','locked','repeat','rex','rexW'))
            or operation.get('reg') != 3 or operation.get('length') != 5):
        return None
    destination, count = operation.get('rm'), operation.get('immediate')
    if (destination,count) not in ((0,4),(0,12),(1,8)):
        return None
    if operation.get('bytes') != bytes((0x66,0x0f,0x73,0xd8+destination,count)).hex():
        return None
    return ['    uint8_t shifted[16]={0};',
            f'    memcpy(shifted,cpu->xmm[{destination}]+{count},{16-count});',
            f'    memcpy(cpu->xmm[{destination}],shifted,16);']


def install(module, admitted_addresses=None):
    previous_float, previous_vector = module.floating_instruction, module.vector_instruction
    def extend(previous, emitter):
        def dispatch(operation, address):
            prior = previous(operation,address)
            if prior is not None:return prior
            if admitted_addresses is not None and address not in admitted_addresses:return None
            return emitter(operation,address)
        return dispatch
    module.floating_instruction = extend(previous_float,floating)
    module.vector_instruction = extend(previous_vector,vector)
    return previous_float,previous_vector
