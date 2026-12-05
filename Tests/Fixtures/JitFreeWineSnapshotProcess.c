// SPDX-License-Identifier: GPL-2.0-or-later
// Ordinary Windows consumer: unchanged Wine owns every API and snapshot walk.
#define __WINESRC__
#include <windows.h>
#include <winternl.h>
#include <tlhelp32.h>
#include <stddef.h>
_Static_assert(sizeof(SYSTEM_PROCESS_INFORMATION)==0x150,"AMD64 process ABI");
_Static_assert(offsetof(SYSTEM_PROCESS_INFORMATION,ti)==0x100,"AMD64 thread array ABI");
_Static_assert(sizeof(SYSTEM_THREAD_INFORMATION)==0x50,"AMD64 thread ABI");
__declspec(dllexport) volatile DWORD FreshProcessChecks;
static HANDLE ready,finish;
static DWORD WINAPI worker(void *unused) {
    (void)unused;
    if(!SetEvent(ready))return 11;
    return WaitForSingleObject(finish,INFINITE)==WAIT_OBJECT_0 ? 0 : 12;
}
static int image_name(const WCHAR *text) {
    static const WCHAR expected[]=L"snapshot-main.exe";
    for(unsigned i=0;i<sizeof(expected)/sizeof(expected[0]);i++)if(text[i]!=expected[i])return 0;
    return 1;
}
static int process_snapshot(HANDLE snapshot,unsigned threads) {
    PROCESSENTRY32W entry={0};entry.dwSize=sizeof(entry);
    if(!Process32FirstW(snapshot,&entry) || entry.th32ProcessID!=GetCurrentProcessId() ||
       entry.th32ParentProcessID!=0 || entry.cntThreads!=threads || !image_name(entry.szExeFile))return 0;
    if(Process32NextW(snapshot,&entry) || GetLastError()!=ERROR_NO_MORE_FILES)return 0;
    // Reopening the view must preserve the snapshot but reset the walk cursor.
    return Process32FirstW(snapshot,&entry) && image_name(entry.szExeFile);
}
static int thread_snapshot(HANDLE snapshot,DWORD main_id,DWORD worker_id,unsigned expected) {
    THREADENTRY32 entry={0};entry.dwSize=sizeof(entry);
    unsigned count=0,seen=0;
    if(!Thread32First(snapshot,&entry))return 0;
    do {
        if(++count>2 || entry.th32OwnerProcessID!=GetCurrentProcessId())return 0;
        unsigned bit=entry.th32ThreadID==main_id ? 1 : entry.th32ThreadID==worker_id ? 2 : 0;
        if(!bit || (seen&bit))return 0;
        seen|=bit;
    } while(Thread32Next(snapshot,&entry));
    return count==expected && seen==(expected==2 ? 3U : 1U) && GetLastError()==ERROR_NO_MORE_FILES;
}
void FreshProcessMain(void) {
    DWORD main_id=GetCurrentThreadId(),worker_id=0,exit_code=99;
    if(GetCurrentProcessId()!=1 || main_id!=2)ExitProcess(1);
    FreshProcessChecks|=1;
    HANDLE self=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|PROCESS_VM_READ|SYNCHRONIZE,FALSE,GetCurrentProcessId());
    WCHAR path[64]={0};DWORD path_chars=64;
    if(!self || !QueryFullProcessImageNameW(self,0,path,&path_chars) || path_chars!=20 ||
       path[0]!='C' || path[1]!=':' || path[2]!='\\' || !image_name(path+3))ExitProcess(9);
    FreshProcessChecks|=128;
    SIZE_T read=0;DWORD observed=0;
    if(!ReadProcessMemory(self,(const void *)&FreshProcessChecks,&observed,4,&read) || read!=4 ||
       observed!=FreshProcessChecks || !GetExitCodeProcess(self,&exit_code) || exit_code!=STILL_ACTIVE ||
       WaitForSingleObject(self,0)!=WAIT_TIMEOUT || !CloseHandle(self))ExitProcess(10);
    FreshProcessChecks|=256;
    HANDLE restricted=OpenProcess(PROCESS_VM_READ,FALSE,GetCurrentProcessId());path_chars=64;
    if(!restricted || QueryFullProcessImageNameW(restricted,0,path,&path_chars) || GetLastError()!=ERROR_ACCESS_DENIED ||
       WaitForSingleObject(restricted,0)!=WAIT_FAILED || GetLastError()!=ERROR_ACCESS_DENIED || !CloseHandle(restricted))ExitProcess(11);
    FreshProcessChecks|=512;
    ready=CreateEventW(NULL,TRUE,FALSE,NULL);finish=CreateEventW(NULL,TRUE,FALSE,NULL);
    HANDLE thread=CreateThread(NULL,0,worker,NULL,0,&worker_id);
    if(!ready || !finish || !thread || WaitForSingleObject(ready,INFINITE)!=WAIT_OBJECT_0)ExitProcess(2);
    FreshProcessChecks|=2;
    HANDLE first=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS|TH32CS_SNAPTHREAD,0);
    if(first==INVALID_HANDLE_VALUE || !process_snapshot(first,2))ExitProcess(3);
    FreshProcessChecks|=4;
    if(!thread_snapshot(first,main_id,worker_id,2))ExitProcess(4);
    FreshProcessChecks|=8;
    if(!SetEvent(finish) || WaitForSingleObject(thread,INFINITE)!=WAIT_OBJECT_0 ||
       !GetExitCodeThread(thread,&exit_code) || exit_code)ExitProcess(5);
    if(!process_snapshot(first,2) || !thread_snapshot(first,main_id,worker_id,2))ExitProcess(6);
    FreshProcessChecks|=16;
    HANDLE second=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS|TH32CS_SNAPTHREAD,0);
    if(second==INVALID_HANDLE_VALUE || !process_snapshot(second,1) ||
       !thread_snapshot(second,main_id,worker_id,1))ExitProcess(7);
    FreshProcessChecks|=32;
    if(!CloseHandle(second) || !CloseHandle(first) || !CloseHandle(thread) ||
       !CloseHandle(ready) || !CloseHandle(finish))ExitProcess(8);
    FreshProcessChecks|=64;
    ExitProcess(0);
}
