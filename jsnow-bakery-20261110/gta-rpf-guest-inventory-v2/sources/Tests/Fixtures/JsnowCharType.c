#include <windows.h>
_Static_assert(sizeof(WCHAR)==2&&sizeof(WORD)==2,"Windows character/type word widths");
volatile DWORD TypeSelector;
volatile int TypeLength;
volatile BOOL TypeImportedOk,TypeResolvedOk;
volatile DWORD TypeAfter,TypeDone;
WCHAR TypeSource[4104];
WORD TypeFirst[4104],TypeSecond[4104];
void TypeMain(void) {
    SetLastError(0x12345678u);
    TypeImportedOk=GetStringTypeW(TypeSelector,TypeSource,TypeLength,TypeFirst);
    typedef BOOL (WINAPI *Classify)(DWORD,LPCWCH,int,LPWORD);
    Classify classify=(Classify)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetStringTypeW");
    TypeResolvedOk=classify(TypeSelector,TypeSource,TypeLength,TypeSecond);
    TypeAfter=GetLastError();TypeDone=1;ExitProcess(0);
}
