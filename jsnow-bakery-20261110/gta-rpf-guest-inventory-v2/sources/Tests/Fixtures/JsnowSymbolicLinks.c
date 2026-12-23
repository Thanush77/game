/* Owned Windows SDK fixture: real link state is inspected by the native owner. */
#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(BOOLEAN)==1,"CreateSymbolicLinkW returns BOOLEAN, not BOOL");
volatile uint64_t LinksReady,LinksRelease,LinksHeartbeat,LinksDone,LinksMode;
typedef BOOLEAN (WINAPI *LinkMaker)(LPCWSTR,LPCWSTR,DWORD);
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void LinksMain(void) {
    if(LinksMode) { CreateSymbolicLinkW(NULL,L"target",0);ExitProcess(99); }
    DWORD before=GetLastError();
    CHECK(CreateSymbolicLinkW(L"C:\\Saves\\guest",L"..\\Game\\asset.bin",0));
    CHECK(GetLastError()==before);
    CHECK(!CreateSymbolicLinkW(L"c:\\saves\\GUEST",L"other",0));
    CHECK(GetLastError()==ERROR_ALREADY_EXISTS);
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    LinkMaker make=(LinkMaker)GetProcAddress(module,"CreateSymbolicLinkW");CHECK(make);
    CHECK(make(L"C:\\Saves\\second",L"C:\\Game\\asset.bin",0));
    CHECK(GetLastError()==ERROR_ALREADY_EXISTS);
    CHECK(make(L"C:\\Saves\\directory",L"C:\\Game",SYMBOLIC_LINK_FLAG_DIRECTORY));
    CHECK(!make(L"C:\\Game\\denied",L"target",0));CHECK(GetLastError()==ERROR_ACCESS_DENIED);
    CHECK(make(L"C:\\Saves\\dangling",L"missing",0));
    LinksReady=1;while(!LinksRelease)LinksHeartbeat++;
    LinksDone=1;ExitProcess(0);
}
