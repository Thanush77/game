// SPDX-License-Identifier: GPL-2.0-or-later
// Authored Windows program: repair page access in a real VEH and retry exactly
// the original instruction. No game code, modified dispatchers or skipped faults.
#include <windows.h>
__declspec(dllexport) volatile DWORD ExceptionMode;
__declspec(dllexport) volatile DWORD ExceptionStage;
__declspec(dllexport) volatile DWORD ExceptionCalls;
__declspec(dllexport) volatile DWORD ExceptionMetadataOK;
__declspec(dllexport) volatile DWORD ExceptionUnexpectedCode;
__declspec(dllexport) volatile DWORD64 ExceptionUnexpectedPC;
static BYTE *page;
static LONG CALLBACK on_exception(EXCEPTION_POINTERS *info) {
    EXCEPTION_RECORD *r=info->ExceptionRecord;CONTEXT *c=info->ContextRecord;
    ExceptionCalls++;
    if(ExceptionMode==11) { // INT 2Dh print service: no exception may be delivered.
        ExceptionUnexpectedCode=r->ExceptionCode;ExceptionUnexpectedPC=c->Rip;ExitProcess(90);
    }
    if(ExceptionMode==10) { // INT 2Dh at page+2 with RAX 0: breakpoint 3 bytes on.
        if(r->ExceptionCode!=EXCEPTION_BREAKPOINT || r->NumberParameters!=1 || r->ExceptionInformation[0]!=0 ||
           r->ExceptionAddress!=page+5 || c->Rip!=(DWORD64)(page+5)) {
            ExceptionUnexpectedCode=r->ExceptionCode;ExceptionUnexpectedPC=c->Rip;ExitProcess(91);
        }
        ExceptionMetadataOK++;
        return EXCEPTION_CONTINUE_EXECUTION;
    }
    if(ExceptionMode>=6) {
        if(r->ExceptionCode!=EXCEPTION_ILLEGAL_INSTRUCTION || r->NumberParameters ||
           r->ExceptionAddress!=page || c->Rip!=(DWORD64)page) {
            ExceptionUnexpectedCode=r->ExceptionCode;ExceptionUnexpectedPC=c->Rip;ExitProcess(87);
        }
        ExceptionMetadataOK++;
        if(ExceptionMode==7)return EXCEPTION_CONTINUE_SEARCH;
        if(ExceptionMode==8)return EXCEPTION_CONTINUE_EXECUTION;
        DWORD old=0;
        if(!VirtualProtect(page,4096,PAGE_READWRITE,&old))ExitProcess(88);
        const BYTE repaired[]={0xb8,91,0,0,0,0xc3};
        for(unsigned i=0;i<sizeof(repaired);i++)page[i]=repaired[i];
        if(!VirtualProtect(page,4096,PAGE_EXECUTE_READ,&old))ExitProcess(89);
        return EXCEPTION_CONTINUE_EXECUTION; // Same RIP, original fixture repairs its own code.
    }
    ULONG_PTR expected=ExceptionMode==0 ? 0 : ExceptionMode==2 ? 8 : 1;
    if(r->ExceptionCode!=EXCEPTION_ACCESS_VIOLATION || r->NumberParameters!=2 ||
       r->ExceptionInformation[0]!=expected || r->ExceptionInformation[1]!=(ULONG_PTR)page ||
       r->ExceptionAddress!=(void *)c->Rip || !(c->ContextFlags&CONTEXT_AMD64))ExitProcess(81);
    ExceptionMetadataOK++;
    if(ExceptionMode==3)return EXCEPTION_CONTINUE_SEARCH;
    if(ExceptionMode==4)return EXCEPTION_CONTINUE_EXECUTION; // Deliberately no repair: budget must stop repeated delivery.
    DWORD old=0;
    if(!VirtualProtect(page,4096,ExceptionMode==2 ? PAGE_EXECUTE_READ : PAGE_READWRITE,&old))ExitProcess(82);
    return EXCEPTION_CONTINUE_EXECUTION;
}
void ExceptionMain(void) {
    page=VirtualAlloc(NULL,4096,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(!page)ExitProcess(83);
    *(DWORD *)page=73;
    if(ExceptionMode==2) {
        const BYTE code[]={0xb8,91,0,0,0,0xc3};
        for(unsigned i=0;i<sizeof(code);i++)page[i]=code[i];
    }
    if(ExceptionMode>=6) { page[0]=0x0f;page[1]=0x0b;page[2]=0xc3; }
    if(ExceptionMode==9)page[0]=0xf4; // HLT is not UD2: unsupported privileged-op handling must remain explicit.
    if(ExceptionMode==10) { // xor eax,eax; int 2dh; (skipped byte); mov eax,91; ret
        const BYTE code[]={0x31,0xc0,0xcd,0x2d,0xcc,0xb8,91,0,0,0,0xc3};
        for(unsigned i=0;i<sizeof(code);i++)page[i]=code[i];
    }
    if(ExceptionMode==11) { // mov eax,1 (BREAKPOINT_PRINT); int 2dh; (skipped byte); mov eax,91; ret
        const BYTE code[]={0xb8,1,0,0,0,0xcd,0x2d,0xcc,0xb8,91,0,0,0,0xc3};
        for(unsigned i=0;i<sizeof(code);i++)page[i]=code[i];
    }
    // Reserved Group 5 opcodes must deliver #UD before any operand access.
    // The authored VEH repairs its own code at the same RIP, as for UD2.
    if(ExceptionMode==12) { page[0]=0xff;page[1]=0xff; }
    if(ExceptionMode==13) { page[0]=0xff;page[1]=0x3f; }
    if(!AddVectoredExceptionHandler(1,on_exception))ExitProcess(84);
    DWORD old=0;
    if(!VirtualProtect(page,4096,ExceptionMode>=6 ? PAGE_EXECUTE_READ : ExceptionMode==0 ? PAGE_NOACCESS : PAGE_READONLY,&old))ExitProcess(85);
    ExceptionStage=1;
    DWORD value;
    if(ExceptionMode==2 || ExceptionMode>=6)value=((DWORD (*)(void))page)();
    else if(ExceptionMode==0)value=*(volatile DWORD *)page;
    else { *(volatile DWORD *)page=91;value=*(volatile DWORD *)page; }
    ExceptionStage=2;
    unsigned expected_calls=ExceptionMode==11 ? 0 : 1;
    if(ExceptionCalls!=expected_calls || ExceptionMetadataOK!=expected_calls || value!=(ExceptionMode==0 ? 73U : 91U))ExitProcess(86);
    ExitProcess(42);
}
