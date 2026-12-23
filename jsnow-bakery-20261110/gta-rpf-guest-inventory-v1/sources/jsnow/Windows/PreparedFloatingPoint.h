#ifndef JSNOW_PREPARED_FLOATING_POINT_H
#define JSNOW_PREPARED_FLOATING_POINT_H
/* Bounded SSE floating-point operations. Non-default MXCSR modes, denormal
 * operands/results and NaN operands/results remain explicit unsupported stops.
 * Preserve the host environment, accrue guest exception flags, and stage writes
 * until every lane succeeds. The generated code selects operations at build time. */
#include "PreparedPE.h"
#include <fenv.h>
#include <math.h>
#include <string.h>
#pragma STDC FENV_ACCESS ON
#define JN_FP_INLINE static inline __attribute__((unused))
JN_FP_INLINE int jn_fp_stop(JNPreparedCPU *cpu) { return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0); }
JN_FP_INLINE int jn_fp_valid(const void *pointer,unsigned width) {
    if(width==4) { uint32_t bits;memcpy(&bits,pointer,4);unsigned exponent=(bits>>23)&255;
        return exponent!=255 && (exponent || !(bits&0x7fffff)); }
    uint64_t bits;memcpy(&bits,pointer,8);unsigned exponent=(unsigned)((bits>>52)&2047);
    return exponent!=2047 && (exponent || !(bits&UINT64_C(0xfffffffffffff)));
}
JN_FP_INLINE int jn_fp_begin(JNPreparedCPU *cpu,fenv_t *saved) {
    if((cpu->mxcsr&~63U)!=0x1f80U || fegetenv(saved))return jn_fp_stop(cpu);
    if(fesetenv(FE_DFL_ENV)) { (void)fesetenv(saved);return jn_fp_stop(cpu); }
    return 1;
}
JN_FP_INLINE int jn_fp_end(JNPreparedCPU *cpu,const fenv_t *saved) {
    int flags=fetestexcept(FE_ALL_EXCEPT);
    if(fesetenv(saved))return jn_fp_stop(cpu);
    cpu->mxcsr|=(flags&FE_INVALID ? 1U:0U)|(flags&FE_DIVBYZERO ? 4U:0U)|(flags&FE_OVERFLOW ? 8U:0U)|
        (flags&FE_UNDERFLOW ? 16U:0U)|(flags&FE_INEXACT ? 32U:0U);return 1;
}
JN_FP_INLINE int jn_fp_binary(JNPreparedCPU *cpu,unsigned operation,unsigned width,unsigned lanes,uint8_t *destination,const uint8_t *source) {
    if((width!=4 && width!=8) || !lanes || lanes>16/width || operation>5)return jn_fp_stop(cpu);
    for(unsigned i=0;i<lanes;i++)if(!jn_fp_valid(destination+i*width,width) || !jn_fp_valid(source+i*width,width))return jn_fp_stop(cpu);
    uint8_t output[16];fenv_t saved;if(!jn_fp_begin(cpu,&saved))return 0;
    for(unsigned i=0;i<lanes;i++) {
        if(width==4) {
            float a,b;memcpy(&a,destination+i*4,4);memcpy(&b,source+i*4,4);volatile float result=0;
            switch(operation) { case 0:result=a+b;break;case 1:result=a-b;break;case 2:result=a*b;break;case 3:result=a/b;break;
                case 4:result=a<b ? a:b;break;case 5:result=a>b ? a:b;break; }
            float value=result;memcpy(output+i*4,&value,4);
        } else {
            double a,b;memcpy(&a,destination+i*8,8);memcpy(&b,source+i*8,8);volatile double result=0;
            switch(operation) { case 0:result=a+b;break;case 1:result=a-b;break;case 2:result=a*b;break;case 3:result=a/b;break;
                case 4:result=a<b ? a:b;break;case 5:result=a>b ? a:b;break; }
            double value=result;memcpy(output+i*8,&value,8);
        }
        if(!jn_fp_valid(output+i*width,width)) { (void)fesetenv(&saved);return jn_fp_stop(cpu); }
    }
    if(!jn_fp_end(cpu,&saved))return 0;memcpy(destination,output,lanes*width);return 1;
}
JN_FP_INLINE int jn_fp_from_int(JNPreparedCPU *cpu,unsigned width,unsigned integer_width,uint8_t *destination,uint64_t source) {
    if((width!=4 && width!=8) || (integer_width!=4 && integer_width!=8))return jn_fp_stop(cpu);
    int64_t integer=integer_width==4 ? (int32_t)source : (int64_t)source;uint8_t output[8];
    fenv_t saved;if(!jn_fp_begin(cpu,&saved))return 0;
    if(width==4) { volatile float result=(float)integer;float value=result;memcpy(output,&value,4); }
    else { volatile double result=(double)integer;double value=result;memcpy(output,&value,8); }
    if(!jn_fp_end(cpu,&saved))return 0;memcpy(destination,output,width);return 1;
}
JN_FP_INLINE int jn_fp_to_int(JNPreparedCPU *cpu,unsigned width,unsigned integer_width,uint64_t *destination,const uint8_t *source) {
    if((width!=4 && width!=8) || (integer_width!=4 && integer_width!=8) || !jn_fp_valid(source,width))return jn_fp_stop(cpu);
    double value;if(width==4) { float single;memcpy(&single,source,4);value=single; }else memcpy(&value,source,8);
    fenv_t saved;if(!jn_fp_begin(cpu,&saved))return 0;
    double limit=integer_width==4 ? 2147483648.0 : 9223372036854775808.0;uint64_t result;
    if(value < -limit || value>=limit) { result=integer_width==4 ? UINT64_C(0x80000000) : UINT64_C(0x8000000000000000);feraiseexcept(FE_INVALID); }
    else { double truncated=trunc(value);result=(uint64_t)(int64_t)truncated;if(value!=truncated)feraiseexcept(FE_INEXACT);if(integer_width==4)result=(uint32_t)result; }
    if(!jn_fp_end(cpu,&saved))return 0;*destination=result;return 1;
}
JN_FP_INLINE int jn_fp_convert(JNPreparedCPU *cpu,unsigned source_width,uint8_t *destination,const uint8_t *source) {
    if((source_width!=4 && source_width!=8) || !jn_fp_valid(source,source_width))return jn_fp_stop(cpu);
    uint8_t output[8];fenv_t saved;if(!jn_fp_begin(cpu,&saved))return 0;
    if(source_width==4) { float a;memcpy(&a,source,4);volatile double result=(double)a;double value=result;memcpy(output,&value,8); }
    else { double a;memcpy(&a,source,8);volatile float result=(float)a;float value=result;memcpy(output,&value,4); }
    if(!jn_fp_valid(output,12-source_width)) { (void)fesetenv(&saved);return jn_fp_stop(cpu); }
    if(!jn_fp_end(cpu,&saved))return 0;memcpy(destination,output,12-source_width);return 1;
}
JN_FP_INLINE int jn_fp_compare(JNPreparedCPU *cpu,unsigned width,const uint8_t *left,const uint8_t *right) {
    if((width!=4 && width!=8) || !jn_fp_valid(left,width) || !jn_fp_valid(right,width))return jn_fp_stop(cpu);
    if((cpu->mxcsr&~63U)!=0x1f80U)return jn_fp_stop(cpu);
    double a,b;if(width==4) { float x,y;memcpy(&x,left,4);memcpy(&y,right,4);a=x;b=y; }else { memcpy(&a,left,8);memcpy(&b,right,8); }
    cpu->flags=(cpu->flags&~0x8d5U)|(a<b ? 1U : a==b ? 64U : 0U);return 1;
}
JN_FP_INLINE int jn_fp_predicate(JNPreparedCPU *cpu,unsigned width,unsigned lanes,unsigned predicate,uint8_t *destination,const uint8_t *source) {
    if((width!=4 && width!=8) || !lanes || lanes>16/width || predicate>7 || (cpu->mxcsr&~63U)!=0x1f80U)return jn_fp_stop(cpu);
    uint8_t output[16];
    for(unsigned i=0;i<lanes;i++) {
        const uint8_t *left=destination+i*width,*right=source+i*width;
        if(!jn_fp_valid(left,width) || !jn_fp_valid(right,width))return jn_fp_stop(cpu);
        double a,b;if(width==4) { float x,y;memcpy(&x,left,4);memcpy(&y,right,4);a=x;b=y; }else { memcpy(&a,left,8);memcpy(&b,right,8); }
        int selected=0;
        switch(predicate) { case 0:selected=a==b;break;case 1:selected=a<b;break;case 2:selected=a<=b;break;
            case 3:selected=0;break;case 4:selected=a!=b;break;case 5:selected=a>=b;break;case 6:selected=a>b;break;case 7:selected=1;break; }
        memset(output+i*width,selected ? 255:0,width);
    }
    memcpy(destination,output,lanes*width);return 1;
}
#undef JN_FP_INLINE
#endif
