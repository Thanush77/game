#include <windows.h>
#include <stddef.h>
_Static_assert(sizeof(CPINFO)==20,"Windows CPINFO ABI size");
_Static_assert(offsetof(CPINFO,MaxCharSize)==0,"MaxCharSize offset");
_Static_assert(offsetof(CPINFO,DefaultChar)==4,"DefaultChar offset");
_Static_assert(offsetof(CPINFO,LeadByte)==6,"LeadByte offset");
_Static_assert(sizeof(((CPINFO*)0)->DefaultChar)==2,"DefaultChar width");
_Static_assert(sizeof(((CPINFO*)0)->LeadByte)==12,"LeadByte width");
volatile UINT InfoPage,InfoNull;
volatile BOOL InfoImportedOk,InfoResolvedOk;
volatile DWORD InfoAfter,InfoDone;
CPINFO InfoFirst,InfoSecond;
void InfoMain(void) {
    SetLastError(0x12345678u);
    InfoImportedOk=GetCPInfo(InfoPage,InfoNull ? 0:&InfoFirst);
    typedef BOOL (WINAPI *Query)(UINT,LPCPINFO);
    Query query=(Query)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetCPInfo");
    InfoResolvedOk=query(InfoPage,InfoNull ? 0:&InfoSecond);
    InfoAfter=GetLastError();InfoDone=1;ExitProcess(0);
}
