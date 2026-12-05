#define WIN32_LEAN_AND_MEAN
#include <windows.h>
// Private image pages, not executable host memory or game inputs.
__declspec(dllexport) const unsigned char OwnedImagePages[8192] __attribute__((aligned(4096)))={0x41,[4096]=0x42};
__declspec(dllexport) volatile DWORD ImageProtectStage,ImageProtectFirstOld,ImageProtectRestoreOld;
DWORD WINAPI ImageProtectMain(void){DWORD old,restore;
    volatile unsigned char *p=(volatile unsigned char *)OwnedImagePages;
    if(!VirtualProtect((void *)(p+17),1,PAGE_READWRITE,&old))return 11;
    ImageProtectFirstOld=old;if(old!=PAGE_READONLY)return 12;
    p[17]=0x37;ImageProtectStage=1;
    if(p[17]!=0x37||p[0]!=0x41||p[4096]!=0x42)return 13;
    if(!VirtualProtect((void *)(p+17),1,PAGE_READONLY,&restore))return 14;
    ImageProtectRestoreOld=restore;if(restore!=PAGE_READWRITE)return 15;
    ImageProtectStage=2;return 74;
}
