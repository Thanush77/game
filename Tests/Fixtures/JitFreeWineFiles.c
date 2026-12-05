/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original Windows file workload; all imports bind to genuine Wine DLLs.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
__declspec(dllexport) volatile ULONG FileChecks;
__declspec(dllexport) volatile ULONG SectionChecks;
__declspec(dllexport) volatile ULONG ImageChecks;
__declspec(dllexport) volatile ULONG ImageMappedSize;
__declspec(dllexport) volatile ULONG_PTR RelocationWitness=(ULONG_PTR)&FileChecks;
// Supplied by the checker only after verifying the complete pinned Wine DLL.
// Calls Wine's unchanged internal initialization body, not a replacement API.
__declspec(dllexport) void (CDECL *WineVersionInitialize)(void);
static void *image_symbol(void *base,const char *name)
{
    ULONG size=0,i;
    IMAGE_EXPORT_DIRECTORY *exports=RtlImageDirectoryEntryToData(base,TRUE,IMAGE_DIRECTORY_ENTRY_EXPORT,&size);
    if (!exports || size<sizeof(*exports) || exports->NumberOfNames>128) return 0;
    for (i=0;i<exports->NumberOfNames;i++) {
        const char *candidate=(const char *)base+((DWORD *)((char *)base+exports->AddressOfNames))[i];
        ULONG j=0;
        while (j<255 && name[j] && candidate[j]==name[j]) j++;
        if (j<255 && !name[j] && !candidate[j]) {
            WORD ordinal=((WORD *)((char *)base+exports->AddressOfNameOrdinals))[i];
            if (ordinal>=exports->NumberOfFunctions) return 0;
            return (char *)base+((DWORD *)((char *)base+exports->AddressOfFunctions))[ordinal];
        }
    }
    return 0;
}
__declspec(dllexport) unsigned long long ProcessBootstrap(void)
{
    PEB *p=NtCurrentTeb()->Peb;
    NLSTABLEINFO info;
    if (!p || !p->AnsiCodePageData || !p->OemCodePageData || !p->UnicodeCaseTableData) return 1;
    RtlInitNlsTables(p->AnsiCodePageData,p->OemCodePageData,p->UnicodeCaseTableData,&info);
    RtlResetRtlTranslations(&info);
    p->ProcessHeap=RtlCreateHeap(HEAP_GROWABLE,0,1024*1024,65536,0,0);
    if (!p->ProcessHeap || !WineVersionInitialize) return 2;
    WineVersionInitialize();
    return 0;
}
ULONG FileMain(void)
{
    HANDLE file;
    LARGE_INTEGER size,position,distance;
    DWORD count;
    char bytes[64];
    unsigned i;
    if (RelocationWitness!=(ULONG_PTR)&FileChecks) return 30;
    file=CreateFileW(L"C:\\SAMPLE.BIN",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
    if (file==INVALID_HANDLE_VALUE) return 31;
    if (!GetFileSizeEx(file,&size) || size.QuadPart!=9) return 32;
    FileChecks|=1;
    if (!ReadFile(file,bytes,sizeof(bytes),&count,0) || count!=9) return 33;
    for (i=0;i<9;i++) if (bytes[i]!='1'+i) return 34;
    FileChecks|=2;
    distance.QuadPart=4;
    if (!SetFilePointerEx(file,distance,&position,FILE_BEGIN) || position.QuadPart!=4) return 35;
    if (!ReadFile(file,bytes,3,&count,0) || count!=3 || bytes[0]!='5' || bytes[2]!='7') return 36;
    distance.QuadPart=1;
    if (!SetFilePointerEx(file,distance,&position,FILE_CURRENT) || position.QuadPart!=8) return 37;
    if (!ReadFile(file,bytes,1,&count,0) || count!=1 || bytes[0]!='9') return 38;
    FileChecks|=4;
    if (!ReadFile(file,bytes,1,&count,0) || count!=0) return 39;
    distance.QuadPart=-1;
    if (SetFilePointerEx(file,distance,&position,FILE_BEGIN) || GetLastError()!=ERROR_NEGATIVE_SEEK) return 40;
    FileChecks|=8;
    if (!CloseHandle(file)) return 41;
    if (ReadFile(file,bytes,1,&count,0) || GetLastError()!=ERROR_INVALID_HANDLE) return 42;
    file=CreateFileW(L"C:\\missing.bin",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
    if (file!=INVALID_HANDLE_VALUE || GetLastError()!=ERROR_FILE_NOT_FOUND) return 43;
    file=CreateFileW(L"C:\\sample.bin",GENERIC_WRITE,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
    if (file!=INVALID_HANDLE_VALUE || GetLastError()!=ERROR_NOT_SUPPORTED) return 44;
    FileChecks|=16;
    file=CreateFileW(L"C:\\\x65c5\x884c\xd83c\xdfae.bin",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
    if (file==INVALID_HANDLE_VALUE) return 45;
    if (!ReadFile(file,bytes,1,&count,0) || count!=1 || bytes[0]!='1' || !CloseHandle(file)) return 46;
    FileChecks|=32;
    {
        HANDLE mapping;
        const volatile char *view;
        volatile char *copy;
        SECTION_BASIC_INFORMATION info;
        SIZE_T returned=~(SIZE_T)0;
        file=CreateFileW(L"C:\\sample.bin",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
        if (file==INVALID_HANDLE_VALUE) return 50;
        mapping=CreateFileMappingW(file,0,PAGE_READONLY,0,0,0);
        if (!mapping) return 51;
        SectionChecks|=1;
        if (NtQuerySection(mapping,SectionBasicInformation,&info,sizeof(info),&returned) ||
            returned!=sizeof(info) || info.Size.QuadPart!=4096 || info.BaseAddress) return 52;
        SectionChecks|=2;
        view=MapViewOfFile(mapping,FILE_MAP_READ,0,0,0);
        if (!view || view[0]!='1' || view[8]!='9' || view[9]!=0) return 53;
        SectionChecks|=4;
        if (!CloseHandle(file) || view[0]!='1') return 54;
        SectionChecks|=8;
        if (MapViewOfFile(mapping,FILE_MAP_READ,0,1,1) || GetLastError()!=ERROR_MAPPED_ALIGNMENT) return 55;
        SectionChecks|=16;
        copy=MapViewOfFile(mapping,FILE_MAP_COPY,0,0,9);
        if (!copy || copy[0]!='1') return 56;
        copy[0]='X';
        if (copy[0]!='X' || view[0]!='1') return 57;
        SectionChecks|=32;
        if (!CloseHandle(mapping) || view[0]!='1' || copy[0]!='X') return 58;
        if (MapViewOfFile(mapping,FILE_MAP_READ,0,0,0) || GetLastError()!=ERROR_INVALID_HANDLE) return 59;
        SectionChecks|=64;
        if (!UnmapViewOfFile((const void *)view) || !UnmapViewOfFile((const void *)copy)) return 60;
        SectionChecks|=128;
    }
    {
        HANDLE mapping;
        void *view,*second;
        SECTION_IMAGE_INFORMATION info;
        IMAGE_NT_HEADERS64 *header;
        SIZE_T returned=~(SIZE_T)0;
        ULONG (WINAPI *answer)(void), (WINAPI *second_answer)(void);
        volatile ULONG *state,*second_state,*attach;
        volatile ULONGLONG *witness;
        file=CreateFileW(L"C:\\image.dll",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
        if (file==INVALID_HANDLE_VALUE) return 70;
        mapping=CreateFileMappingW(file,0,PAGE_READONLY|SEC_IMAGE,0,0,0);
        if (!mapping) return 71;
        ImageChecks|=1;
        if (NtQuerySection(mapping,SectionImageInformation,&info,sizeof(info),&returned) ||
            returned!=sizeof(info) || info.Machine!=IMAGE_FILE_MACHINE_AMD64 || !info.ImageContainsCode) return 72;
        ImageChecks|=2;
        view=MapViewOfFile(mapping,FILE_MAP_READ,0,0,0);
        if (!view) return 73;
        header=RtlImageNtHeader(view);
        if (!header || header->OptionalHeader.Magic!=IMAGE_NT_OPTIONAL_HDR64_MAGIC ||
            (ULONG_PTR)info.TransferAddress!=header->OptionalHeader.ImageBase+header->OptionalHeader.AddressOfEntryPoint) return 73;
        ImageMappedSize=header->OptionalHeader.SizeOfImage;
        ImageChecks|=4;
        answer=image_symbol(view,"ImageAnswer");state=image_symbol(view,"ImageState");
        attach=image_symbol(view,"ImageAttachCalls");witness=image_symbol(view,"ImageWitness");
        if (!answer || !state || !attach || !witness || *state!=40 || *attach!=0 || answer()!=42) return 74;
        if (*witness!=header->OptionalHeader.ImageBase+((char *)state-(char *)view)) return 75;
        ImageChecks|=8;
        second=MapViewOfFile(mapping,FILE_MAP_READ,0,0,0);
        if (!second || second==view) return 76;
        second_answer=image_symbol(second,"ImageAnswer");second_state=image_symbol(second,"ImageState");
        if (!second_answer || !second_state || second_answer()!=42) return 77;
        ImageChecks|=16;
        *second_state=77;
        if (*state!=40 || answer()!=42 || second_answer()!=79) return 78;
        ImageChecks|=32;
        if (!CloseHandle(file) || !CloseHandle(mapping) || answer()!=42 || second_answer()!=79) return 79;
        ImageChecks|=64;
        if (!UnmapViewOfFile(view) || !UnmapViewOfFile(second)) return 80;
        ImageChecks|=128;
        file=CreateFileW(L"C:\\sample.bin",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,0);
        if (file==INVALID_HANDLE_VALUE) return 81;
        if (CreateFileMappingW(file,0,PAGE_READONLY|SEC_IMAGE,0,0,0) || GetLastError()!=ERROR_BAD_EXE_FORMAT) return 82;
        if (!CloseHandle(file)) return 83;
        ImageChecks|=256;
    }
    return 0;
}
