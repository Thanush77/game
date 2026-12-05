// SPDX-License-Identifier: GPL-2.0-or-later
// Original Wine DLLs: checked native Crypt32, headless OpenGL and ANSI USER.
// No game code or graphics rendering is qualified by this authored fixture.
#include <windows.h>
#include <winternl.h>
#include <wincrypt.h>
#include <GL/gl.h>
static unsigned created;
static LRESULT WINAPI proc(HWND w,UINT msg,WPARAM wp,LPARAM lp) {
    if(msg==WM_NCCREATE) {
        CREATESTRUCTA *s=(void *)lp;
        if(!s || !s->lpszName || s->lpszName[0]!='A' || s->lpszName[1]!='N' ||
           s->lpszName[2]!='S' || s->lpszName[3]!='I' || s->lpszName[4]!=0)return FALSE;
        created++;return TRUE;
    }
    if(msg==WM_SETTEXT) {
        const char *s=(void *)lp;
        return s && s[0]=='H' && s[1]=='i' && !s[2] ? 11 : -1;
    }
    return DefWindowProcA(w,msg,wp,lp);
}
void RuntimeServicesSmokeMain(void) {
    BYTE bad[]={0,0x10,0xff,0x43};CRYPT_DATA_BLOB blob={4,bad};
    char encoded[32]={0};DWORD size=32;
    if(!CryptBinaryToStringA(bad,4,CRYPT_STRING_BASE64|CRYPT_STRING_NOCRLF,encoded,&size))ExitProcess(1);
    BYTE decoded[8]={0};size=8;
    if(!CryptStringToBinaryA(encoded,0,CRYPT_STRING_BASE64,decoded,&size,NULL,NULL) || size!=4)ExitProcess(2);
    for(unsigned i=0;i<4;i++)if(decoded[i]!=bad[i])ExitProcess(3);
    SetLastError(0x5a);HCERTSTORE store=PFXImportCertStore(&blob,L"",PKCS12_NO_PERSIST_KEY);
    if(store || GetLastError()!=0x5a)ExitProcess(4);
    if(wglGetCurrentContext()!=NULL || glGetError()!=GL_INVALID_OPERATION || glGetString(GL_VENDOR)!=NULL)ExitProcess(5);
    SYSTEM_INFO system={0};GetSystemInfo(&system);
    if(system.wProcessorArchitecture!=PROCESSOR_ARCHITECTURE_AMD64 || system.dwPageSize!=4096 ||
       system.dwAllocationGranularity!=65536 || system.dwNumberOfProcessors!=1 ||
       system.dwActiveProcessorMask!=1 || system.dwProcessorType!=PROCESSOR_AMD_X8664)ExitProcess(18);
    SYSTEM_INFO native={0};GetNativeSystemInfo(&native);
    if(native.wProcessorArchitecture!=system.wProcessorArchitecture || native.dwPageSize!=system.dwPageSize ||
       native.dwNumberOfProcessors!=system.dwNumberOfProcessors)ExitProcess(19);
    MEMORY_BASIC_INFORMATION memory={0};
    BYTE *allocation=VirtualAlloc(NULL,3*4096,MEM_RESERVE,PAGE_READWRITE);
    if(!allocation || VirtualQuery(allocation+123,&memory,sizeof(memory))!=sizeof(memory) ||
       memory.BaseAddress!=allocation || memory.AllocationBase!=allocation || memory.RegionSize!=3*4096 ||
       memory.State!=MEM_RESERVE || memory.Protect || memory.AllocationProtect!=PAGE_READWRITE || memory.Type!=MEM_PRIVATE)ExitProcess(12);
    if(VirtualAlloc(allocation+4096,4096,MEM_COMMIT,PAGE_NOACCESS)!=allocation+4096 ||
       VirtualQuery(allocation+4097,&memory,sizeof(memory))!=sizeof(memory) || memory.State!=MEM_COMMIT ||
       memory.Protect!=PAGE_NOACCESS || memory.RegionSize!=4096 || memory.AllocationBase!=allocation)ExitProcess(13);
    if(!VirtualFree(allocation,0,MEM_RELEASE) || VirtualQuery(allocation,&memory,sizeof(memory))!=sizeof(memory) ||
       memory.State!=MEM_FREE || memory.AllocationBase || memory.Type)ExitProcess(14);
#if defined(PC_JF_FIXTURE_PRIVATE_MEMORY_MIB) && PC_JF_FIXTURE_PRIVATE_MEMORY_MIB>64
    // Reserve a genuine larger PRIVATE region, committing only its edge pages.
    // The original Windows API must preserve the uncommitted interior.
    const SIZE_T large_bytes=64ULL*1024*1024+4096;
    BYTE *large=VirtualAlloc(NULL,large_bytes,MEM_RESERVE,PAGE_READWRITE);
    if(!large || VirtualQuery(large+large_bytes-1,&memory,sizeof(memory))!=sizeof(memory) ||
       memory.State!=MEM_RESERVE || memory.AllocationBase!=large || memory.BaseAddress!=large+large_bytes-4096 ||
       memory.RegionSize!=4096)ExitProcess(29);
    if(VirtualAlloc(large,4096,MEM_COMMIT,PAGE_READWRITE)!=large ||
       VirtualAlloc(large+large_bytes-4096,4096,MEM_COMMIT,PAGE_READWRITE)!=large+large_bytes-4096 ||
       large[0] || large[large_bytes-1])ExitProcess(30);
    large[0]=123;large[large_bytes-1]=45;
    if(VirtualQuery(large+4096,&memory,sizeof(memory))!=sizeof(memory) || memory.State!=MEM_RESERVE ||
       large[0]!=123 || large[large_bytes-1]!=45 || !VirtualFree(large,0,MEM_RELEASE))ExitProcess(31);
#endif
    BYTE *code=VirtualAlloc(NULL,4096,MEM_RESERVE|MEM_COMMIT,PAGE_EXECUTE_READWRITE);
    if(!code)ExitProcess(15);
    const BYTE leaf[]={0xb8,42,0,0,0,0xc3};
    for(unsigned i=0;i<sizeof(leaf);i++)code[i]=leaf[i];
    if(!FlushInstructionCache(GetCurrentProcess(),code,sizeof(leaf)) || ((int (*)(void))code)()!=42)ExitProcess(16);
    code[1]=43;
    if(!FlushInstructionCache(GetCurrentProcess(),code,sizeof(leaf)) || ((int (*)(void))code)()!=43 ||
        !FlushInstructionCache(GetCurrentProcess(),NULL,0) || !VirtualFree(code,0,MEM_RELEASE))ExitProcess(17);
    HINSTANCE instance=GetModuleHandleW(NULL);
    WNDCLASSA cls={0};cls.style=CS_HREDRAW|CS_VREDRAW;cls.lpfnWndProc=proc;cls.hInstance=instance;cls.lpszClassName="ANSI Runtime Test";
    ATOM atom=RegisterClassA(&cls);if(!atom)ExitProcess(6);
    typedef ULONG (WINAPI *atom_name_proc)(ATOM,UNICODE_STRING *);
    atom_name_proc atom_name=(void *)GetProcAddress(GetModuleHandleW(L"win32u.dll"),"NtUserGetAtomName");
    if(!atom_name)ExitProcess(20);
    WCHAR atom_buffer[32]={0};UNICODE_STRING atom_string={0,sizeof(atom_buffer),atom_buffer};
    if(atom_name(atom,&atom_string)!=17 || atom_buffer[0]!='A' || atom_buffer[16]!='t' || atom_buffer[17])ExitProcess(21);
    atom_string.MaximumLength=8;
    if(atom_name(32770,&atom_string)!=3 || atom_buffer[0]!='#' || atom_buffer[1]!='3' || atom_buffer[2]!='2' || atom_buffer[3])ExitProcess(22);
    atom_string.MaximumLength=sizeof(atom_buffer);
    if(atom_name(32770,&atom_string)!=6 || atom_buffer[5]!='0' || atom_buffer[6])ExitProcess(23);
    atom_string.MaximumLength=1;SetLastError(0);
    if(atom_name(atom,&atom_string) || GetLastError()!=ERROR_INSUFFICIENT_BUFFER)ExitProcess(24);
    atom_string.MaximumLength=sizeof(atom_buffer);SetLastError(0);
    if(atom_name(0,&atom_string) || GetLastError()!=ERROR_INVALID_PARAMETER)ExitProcess(25);
    WNDCLASSEXW dialog={0};dialog.cbSize=sizeof(dialog);
    if(!GetClassInfoExW(NULL,(LPCWSTR)(ULONG_PTR)32770,&dialog) || !dialog.lpfnWndProc ||
       dialog.cbWndExtra!=DLGWINDOWEXTRA || dialog.style!=(CS_SAVEBITS|CS_DBLCLKS))ExitProcess(26);
    WNDCLASSEXA dialog_a={0};dialog_a.cbSize=sizeof(dialog_a);
    if(!GetClassInfoExA(NULL,MAKEINTATOM(32770),&dialog_a) || !dialog_a.lpfnWndProc ||
       dialog_a.cbWndExtra!=dialog.cbWndExtra || dialog_a.lpfnWndProc==(WNDPROC)dialog.lpfnWndProc)ExitProcess(27);
    WNDCLASSEXW builtin_button={0};builtin_button.cbSize=sizeof(builtin_button);
    if(!GetClassInfoExW(NULL,L"bUtToN",&builtin_button) || !builtin_button.lpfnWndProc ||
       builtin_button.cbWndExtra!=20 || builtin_button.style!=(CS_DBLCLKS|CS_VREDRAW|CS_HREDRAW|CS_PARENTDC))ExitProcess(28);
    WNDCLASSEXA definition={0};definition.cbSize=sizeof(definition);
    if(!GetClassInfoExA(instance,cls.lpszClassName,&definition) || definition.lpfnWndProc!=proc)ExitProcess(7);
    HWND window=CreateWindowExA(0,cls.lpszClassName,"ANSI",0,32,32,320,180,NULL,NULL,instance,NULL);
    if(!window || created!=1)ExitProcess(8);
    WNDCLASSEXW wide={0};wide.cbSize=sizeof(wide);
    if(!GetClassInfoExW(instance,L"ANSI Runtime Test",&wide) || wide.lpfnWndProc==proc)ExitProcess(10);
    if(CallWindowProcW(wide.lpfnWndProc,window,WM_SETTEXT,0,(LPARAM)L"Hi")!=11)ExitProcess(11);
    if(!DestroyWindow(window) || !UnregisterClassA(cls.lpszClassName,instance))ExitProcess(9);
    ExitProcess(94);
}
