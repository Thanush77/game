#define _CRT_RAND_S 1
#include <windows.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <io.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>

_Static_assert(sizeof(SYSTEM_INFO)==48,"Windows x64 SYSTEM_INFO ABI");
_Static_assert(offsetof(SYSTEM_INFO,lpMinimumApplicationAddress)==8,"SYSTEM_INFO pointer offset");
_Static_assert(offsetof(SYSTEM_INFO,dwNumberOfProcessors)==32,"SYSTEM_INFO CPU count offset");
_Static_assert(offsetof(SYSTEM_INFO,wProcessorRevision)==46,"SYSTEM_INFO revision offset");
_Static_assert(sizeof(MEMORY_BASIC_INFORMATION)==48,"Windows x64 memory query ABI");
_Static_assert(offsetof(MEMORY_BASIC_INFORMATION,RegionSize)==24,"memory query size offset");
_Static_assert(offsetof(MEMORY_BASIC_INFORMATION,Type)==40,"memory query type offset");

__declspec(dllimport) int *__cdecl __p___argc(void);
__declspec(dllimport) wchar_t ***__cdecl __p___wargv(void);
__declspec(dllimport) wchar_t **__cdecl __p__wcmdln(void);
__declspec(dllimport) int __cdecl _configure_wide_argv(int);
__declspec(dllimport) int __cdecl _initialize_wide_environment(void);
#define CHECK(value) do { if(!(value))ExitProcess(__LINE__); } while(0)
static unsigned created,painted,destroyed;
static int cookie=7;
static LRESULT CALLBACK ServiceProc(HWND window,UINT message,WPARAM parameter,LPARAM long_parameter) {
    CHECK(GetWindowLongPtrW(window,GWLP_USERDATA)==(LONG_PTR)&cookie);
    if(message==WM_CREATE)created++;
    if(message==WM_PAINT)painted++;
    if(message==WM_DESTROY) { destroyed++;PostQuitMessage(37); }
    return DefWindowProcW(window,message,parameter,long_parameter);
}
static LRESULT CALLBACK SetupProc(HWND window,UINT message,WPARAM parameter,LPARAM long_parameter) {
    CHECK(message==WM_NCCREATE);
    CHECK(((const CREATESTRUCTW *)long_parameter)->lpCreateParams==&cookie);
    CHECK(!SetWindowLongPtrW(window,GWLP_USERDATA,(LONG_PTR)&cookie));
    CHECK(SetWindowLongPtrW(window,GWLP_WNDPROC,(LONG_PTR)&ServiceProc)==(LONG_PTR)&SetupProc);
    return DefWindowProcW(window,message,parameter,long_parameter);
}
void ServiceMain(void) {
#ifdef JN_WIN32_BAD_SYSTEM_INFO
    GetSystemInfo(NULL);
#else
    SYSTEM_INFO system;
    memset(&system,0xa5,sizeof(system));GetSystemInfo(&system);
    CHECK(system.wProcessorArchitecture==PROCESSOR_ARCHITECTURE_AMD64 && !system.wReserved);
    CHECK(system.dwPageSize==4096 && system.dwAllocationGranularity==65536);
    CHECK((uintptr_t)system.lpMinimumApplicationAddress==65536 && (uintptr_t)system.lpMaximumApplicationAddress==UINT64_C(0x7ffffffeffff));
    CHECK(system.dwActiveProcessorMask==1 && system.dwNumberOfProcessors==1);
    CHECK(system.dwProcessorType==PROCESSOR_AMD_X8664 && system.wProcessorLevel==6 && !system.wProcessorRevision);
#endif
    MEMORY_BASIC_INFORMATION region;
#ifdef JN_WIN32_BAD_QUERY_OUTPUT
    (void)VirtualQuery(&region,NULL,sizeof(region));
#elif defined(JN_WIN32_READONLY_QUERY_OUTPUT)
    (void)VirtualQuery(&region,(PMEMORY_BASIC_INFORMATION)GetModuleHandleW(NULL),sizeof(region));
#elif defined(JN_WIN32_UNKNOWN_QUERY)
    (void)VirtualQuery((void *)UINT64_C(0x68000000),&region,sizeof(region));
#else
    CHECK(VirtualQuery(&region,&region,sizeof(region))==sizeof(region));
    CHECK(region.State==MEM_COMMIT && region.Protect==PAGE_READWRITE && region.Type==MEM_PRIVATE);
    CHECK(!((uintptr_t)region.BaseAddress&4095) && !((uintptr_t)region.AllocationBase&65535));
    CHECK(region.RegionSize>=sizeof(region) && (uintptr_t)&region>=(uintptr_t)region.BaseAddress);
    uintptr_t last_page=(uintptr_t)region.BaseAddress+region.RegionSize-4096;
    CHECK(VirtualQuery((void *)(last_page+4095),&region,sizeof(region))==sizeof(region));
    CHECK((uintptr_t)region.BaseAddress==last_page && region.RegionSize==4096);
    HMODULE image=GetModuleHandleW(NULL);CHECK(image);
    CHECK(VirtualQuery(image,&region,sizeof(region))==sizeof(region));
    CHECK(region.AllocationBase==image && region.BaseAddress==image && region.Protect==PAGE_READONLY && region.Type==MEM_IMAGE);
    CHECK(VirtualQuery((char *)image+1,&region,sizeof(region))==sizeof(region) && region.BaseAddress==image);
    CHECK(VirtualQuery(ServiceMain,&region,sizeof(region))==sizeof(region));
    CHECK(region.AllocationBase==image && region.Protect==PAGE_EXECUTE_READ && region.Type==MEM_IMAGE);
    memset(&region,0x6b,sizeof(region));
    CHECK(!VirtualQuery(image,&region,sizeof(region)-1) && GetLastError()==ERROR_BAD_LENGTH);
    CHECK(((unsigned char *)&region)[0]==0x6b && ((unsigned char *)&region)[sizeof(region)-1]==0x6b);
    CHECK(!VirtualQuery((void *)UINT64_MAX,&region,sizeof(region)) && GetLastError()==ERROR_INVALID_PARAMETER);
#endif
    STARTUPINFOW info;
    GetStartupInfoW(&info);CHECK(info.cb==sizeof(info) && !info.dwFlags);
    CHECK(GetModuleHandleW(NULL)!=NULL);
    CHECK(*__p___argc()==1);
    CHECK(wcslen((*__p___wargv())[0])==12);
    const wchar_t *command=*__p__wcmdln();
    for(unsigned i=0;i<13;i++)CHECK(command[i]==L"services.exe"[i]);
    CHECK(_configure_wide_argv(1)==0 && _initialize_wide_environment()==0);
    unsigned char *bytes=calloc(32,1);CHECK(bytes);
    CHECK(VirtualQuery(bytes,&region,sizeof(region))==sizeof(region) && region.Protect==PAGE_READWRITE && region.Type==MEM_PRIVATE);
    for(unsigned i=0;i<32;i++)CHECK(!bytes[i]);
    memset(bytes,0x6b,32);CHECK(memchr(bytes,0x6b,32)==bytes);
    CHECK(!memchr(bytes,0x6a,32));
    unsigned char *grown=realloc(bytes,64);CHECK(grown);
    for(unsigned i=0;i<32;i++)CHECK(grown[i]==0x6b);
    unsigned char *copy=malloc(64);CHECK(copy);
    memcpy(copy,grown,32);CHECK(!memcmp(copy,grown,32));
    copy[31]++;CHECK(memcmp(copy,grown,32)>0);
    free(copy);
#ifdef JN_WIN32_BAD_REALLOC
    (void)realloc(grown+1,128);
#else
    CHECK(!realloc(grown,0));
#endif
#ifdef JN_WIN32_BAD_ALIGNMENT
    (void)_aligned_malloc(64,3);
#else
    void *aligned=_aligned_malloc(73,256);CHECK(aligned && !((uintptr_t)aligned&255));
    memset(aligned,0x38,73);_aligned_free(aligned);
#endif
    CHECK(_fileno(__acrt_iob_func(1))==1);
    CHECK(_setmode(1,_O_BINARY)==_O_TEXT && _setmode(1,_O_TEXT)==_O_BINARY);
    unsigned random_value=0;CHECK(!rand_s(&random_value));
    FILETIME time;GetSystemTimeAsFileTime(&time);CHECK(time.dwHighDateTime);
    HMODULE kernel=GetModuleHandleW(L"kernel32.dll");CHECK(kernel);
    typedef VOID (WINAPI *ClockFunction)(LPFILETIME);
    ClockFunction clock=(ClockFunction)GetProcAddress(kernel,"GetSystemTimePreciseAsFileTime");CHECK(clock);
    clock(&time);CHECK(time.dwHighDateTime);
    HINSTANCE instance=GetModuleHandleW(NULL);
    WNDCLASSEXW window_class={0};window_class.cbSize=sizeof(window_class);window_class.lpfnWndProc=SetupProc;
    window_class.hInstance=instance;window_class.lpszClassName=L"JSNOW services";
    CHECK(RegisterClassExW(&window_class));
    RECT rectangle={0,0,320,240};DWORD style=WS_CAPTION|WS_MINIMIZEBOX|WS_SYSMENU;
    CHECK(AdjustWindowRect(&rectangle,style,FALSE));
    HWND window=CreateWindowExW(0,window_class.lpszClassName,L"Services",style,0,0,
        rectangle.right-rectangle.left,rectangle.bottom-rectangle.top,NULL,NULL,instance,&cookie);
    CHECK(window && created==1);
    CHECK(!ShowWindow(window,SW_SHOWDEFAULT));CHECK(ShowWindow(window,SW_SHOW));
    CHECK(UpdateWindow(window) && painted==1);
    MSG message;CHECK(!PeekMessageW(&message,NULL,0,0,PM_REMOVE));
    CHECK(!DefWindowProcW(window,WM_CLOSE,0,0) && destroyed==1);
    CHECK(PeekMessageW(&message,NULL,0,0,PM_REMOVE) && message.message==WM_QUIT && message.wParam==37);
    CHECK(!TranslateMessage(&message) && !DispatchMessageW(&message));
    CHECK(UnregisterClassW(window_class.lpszClassName,instance));
    ExitProcess(0);
}
