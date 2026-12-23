/* Owned SDK fixture. Three records describe one serialized virtual processor;
 * no host cache size or physical compute performance is asserted. */
#include <windows.h>
#include <stdint.h>
#include <stddef.h>
_Static_assert(sizeof(SYSTEM_LOGICAL_PROCESSOR_INFORMATION)==32,"Windows x64 topology ABI");
_Static_assert(offsetof(SYSTEM_LOGICAL_PROCESSOR_INFORMATION,Relationship)==8,"Relationship offset");
_Static_assert(offsetof(SYSTEM_LOGICAL_PROCESSOR_INFORMATION,Reserved)==16,"Union offset");
SYSTEM_LOGICAL_PROCESSOR_INFORMATION TopologyRecords[4];
volatile uint64_t TopologyReady,TopologyRelease,TopologyHeartbeat,TopologyDone;
DWORD TopologyLength;
typedef BOOL (WINAPI *TopologyGetter)(PSYSTEM_LOGICAL_PROCESSOR_INFORMATION,PDWORD);
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
static void validate(void) {
    CHECK(TopologyLength==96);
    CHECK(TopologyRecords[0].ProcessorMask==1 && TopologyRecords[0].Relationship==RelationProcessorCore);
    CHECK(TopologyRecords[0].ProcessorCore.Flags==0);
    CHECK(TopologyRecords[1].ProcessorMask==1 && TopologyRecords[1].Relationship==RelationNumaNode);
    CHECK(TopologyRecords[1].NumaNode.NodeNumber==0);
    CHECK(TopologyRecords[2].ProcessorMask==1 && TopologyRecords[2].Relationship==RelationProcessorPackage);
}
void TopologyMain(void) {
    TopologyLength=0;
    CHECK(!GetLogicalProcessorInformation(NULL,&TopologyLength));
    CHECK(TopologyLength==96 && GetLastError()==ERROR_INSUFFICIENT_BUFFER);
    CHECK(GetLogicalProcessorInformation(TopologyRecords,&TopologyLength));validate();
    CHECK(GetLastError()==ERROR_INSUFFICIENT_BUFFER); /* Success does not clear it. */
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    TopologyGetter function=(TopologyGetter)GetProcAddress(module,"GetLogicalProcessorInformation");CHECK(function);
    TopologyLength=sizeof(TopologyRecords);CHECK(function(TopologyRecords,&TopologyLength));validate();
    TopologyReady=1;while(!TopologyRelease)TopologyHeartbeat++;
    TopologyDone=1;ExitProcess(0);
}
