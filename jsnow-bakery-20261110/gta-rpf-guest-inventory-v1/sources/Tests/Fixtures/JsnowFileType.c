#include <windows.h>

volatile HANDLE FileTypeHandle;
volatile ULONGLONG FileTypeInvalid;
volatile DWORD FileTypeKind,FileTypePreserved,FileTypeResolvedKind;
volatile DWORD FileTypeWriteOk,FileTypeWritten,FileTypeInvalidKind,FileTypeError;

void FileTypeMain(void) {
    HANDLE output=GetStdHandle(STD_OUTPUT_HANDLE);
    FileTypeHandle=output;
    FileTypeKind=GetFileType(output);
    FileTypePreserved=GetLastError();
    typedef DWORD (WINAPI *FileTypeFunction)(HANDLE);
    FileTypeFunction resolved=(FileTypeFunction)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetFileType");
    FileTypeResolvedKind=resolved(output);
    FileTypeWriteOk=WriteFile(output,"JSNOW\n",6,(DWORD *)&FileTypeWritten,NULL);
    FileTypeInvalidKind=GetFileType((HANDLE)(ULONG_PTR)FileTypeInvalid);
    FileTypeError=GetLastError();
    ExitProcess(0);
}
