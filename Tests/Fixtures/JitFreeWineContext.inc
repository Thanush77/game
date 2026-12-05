/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original AMD64 context round trip through Wine's capture and NT continuation.
 * The x87 stack has TOP=5 and a zero tag, distinguishing logical ST(i) from
 * physical FP(i) and exercising reconstruction of the full x87 tag word.
 */
static ULONG pc_wine_context_check(void)
{
    __attribute__((aligned(16))) unsigned char original_fp[512];
    __attribute__((aligned(16))) CONTEXT context={0};
    __attribute__((aligned(16))) unsigned char restored_fp[512]={0};
    static const double first=3.5,second=7.25;
    static const ULONGLONG expected_xmm[2]={0x123456789abcdef0ULL,0xfedcba9876543210ULL};
    ULONGLONG actual_xmm[2]={0,0};
    double actual_first=0,actual_second=0;
    double actual_zero=1;
    unsigned char restored_environment[28]={0};
    volatile ULONG continued=0;
    ULONG error=0;
    TEB *original_teb=NtCurrentTeb();

    __asm__ volatile("fxsave %0" : "=m"(original_fp) : : "memory");
    __asm__ volatile("fninit\n\tfldl %0\n\tfldl %1\n\tfldz\n\tmovdqu %2,%%xmm6"
                     : : "m"(first),"m"(second),"m"(expected_xmm)
                     : "st","st(1)","st(2)","xmm6","memory");
    RtlCaptureContext(&context);
    if(!continued) {
        if(context.ContextFlags!=(CONTEXT_FULL|CONTEXT_SEGMENTS) ||
           context.SegCs!=0x33 || context.SegSs!=0x2b ||
           ((context.FltSave.StatusWord>>11)&7)!=5 || context.FltSave.TagWord!=0xe0 ||
           context.FltSave.XmmRegisters[6].Low!=expected_xmm[0] ||
           (ULONGLONG)context.FltSave.XmmRegisters[6].High!=expected_xmm[1]) {
            error=1;goto done;
        }
        continued=1;
        // Both the x87 TOP/data and a nonvolatile vector register differ from
        // the captured values. A successful NtContinue resumes after capture.
        __asm__ volatile("fninit\n\tfldz\n\tpxor %%xmm6,%%xmm6"
                         : : : "st","xmm6","memory");
        NtContinue(&context,FALSE);
        error=2;goto done;
    }
    __asm__ volatile("fxsave %0" : "=m"(restored_fp) : : "memory");
    __asm__ volatile("fnstenv %0" : "=m"(restored_environment) : : "memory");
    USHORT restored_tag=0;memcpy(&restored_tag,restored_environment+8,2);
    ULONGLONG restored_ip=0,captured_ip=0;
    memcpy(&restored_ip,restored_fp+8,sizeof(restored_ip));
    memcpy(&captured_ip,(unsigned char *)&context.FltSave+8,sizeof(captured_ip));
    __asm__ volatile("fstpl %0\n\tfstpl %1\n\tfstpl %2\n\tmovdqu %%xmm6,%3"
                     : "=m"(actual_zero),"=m"(actual_second),"=m"(actual_first),"=m"(actual_xmm)
                     : : "st","st(1)","st(2)","memory");
    if(NtCurrentTeb()!=original_teb || restored_ip!=captured_ip ||
       restored_tag!=0x7ff || actual_zero!=0 || actual_first!=first || actual_second!=second ||
       actual_xmm[0]!=expected_xmm[0] || actual_xmm[1]!=expected_xmm[1])error=3;
done:
    __asm__ volatile("fxrstor %0" : : "m"(original_fp) : "memory");
    return error;
}
