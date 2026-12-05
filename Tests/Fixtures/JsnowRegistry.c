#include <windows.h>

volatile HKEY RegistryOpened,RegistryMissing,RegistryRoot;
volatile LONG RegistryOpenStatus,RegistryCloseStatus,RegistryStaleStatus;
volatile LONG RegistryMissingStatus,RegistryRootStatus;
volatile DWORD RegistryBefore,RegistryAfter,RegistryDone;
const WCHAR RegistryPath[]=L"Software\\HALLOW";
const WCHAR RegistryAbsentPath[]=L"Software\\HALLOW\\Absent";

void RegistryMain(void) {
    RegistryBefore=GetLastError();
    HKEY key=(HKEY)(ULONG_PTR)0x123456789abcdef0ULL;
    RegistryOpenStatus=RegOpenKeyExW(HKEY_LOCAL_MACHINE,RegistryPath,0,KEY_READ,&key);
    RegistryOpened=key;
    RegistryCloseStatus=RegCloseKey(key);
    RegistryStaleStatus=RegCloseKey(key);
    key=(HKEY)(ULONG_PTR)0x123456789abcdef0ULL;
    RegistryMissingStatus=RegOpenKeyExW(HKEY_LOCAL_MACHINE,RegistryAbsentPath,0,KEY_READ,&key);
    RegistryMissing=key;
    RegistryRootStatus=RegOpenKeyExW(HKEY_CURRENT_USER,NULL,0,KEY_READ,&key);
    RegistryRoot=key;
    RegistryAfter=GetLastError();RegistryDone=1;
    ExitProcess(0);
}
