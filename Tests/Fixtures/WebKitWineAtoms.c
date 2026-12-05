#define WIN32_LEAN_AND_MEAN
#include <windows.h>
__declspec(dllexport) volatile DWORD AtomStage;
DWORD WINAPI AtomMain(void){WCHAR buffer[32];ATOM first=GlobalAddAtomW(L"Shared caf\xe9"),second=GlobalAddAtomW(L"SHARED CAF\xc9");
    if(first<0xc000||first!=second||GlobalFindAtomW(L"shared caf\xe9")!=first)return 11;
    if(GlobalGetAtomNameW(first,buffer,32)!=11||buffer[0]!='S'||buffer[10]!=0xe9)return 12;
    AtomStage=1;
    if(GlobalDeleteAtom(first)||GlobalFindAtomW(L"Shared caf\xe9")!=first)return 13;
    if(GlobalDeleteAtom(second)||GlobalFindAtomW(L"Shared caf\xe9"))return 14;
    if(GlobalAddAtomW(L"#123")!=123||GlobalDeleteAtom(123)||GlobalGetAtomNameW(123,buffer,32)!=4)return 15;
    AtomStage=2;return 78;
}
