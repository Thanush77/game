#include <windows.h>
#include <stdint.h>
volatile uint64_t FlsMode,FlsResolve,FlsIndex=0xffffffff,FlsAfterAlloc,FlsInitial,FlsReadback,FlsDone,FlsCallbackCalls;
volatile uint64_t FlsCallbackOverride,FlsValue=0x1234567887654321;
typedef DWORD (WINAPI *Allocate)(PFLS_CALLBACK_FUNCTION);
__attribute__((section(".flscb"))) void WINAPI FlsCleanup(void *value) { (void)value;FlsCallbackCalls++; }
void *FlsKeepCleanup=(void *)FlsCleanup;
void FlsMain(void) {
    PFLS_CALLBACK_FUNCTION callback=(FlsMode==0 || FlsMode==4)?NULL:FlsCleanup;
    if(FlsCallbackOverride)callback=(PFLS_CALLBACK_FUNCTION)FlsCallbackOverride;
    if(FlsResolve) {
        HMODULE module=GetModuleHandleW(L"kernel32.dll");
        Allocate allocate=(Allocate)GetProcAddress(module,"FlsAlloc");
        FlsIndex=allocate(callback);
    }else FlsIndex=FlsAlloc(callback);
    FlsAfterAlloc=1;
    if(FlsIndex==FLS_OUT_OF_INDEXES)ExitProcess(91);
    FlsInitial=(uint64_t)FlsGetValue((DWORD)FlsIndex);
    if(FlsMode!=1 && FlsMode!=6) {
        if(!FlsSetValue((DWORD)FlsIndex,(void *)FlsValue))ExitProcess(92);
        FlsReadback=(uint64_t)FlsGetValue((DWORD)FlsIndex);
    }
    if(FlsMode==5)FlsSetValue((DWORD)FlsIndex,NULL);
    if(FlsMode!=3 && FlsMode!=4 && FlsMode!=6 && FlsMode!=7)FlsFree((DWORD)FlsIndex);
    FlsDone=1;
    if(FlsMode==7)return;
    ExitProcess(0);
}
