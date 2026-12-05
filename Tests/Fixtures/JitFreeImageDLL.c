// SPDX-License-Identifier: GPL-2.0-or-later
// Original import-free AMD64 image. NtMapView must not call DllMain or apply
// loader relocations; the interpreter executes ImageAnswer only on demand.
__declspec(dllexport) volatile unsigned long ImageState=40;
__declspec(dllexport) volatile unsigned long ImageAttachCalls;
__declspec(dllexport) volatile unsigned long long ImageWitness=(unsigned long long)&ImageState;
__declspec(dllexport) unsigned long ImageAnswer(void) { return ImageState+2; }
int __stdcall ImageDllMain(void *module,unsigned long reason,void *reserved) {
    (void)module;(void)reserved;
    if (reason==1) ImageAttachCalls++;
    return 1;
}
