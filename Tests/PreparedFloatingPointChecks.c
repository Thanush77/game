#include "PreparedFloatingPoint.h"
#include <xmmintrin.h>
#include <emmintrin.h>
#include <float.h>
#include <stdio.h>
#include <limits.h>

static unsigned checks,stops;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;(void)target;stops+=status==JN_PREPARED_UNSUPPORTED;return 0;
}
#define CHECK(condition) do { checks++;if(!(condition)) { fprintf(stderr,"check failed line %u\n",__LINE__);return 1; } } while(0)
__attribute__((noinline)) static void hardware(unsigned op,unsigned width,void *out,const void *a,const void *b) {
    if(width==4) {
        __m128 x=_mm_loadu_ps(a),y=_mm_loadu_ps(b),z;
        switch(op) { case 0:z=_mm_add_ss(x,y);break;case 1:z=_mm_sub_ss(x,y);break;case 2:z=_mm_mul_ss(x,y);break;
            case 3:z=_mm_div_ss(x,y);break;case 4:z=_mm_min_ss(x,y);break;default:z=_mm_max_ss(x,y);break; }
        _mm_storeu_ps(out,z);
    } else {
        __m128d x=_mm_loadu_pd(a),y=_mm_loadu_pd(b),z;
        switch(op) { case 0:z=_mm_add_sd(x,y);break;case 1:z=_mm_sub_sd(x,y);break;case 2:z=_mm_mul_sd(x,y);break;
            case 3:z=_mm_div_sd(x,y);break;case 4:z=_mm_min_sd(x,y);break;default:z=_mm_max_sd(x,y);break; }
        _mm_storeu_pd(out,z);
    }
}
int main(void) {
    const double values[]={0.0,-0.0,1.0,-2.5,3.75,1.0/3.0,16777217.0,1e20};
    unsigned original=_mm_getcsr();
    for(unsigned width=4;width<=8;width+=4)for(unsigned op=0;op<6;op++)for(unsigned i=0;i<8;i++)for(unsigned j=0;j<8;j++) {
        uint8_t a[16],b[16],expected[16],actual[16];memset(a,0xa5,16);memset(b,0x5a,16);
        if(width==4) { float x=(float)values[i],y=(float)values[j];memcpy(a,&x,4);memcpy(b,&y,4); }
        else { memcpy(a,values+i,8);memcpy(b,values+j,8); }
        _mm_setcsr(0x1f80);hardware(op,width,expected,a,b);unsigned expected_flags=_mm_getcsr()&63;
        _mm_setcsr(0x3fa0);unsigned host=_mm_getcsr();memcpy(actual,a,16);
        JNPreparedCPU cpu={0};cpu.mxcsr=0x1f80;
        int okay=jn_fp_binary(&cpu,op,width,1,actual,b);
        CHECK(_mm_getcsr()==host);
        if(jn_fp_valid(expected,width)) { CHECK(okay);CHECK(!memcmp(actual,expected,16));CHECK(cpu.mxcsr==(0x1f80|expected_flags)); }
        else { CHECK(!okay);CHECK(!memcmp(actual,a,16));CHECK(cpu.mxcsr==0x1f80); }
    }
    const int64_t integers[]={0,1,-1,16777217,-16777217,INT32_MAX,INT32_MIN,INT64_MAX,INT64_MIN};
    for(unsigned width=4;width<=8;width+=4)for(unsigned iw=4;iw<=8;iw+=4)for(unsigned i=0;i<9;i++) {
        uint8_t expected[16],actual[16];memset(expected,0x69,16);memcpy(actual,expected,16);
        _mm_setcsr(0x1f80);
        if(width==4) {
            __m128 a=_mm_loadu_ps((const float *)expected);a=iw==4 ? _mm_cvtsi32_ss(a,(int32_t)integers[i]) : _mm_cvtsi64_ss(a,integers[i]);_mm_storeu_ps((float *)expected,a);
        } else {
            __m128d a=_mm_loadu_pd((const double *)expected);a=iw==4 ? _mm_cvtsi32_sd(a,(int32_t)integers[i]) : _mm_cvtsi64_sd(a,integers[i]);_mm_storeu_pd((double *)expected,a);
        }
        unsigned flags=_mm_getcsr()&63;_mm_setcsr(0x3fa0);JNPreparedCPU cpu={0};cpu.mxcsr=0x1f80;
        CHECK(jn_fp_from_int(&cpu,width,iw,actual,(uint64_t)integers[i]));CHECK(!memcmp(actual,expected,16));CHECK(cpu.mxcsr==(0x1f80|flags));CHECK(_mm_getcsr()==0x3fa0);
    }
    for(unsigned width=4;width<=8;width+=4)for(unsigned iw=4;iw<=8;iw+=4)for(unsigned i=0;i<8;i++) {
        uint8_t source[16]={0};if(width==4) { float value=(float)values[i];memcpy(source,&value,4); }else memcpy(source,values+i,8);
        _mm_setcsr(0x1f80);uint64_t expected;
        if(width==4) { __m128 a=_mm_loadu_ps((const float *)source);expected=iw==4 ? (uint32_t)_mm_cvttss_si32(a) : (uint64_t)_mm_cvttss_si64(a); }
        else { __m128d a=_mm_loadu_pd((const double *)source);expected=iw==4 ? (uint32_t)_mm_cvttsd_si32(a) : (uint64_t)_mm_cvttsd_si64(a); }
        unsigned flags=_mm_getcsr()&63;_mm_setcsr(0x3fa0);JNPreparedCPU cpu={0};cpu.mxcsr=0x1f80;uint64_t actual=0;
        CHECK(jn_fp_to_int(&cpu,width,iw,&actual,source));CHECK(actual==expected);CHECK(cpu.mxcsr==(0x1f80|flags));CHECK(_mm_getcsr()==0x3fa0);
    }
    for(unsigned width=4;width<=8;width+=4)for(unsigned i=0;i<8;i++) {
        uint8_t source[16]={0},expected[16],actual[16];memset(expected,0xa3,16);memcpy(actual,expected,16);
        if(width==4) { float value=(float)values[i];memcpy(source,&value,4); }else memcpy(source,values+i,8);
        _mm_setcsr(0x1f80);
        if(width==4) { __m128 a=_mm_loadu_ps((const float *)source);__m128d b=_mm_loadu_pd((const double *)expected);_mm_storeu_pd((double *)expected,_mm_cvtss_sd(b,a)); }
        else { __m128d a=_mm_loadu_pd((const double *)source);__m128 b=_mm_loadu_ps((const float *)expected);_mm_storeu_ps((float *)expected,_mm_cvtsd_ss(b,a)); }
        unsigned flags=_mm_getcsr()&63;_mm_setcsr(0x3fa0);JNPreparedCPU cpu={0};cpu.mxcsr=0x1f80;
        CHECK(jn_fp_convert(&cpu,width,actual,source));CHECK(!memcmp(actual,expected,16));CHECK(cpu.mxcsr==(0x1f80|flags));
    }
    JNPreparedCPU cpu={0};cpu.mxcsr=0x3f80;uint8_t destination[16]={0},source[16]={0},before[16];memcpy(before,destination,16);
    CHECK(!jn_fp_binary(&cpu,0,4,1,destination,source));CHECK(!memcmp(before,destination,16));
    cpu.mxcsr=0x1f80;uint32_t subnormal=1;memcpy(source,&subnormal,4);
    CHECK(!jn_fp_binary(&cpu,0,4,1,destination,source));CHECK(!memcmp(before,destination,16));
    float a[4]={1,2,3,4},b[4]={5,6,7,8};CHECK(jn_fp_binary(&cpu,0,4,4,(uint8_t *)a,(const uint8_t *)b));CHECK(a[0]==6 && a[1]==8 && a[2]==10 && a[3]==12);
    for(unsigned width=4;width<=8;width+=4)for(unsigned i=0;i<8;i++)for(unsigned j=0;j<8;j++) {
        uint8_t left[8],right[8];if(width==4) { float x=(float)values[i],y=(float)values[j];memcpy(left,&x,4);memcpy(right,&y,4); }else { memcpy(left,values+i,8);memcpy(right,values+j,8); }
        cpu.flags=0xffff;CHECK(jn_fp_compare(&cpu,width,left,right));CHECK(cpu.flags==((0xffff&~0x8d5U)|(values[i]<values[j] ? 1U:values[i]==values[j] ? 64U:0U)));
    }
    for(unsigned width=4;width<=8;width+=4)for(unsigned predicate=0;predicate<8;predicate++)for(unsigned i=0;i<8;i++)for(unsigned j=0;j<8;j++) {
        uint8_t left[16],right[16],expected[16],actual[16];memset(left,0xa5,16);memset(right,0x5a,16);
        if(width==4) { float x=(float)values[i],y=(float)values[j];memcpy(left,&x,4);memcpy(right,&y,4); }else { memcpy(left,values+i,8);memcpy(right,values+j,8); }
        _mm_setcsr(0x1f80);
        if(width==4) {
            __m128 a=_mm_loadu_ps((const float *)left),b=_mm_loadu_ps((const float *)right),z;
            switch(predicate) { case 0:z=_mm_cmpeq_ss(a,b);break;case 1:z=_mm_cmplt_ss(a,b);break;case 2:z=_mm_cmple_ss(a,b);break;case 3:z=_mm_cmpunord_ss(a,b);break;
                case 4:z=_mm_cmpneq_ss(a,b);break;case 5:z=_mm_cmpnlt_ss(a,b);break;case 6:z=_mm_cmpnle_ss(a,b);break;default:z=_mm_cmpord_ss(a,b);break; }
            _mm_storeu_ps((float *)expected,z);
        } else {
            __m128d a=_mm_loadu_pd((const double *)left),b=_mm_loadu_pd((const double *)right),z;
            switch(predicate) { case 0:z=_mm_cmpeq_sd(a,b);break;case 1:z=_mm_cmplt_sd(a,b);break;case 2:z=_mm_cmple_sd(a,b);break;case 3:z=_mm_cmpunord_sd(a,b);break;
                case 4:z=_mm_cmpneq_sd(a,b);break;case 5:z=_mm_cmpnlt_sd(a,b);break;case 6:z=_mm_cmpnle_sd(a,b);break;default:z=_mm_cmpord_sd(a,b);break; }
            _mm_storeu_pd((double *)expected,z);
        }
        unsigned flags=_mm_getcsr()&63;_mm_setcsr(0x3fa0);memcpy(actual,left,16);cpu.mxcsr=0x1f80;cpu.flags=0xffff;
        CHECK(jn_fp_predicate(&cpu,width,1,predicate,actual,right));CHECK(!memcmp(actual,expected,16));CHECK(cpu.mxcsr==(0x1f80|flags));CHECK(cpu.flags==0xffff);CHECK(_mm_getcsr()==0x3fa0);
    }
    _mm_setcsr(original);printf("{\"passed\":true,\"checks\":%u,\"explicitUnsupportedStops\":%u,\"reference\":\"physical x86 SSE at default MXCSR\"}\n",checks,stops);return 0;
}
