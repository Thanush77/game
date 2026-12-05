// SPDX-License-Identifier: GPL-2.0-or-later
#include <windows.h>
#ifndef PC_JF_TEST_THREAD_STRIDE
#define PC_JF_TEST_THREAD_STRIDE 16
#endif
__declspec(dllexport) volatile DWORD ParentStage;
__declspec(dllexport) volatile DWORD ParentChildPID;
__declspec(dllexport) volatile DWORD ParentChildTID;
__declspec(dllexport) volatile DWORD ParentExitCode;
__declspec(dllexport) volatile DWORD ParentMissingRejected;
static STARTUPINFOW startup={.cb=sizeof(STARTUPINFOW)};
static PROCESS_INFORMATION info;
#ifdef PC_JF_TWO_ROOTS
#define CHILD_IMAGE L"D:\\child-main.exe"
#define CHILD_DIRECTORY L"D:\\"
#else
#define CHILD_IMAGE L"C:\\child-main.exe"
#define CHILD_DIRECTORY L"C:\\"
#endif
static WCHAR command[]=CHILD_IMAGE L" --session-test";
static WCHAR environment[]=L"SESSION_MARKER=present\0\0";
DWORD WINAPI ParentMain(void *peb) {
    (void)peb;
    if(GetCurrentProcessId()!=1 || GetCurrentThreadId()!=2)return 11;
    // Genuine missing-file rejection must not fabricate a process.
    if(CreateProcessW(L"C:\\missing.exe",NULL,NULL,NULL,FALSE,0,NULL,NULL,&startup,&info))return 10;
    ParentMissingRejected=1;
    if(!CreateProcessW(CHILD_IMAGE,command,NULL,NULL,FALSE,
        CREATE_SUSPENDED|CREATE_UNICODE_ENVIRONMENT,environment,CHILD_DIRECTORY,&startup,&info))return 12;
    ParentStage=1;ParentChildPID=info.dwProcessId;ParentChildTID=info.dwThreadId;
    if(info.dwProcessId!=2 || info.dwThreadId!=2+PC_JF_TEST_THREAD_STRIDE || GetProcessId(info.hProcess)!=2 || GetThreadId(info.hThread)!=2+PC_JF_TEST_THREAD_STRIDE)return 13;
    DWORD code=0;
    if(!GetExitCodeProcess(info.hProcess,&code) || code!=STILL_ACTIVE)return 14;
    HANDLE restricted=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,2);
    if(!restricted || GetProcessId(restricted)!=2)return 15;
    WCHAR child_path[128];DWORD path_chars=2;BOOL wow64=TRUE;
    if(QueryFullProcessImageNameW(restricted,0,child_path,&path_chars) || GetLastError()!=ERROR_INSUFFICIENT_BUFFER)return 23;
    path_chars=128;
    if(!QueryFullProcessImageNameW(restricted,0,child_path,&path_chars) || path_chars!=17)return 24;
    const WCHAR expected[]=CHILD_IMAGE;
    for(DWORD i=0;i<=path_chars;i++)if(child_path[i]!=expected[i])return 25;
    if(!IsWow64Process(restricted,&wow64) || wow64)return 26;
    unsigned char mz[2];SIZE_T got=0;
    if(FlushInstructionCache(restricted,(void *)0x140000000ULL,2) || GetLastError()!=ERROR_ACCESS_DENIED)return 28;
    if(!FlushInstructionCache(info.hProcess,(void *)0x140000000ULL,2))return 29;
    if(ReadProcessMemory(restricted,(void *)0x140000000ULL,mz,2,&got) || !CloseHandle(restricted))return 16;
    if(!ReadProcessMemory(info.hProcess,(void *)0x140000000ULL,mz,2,&got) || got!=2 || mz[0]!='M' || mz[1]!='Z')return 17;
    if(WaitForSingleObject(info.hProcess,0)!=WAIT_TIMEOUT || WaitForSingleObject(info.hThread,0)!=WAIT_TIMEOUT)return 27;
    if(ResumeThread(info.hThread)!=1)return 18;
    ParentStage=2;
    // The native session keeps an absolute ten-second deadline. Do not impose
    // a two-second loader performance requirement on sanitized host execution.
    if(WaitForSingleObject(info.hProcess,INFINITE)!=WAIT_OBJECT_0 || WaitForSingleObject(info.hThread,INFINITE)!=WAIT_OBJECT_0)return 19;
    if(!GetExitCodeProcess(info.hProcess,&code) || code!=73)return 20;
    ParentExitCode=code;
    if(!CloseHandle(info.hThread) || !CloseHandle(info.hProcess))return 21;
    if(GetProcessId(info.hProcess)!=0)return 22;
    ParentStage=3;return 47;
}
