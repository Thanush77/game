#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <time.h>
#include <stdatomic.h>
#include "PreparedFiles.inc"
#include "PreparedRegistry.inc"
#define JN_COLLATION_API static
#include "PreparedCollation.inc"
#undef JN_COLLATION_API
#define JN_CASING_API static
#include "PreparedCasing.inc"
#undef JN_CASING_API
#define JN_DATE_API static
#include "PreparedDate.inc"
#undef JN_DATE_API
#define JN_LOCALE_INFO_API static
#include "PreparedLocaleInfo.inc"
#undef JN_LOCALE_INFO_API
#define JN_TIME_API static
#include "PreparedTime.inc"
#undef JN_TIME_API

#define HEAP_BASE JN_PREPARED_HEAP_BASE
#define HEAP_BYTES JN_PREPARED_HEAP_BYTES
#define COMMAND_LINE_OFFSET 2048U
#define COMMAND_LINE_BYTES 1024U
enum { ALLOCATION_CRT=1, ALLOCATION_PROCESS=2, ALLOCATION_LOCALE_ENUM=3, ALLOCATION_ENVIRONMENT=4,
       ALLOCATION_COMMAND_LINE=5 };
typedef struct { uint64_t address;size_t capacity,requested;int active,kind; } Allocation;
typedef struct { uint64_t address;unsigned recursion;int active;uint32_t owner; } CriticalSection;
typedef struct { uint64_t handle;uint32_t count,maximum,access;int active; } Semaphore;
typedef struct { uint64_t handle;uint32_t access;unsigned active,manual,signaled; } Event;
/* Only never-armed timers are currently supported. Retain the actual callback
 * association; a deadline must stop until worker execution/queueing exists. */
typedef struct { uint64_t address,callback,context;int active; } ThreadpoolTimer;
#define TIMER_BASE UINT64_C(0x750000000000)
#define TIMER_BYTES UINT64_C(0x1000000000)
static atomic_uint_fast64_t next_timer_identity=1;
/* A newly created wait has no associated handle and no queued callbacks.
 * Binding one requires a real subscription/worker model and remains a stop. */
typedef struct { uint64_t address,callback,context;int active; } ThreadpoolWait;
typedef struct { uint32_t id;uint64_t tls[128],fls[128]; } ThreadValues;
#define WAIT_BASE UINT64_C(0x740000000000)
#define WAIT_BYTES UINT64_C(0x1000000000)
static atomic_uint_fast64_t next_wait_identity=1;
/* Stable JSNOW native-entry addresses. The mapped PE export directory and the
 * backend dispatch table describe the same implemented services, independently
 * of the application's IAT. These are NOT Windows-version ordinal assignments.
 * Native entries are handled by the checked backend call ABI, never decoded as
 * guest game instructions. Their INT3 marker bytes fail closed outside it. */
#define KERNEL_EXPORT(index,name) {0x1000+(index)*16,0,"kernel32.dll",#name}
static const JNPreparedImport kernel_exports[]={
    KERNEL_EXPORT(0,InitializeCriticalSection),KERNEL_EXPORT(1,EnterCriticalSection),
    KERNEL_EXPORT(2,LeaveCriticalSection),KERNEL_EXPORT(3,DeleteCriticalSection),
    KERNEL_EXPORT(4,GetStartupInfoA),KERNEL_EXPORT(5,GetStartupInfoW),
    KERNEL_EXPORT(6,GetSystemInfo),KERNEL_EXPORT(7,VirtualQuery),KERNEL_EXPORT(8,VirtualProtect),
    KERNEL_EXPORT(9,GetModuleHandleW),KERNEL_EXPORT(10,GetProcAddress),
    KERNEL_EXPORT(11,GetSystemTimeAsFileTime),KERNEL_EXPORT(12,GetCurrentThreadId),
    KERNEL_EXPORT(13,GetCurrentProcessId),KERNEL_EXPORT(14,QueryPerformanceCounter),
    KERNEL_EXPORT(15,QueryPerformanceFrequency),KERNEL_EXPORT(16,GetProcessHeap),
    KERNEL_EXPORT(17,HeapAlloc),KERNEL_EXPORT(18,HeapReAlloc),KERNEL_EXPORT(19,HeapFree),
    KERNEL_EXPORT(20,HeapSize),KERNEL_EXPORT(21,EncodePointer),KERNEL_EXPORT(22,DecodePointer),
    KERNEL_EXPORT(23,SetUnhandledExceptionFilter),KERNEL_EXPORT(24,GetLastError),
    KERNEL_EXPORT(25,TlsGetValue),KERNEL_EXPORT(26,IsDBCSLeadByte),
    KERNEL_EXPORT(27,FlsAlloc),KERNEL_EXPORT(28,FlsFree),
    KERNEL_EXPORT(29,FlsGetValue),KERNEL_EXPORT(30,FlsSetValue),
    KERNEL_EXPORT(31,InitializeCriticalSectionEx),
    KERNEL_EXPORT(32,CreateSemaphoreExW),KERNEL_EXPORT(33,ReleaseSemaphore),
    KERNEL_EXPORT(34,WaitForSingleObject),KERNEL_EXPORT(35,WaitForSingleObjectEx),
    KERNEL_EXPORT(36,CloseHandle),KERNEL_EXPORT(37,SetThreadStackGuarantee),
    KERNEL_EXPORT(38,CreateThreadpoolTimer),KERNEL_EXPORT(39,SetThreadpoolTimer),
    KERNEL_EXPORT(40,WaitForThreadpoolTimerCallbacks),KERNEL_EXPORT(41,CloseThreadpoolTimer),
    KERNEL_EXPORT(42,IsThreadpoolTimerSet),
    KERNEL_EXPORT(43,CreateThreadpoolWait),KERNEL_EXPORT(44,SetThreadpoolWait),
    KERNEL_EXPORT(45,WaitForThreadpoolWaitCallbacks),KERNEL_EXPORT(46,CloseThreadpoolWait),
    KERNEL_EXPORT(47,FlushProcessWriteBuffers),
    KERNEL_EXPORT(48,TlsAlloc),KERNEL_EXPORT(49,TlsFree),KERNEL_EXPORT(50,TlsSetValue),
    KERNEL_EXPORT(51,FreeLibraryWhenCallbackReturns),
    KERNEL_EXPORT(52,GetCurrentProcessorNumber),
    KERNEL_EXPORT(53,GetLogicalProcessorInformation),
    KERNEL_EXPORT(54,CreateSymbolicLinkW),
    KERNEL_EXPORT(55,SetDefaultDllDirectories),
    KERNEL_EXPORT(56,EnumSystemLocalesEx),
    KERNEL_EXPORT(57,CompareStringEx),
    KERNEL_EXPORT(58,GetDateFormatEx),
    KERNEL_EXPORT(59,GetLocaleInfoEx),
    KERNEL_EXPORT(60,GetTimeFormatEx),
    KERNEL_EXPORT(61,GetUserDefaultLocaleName),
    KERNEL_EXPORT(62,IsValidLocaleName),
    KERNEL_EXPORT(63,LCMapStringEx),
    KERNEL_EXPORT(64,GetCurrentPackageId),
    KERNEL_EXPORT(65,InitializeCriticalSectionAndSpinCount),
    KERNEL_EXPORT(66,GetFileType),
    KERNEL_EXPORT(67,GetCommandLineA),
    KERNEL_EXPORT(68,GetEnvironmentStringsW),KERNEL_EXPORT(69,FreeEnvironmentStringsW),
    KERNEL_EXPORT(70,WideCharToMultiByte),KERNEL_EXPORT(71,SetLastError),KERNEL_EXPORT(72,GetACP),
    KERNEL_EXPORT(73,IsValidCodePage),KERNEL_EXPORT(74,GetCPInfo),KERNEL_EXPORT(75,MultiByteToWideChar),KERNEL_EXPORT(76,GetStringTypeW),
    KERNEL_EXPORT(77,GetModuleFileNameA),
    KERNEL_EXPORT(78,VirtualAlloc),KERNEL_EXPORT(79,VirtualFree),
    KERNEL_EXPORT(80,CreateSemaphoreA),KERNEL_EXPORT(81,GetEnvironmentVariableA),
    KERNEL_EXPORT(82,CreateEventExW),KERNEL_EXPORT(83,SetEvent),KERNEL_EXPORT(84,ResetEvent),
    KERNEL_EXPORT(85,GetTickCount64),
    KERNEL_EXPORT(86,LoadLibraryExW),KERNEL_EXPORT(87,FreeLibrary),
    KERNEL_EXPORT(88,GetCommandLineW),
    KERNEL_EXPORT(89,InitializeSListHead),
    KERNEL_EXPORT(90,GetModuleFileNameW),
    KERNEL_EXPORT(91,AreFileApisANSI),
    KERNEL_EXPORT(92,SetFileApisToANSI),KERNEL_EXPORT(93,SetFileApisToOEM)
};
#undef KERNEL_EXPORT
#define KERNEL_EXPORT_COUNT (sizeof(kernel_exports)/sizeof(kernel_exports[0]))
_Static_assert(KERNEL_EXPORT_COUNT<=128,"Builtin export table exceeds bounded PE metadata");
struct JNPreparedWin32 {
    JNPreparedGDI *gdi;
    JNPreparedFiles *files;
    JNPreparedRegistry *registry;
    struct {
        uint32_t flags;
        int configured;
        char application[JN_FILES_PATH_BYTES],system32[JN_FILES_PATH_BYTES];
    } dll_search;
    struct { unsigned user,system;int configured;unsigned user_locale,system_locale; } nls;
    int user_locale_name_canonical;
    int unpacked_process_configured;
    int modern_critical_sections;
    int synch_api_set_profile;
    int fibers_api_set_profile;
    int localization_api_set_profile;
    int kernel32_load_profile;
    int modern_slist_profile;
    uint64_t api_set_host_load_refs;
    int primary_fls;
    int command_line_configured;
    uint16_t command_line_wide[COMMAND_LINE_BYTES];
    size_t command_line_words;
    uint64_t command_line_wide_address;
    int heap_word_reads;
    char primary_module_path[JN_FILES_PATH_BYTES];
    uint16_t environment[JN_PREPARED_ENVIRONMENT_UNITS];
    size_t environment_units;
    uint32_t ansi_code_page;
    atomic_uint file_apis_ansi;
    uint64_t fls_callbacks[128];
    struct { int configured;JNPreparedLocalDateSource clock;void *context; } date;
    struct { int configured;JNPreparedLocalTimeSource clock;void *context; } time_environment;
    uint8_t *heap;
    size_t heap_end;
    uint32_t process_id;
    uint64_t pointer_secret;
    Allocation allocations[256];
    CriticalSection critical_inline[64];
    CriticalSection *critical;
    size_t critical_capacity;
    unsigned critical_count;
    uint64_t exception_filter,invalid_parameter,math_error,exit_callbacks[64],signals[32];
    size_t exit_count;
    int app_type,new_mode,locale_mode;
    uint32_t file_modes[3];
    uint8_t kernel32_image[JN_PREPARED_KERNEL32_BYTES];
    /* Index allocation belongs to the process; values to runtime thread IDs.
     * No fiber switching or non-NULL cleanup callbacks are supported. FLS0
     * remains reserved; dynamic TLS0 is a valid allocated index. */
    ThreadValues thread_values[4];
    uint8_t fls_active[128],tls_active[128];
    /* Unnamed, non-inheritable, process-owned objects only. Monotonic handle
     * serials never revive a stale handle when an object record is reused. */
    Semaphore semaphores[32];
    uint32_t semaphore_serial;
    Event events[32];
    uint32_t event_serial;
    ThreadpoolTimer timers[32];
    ThreadpoolWait waits[32];
};
#include "PreparedDllSearch.inc"
static void u16(uint8_t *p,uint16_t value) { memcpy(p,&value,2); }
static void u32(uint8_t *p,uint32_t value) { memcpy(p,&value,4); }
static void u64(uint8_t *p,uint64_t value) { memcpy(p,&value,8); }
static int initialize_kernel32(JNPreparedWin32 *state) {
    if(jn_prepared_image_size>UINT64_MAX-jn_prepared_base ||
       (jn_prepared_base<JN_PREPARED_KERNEL32_BASE+JN_PREPARED_KERNEL32_BYTES &&
        JN_PREPARED_KERNEL32_BASE<jn_prepared_base+jn_prepared_image_size))return 0;
    uint8_t *m=state->kernel32_image,*coff=m+0x84,*opt=m+0x98,*sections=opt+240;
    m[0]='M';m[1]='Z';u32(m+0x3c,0x80);memcpy(m+0x80,"PE\0\0",4);
    u16(coff,0x8664);u16(coff+2,2);u16(coff+16,240);u16(coff+18,0x2023);
    u16(opt,0x20b);u32(opt+4,0x1000);u32(opt+8,0x1000);u32(opt+20,0x1000);
    u64(opt+24,JN_PREPARED_KERNEL32_BASE);u32(opt+32,0x1000);u32(opt+36,0x200);
    u16(opt+40,6);u16(opt+44,1);u16(opt+48,6);u32(opt+56,0x3000);u32(opt+60,0x1000);
    u16(opt+68,3);u16(opt+70,0x100);u64(opt+72,0x100000);u64(opt+80,0x1000);
    u64(opt+88,0x100000);u64(opt+96,0x1000);u32(opt+108,16);
    memcpy(sections,".text",5);u32(sections+8,0x1000);u32(sections+12,0x1000);
    u32(sections+16,0x1000);u32(sections+20,0x1000);u32(sections+36,0x60000020);
    memcpy(sections+40,".edata",6);u32(sections+48,0x1000);u32(sections+52,0x2000);
    u32(sections+56,0x1000);u32(sections+60,0x2000);u32(sections+76,0x40000040);
    memset(m+0x1000,0xcc,0x1000);
    unsigned order[KERNEL_EXPORT_COUNT];
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++) {
        order[i]=i;
        for(unsigned j=i;j && strcmp(kernel_exports[order[j-1]].name,kernel_exports[order[j]].name)>0;j--) {
            unsigned prior=order[j-1];order[j-1]=order[j];order[j]=prior;
        }
    }
    uint32_t count=(uint32_t)KERNEL_EXPORT_COUNT,eat=0x2028,names=eat+count*4,ordinals=names+count*4;
    uint32_t cursor=ordinals+count*2;uint8_t *exports=m+0x2000;
    u32(exports+12,cursor);memcpy(m+cursor,"kernel32.dll",13);cursor+=13;
    u32(exports+16,1);u32(exports+20,count);u32(exports+24,count);
    u32(exports+28,eat);u32(exports+32,names);u32(exports+36,ordinals);
    for(unsigned i=0;i<count;i++) {
        u32(m+eat+i*4,kernel_exports[i].rva);
        unsigned index=order[i];size_t length=strlen(kernel_exports[index].name)+1;
        if(length>sizeof(state->kernel32_image)-cursor)return 0;
        u32(m+names+i*4,cursor);u16(m+ordinals+i*2,(uint16_t)index);
        memcpy(m+cursor,kernel_exports[index].name,length);cursor+=(uint32_t)length;
    }
    u32(opt+112,0x2000);u32(opt+116,cursor-0x2000);return 1;
}
static const JNPreparedImport *identify(uint64_t token) {
    for(size_t index=0;index<KERNEL_EXPORT_COUNT;index++)
        if(token==JN_PREPARED_KERNEL32_BASE+kernel_exports[index].rva)return kernel_exports+index;
    for(size_t index=0;index<jn_prepared_import_count;index++)
        if(token==UINT64_C(0x7fff00000000)+jn_prepared_imports[index].function)return jn_prepared_imports+index;
    return NULL;
}
static uint8_t *memory(void *opaque,uint64_t address,size_t bytes,int write) {
    JNPreparedWin32 *state=opaque;
    if(address>=JN_PREPARED_KERNEL32_BASE && bytes<=JN_PREPARED_KERNEL32_BYTES &&
       address-JN_PREPARED_KERNEL32_BASE<=JN_PREPARED_KERNEL32_BYTES-bytes)
        return write ? NULL:state->kernel32_image+(address-JN_PREPARED_KERNEL32_BASE);
    if(address<HEAP_BASE || bytes>HEAP_BYTES || address-HEAP_BASE>HEAP_BYTES-bytes)return NULL;
    size_t offset=(size_t)(address-HEAP_BASE);
    if(offset<4096 && bytes<=4096-offset)return state->heap+offset;
    for(size_t index=0;index<256;index++) {
        const Allocation *allocation=state->allocations+index;
        if(allocation->active && address>=allocation->address && bytes<=allocation->requested && address-allocation->address<=allocation->requested-bytes) {
            if(write && (allocation->kind==ALLOCATION_ENVIRONMENT || allocation->kind==ALLOCATION_COMMAND_LINE))return NULL;
            return state->heap+offset;
        }
        /* Explicit x64 word-read profile, not whole-heap/page admission.
         * A valid aligned word beginning inside a live process allocation can
         * include its own rounded tail. Return actual retained bytes; never
         * invent zeroes, merge records, permit a padding-only start or write.
         * Logical HeapSize/resize and all other allocation kinds stay exact. */
        if(state->heap_word_reads && !write && bytes==8 && !(address&7) &&
           allocation->active && allocation->kind==ALLOCATION_PROCESS &&
           address>=allocation->address && address-allocation->address<allocation->requested &&
           bytes<=allocation->capacity && address-allocation->address<=allocation->capacity-bytes)
            return state->heap+offset;
    }
    return NULL;
}
static uint64_t allocate_aligned(JNPreparedWin32 *state,size_t bytes,size_t alignment,int kind) {
    size_t requested=bytes;
    if(!bytes)bytes=1;
    if(bytes>HEAP_BYTES-16 || alignment<16 || alignment>65536 || (alignment&(alignment-1)))return 0;
    bytes=(bytes+15)&~(size_t)15;
    for(size_t index=0;index<256;index++) {
        Allocation *allocation=state->allocations+index;
        if(!allocation->active && allocation->capacity>=bytes && !(allocation->address&(alignment-1))) {
            allocation->active=1;allocation->requested=requested;allocation->kind=kind;return allocation->address;
        }
    }
    for(size_t index=0;index<256;index++) {
        Allocation *allocation=state->allocations+index;
        size_t start=(state->heap_end+alignment-1)&~(alignment-1);
        if(!allocation->capacity && start<=HEAP_BYTES && bytes<=HEAP_BYTES-start) {
            allocation->address=HEAP_BASE+start;allocation->capacity=bytes;allocation->requested=requested;
            allocation->active=1;allocation->kind=kind;
            state->heap_end=start+bytes;return allocation->address;
        }
    }
    return 0;
}
static uint64_t allocate(JNPreparedWin32 *state,size_t bytes,int kind) { return allocate_aligned(state,bytes,16,kind); }
static Allocation *find_allocation(JNPreparedWin32 *state,uint64_t address,int kind) {
    for(size_t index=0;index<256;index++) {
        Allocation *allocation=state->allocations+index;
        if(allocation->active && allocation->address==address && allocation->kind==kind)return allocation;
    }
    return NULL;
}
static int release(JNPreparedWin32 *state,uint64_t address,int kind) {
    if(!address)return 1;
    Allocation *allocation=find_allocation(state,address,kind);if(!allocation)return 0;
    allocation->active=0;return 1;
}
static uint64_t resize_allocation(JNPreparedWin32 *state,Allocation *old,size_t bytes,unsigned flags) {
    size_t previous=old->requested;
    if(bytes<=old->capacity) {
        if((flags&8) && bytes>previous)memset(state->heap+old->address-HEAP_BASE+previous,0,bytes-previous);
        old->requested=bytes;return old->address;
    }
    if(flags&16)return 0;
    uint64_t address=allocate(state,bytes,old->kind);if(!address)return 0;
    memcpy(state->heap+address-HEAP_BASE,state->heap+old->address-HEAP_BASE,previous);
    if(flags&8)memset(state->heap+address-HEAP_BASE+previous,0,bytes-previous);
    old->active=0;return address;
}
static uint64_t process_heap_handle(const JNPreparedWin32 *state) {
    /* Opaque guest capability, not a host pointer or a dereferenceable PEB.
     * Unique runtime process IDs prevent use in another session's heap. */
    return UINT64_C(0x600000000000)+((uint64_t)state->process_id<<4);
}
static int multimedia_milliseconds(const struct timespec *time,uint32_t *value) {
    if(time->tv_sec<0 || time->tv_nsec<0 || time->tv_nsec>=1000000000)return 0;
    /* Unsigned modular arithmetic retains the documented DWORD wrap. */
    *value=(uint32_t)((uint64_t)time->tv_sec*UINT64_C(1000)+(uint64_t)time->tv_nsec/1000000);return 1;
}
static int boot_milliseconds64(const struct timespec *time,uint64_t *value) {
    if(time->tv_sec<0 || time->tv_nsec<0 || time->tv_nsec>=1000000000)return 0;
    uint64_t fraction=(uint64_t)time->tv_nsec/1000000;
    if((uint64_t)time->tv_sec>(UINT64_MAX-fraction)/1000)return 0;
    *value=(uint64_t)time->tv_sec*1000+fraction;return 1;
}
static int accepts(void *opaque,uint64_t token) {
    JNPreparedWin32 *state=opaque;const JNPreparedImport *entry=identify(token);
    if(!entry)return 0;
    if(!strcmp(entry->library,"advapi32.dll"))
        return state && state->registry &&
            (!strcmp(entry->name,"RegOpenKeyExW") || !strcmp(entry->name,"RegCloseKey"));
    if(jn_prepared_gdi_accepts(entry))return 1;
    if(!strcmp(entry->library,"winmm.dll"))return !strcmp(entry->name,"timeGetTime");
    const char *runtime[]={"__p__environ","__p___argc","__p___argv","__p__acmdln","__p__fmode","__p__commode",
        "_set_new_mode","_configthreadlocale","__setusermatherr","_set_invalid_parameter_handler","_set_app_type",
        "_configure_narrow_argv","_initialize_narrow_environment","_initterm","_initterm_e","_crt_atexit","_cexit",
        "__p___wargv","__p__wcmdln","__p__wenviron","_configure_wide_argv","_initialize_wide_environment","_errno",
        "__acrt_iob_func","setvbuf","fflush","_fileno","_setmode","malloc","calloc","free","realloc","_aligned_malloc","_aligned_free",
        "memcpy","memmove","memset","memcmp","memchr","strlen","wcslen","strncmp","rand_s","signal","exit","_exit",NULL};
    if(!strcmp(entry->library,"kernel32.dll")) {
        for(size_t index=0;index<KERNEL_EXPORT_COUNT;index++)if(!strcmp(entry->name,kernel_exports[index].name))return 1;
        return 0;
    }
    const char **names=!strncmp(entry->library,"api-ms-win-crt-",15) ? runtime : NULL;
    if(names)for(size_t index=0;names[index];index++)if(!strcmp(entry->name,names[index]))return 1;
    return 0;
}
static int bounded_string(JNPreparedCPU *cpu,uint64_t address,size_t maximum,size_t *length) {
    for(size_t index=0;index<maximum;index++) {
        uint8_t *byte=jn_prepared_memory(cpu,address+index,1,0);
        if(!byte)return 0;
        if(!*byte) { *length=index;return 1; }
    }
    return 0;
}
static int file_path_string(JNPreparedCPU *cpu,uint64_t address,char output[JN_FILES_PATH_BYTES]) {
    if(!address)return 0;
    for(size_t i=0;i<JN_FILES_PATH_BYTES;i++) {
        if(address>UINT64_MAX-i*2-2)return 0;
        const uint8_t *p=jn_prepared_memory(cpu,address+i*2,2,0);if(!p)return 0;
        uint16_t ch;memcpy(&ch,p,2);if(ch>127)return 0;
        output[i]=(char)ch;if(!ch)return 1;
    }
    return 0;
}
static int same_name(const char *left,const char *right) {
    for(size_t index=0;index<128;index++) {
        unsigned a=(unsigned char)left[index],b=(unsigned char)right[index];
        if(a>='A' && a<='Z')a+=32;if(b>='A' && b<='Z')b+=32;
        if(a!=b)return 0;if(!a)return 1;
    }
    return 0;
}
static int configured_api_set_name(const JNPreparedWin32 *state,const char *name) {
    return (state->synch_api_set_profile &&
        (same_name(name,"api-ms-win-core-synch-l1-2-0") || same_name(name,"api-ms-win-core-synch-l1-2-0.dll"))) ||
        (state->fibers_api_set_profile &&
        (same_name(name,"api-ms-win-core-fibers-l1-1-1") || same_name(name,"api-ms-win-core-fibers-l1-1-1.dll"))) ||
        (state->localization_api_set_profile &&
        (same_name(name,"api-ms-win-core-localization-l1-2-1") || same_name(name,"api-ms-win-core-localization-l1-2-1.dll")));
}
int jn_prepared_win32_resolve_import(void *opaque,const char *library,const char *name,uint64_t *output) {
    if(!opaque || !library || !name || !output || !same_name(library,"kernel32.dll"))return JN_PREPARED_UNSUPPORTED;
    for(size_t i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(name,kernel_exports[i].name)) {
        uint64_t address=JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
        if(!accepts(opaque,address))return JN_PREPARED_UNSUPPORTED;
        *output=address;return JN_PREPARED_OK;
    }
    return JN_PREPARED_UNSUPPORTED;
}
static int query_known_region(JNPreparedCPU *cpu,uint64_t address,uint8_t record[48]) {
    JNPreparedMemoryRegion region;
    if(!jn_prepared_query_memory(cpu,address,&region)) {
        /* The Win32 heap belongs to this backend, not the core page model.
         * Protection changes for backend-owned regions are not implemented. */
        uint64_t base=address&~UINT64_C(4095);
        if(base>=JN_PREPARED_KERNEL32_BASE && base-JN_PREPARED_KERNEL32_BASE<JN_PREPARED_KERNEL32_BYTES) {
            uint32_t protection=base==JN_PREPARED_KERNEL32_BASE+0x1000 ? 0x20:2;
            region=(JNPreparedMemoryRegion){base,JN_PREPARED_KERNEL32_BASE,0x1000,protection,0x1000,protection,0x1000000};
        } else {
            if(base<HEAP_BASE || base-HEAP_BASE>=HEAP_BYTES)return 0;
            region=(JNPreparedMemoryRegion){base,HEAP_BASE,HEAP_BASE+HEAP_BYTES-base,4,0x1000,4,0x20000};
        }
    }
    memset(record,0,48);
    memcpy(record,&region.base,8);memcpy(record+8,&region.allocation,8);memcpy(record+16,&region.initial,4);
    memcpy(record+24,&region.bytes,8);memcpy(record+32,&region.state,4);memcpy(record+36,&region.protection,4);memcpy(record+40,&region.type,4);
    return 1;
}
static int stack_argument(JNPreparedCPU *cpu,unsigned index,uint64_t *value) {
    if(!cpu || !value || index<4 || index>8)return 0;
    uint64_t offset=40+(uint64_t)(index-4)*8;
    if(cpu->reg[4]>UINT64_MAX-offset || cpu->reg[4]+offset>UINT64_MAX-7)return 0;
    const uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4]+offset,8,0);
    if(!slot)return 0;memcpy(value,slot,8);return 1;
}
static int win32_error_result(JNPreparedCPU *cpu,uint64_t result,uint32_t error) {
    if(cpu->gs_base>UINT64_MAX-0x68)return 0;
    uint8_t *slot=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!slot)return 0;
    memcpy(slot,&error,4);cpu->reg[0]=result;return 1;
}
/* LSTATUS APIs return the error directly, without replacing TEB LastError.
 * Snapshot inputs and validate the result cell before changing registry state.
 * Negative core statuses are unsupported/capacity stops, never LSTATUS success. */
static int registry_open_w(JNPreparedWin32 *state,JNPreparedCPU *cpu) {
    uint64_t result_address;
    if(!state->registry || !stack_argument(cpu,4,&result_address) || !result_address)return 0;
    char path[JN_REGISTRY_MAX_PATH]={0};size_t units=0;
    uint64_t source=cpu->reg[2];
    if(source) {
        for(;units<sizeof(path);units++) {
            if(source>UINT64_MAX-units*2-1)return 0;
            const uint8_t *p=jn_prepared_memory(cpu,source+units*2,2,0);if(!p)return 0;
            uint16_t word;memcpy(&word,p,2);
            if(!word)break;
            if(word<32 || word>=127)return 0;
            path[units]=(char)word;
        }
        if(units==sizeof(path))return 0;
        size_t bytes=(units+1)*2;
        if(result_address>=source ? result_address-source<bytes:source-result_address<8)return 0;
    }
    uint8_t *destination=jn_prepared_memory(cpu,result_address,8,1);if(!destination)return 0;
    uint64_t result=0;
    int status=jn_prepared_registry_open(state->registry,cpu->reg[1],path,
                                       (uint32_t)cpu->reg[8],(uint32_t)cpu->reg[9],&result);
    if(status<0)return 0;
    memcpy(destination,&result,8);cpu->reg[0]=(uint32_t)status;return 1;
}
static uint16_t windows1252_word(uint8_t byte);
static int wide_to_byte(JNPreparedWin32 *state,JNPreparedCPU *cpu) {
    uint64_t output,capacity_arg,default_character,used_default;
    if(!stack_argument(cpu,4,&output) || !stack_argument(cpu,5,&capacity_arg) ||
       !stack_argument(cpu,6,&default_character) || !stack_argument(cpu,7,&used_default))return 0;
    uint32_t page=(uint32_t)cpu->reg[1],flags=(uint32_t)cpu->reg[2];
    int32_t length=(int32_t)(uint32_t)cpu->reg[9],capacity=(int32_t)(uint32_t)capacity_arg;
    uint64_t source=cpu->reg[8];
    if(!page) { if(!state->ansi_code_page)return 0;page=state->ansi_code_page; }
    if(page!=1252 || flags || default_character || used_default)return 0;
    if(!length || length < -1 || capacity<0)return win32_error_result(cpu,0,87);
    if(!source)return 0;
    /* Only the documented, non-query exact-pointer error is modeled. Query
     * aliases and partial overlap are outside this subset; no guessed outcome. */
    if(output==source)return capacity ? win32_error_result(cpu,0,87):0;
    if(length>4096)return 0;
    uint8_t snapshot[4096];size_t count=0;
    while(count<sizeof(snapshot)) {
        if(source>UINT64_MAX-count*2 || source+count*2==UINT64_MAX)return 0;
        const uint8_t *cell=jn_prepared_memory(cpu,source+count*2,2,0);if(!cell)return 0;
        /* Direct round trips plus the actually reached Windows best-fit
         * U+0191 -> 0x83 (Microsoft bestfit1252.txt, SHA256 72ea23c939c5b26f
         * ae7aded0207b327e2f3902d7d3c168d7087f5cfc38ee76a9). Only zero flags
         * and NULL default pointers are admitted above; other best-fit/default
         * behavior remains an explicit stop, never a guessed replacement. */
        uint16_t word=(uint16_t)(cell[0]|((uint16_t)cell[1]<<8));
        unsigned selected=word<128 ? word:256;
        if(selected==256)for(unsigned byte=128;byte<256;byte++)
            if(windows1252_word((uint8_t)byte)==word) { selected=byte;break; }
        if(selected==256 && word==0x0191)selected=0x83;
        if(selected==256)return 0;
        snapshot[count++]=(uint8_t)selected;
        if((length==-1 && !word) || (length>0 && count==(size_t)length))break;
    }
    if(length==-1 && snapshot[count-1])return 0;
    if(!capacity) { cpu->reg[0]=count;return 1; }
    /* Windows can partially write short buffers; leave that unqualified mode
     * as an explicit stop, not an invented atomic Win32 failure/success. */
    if((size_t)capacity<count || !output || output>UINT64_MAX-(count-1))return 0;
    if(output>=source ? output-source<count*2:source-output<count)return 0;
    uint8_t *destination=jn_prepared_memory(cpu,output,count,1);if(!destination)return 0;
    memcpy(destination,snapshot,count);cpu->reg[0]=count;return 1;
}
/* Windows1252 single-byte to UTF-16 facts, including the five identity control
 * entries. Other code pages and decomposition/glyph modes remain unsupported. */
static uint16_t windows1252_word(uint8_t byte) {
    static const uint16_t high_controls[32]={
        0x20ac,0x0081,0x201a,0x0192,0x201e,0x2026,0x2020,0x2021,
        0x02c6,0x2030,0x0160,0x2039,0x0152,0x008d,0x017d,0x008f,
        0x0090,0x2018,0x2019,0x201c,0x201d,0x2022,0x2013,0x2014,
        0x02dc,0x2122,0x0161,0x203a,0x0153,0x009d,0x017e,0x0178};
    return byte>=0x80 && byte<0xa0 ? high_controls[byte-0x80]:byte;
}
static int byte_to_wide(JNPreparedWin32 *state,JNPreparedCPU *cpu) {
    uint64_t output,capacity_arg;
    if(!stack_argument(cpu,4,&output) || !stack_argument(cpu,5,&capacity_arg))return 0;
    uint32_t page=(uint32_t)cpu->reg[1],flags=(uint32_t)cpu->reg[2];
    int32_t length=(int32_t)(uint32_t)cpu->reg[9],capacity=(int32_t)(uint32_t)capacity_arg;
    uint64_t source=cpu->reg[8];
    if(state->ansi_code_page!=1252 || (page && page!=1252) || (flags!=0 && flags!=1))return 0;
    if(!length || length < -1 || capacity<0)return win32_error_result(cpu,0,87);
    if(!source || length>4096)return 0;
    if(capacity && output==source)return win32_error_result(cpu,0,87);
    uint16_t snapshot[4096];size_t count=0;
    while(count<sizeof(snapshot)/sizeof(snapshot[0])) {
        if(source>UINT64_MAX-count)return 0;
        const uint8_t *cell=jn_prepared_memory(cpu,source+count,1,0);if(!cell)return 0;
        uint8_t byte=*cell;snapshot[count++]=windows1252_word(byte);
        if((length==-1 && !byte) || (length>0 && count==(size_t)length))break;
    }
    if(length==-1 && snapshot[count-1])return 0;
    /* Queries never inspect or write the output buffer, including query aliases. */
    if(!capacity) { cpu->reg[0]=count;return 1; }
    size_t bytes=count*2;
    /* Short-buffer partial publication and overlapping conversion are not yet
     * qualified Windows behaviors here. Stop explicitly before any publication. */
    if((size_t)capacity<count || !output || output>UINT64_MAX-(bytes-1))return 0;
    if(output>=source ? output-source<count:source-output<bytes)return 0;
    uint8_t *destination=jn_prepared_memory(cpu,output,bytes,1);if(!destination)return 0;
    memcpy(destination,snapshot,bytes);cpu->reg[0]=count;return 1;
}
#include "PreparedCharacterType.inc"
#include "PreparedLocales.inc"
#include "PreparedUserLocaleName.inc"
#include "PreparedValidLocaleName.inc"
#include "PreparedCompareString.inc"
#include "PreparedMapString.inc"
#include "PreparedPackageIdentity.inc"
int jn_prepared_win32_configure_modern_critical_sections(JNPreparedWin32 *state) {
    if(!state || state->process_id)return 0;
    state->modern_critical_sections=1;return 1;
}
int jn_prepared_win32_configure_synch_api_set(JNPreparedWin32 *state) {
    if(!state || state->process_id || state->synch_api_set_profile || !state->modern_critical_sections)return 0;
    state->synch_api_set_profile=1;return 1;
}
int jn_prepared_win32_configure_fibers_api_set(JNPreparedWin32 *state) {
    if(!state || state->process_id || state->fibers_api_set_profile || !state->primary_fls)return 0;
    state->fibers_api_set_profile=1;return 1;
}
int jn_prepared_win32_configure_localization_api_set(JNPreparedWin32 *state) {
    if(!state || state->process_id || state->localization_api_set_profile)return 0;
    state->localization_api_set_profile=1;return 1;
}
int jn_prepared_win32_configure_kernel32_loads(JNPreparedWin32 *state) {
    if(!state || state->process_id || state->kernel32_load_profile)return 0;
    state->kernel32_load_profile=1;return 1;
}
int jn_prepared_win32_configure_modern_slist(JNPreparedWin32 *state) {
    if(!state || state->process_id || state->modern_slist_profile)return 0;
    state->modern_slist_profile=1;return 1;
}
int jn_prepared_win32_configure_primary_fls(JNPreparedWin32 *state) {
    if(!state || state->process_id)return 0;
    state->primary_fls=1;return 1;
}
#include "PreparedDateFormat.inc"
#include "PreparedLocaleInfoAdapter.inc"
#include "PreparedTimeFormat.inc"
static Semaphore *find_semaphore(JNPreparedWin32 *state,uint64_t handle) {
    for(unsigned index=0;index<32;index++)
        if(state->semaphores[index].active && state->semaphores[index].handle==handle)return state->semaphores+index;
    return NULL;
}
static Event *find_event(JNPreparedWin32 *state,uint64_t handle) {
    for(unsigned i=0;i<32;i++)if(state->events[i].active && state->events[i].handle==handle)return state->events+i;
    return NULL;
}
static ThreadpoolTimer *find_timer(JNPreparedWin32 *state,uint64_t address) {
    for(unsigned index=0;index<32;index++)
        if(state->timers[index].active && state->timers[index].address==address)return state->timers+index;
    return NULL;
}
static uint64_t allocate_timer_identity(void) {
    /* Canonical guest addresses, never host pointers or recycled identities.
     * The finite namespace is shared by all backends in this runtime. Exhaustion
     * is explicit; unsigned overflow must not revive a stale object. */
    uint_fast64_t next=atomic_load_explicit(&next_timer_identity,memory_order_relaxed);
    for(;;) {
        if(next>UINT32_MAX)return 0;
        if(atomic_compare_exchange_weak_explicit(&next_timer_identity,&next,next+1,memory_order_relaxed,memory_order_relaxed))
            return TIMER_BASE+(uint64_t)next*16;
    }
}
static ThreadpoolWait *find_wait(JNPreparedWin32 *state,uint64_t address) {
    for(unsigned index=0;index<32;index++)
        if(state->waits[index].active && state->waits[index].address==address)return state->waits+index;
    return NULL;
}
static uint64_t allocate_wait_identity(void) {
    uint_fast64_t next=atomic_load_explicit(&next_wait_identity,memory_order_relaxed);
    for(;;) {
        if(next>UINT32_MAX)return 0;
        if(atomic_compare_exchange_weak_explicit(&next_wait_identity,&next,next+1,memory_order_relaxed,memory_order_relaxed))
            return WAIT_BASE+(uint64_t)next*16;
    }
}
static int threadpool_callback_address(JNPreparedCPU *cpu,uint64_t address) {
    /* Retain a mapped executable guest-image address without invoking it.
     * This does not qualify an instruction boundary or prepared callback code;
     * future arming requires exact code/entry/worker checks of its own. */
    if(!address)return 0;
    for(size_t index=0;index<jn_prepared_section_count;index++) {
        const JNPreparedSection *section=jn_prepared_sections+index;
        uint64_t start=jn_prepared_base+section->rva;
        if((section->permissions&4) && address>=start && address-start<section->size) {
            JNPreparedMemoryRegion region;
            return jn_prepared_query_memory(cpu,address,&region) && region.state==0x1000 &&
                (region.protection==0x10 || region.protection==0x20 || region.protection==0x40);
        }
    }
    return 0;
}
static ThreadValues *find_thread_values(JNPreparedWin32 *state,uint32_t thread,int create) {
    if(!thread)return NULL;
    ThreadValues *empty=NULL;
    for(unsigned i=0;i<4;i++) {
        ThreadValues *values=state->thread_values+i;
        if(values->id==thread)return values;
        if(!values->id && !empty)empty=values;
    }
    if(create && empty) { empty->id=thread;return empty; }
    return NULL;
}
static int reserve_worker_values(void *opaque,uint32_t process,uint32_t thread) {
    JNPreparedWin32 *state=opaque;
    if(state && state->primary_fls)return JN_PREPARED_UNSUPPORTED;
    if(!state || !process || !thread || (state->process_id && state->process_id!=process) ||
       find_thread_values(state,thread,0))return JN_PREPARED_CONTROL;
    if(!find_thread_values(state,thread,1))return JN_PREPARED_MEMORY;
    state->process_id=process;return JN_PREPARED_OK;
}
static uint64_t pending_fls_exit(void *opaque,const JNPreparedCPU *cpu) {
    JNPreparedWin32 *state=opaque;(void)cpu;
    for(unsigned index=1;index<128;index++)if(state->fls_active[index] && state->fls_callbacks[index])
        for(unsigned t=0;t<4;t++)if(state->thread_values[t].fls[index])return state->fls_callbacks[index];
    return 0;
}
static int release_worker_values(void *opaque,uint32_t process,uint32_t thread) {
    JNPreparedWin32 *state=opaque;
    if(!state || state->process_id!=process)return JN_PREPARED_CONTROL;
    ThreadValues *values=find_thread_values(state,thread,0);if(!values)return JN_PREPARED_CONTROL;
    /* Only NULL cleanup callbacks can have been registered. Clear values,
     * without freeing memory addressed by application-owned pointer bits. */
    memset(values,0,sizeof(*values));return JN_PREPARED_OK;
}
static int grow_critical_registry(JNPreparedWin32 *);
static unsigned environment_fold(unsigned);
static int environment_variable_a(JNPreparedWin32 *state,JNPreparedCPU *cpu) {
    /* Query only the explicitly configured virtual process environment.
     * ASCII names/values under the established1252 profile; no host fallback
     * or guessed conversion. Snapshot the input before any aliased output. */
    if(!state->environment_units || state->ansi_code_page!=1252 || !cpu->reg[1])return 0;
    char name[JN_PREPARED_ENVIRONMENT_UNITS];size_t length=0;
    for(;length<sizeof(name);length++) {
        if(cpu->reg[1]>UINT64_MAX-length)return 0;
        const uint8_t *p=jn_prepared_memory(cpu,cpu->reg[1]+length,1,0);if(!p)return 0;
        name[length]=(char)*p;if(!*p)break;
        if(*p<32 || *p>126 || *p=='=')return 0;
    }
    if(!length || length==sizeof(name))return 0;
    size_t cursor=0,value_start=0,value_length=0;int found=0;
    while(cursor<state->environment_units-1 && state->environment[cursor]) {
        size_t start=cursor;
        while(cursor<state->environment_units && state->environment[cursor]!='=')cursor++;
        if(cursor==state->environment_units)return 0;
        size_t count=cursor-start;cursor++;
        int equal=count==length;
        for(size_t i=0;equal && i<count;i++)
            equal=environment_fold(state->environment[start+i])==environment_fold((unsigned char)name[i]);
        size_t begin=cursor;
        while(cursor<state->environment_units && state->environment[cursor])cursor++;
        if(cursor==state->environment_units)return 0;
        if(equal) { found=1;value_start=begin;value_length=cursor-begin;break; }
        cursor++;
    }
    if(!found)return win32_error_result(cpu,0,203); /* ERROR_ENVVAR_NOT_FOUND */
    /* Empty-value LastError behavior has not been qualified; retain an
     * explicit stop rather than choosing a missing-variable result. */
    if(!value_length)return 0;
    char value[JN_PREPARED_ENVIRONMENT_UNITS];
    for(size_t i=0;i<value_length;i++) {
        unsigned unit=state->environment[value_start+i];if(unit>127)return 0;
        value[i]=(char)unit;
    }
    value[value_length]=0;uint32_t capacity=(uint32_t)cpu->reg[8];
    if(capacity && !cpu->reg[2])return 0;
    if(capacity<=value_length) { cpu->reg[0]=value_length+1;return 1; }
    if(!cpu->reg[2])return 0;
    uint8_t *output=jn_prepared_memory(cpu,cpu->reg[2],value_length+1,1);if(!output)return 0;
    memcpy(output,value,value_length+1);cpu->reg[0]=value_length;return 1;
}
static int invoke(void *opaque,JNPreparedCPU *cpu,uint64_t token) {
    JNPreparedWin32 *state=opaque;const JNPreparedImport *entry=identify(token);
    if(!entry || !accepts(opaque,token))return 0;
    /* A Win32 backend is process-owned. Sharing one with another process is
     * unsupported, rather than silently sharing CRT/heap/critical state. */
    uint32_t process=jn_prepared_process_id(cpu);if(!process)return 0;
    if(state->process_id && state->process_id!=process)return 0;
    state->process_id=process;
    if(jn_prepared_gdi_accepts(entry))return jn_prepared_gdi_invoke(state->gdi,cpu,entry);
    if(!strcmp(entry->library,"winmm.dll") && !strcmp(entry->name,"timeGetTime")) {
        struct timespec now;uint32_t value;
        /* Host boot-relative continuous clock includes time spent asleep.
         * No process-local offset, wall-clock substitution or fake tick. */
        if(clock_gettime(CLOCK_MONOTONIC_RAW,&now) || !multimedia_milliseconds(&now,&value))
            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,token);
        cpu->reg[0]=value;return 1;
    }
    const char *name=entry->name;uint64_t first=cpu->reg[1],second=cpu->reg[2],third=cpu->reg[8];
    if(!strcmp(entry->library,"kernel32.dll") && !strcmp(name,"InitializeSListHead")) {
        /* Explicit contemporary x64 HeaderX64 representation from winnt.h:
         * Depth/Sequence/Reserved/NextEntry all start at zero. This is our
         * bounded opaque-header policy, not a Windows-version byte oracle.
         * Legacy Header8/Header16 selector encodings are not inferred. No
         * push/pop/flush or concurrent queue operations are implemented here.
         * A void API has no success value; keep guest registers/LastError.
         * Validate the entire aligned object before writing any byte. */
        if(!state->modern_slist_profile || !first || (first&15))return 0;
        uint8_t *head=jn_prepared_memory(cpu,first,16,1);if(!head)return 0;
        memset(head,0,16);return 1;
    }
    if(!strcmp(entry->library,"kernel32.dll") && !strcmp(name,"GetTickCount64")) {
        struct timespec now;uint64_t value;
        if(clock_gettime(CLOCK_MONOTONIC_RAW,&now) || !boot_milliseconds64(&now,&value))
            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,token);
        cpu->reg[0]=value;return 1;
    }
    if(!strcmp(entry->library,"kernel32.dll") && !strcmp(name,"GetEnvironmentVariableA"))return environment_variable_a(state,cpu);
    if(!strcmp(entry->library,"advapi32.dll")) {
        if(!strcmp(name,"RegOpenKeyExW"))return registry_open_w(state,cpu);
        if(!strcmp(name,"RegCloseKey")) {
            int status=jn_prepared_registry_close(state->registry,first);
            if(status<0)return 0;cpu->reg[0]=(uint32_t)status;return 1;
        }
        return 0;
    }
    if(!strcmp(name,"WideCharToMultiByte"))return wide_to_byte(state,cpu);
    if(!strcmp(name,"MultiByteToWideChar"))return byte_to_wide(state,cpu);
    if(!strcmp(name,"GetStringTypeW"))return type1_query(cpu);
    if(!strcmp(name,"CompareStringEx"))return jnc_compare(state,cpu,first,(uint32_t)second,third,(int32_t)(uint32_t)cpu->reg[9]);
    if(!strcmp(name,"GetDateFormatEx"))return jnd_format(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);
    if(!strcmp(name,"GetLocaleInfoEx"))return jnli_guest(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);
    if(!strcmp(name,"GetTimeFormatEx"))return jnt_format(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);
    if(!strcmp(name,"GetUserDefaultLocaleName"))return jnln_get(state,cpu,first,second);
    if(!strcmp(name,"IsValidLocaleName"))return jnvl_valid(cpu,first);
    if(!strcmp(name,"LCMapStringEx"))return jnm_guest(state,cpu,first,(uint32_t)second,third,(int32_t)(uint32_t)cpu->reg[9]);
    if(!strcmp(name,"GetCurrentPackageId"))return jnpi_query(state,cpu,first,second);
    if(!strcmp(name,"EnumSystemLocalesEx"))return jnl_enumerate(state,cpu,first,(uint32_t)second,third,cpu->reg[9]);
    if(!strcmp(name,"SetDefaultDllDirectories")) {
        /* Validate the error slot before any policy mutation. DWORD parameters
         * ignore the upper register half; BOOL results are zero-extended. */
        uint8_t *last_error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!last_error)return 0;
        int error=jnd_set_default(state,(uint32_t)first);if(error<0)return 0;
        if(error) { uint32_t code=(uint32_t)error;memcpy(last_error,&code,4);cpu->reg[0]=0; }
        else cpu->reg[0]=1;
        return 1;
    }
    if(!strcmp(name,"CreateSymbolicLinkW")) {
        char link[JN_FILES_PATH_BYTES],target[JN_FILES_PATH_BYTES];
        if(!file_path_string(cpu,first,link) || !file_path_string(cpu,second,target))return 0;
        uint8_t *last_error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!last_error)return 0;
        int error=jn_prepared_files_link(state->files,link,target,(uint32_t)third);
        if(error<0)return 0;
        if(error) { uint32_t code=(uint32_t)error;memcpy(last_error,&code,4);cpu->reg[0]=0; }
        else cpu->reg[0]=1; /* BOOLEAN result; no change to LastError on success. */
        return 1;
    }
    if(!strcmp(name,"FreeLibraryWhenCallbackReturns")) {
        /* Only a genuinely entered, still-active typed callback instance on
         * this guest worker is admitted. The runtime owner retains the exact
         * acquired reference until actual return and detach/unmap completion.
         * Unknown instances/modules/repeats stop; this is not a success stub. */
        return jn_prepared_simple_callback_defer(cpu,first,second);
    }
    if(!strcmp(name,"FlushProcessWriteBuffers")) {
        /* The process lease serializes guest threads; step's
         * acquire/release ownership also orders migration between host threads.
         * There are no other concurrent guest writers to rendezvous with here.
         * This fence orders the active guest executor's writes. Before adding
         * concurrent guest workers/shared mappings, replace this bounded model
         * with a qualified process-wide visibility protocol. Not a host IPI,
         * instruction-cache flush, code-version acceptance or permission change. */
        atomic_thread_fence(memory_order_seq_cst);return 1;
    }
    if(!strcmp(name,"CreateThreadpoolWait")) {
        if(third || !threadpool_callback_address(cpu,first))return 0;
        if(jn_prepared_base<WAIT_BASE+WAIT_BYTES && WAIT_BASE<jn_prepared_base+jn_prepared_image_size)return 0;
        ThreadpoolWait *object=NULL;
        for(unsigned index=0;index<32;index++)if(!state->waits[index].active) { object=state->waits+index;break; }
        if(!object)return win32_error_result(cpu,0,8);
        uint64_t address=allocate_wait_identity();if(!address)return win32_error_result(cpu,0,8);
        *object=(ThreadpoolWait){address,first,second,1};cpu->reg[0]=address;return 1;
    }
    if(!strcmp(name,"SetThreadpoolWait") || !strcmp(name,"WaitForThreadpoolWaitCallbacks") ||
       !strcmp(name,"CloseThreadpoolWait")) {
        ThreadpoolWait *object=find_wait(state,first);if(!object)return 0;
        if(!strcmp(name,"SetThreadpoolWait")) {
            /* Only NULL handle/timeout on an object never bound to a handle.
             * Do not consume a semaphore signal, queue work or promise a
             * deadline without a worker. Unknown timeout inputs also stop. */
            if(second || third)return 0;
            return 1;
        }
        if(!strcmp(name,"WaitForThreadpoolWaitCallbacks"))return 1; /* No pending/running work can exist. */
        memset(object,0,sizeof(*object));return 1;
    }
    if(!strcmp(name,"CreateThreadpoolTimer")) {
        if(third || !threadpool_callback_address(cpu,first))return 0;
        /* The opaque object namespace must not alias this guest's image. */
        if(jn_prepared_base<TIMER_BASE+TIMER_BYTES && TIMER_BASE<jn_prepared_base+jn_prepared_image_size)return 0;
        ThreadpoolTimer *object=NULL;
        for(unsigned index=0;index<32;index++)if(!state->timers[index].active) { object=state->timers+index;break; }
        if(!object)return win32_error_result(cpu,0,8);
        uint64_t address=allocate_timer_identity();if(!address)return win32_error_result(cpu,0,8);
        *object=(ThreadpoolTimer){address,first,second,1};cpu->reg[0]=address;return 1;
    }
    if(!strcmp(name,"SetThreadpoolTimer") || !strcmp(name,"WaitForThreadpoolTimerCallbacks") ||
       !strcmp(name,"CloseThreadpoolTimer") || !strcmp(name,"IsThreadpoolTimerSet")) {
        ThreadpoolTimer *object=find_timer(state,first);if(!object)return 0;
        if(!strcmp(name,"SetThreadpoolTimer")) {
            /* Only the documented NULL/0/0 cancellation pattern on an object
             * that has never had work queued. Even due-time zero needs an actual
             * callback on a worker, so no non-NULL pointer is accepted. */
            if(second || (uint32_t)third || (uint32_t)cpu->reg[9])return 0;
            return 1;
        }
        if(!strcmp(name,"WaitForThreadpoolTimerCallbacks"))return 1; /* No queued/running work. */
        if(!strcmp(name,"IsThreadpoolTimerSet")) { cpu->reg[0]=0;return 1; }
        memset(object,0,sizeof(*object));return 1;
    }
    if(!strcmp(name,"SetThreadStackGuarantee")) {
        /* Query-only subset for the sole serialized thread: no explicit
         * emergency reservation has been established. Zero is the initial
         * Windows query value, not this runtime's total committed stack size.
         * Every nonzero request needs real overflow reserve/SEH support; stop
         * before changing guest bytes, RAX or LastError rather than promising
         * an emergency stack that the core cannot deliver. */
        const uint8_t *input=jn_prepared_memory(cpu,first,4,0);if(!input)return 0;
        uint32_t requested=0;memcpy(&requested,input,4);if(requested)return 0;
        uint8_t *output=jn_prepared_memory(cpu,first,4,1);if(!output)return 0;
        uint32_t current=0;memcpy(output,&current,4);cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"CreateEventExW")) {
        uint32_t flags=(uint32_t)third,access=(uint32_t)cpu->reg[9];
        if(first || second || (flags&~3U) || (access!=0 && access!=2 && access!=0x100000 && access!=0x100002 && access!=0x1f0003))return 0;
        Event *event=NULL;
        for(unsigned i=0;i<32;i++)if(!state->events[i].active) { event=state->events+i;break; }
        if(!event || state->event_serial==65535)return win32_error_result(cpu,0,8);
        uint64_t handle=UINT64_C(0x6300000000000000)|((uint64_t)state->process_id<<16)|(state->event_serial+1);
        if(!win32_error_result(cpu,handle,0))return 0;
        state->event_serial++;
        *event=(Event){handle,access,1,!!(flags&1U),!!(flags&2U)};return 1;
    }
    if(!strcmp(name,"SetEvent") || !strcmp(name,"ResetEvent")) {
        Event *event=find_event(state,first);if(!event)return 0;
        if(!(event->access&2))return win32_error_result(cpu,0,5);
        event->signaled=!strcmp(name,"SetEvent");cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"WaitForSingleObject") || !strcmp(name,"WaitForSingleObjectEx") || !strcmp(name,"CloseHandle")) {
        Event *event=find_event(state,first);
        if(event) {
            if(!strcmp(name,"CloseHandle")) { event->active=0;cpu->reg[0]=1;return 1; }
            if(!strcmp(name,"WaitForSingleObjectEx") && (uint32_t)third)return 0;
            if(!(event->access&0x100000))return win32_error_result(cpu,UINT32_MAX,5);
            if(event->signaled) {
                if(!event->manual)event->signaled=0;
                cpu->reg[0]=0;return 1;
            }
            /* A scheduler/APC protocol is required for real blocking waits. */
            if((uint32_t)second)return 0;
            cpu->reg[0]=0x102;return 1;
        }
    }
    if(!strcmp(name,"CreateSemaphoreExW") || !strcmp(name,"CreateSemaphoreA")) {
        /* CreateSemaphoreA has four arguments and grants SEMAPHORE_ALL_ACCESS.
         * Never read nonexistent fifth/sixth arguments for this entry point.
         * Names/security remain explicit stops in the shared bounded model. */
        uint64_t flags=0,rights=0x1f0003;
        if(!strcmp(name,"CreateSemaphoreExW") &&
           (!stack_argument(cpu,4,&flags) || !stack_argument(cpu,5,&rights)))return 0;
        uint32_t access=(uint32_t)rights;
        /* No security descriptors, inheritance, named-object namespace or
         * generic-right mapping is claimed. Do not invent an absent feature. */
        if(first || cpu->reg[9] || (uint32_t)flags ||
           (access!=0 && access!=2 && access!=0x100000 && access!=0x100002 && access!=0x1f0003))return 0;
        int32_t initial=(int32_t)(uint32_t)second,maximum=(int32_t)(uint32_t)third;
        if(initial<0 || maximum<=0 || initial>maximum)return win32_error_result(cpu,0,87);
        Semaphore *object=NULL;
        for(unsigned index=0;index<32;index++)if(!state->semaphores[index].active) { object=state->semaphores+index;break; }
        if(!object || state->semaphore_serial==65535)return win32_error_result(cpu,0,8);
        /* Opaque capability: disjoint tag, complete DWORD process identity,
         * sixteen serial bits. Not an address or a Windows handle bit format. */
        uint64_t handle=UINT64_C(0x6200000000000000)|((uint64_t)state->process_id<<16)|(state->semaphore_serial+1);
        if(!win32_error_result(cpu,handle,0))return 0;
        state->semaphore_serial++;
        *object=(Semaphore){handle,(uint32_t)initial,(uint32_t)maximum,access,1};return 1;
    }
    if(!strcmp(name,"ReleaseSemaphore") || !strcmp(name,"WaitForSingleObject") ||
       !strcmp(name,"WaitForSingleObjectEx") || !strcmp(name,"CloseHandle")) {
        Semaphore *object=find_semaphore(state,first);if(!object)return 0;
        if(!strcmp(name,"CloseHandle")) { object->active=0;cpu->reg[0]=1;return 1; }
        if(!strcmp(name,"ReleaseSemaphore")) {
            if(!(object->access&2))return win32_error_result(cpu,0,5);
            uint8_t *previous=third ? jn_prepared_memory(cpu,third,4,1):NULL;
            if(third && !previous)return 0;
            int32_t count=(int32_t)(uint32_t)second;
            if(count<=0)return win32_error_result(cpu,0,87);
            if((uint32_t)count>object->maximum-object->count)return win32_error_result(cpu,0,298);
            if(previous)memcpy(previous,&object->count,4);
            object->count+=(uint32_t)count;cpu->reg[0]=1;return 1;
        }
        if(!strcmp(name,"WaitForSingleObjectEx") && (uint32_t)third)return 0;
        if(!(object->access&0x100000))return win32_error_result(cpu,UINT32_MAX,5);
        if(object->count) { object->count--;cpu->reg[0]=0;return 1; }
        if((uint32_t)second)return 0; /* Requires a scheduler/real timed wait. */
        cpu->reg[0]=0x102;return 1;
    }
    if(!strcmp(name,"FlsAlloc") || !strcmp(name,"TlsAlloc")) {
        int fls=!strcmp(name,"FlsAlloc");
        if(fls && first && (!state->primary_fls ||
           (!threadpool_callback_address(cpu,first) && !jn_prepared_auxiliary_callback_address(cpu,first)) ||
           !jn_prepared_primary_exit_guard(cpu,pending_fls_exit,state)))return 0;
        uint8_t *active=fls ? state->fls_active:state->tls_active;
        for(unsigned index=fls ? 1:0;index<128;index++)if(!active[index]) {
            for(unsigned t=0;t<4;t++) {
                uint64_t *values=fls ? state->thread_values[t].fls:state->thread_values[t].tls;values[index]=0;
            }
            if(fls)state->fls_callbacks[index]=first;
            active[index]=1;cpu->reg[0]=index;return 1;
        }
        uint8_t *slot=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!slot)return 0;
        uint32_t error=8;memcpy(slot,&error,4);cpu->reg[0]=UINT32_MAX;return 1;
    }
    if(!strcmp(name,"FlsFree") || !strcmp(name,"FlsGetValue") || !strcmp(name,"FlsSetValue") ||
       !strcmp(name,"TlsFree") || !strcmp(name,"TlsGetValue") || !strcmp(name,"TlsSetValue")) {
        /* DWORD index parameters ignore upper argument-register bits under the
         * Win64 ABI. Unallocated/stale/out-of-prototype-range indexes stop;
         * do not claim Windows-version-specific invalid-index behavior. */
        uint32_t index=(uint32_t)first;
        int fls=name[0]=='F',get=!strcmp(name+3,"GetValue"),set=!strcmp(name+3,"SetValue");
        uint8_t *active=fls ? state->fls_active:state->tls_active;
        if((fls && !index) || index>=128 || !active[index])return 0;
        if(!get && !set) {
            if(fls && state->fls_callbacks[index])
                for(unsigned t=0;t<4;t++)if(state->thread_values[t].fls[index])
                    return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,state->fls_callbacks[index]);
            for(unsigned t=0;t<4;t++) {
                uint64_t *values=fls ? state->thread_values[t].fls:state->thread_values[t].tls;values[index]=0;
            }
            if(fls)state->fls_callbacks[index]=0;
            active[index]=0;cpu->reg[0]=1;return 1;
        }
        uint8_t *slot=NULL;
        if(get) {
            slot=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!slot)return 0;
        }
        ThreadValues *row=find_thread_values(state,jn_prepared_thread_id(cpu),1);if(!row)return 0;
        uint64_t *values=fls ? row->fls:row->tls;
        if(get) { memset(slot,0,4);cpu->reg[0]=values[index];return 1; }
        values[index]=second;
        cpu->reg[0]=1;return 1;
    }
    /* winbase.h promises process-secret obfuscation and its inverse, not a
     * fixed Windows bit representation. These are guest pointer bits only;
     * neither operation dereferences them or exposes a host pointer. */
    if(!strcmp(name,"EncodePointer")) {
        uint64_t bits=first^state->pointer_secret;cpu->reg[0]=(bits<<17)|(bits>>47);return 1;
    }
    if(!strcmp(name,"DecodePointer")) {
        cpu->reg[0]=((first>>17)|(first<<47))^state->pointer_secret;return 1;
    }
    if(!strcmp(name,"GetCommandLineA")) {
        /* The owner supplies the exact raw launch string before any API call.
         * No guessed arguments, host command line, or mutable CRT argv alias.
         * ASCII is invariant across the admitted ANSI-code-page subset. */
        if(!state->command_line_configured)return 0;
        cpu->reg[0]=HEAP_BASE+COMMAND_LINE_OFFSET;return 1;
    }
    if(!strcmp(name,"GetCommandLineW")) {
        /* Lossless UTF-16 view of the owner's existing ASCII launch profile.
         * Keep a separate snapshot from guest-mutable ANSI/CRT cells. Allocate
         * on first query so preexisting launch/heap addresses do not move.
         * This system-owned object cannot be written or freed by the guest.
         * Resource exhaustion stops explicitly; it is not a Win32 NULL result. */
        if(!state->command_line_configured)return 0;
        if(!state->command_line_wide_address) {
            size_t bytes=state->command_line_words*sizeof(uint16_t);
            uint64_t address=allocate(state,bytes,ALLOCATION_COMMAND_LINE);
            if(!address)return 0;
            memcpy(state->heap+(address-HEAP_BASE),state->command_line_wide,bytes);
            state->command_line_wide_address=address;
        }
        cpu->reg[0]=state->command_line_wide_address;return 1;
    }
    if(!strcmp(name,"GetModuleFileNameA") || !strcmp(name,"GetModuleFileNameW")) {
        /* Explicit owner-selected loaded-image identity, not the Mac binary's
         * path, argv[0], a mutable CRT string, or a guessed DLL location.
         * Microsoft libloaderapi.h: length excludes NUL on success; truncation
         * includes NUL, returns nSize and sets122. Modern Windows resets error
         * on full success (also checked by Wine's primary module API tests).
         * Unknown handles and zero-size/platform-dependent error modes stop. */
        if(!state->primary_module_path[0] || (first && first!=jn_prepared_base))return 0;
        uint32_t capacity=(uint32_t)third;if(!capacity)return 0;
        size_t length=strlen(state->primary_module_path);
        size_t written=length<capacity ? length+1:capacity;
        int wide=!strcmp(name,"GetModuleFileNameW");
        size_t bytes=written*(wide ? 2U:1U);
        uint8_t *output=jn_prepared_memory(cpu,second,bytes,1);if(!output)return 0;
        if(cpu->gs_base>UINT64_MAX-0x68)return 0;
        uint64_t error_address=cpu->gs_base+0x68;
        uint8_t *error_slot=jn_prepared_memory(cpu,error_address,4,1);if(!error_slot)return 0;
        /* A buffer aliasing LastError is outside this qualified subset. */
        if(second<error_address+4 && error_address<second+bytes)return 0;
        if(wide) {
            /* The selected path is ASCII; this is its exact UTF-16 view,
             * with nSize/return measured in WCHARs, not bytes. memcpy-based
             * stores also preserve valid unaligned x64 buffer behavior. */
            for(size_t i=0;i<written-1;i++)u16(output+i*2,(unsigned char)state->primary_module_path[i]);
            u16(output+(written-1)*2,0);
        } else { memcpy(output,state->primary_module_path,written-1);output[written-1]=0; }
        uint32_t error=length<capacity ? 0:122;memcpy(error_slot,&error,4);
        cpu->reg[0]=length<capacity ? length:capacity;return 1;
    }
    if(!strcmp(name,"GetEnvironmentStringsW")) {
        /* Unknown is unsupported, not a fabricated empty environment. Each
         * successful query owns a separately releasable snapshot. Nothing is
         * borrowed from the host environment, CRT cells or previous queries. */
        if(!state->environment_units)return 0;
        size_t bytes=state->environment_units*sizeof(uint16_t);
        uint64_t address=allocate(state,bytes,ALLOCATION_ENVIRONMENT);
        if(!address)return win32_error_result(cpu,0,8); /* resource exhaustion */
        memcpy(state->heap+(address-HEAP_BASE),state->environment,bytes);
        cpu->reg[0]=address;return 1;
    }
    if(!strcmp(name,"FreeEnvironmentStringsW")) {
        /* The documented precondition requires an active W-query result from
         * this process. Reject other pointers rather than inventing a Windows
         * invalid-pointer error code. Numerical pointer reuse remains possible. */
        if(!first || !release(state,first,ALLOCATION_ENVIRONMENT))return 0;
        cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"GetFileType")) {
        /* The core exposes one real bounded virtual character-output device.
         * Classify that capability only; heap/semaphore/module addresses and
         * arbitrary numbers are not file handles. Disk/pipe handles must gain
         * their own lifetime/type registry before they can be recognized. */
        if(first==JN_PREPARED_STDOUT_CAPABILITY) { cpu->reg[0]=2;return 1; }
        return win32_error_result(cpu,0,6); /* UNKNOWN / ERROR_INVALID_HANDLE */
    }
    if(!strcmp(name,"GetProcessHeap")) { cpu->reg[0]=process_heap_handle(state);return 1; }
    if(!strcmp(name,"HeapAlloc") || !strcmp(name,"HeapReAlloc") || !strcmp(name,"HeapFree") || !strcmp(name,"HeapSize")) {
        /* heapapi.h: 0/ZERO_MEMORY; resize additionally IN_PLACE_ONLY.
         * NO_SERIALIZE on the default heap and SEH-generating/unknown modes
         * remain explicit unsupported stops. Invalid/stale/foreign pointers
         * also stop; Windows does not define a portable result for them.
         * Resource failure preserves LastError and any old allocation. */
        if(first!=process_heap_handle(state))return 0;
        int resizing=!strcmp(name,"HeapReAlloc"),allocating=!strcmp(name,"HeapAlloc");
        unsigned flags=(uint32_t)second,allowed=resizing ? 24U:allocating ? 8U:0U;
        if(flags&~allowed)return 0;
        if(allocating) {
            cpu->reg[0]=allocate(state,(size_t)third,ALLOCATION_PROCESS);
            if(cpu->reg[0] && (flags&8))memset(state->heap+cpu->reg[0]-HEAP_BASE,0,(size_t)third);
            return 1;
        }
        if(!strcmp(name,"HeapFree") && !third) { cpu->reg[0]=1;return 1; }
        Allocation *allocation=find_allocation(state,third,ALLOCATION_PROCESS);if(!allocation)return 0;
        if(resizing)cpu->reg[0]=resize_allocation(state,allocation,(size_t)cpu->reg[9],flags);
        else if(!strcmp(name,"HeapSize"))cpu->reg[0]=allocation->requested;
        else { allocation->active=0;cpu->reg[0]=1; }
        return 1;
    }
    if(!strcmp(name,"exit") || !strcmp(name,"_exit")) { jn_prepared_exit(cpu,(uint32_t)first);return 1; }
    if(strstr(name,"CriticalSection")) {
        int extended=!strcmp(name,"InitializeCriticalSectionEx"),spin=!strcmp(name,"InitializeCriticalSectionAndSpinCount");
        if(spin && !state->modern_critical_sections)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,first);
        /* The no-debug form has no unimplemented debug-object/list lifetime.
         * Other flag modes stop before touching the guest object. Single
         * virtual processor: Windows specifies a zero effective spin count. */
        /* Explicit modern lazy-debug policy: public flags=0 shares the
         * existing no-debug representation; legacy/default stays a stop. */
        if(extended && (uint32_t)third!=0x01000000U &&
           !((uint32_t)third==0 && state->modern_critical_sections))return 0;
        size_t limit=state->modern_critical_sections?state->critical_capacity:32;
        CriticalSection *critical=NULL;
        for(size_t index=0;index<limit;index++)if(state->critical[index].active && state->critical[index].address==first)critical=state->critical+index;
        uint8_t *record=jn_prepared_memory(cpu,first,40,1);
        if(!record)return spin?jn_prepared_stop(cpu,JN_PREPARED_ACCESS,first):0;
        if(!strcmp(name,"InitializeCriticalSection") || extended || spin) {
            if(critical)return 0;
            for(size_t index=0;index<limit;index++)if(!state->critical[index].active) { critical=state->critical+index;break; }
            if(!critical && state->modern_critical_sections && grow_critical_registry(state))critical=state->critical+limit;
            if(!critical) {
                if(spin)return jn_prepared_stop(cpu,JN_PREPARED_MEMORY,first);
                if(!extended)return 0;
                uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!error)return 0;
                uint32_t code=8;memcpy(error,&code,4);cpu->reg[0]=0;return 1;
            }
            memset(critical,0,sizeof(*critical));critical->active=1;critical->address=first;state->critical_count++;
            memset(record,0,40);int32_t unlocked=-1;memcpy(record+8,&unlocked,4);
            if(extended || spin) { uint64_t no_debug=UINT64_MAX;memcpy(record,&no_debug,8);cpu->reg[0]=1; }
            return 1;
        }
        if(!critical)return 0;
        if(!strcmp(name,"EnterCriticalSection")) {
            if(critical->recursion && critical->owner!=jn_prepared_thread_id(cpu))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,first);
            if(critical->recursion==INT_MAX)return 0;
            critical->owner=jn_prepared_thread_id(cpu);
            critical->recursion++;
        } else if(!strcmp(name,"LeaveCriticalSection")) {
            if(!critical->recursion)return 0;
            if(critical->owner!=jn_prepared_thread_id(cpu))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,first);
            critical->recursion--;
            if(!critical->recursion)critical->owner=0;
        } else {
            if(critical->recursion)return 0;
            critical->active=0;state->critical_count--;memset(record,0,40);return 1;
        }
        int32_t lock_count=(int32_t)critical->recursion-1;
        uint32_t recursion=critical->recursion;uint64_t owner=critical->owner;
        memcpy(record+8,&lock_count,4);memcpy(record+12,&recursion,4);memcpy(record+16,&owner,8);return 1;
    }
    if(!strcmp(name,"GetStartupInfoA") || !strcmp(name,"GetStartupInfoW")) {
        uint8_t *info=jn_prepared_memory(cpu,first,104,1);if(!info)return 0;
        memset(info,0,104);uint32_t bytes=104;memcpy(info,&bytes,4);return 1;
    }
    if(!strcmp(name,"GetLogicalProcessorInformation")) {
        /* Windows x64 records describe the same serialized virtual CPU as
         * GetSystemInfo/GetCurrentProcessorNumber: one core, NUMA node and
         * package. No physical cache sizes or extra execution power are invented.
         * SDK layout: mask[8], relationship[4], padding[4], union[16]. */
        const uint8_t *input=jn_prepared_memory(cpu,second,4,0);if(!input)return 0;
        uint32_t capacity;memcpy(&capacity,input,4);
        uint8_t *length=jn_prepared_memory(cpu,second,4,1);if(!length)return 0;
        const uint32_t required=96;
        if(capacity<required) {
            uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!error)return 0;
            uint32_t code=122;memcpy(length,&required,4);memcpy(error,&code,4);cpu->reg[0]=0;return 1;
        }
        /* Invalid or aliased copy-out remains explicitly unsupported, without
         * a partial record, fabricated Windows error or successful response. */
        if(first>UINT64_MAX-required || second>UINT64_MAX-4 ||
           (first<second+4 && second<first+required))return 0;
        uint8_t *output=jn_prepared_memory(cpu,first,required,1);if(!output)return 0;
        uint8_t record[96]={0};uint64_t mask=1;const uint32_t relation[3]={0,1,3};
        for(unsigned i=0;i<3;i++) {
            memcpy(record+i*32,&mask,8);memcpy(record+i*32+8,relation+i,4);
        }
        memcpy(output,record,sizeof(record));memcpy(length,&required,4);cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"GetCurrentProcessorNumber")) {
        /* Same single serialized virtual processor exposed by GetSystemInfo.
         * Its number is zero for every guest thread, even when the native
         * owner moves between host threads/cores. No physical speed claim.
         * DWORD return clears the high half of RAX; LastError is unchanged. */
        cpu->reg[0]=0;return 1;
    }
    if(!strcmp(name,"GetSystemInfo")) {
        /* Windows x64 SYSTEM_INFO, not the host's native struct/CPU count.
         * JSNOW currently exposes one serialized virtual x64 processor. This
         * describes its guest address model, never extra physical horsepower.
         * Allocations and protection changes use the core's guest page map.
         * ABI: learn.microsoft.com/windows/win32/api/sysinfoapi/ns-sysinfoapi-system_info */
        uint8_t *info=jn_prepared_memory(cpu,first,48,1);if(!info)return 0;
        uint8_t record[48]={0};
        uint16_t architecture=9,level=6,revision=0;
        (void)jn_prepared_cpu_version(cpu,&level,&revision);
        uint32_t page=4096,count=1,type=8664,granularity=65536;
        uint64_t minimum=65536,maximum=UINT64_C(0x7ffffffeffff),mask=1;
        memcpy(record,&architecture,2);memcpy(record+4,&page,4);
        memcpy(record+8,&minimum,8);memcpy(record+16,&maximum,8);memcpy(record+24,&mask,8);
        memcpy(record+32,&count,4);memcpy(record+36,&type,4);memcpy(record+40,&granularity,4);memcpy(record+44,&level,2);memcpy(record+46,&revision,2);
        memcpy(info,record,sizeof(record));return 1;
    }
    if(!strcmp(name,"VirtualQuery")) {
        /* Windows x64 MEMORY_BASIC_INFORMATION ABI; no host pointers escape. */
        if(third<48 || first>UINT64_C(0x7ffffffeffff)) {
            uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!error)return 0;
            uint32_t code=third<48 ? 24:87;memcpy(error,&code,4);cpu->reg[0]=0;return 1;
        }
        uint8_t record[48];if(!query_known_region(cpu,first,record))return 0;
        uint8_t *output=jn_prepared_memory(cpu,second,48,1);if(!output)return 0;
        memcpy(output,record,48);cpu->reg[0]=48;return 1;
    }
    if(!strcmp(name,"VirtualAlloc") || !strcmp(name,"VirtualFree")) {
        /* Check LastError copy-out before mutating process memory. Unsupported
         * operations stop at their actual service entry, never return success. */
        if(!jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1))return 0;
        int allocate=!strcmp(name,"VirtualAlloc");uint64_t address=0;
        uint32_t error=allocate ? jn_prepared_allocate_memory(cpu,first,second,(uint32_t)third,(uint32_t)cpu->reg[9],&address):
            jn_prepared_free_memory(cpu,first,second,(uint32_t)third);
        if(error==50)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,token);
        if(error)return win32_error_result(cpu,0,error);
        cpu->reg[0]=allocate ? address:1;return 1;
    }
    if(!strcmp(name,"VirtualProtect")) {
        uint32_t previous=0;
        uint8_t *output=jn_prepared_memory(cpu,cpu->reg[9],4,1);
        uint32_t error=output ? jn_prepared_protect_memory(cpu,first,second,(uint32_t)third,&previous):998;
        if(error) {
            uint8_t *slot=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!slot)return 0;
            memcpy(slot,&error,4);cpu->reg[0]=0;return 1;
        }
        /* Kernel-style copy-out uses the already checked pointer, even if the
         * request just changed the output page's own user-mode protection. */
        memcpy(output,&previous,4);cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"LoadLibraryExW")) {
        /* Explicit OS-schema contracts redirect to the real, already
         * mapped builtin host. No file search, new DLL, initializer or missing
         * contract result is invented. DWORD flags use their Windows width. */
        if((!state->synch_api_set_profile && !state->fibers_api_set_profile && !state->localization_api_set_profile && !state->kernel32_load_profile) || second || (uint32_t)third!=0x800 ||
           state->api_set_host_load_refs==UINT64_MAX)return 0;
        char module[JN_FILES_PATH_BYTES];
        if(!file_path_string(cpu,first,module))return 0;
        /* Exact already-mapped host lookup: no filesystem search or original
         * DLL initializer is skipped. Windows appends .dll to an extensionless
         * simple name; qualify only these two case-insensitive spellings. */
        int own_host=state->kernel32_load_profile && (same_name(module,"kernel32") || same_name(module,"kernel32.dll"));
        if(!own_host && !configured_api_set_name(state,module))return 0;
        state->api_set_host_load_refs++;cpu->reg[0]=JN_PREPARED_KERNEL32_BASE;return 1;
    }
    if(!strcmp(name,"FreeLibrary")) {
        /* Release only acquired references from the qualified load operation.
         * The builtin's initial process reference is retained. Borrowed-handle
         * releases and arbitrary DLL unloads require the wider loader model. */
        if((!state->synch_api_set_profile && !state->fibers_api_set_profile && !state->localization_api_set_profile && !state->kernel32_load_profile) || first!=JN_PREPARED_KERNEL32_BASE ||
           !state->api_set_host_load_refs)return 0;
        state->api_set_host_load_refs--;cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"GetModuleHandleW")) {
        if(!first) { cpu->reg[0]=jn_prepared_base;return 1; }
        char module[128]={0};int ended=0;
        for(size_t i=0;i<sizeof(module);i++) {
            uint8_t *cell=jn_prepared_memory(cpu,first+i*2,2,0);uint16_t value=0;if(!cell)return 0;memcpy(&value,cell,2);
            if(value>127)return 0;module[i]=(char)value;if(!value) { ended=1;break; }
        }
        if(!ended || !module[0])return 0;
        /* Only simple ASCII module names are currently qualified. Paths,
         * trailing-dot/extensionless names and Unicode normalization need a
         * loader namespace, not guessed basename stripping. */
        if(strchr(module,'\\') || strchr(module,'/') || strchr(module,':') || module[strlen(module)-1]=='.')return 0;
        if(same_name(module,(const char *)state->heap+256)) { cpu->reg[0]=jn_prepared_base;return 1; }
        if(!strchr(module,'.')) {
            size_t length=strlen(module);if(length>sizeof(module)-5)return 0;
            memcpy(module+length,".dll",5);
        }
        if(same_name(module,"kernel32.dll")) { cpu->reg[0]=JN_PREPARED_KERNEL32_BASE;return 1; }
        if(configured_api_set_name(state,module)) {
            cpu->reg[0]=JN_PREPARED_KERNEL32_BASE;return 1;
        }
        uint64_t loaded;int found=jn_prepared_loaded_module(cpu,module,&loaded);
        if(found==JN_PREPARED_LOOKUP_FOUND) { cpu->reg[0]=loaded;return 1; }
        if(found==JN_PREPARED_LOOKUP_MISSING)return win32_error_result(cpu,0,126);
        /* Other imported libraries are not yet qualified loaded modules. */
        for(size_t i=0;i<jn_prepared_import_count;i++)if(same_name(module,jn_prepared_imports[i].library))return 0;
        uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!error)return 0;
        uint32_t missing=126;memcpy(error,&missing,4);cpu->reg[0]=0;return 1;
    }
    if(!strcmp(name,"GetProcAddress")) {
        /* The owned builtin uses actual mapped export RVAs. Windows-version
         * ordinals, original EXE exports, data and forwarded exports stay
         * explicit unsupported requests in this bounded implementation. */
        if(first!=JN_PREPARED_KERNEL32_BASE) {
            uint64_t address;int found;
            if(second<=65535)found=jn_prepared_loaded_symbol(cpu,first,NULL,(unsigned)second,&address);
            else {
                size_t count;if(!bounded_string(cpu,second,128,&count))return 0;
                uint8_t *symbol=jn_prepared_memory(cpu,second,count+1,0);if(!symbol)return 0;
                found=jn_prepared_loaded_symbol(cpu,first,(const char *)symbol,0,&address);
            }
            if(found==JN_PREPARED_LOOKUP_FOUND) { cpu->reg[0]=address;return 1; }
            return found==JN_PREPARED_LOOKUP_MISSING ? win32_error_result(cpu,0,127):0;
        }
        if(second<=65535)return 0;
        size_t length=0;if(!bounded_string(cpu,second,128,&length))return 0;
        uint8_t *source=jn_prepared_memory(cpu,second,length+1,0);if(!source)return 0;
        const char *symbol=(const char *)source;
        for(size_t i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(symbol,kernel_exports[i].name)) {
            uint64_t gate=JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
            if(!accepts(opaque,gate))return 0;
            cpu->reg[0]=gate;return 1;
        }
        /* These exact CRT feature probes are not A/W Windows API names:
         * GetFileInformationByHandleEx and SetFileInformationByHandle take
         * handles, not encoded paths. Their documented declarations and the
         * checked SDK/Wine export inventories have no W aliases. Report an
         * actual missing name, without inventing either file-information API.
         * Canonical but unimplemented names and every other unknown request
         * retain the explicit unsupported stop below. */
        if(!strcmp(symbol,"GetFileInformationByHandleExW") ||
           !strcmp(symbol,"SetFileInformationByHandleW"))
            return win32_error_result(cpu,0,127);
        /* This builtin's supported export set is not a complete Windows
         * kernel32 catalogue. An unknown/unsupported Windows export must not
         * manufacture ERROR_PROC_NOT_FOUND or choose a feature fallback.
         * Preserve guest registers/LastError and stop explicitly unsupported. */
        return 0;
    }
    if(!strcmp(name,"GetSystemTimeAsFileTime")) {
        uint8_t *output=jn_prepared_memory(cpu,first,8,1);struct timespec now;
        if(!output || clock_gettime(CLOCK_REALTIME,&now) || now.tv_sec<0 || (uint64_t)now.tv_sec>(UINT64_MAX-UINT64_C(116444736000000000))/10000000)return 0;
        uint64_t value=UINT64_C(116444736000000000)+(uint64_t)now.tv_sec*10000000+(uint64_t)now.tv_nsec/100;
        memcpy(output,&value,8);return 1;
    }
    if(!strcmp(name,"GetCurrentThreadId")) { cpu->reg[0]=jn_prepared_thread_id(cpu);return 1; }
    if(!strcmp(name,"GetCurrentProcessId")) { cpu->reg[0]=jn_prepared_process_id(cpu);return 1; }
    if(!strcmp(name,"QueryPerformanceCounter") || !strcmp(name,"QueryPerformanceFrequency")) {
        uint8_t *output=jn_prepared_memory(cpu,first,8,1);struct timespec now;
        if(!output)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,first);
        /* Both calls describe the same real monotonic counter in nanoseconds.
         * The frequency is the counter's unit, not CPU/GPU compute throughput. */
        if(clock_gettime(CLOCK_MONOTONIC,&now) || now.tv_sec<0 || now.tv_nsec<0 || now.tv_nsec>=1000000000 ||
           (uint64_t)now.tv_sec>((uint64_t)INT64_MAX-(uint64_t)now.tv_nsec)/1000000000)
            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,token);
        int64_t value=!strcmp(name,"QueryPerformanceFrequency") ? INT64_C(1000000000):
            (int64_t)now.tv_sec*INT64_C(1000000000)+now.tv_nsec;
        memcpy(output,&value,8);cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"SetUnhandledExceptionFilter")) { cpu->reg[0]=state->exception_filter;state->exception_filter=first;return 1; }
    if(!strcmp(name,"AreFileApisANSI")) {
        cpu->reg[0]=atomic_load(&state->file_apis_ansi);return 1;
    }
    if(!strcmp(name,"SetFileApisToANSI") || !strcmp(name,"SetFileApisToOEM")) {
        /* A process-wide filename selector, independent of ACP/command line.
         * Existing filename APIs admit ASCII only, invariant in both modes.
         * Extended filenames still stop until actual code-page conversion is
         * implemented. These VOID functions define no guest return value. */
        atomic_store(&state->file_apis_ansi,!strcmp(name,"SetFileApisToANSI"));
        return 1;
    }
    if(!strcmp(name,"GetACP")) {
        /* The same explicit process profile drives CP_ACP conversion. An
         * unknown profile cannot inherit the host's locale or invent a page. */
        if(!state->ansi_code_page)return 0;
        cpu->reg[0]=state->ansi_code_page;return 1;
    }
    if(!strcmp(name,"IsValidCodePage")) {
        /* Availability is established only for the explicit Windows1252
         * profile. Unknown pages stop, rather than selecting a false fallback.
         * This does not expand the separately checked conversion subset. */
        if(state->ansi_code_page!=1252 || (uint32_t)first!=1252)return 0;
        cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"GetCPInfo")) {
        uint32_t page=(uint32_t)first;
        if(state->ansi_code_page!=1252 || (page && page!=1252))return 0;
        if(!second) {
            if(cpu->gs_base>UINT64_MAX-0x68)return 0;
            uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!error)return 0;
            uint32_t value=87;memcpy(error,&value,4);cpu->reg[0]=0;return 1;
        }
        /* CPINFO's defined fields occupy18bytes; its two trailing ABI padding
         * bytes are not fields. Preserve them and all surrounding storage.
         * Windows1252 is single-byte, default '?' and has no lead-byte ranges.
         * These metadata do not widen the separately supported conversions. */
        uint8_t *output=jn_prepared_memory(cpu,second,18,1);if(!output)return 0;
        const uint8_t info[18]={1,0,0,0,63,0,0,0,0,0,0,0,0,0,0,0,0,0};
        memcpy(output,info,sizeof(info));cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"SetLastError")) {
        /* DWORD input, VOID result: update only this calling thread's checked
         * error cell. No synthetic return value or unchecked GS arithmetic. */
        if(cpu->gs_base>UINT64_MAX-0x68)return 0;
        uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);if(!error)return 0;
        uint32_t value=(uint32_t)first;memcpy(error,&value,4);return 1;
    }
    if(!strcmp(name,"GetLastError")) { uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,0);if(!error)return 0;uint32_t value;memcpy(&value,error,4);cpu->reg[0]=value;return 1; }
    if(!strcmp(name,"IsDBCSLeadByte")) { cpu->reg[0]=0;return 1; }
    const char *variables[]={"__p___argc","__p___argv","__p__acmdln","__p__environ","__p__fmode","__p__commode"};
    for(size_t index=0;index<6;index++)if(!strcmp(name,variables[index])) { cpu->reg[0]=HEAP_BASE+index*16;return 1; }
    if(!strcmp(name,"__p___wargv")) { cpu->reg[0]=HEAP_BASE+96;return 1; }
    if(!strcmp(name,"__p__wcmdln")) { cpu->reg[0]=HEAP_BASE+112;return 1; }
    if(!strcmp(name,"__p__wenviron")) { cpu->reg[0]=HEAP_BASE+48;return 1; }
    if(!strcmp(name,"_errno")) { cpu->reg[0]=HEAP_BASE+384;return 1; }
    if(!strcmp(name,"_set_invalid_parameter_handler")) { cpu->reg[0]=state->invalid_parameter;state->invalid_parameter=first;return 1; }
    if(!strcmp(name,"__setusermatherr")) { state->math_error=first;return 1; }
    if(!strcmp(name,"_set_new_mode")) { if(first>1)return 0;cpu->reg[0]=(uint32_t)state->new_mode;state->new_mode=(int)first;return 1; }
    if(!strcmp(name,"_configthreadlocale")) { if(first>2)return 0;cpu->reg[0]=(uint32_t)state->locale_mode;if(first)state->locale_mode=(int)first;return 1; }
    if(!strcmp(name,"_set_app_type")) { if(first>2)return 0;state->app_type=(int)first;return 1; }
    if(!strcmp(name,"_configure_narrow_argv") || !strcmp(name,"_configure_wide_argv")) { if(first!=1 && first!=2)return 0;cpu->reg[0]=0;return 1; }
    if(!strcmp(name,"_initialize_narrow_environment") || !strcmp(name,"_initialize_wide_environment")) { cpu->reg[0]=0;return 1; }
    if(!strcmp(name,"_initterm") || !strcmp(name,"_initterm_e")) {
        if(second<first || (second-first)%8 || second-first>64*8)return 0;
        JNPreparedCallback calls[64]={0};size_t count=0;
        for(uint64_t address=first;address<second;address+=8) {
            uint8_t *slot=jn_prepared_memory(cpu,address,8,0);uint64_t target=0;if(!slot)return 0;memcpy(&target,slot,8);
            if(target)calls[count++].target=target;
        }
        cpu->reg[0]=0;
        return !count || jn_prepared_queue_callbacks(cpu,calls,count,!strcmp(name,"_initterm_e"));
    }
    if(!strcmp(name,"_crt_atexit")) { if(state->exit_count==64 || !first)return 0;state->exit_callbacks[state->exit_count++]=first;cpu->reg[0]=0;return 1; }
    if(!strcmp(name,"_cexit")) {
        JNPreparedCallback calls[64]={0};size_t count=state->exit_count;
        for(size_t index=0;index<count;index++)calls[index].target=state->exit_callbacks[count-index-1];
        state->exit_count=0;return !count || jn_prepared_queue_callbacks(cpu,calls,count,0);
    }
    if(!strcmp(name,"__acrt_iob_func")) { if(first>2)return 0;cpu->reg[0]=HEAP_BASE+512+first*256;return 1; }
    if(!strcmp(name,"_fileno")) {
        for(unsigned index=0;index<3;index++)if(first==HEAP_BASE+512+index*256) { cpu->reg[0]=index;return 1; }
        return 0;
    }
    if(!strcmp(name,"_setmode")) {
        uint32_t mode=(uint32_t)second;
        if(first>2 || (mode!=0x4000 && mode!=0x8000 && mode!=0x10000 && mode!=0x20000 && mode!=0x40000))return 0;
        cpu->reg[0]=state->file_modes[first];state->file_modes[first]=mode;return 1;
    }
    if(!strcmp(name,"setvbuf") || !strcmp(name,"fflush")) {
        if(first && first!=HEAP_BASE+512 && first!=HEAP_BASE+768 && first!=HEAP_BASE+1024)return 0;
        if(!strcmp(name,"setvbuf") && (second || (third!=0 && third!=4 && third!=64)))return 0;
        cpu->reg[0]=0;return 1;
    }
    if(!strcmp(name,"malloc") || !strcmp(name,"calloc")) {
        if(!strcmp(name,"calloc") && second && first>SIZE_MAX/second) { cpu->reg[0]=0;return 1; }
        size_t bytes=(size_t)(!strcmp(name,"calloc") ? first*second : first);
        cpu->reg[0]=allocate(state,bytes,ALLOCATION_CRT);
        if(cpu->reg[0] && !strcmp(name,"calloc"))memset(state->heap+(cpu->reg[0]-HEAP_BASE),0,bytes);
        return 1;
    }
    if(!strcmp(name,"_aligned_malloc")) {
        if(!second || (second&(second-1)) || second>65536)return 0;
        cpu->reg[0]=allocate_aligned(state,(size_t)first,second<16 ? 16 : (size_t)second,ALLOCATION_CRT);return 1;
    }
    if(!strcmp(name,"free") || !strcmp(name,"_aligned_free"))return release(state,first,ALLOCATION_CRT);
    if(!strcmp(name,"realloc")) {
        if(!first) { cpu->reg[0]=allocate(state,(size_t)second,ALLOCATION_CRT);return 1; }
        Allocation *old=find_allocation(state,first,ALLOCATION_CRT);
        if(!old)return 0;
        if(!second) { old->active=0;cpu->reg[0]=0;return 1; }
        cpu->reg[0]=resize_allocation(state,old,(size_t)second,0);
        return 1;
    }
    if(!strcmp(name,"memcpy") || !strcmp(name,"memmove")) {
        if(third>HEAP_BYTES)return 0;
        if(!third) { cpu->reg[0]=first;return 1; }
        uint8_t *destination=jn_prepared_memory(cpu,first,(size_t)third,1),*source=jn_prepared_memory(cpu,second,(size_t)third,0);
        if(!destination || !source)return 0;
        memmove(destination,source,(size_t)third);cpu->reg[0]=first;return 1;
    }
    if(!strcmp(name,"strlen")) { size_t length=0;if(!bounded_string(cpu,first,HEAP_BYTES,&length))return 0;cpu->reg[0]=length;return 1; }
    if(!strcmp(name,"wcslen")) {
        for(size_t index=0;index<HEAP_BYTES/2;index++) {
            uint8_t *cell=jn_prepared_memory(cpu,first+index*2,2,0);uint16_t value=0;if(!cell)return 0;memcpy(&value,cell,2);
            if(!value) { cpu->reg[0]=index;return 1; }
        }
        return 0;
    }
    if(!strcmp(name,"memset") || !strcmp(name,"memchr") || !strcmp(name,"memcmp")) {
        if(third>HEAP_BYTES)return 0;
        int fill=!strcmp(name,"memset"),compare=!strcmp(name,"memcmp");
        if(!third) { cpu->reg[0]=fill ? first : 0;return 1; }
        uint8_t *left=jn_prepared_memory(cpu,first,(size_t)third,fill);if(!left)return 0;
        if(fill) { memset(left,(uint8_t)second,(size_t)third);cpu->reg[0]=first; }
        else if(compare) {
            uint8_t *right=jn_prepared_memory(cpu,second,(size_t)third,0);if(!right)return 0;
            cpu->reg[0]=(uint32_t)memcmp(left,right,(size_t)third);
        } else { uint8_t *found=memchr(left,(uint8_t)second,(size_t)third);cpu->reg[0]=found ? first+(uint64_t)(found-left) : 0; }
        return 1;
    }
    if(!strcmp(name,"rand_s")) {
        uint8_t *output=jn_prepared_memory(cpu,first,4,1);if(!output)return 0;
        arc4random_buf(output,4);cpu->reg[0]=0;return 1;
    }
    if(!strcmp(name,"strncmp")) {
        if(third>HEAP_BYTES)return 0;
        int result=0;
        for(size_t index=0;index<(size_t)third;index++) {
            uint8_t *left=jn_prepared_memory(cpu,first+index,1,0),*right=jn_prepared_memory(cpu,second+index,1,0);
            if(!left || !right)return 0;
            result=(int)*left-(int)*right;if(result || !*left)break;
        }
        cpu->reg[0]=(uint32_t)result;return 1;
    }
    if(!strcmp(name,"signal")) { if(first>=32)return 0;cpu->reg[0]=state->signals[first];state->signals[first]=second;return 1; }
    return 0;
}
/* Serialized guest model. Grow only private host metadata, never guest memory.
 * Existing entries remain intact if allocation fails. No host pointer is exposed. */
static int grow_critical_registry(JNPreparedWin32 *state) {
    size_t current=state->critical_capacity;
    if(!state->modern_critical_sections || current>=UINT_MAX || current>SIZE_MAX/2)return 0;
    size_t capacity=current*2;
    if(capacity>UINT_MAX)capacity=UINT_MAX;
    if(capacity<=current || capacity>SIZE_MAX/sizeof(*state->critical))return 0;
    CriticalSection *next=calloc(capacity,sizeof(*next));if(!next)return 0;
    memcpy(next,state->critical,current*sizeof(*next));
    if(state->critical!=state->critical_inline)free(state->critical);
    state->critical=next;state->critical_capacity=capacity;return 1;
}

JNPreparedWin32 *jn_prepared_win32_create(void) {
    JNPreparedWin32 *state=calloc(1,sizeof(*state));if(!state)return NULL;
    atomic_init(&state->file_apis_ansi,1); /* Windows non-console file API default. */
    state->critical=state->critical_inline;state->critical_capacity=64;
    if(!initialize_kernel32(state)) { free(state);return NULL; }
    state->heap=calloc(1,HEAP_BYTES);if(!state->heap) { free(state);return NULL; }
    state->gdi=jn_prepared_gdi_create();if(!state->gdi) { free(state->heap);free(state);return NULL; }
    /* This private guest volume permits link creation, never physical host
     * privilege escalation. Product owners replace it with a sealed catalog. */
    state->files=jn_prepared_files_create(NULL,1,0);
    if(!state->files || jn_prepared_files_seal(state->files)) { jn_prepared_win32_destroy(state);return NULL; }
    state->files->owner=state;
    do { arc4random_buf(&state->pointer_secret,sizeof(state->pointer_secret)); }while(!state->pointer_secret);
    state->heap_end=4096;state->locale_mode=1;
    uint32_t argc=1,mode=0x4000;uint64_t value=HEAP_BASE+128;
    memcpy(state->heap,&argc,4);memcpy(state->heap+16,&value,8);
    value=HEAP_BASE+256;memcpy(state->heap+32,&value,8);memcpy(state->heap+128,&value,8);
    value=HEAP_BASE+160;memcpy(state->heap+48,&value,8);memcpy(state->heap+64,&mode,4);
    for(unsigned index=0;index<3;index++)state->file_modes[index]=0x4000;
    if(!jn_prepared_win32_program(state,"tetris.exe")) { jn_prepared_win32_destroy(state);return NULL; }
    return state;
}
int jn_prepared_win32_configure_command_line(JNPreparedWin32 *state,const char *line) {
    if(!state || !line || state->process_id)return 0;
    char snapshot[COMMAND_LINE_BYTES];size_t count=0;
    for(;;) {
        unsigned byte=(unsigned char)line[count];
        if(count==sizeof(snapshot)-1 && byte)return 0;
        if(byte && byte!=9 && (byte<32 || byte>126))return 0;
        snapshot[count++]=(char)byte;if(!byte)break;
    }
    /* Take a full snapshot before writing: an owner may select an existing
     * pre-launch buffer as its source. Failed selection changes nothing. */
    memset(state->heap+COMMAND_LINE_OFFSET,0,COMMAND_LINE_BYTES);
    memcpy(state->heap+COMMAND_LINE_OFFSET,snapshot,count);
    memset(state->command_line_wide,0,sizeof(state->command_line_wide));
    for(size_t i=0;i<count;i++)state->command_line_wide[i]=(unsigned char)snapshot[i];
    state->command_line_words=count;
    state->command_line_configured=1;return 1;
}
int jn_prepared_win32_configure_module_path(JNPreparedWin32 *state,const char *path) {
    if(!state || !path || state->process_id)return 0;
    char snapshot[JN_FILES_PATH_BYTES];size_t count=0;
    for(;;) {
        unsigned byte=(unsigned char)path[count];
        if(count==sizeof(snapshot)-1 && byte)return 0;
        if(byte && (byte<32 || byte>126 || strchr("/\"<>|?*",(int)byte)))return 0;
        snapshot[count++]=(char)byte;if(!byte)break;
    }
    if(count<5 || (snapshot[0]!='C' && snapshot[0]!='c') || snapshot[1]!=':' || snapshot[2]!='\\')return 0;
    size_t component=3;
    for(size_t i=3;i<count;i++) {
        if(snapshot[i]==':')return 0;
        if(!snapshot[i] || snapshot[i]=='\\') {
            size_t length=i-component;
            if(!length || snapshot[i-1]=='.' || snapshot[i-1]==' ')return 0;
            if(!snapshot[i] && !same_name(snapshot+component,(const char *)state->heap+256))return 0;
            component=i+1;
        }
    }
    /* Snapshot first so aliases and every rejected selection are atomic. */
    memset(state->primary_module_path,0,sizeof(state->primary_module_path));
    memcpy(state->primary_module_path,snapshot,count);return 1;
}
static unsigned environment_fold(unsigned unit) {
    return unit>='a' && unit<='z' ? unit-('a'-'A'):unit;
}
int jn_prepared_win32_configure_ansi_code_page(JNPreparedWin32 *state,uint32_t page) {
    if(!state || state->process_id || page!=1252)return 0;
    state->ansi_code_page=page;return 1;
}
int jn_prepared_win32_configure_heap_word_reads(JNPreparedWin32 *state,unsigned enabled) {
    if(!state || state->process_id || enabled>1)return 0;
    state->heap_word_reads=(int)enabled;return 1;
}
int jn_prepared_win32_configure_environment(JNPreparedWin32 *state,const uint16_t *block,size_t units) {
    if(!state || !block || state->process_id || units<2 || units>JN_PREPARED_ENVIRONMENT_UNITS)return 0;
    uint16_t snapshot[JN_PREPARED_ENVIRONMENT_UNITS];
    memcpy(snapshot,block,units*sizeof(uint16_t));
    if(snapshot[units-1] || snapshot[units-2])return 0;
    if(!snapshot[0]) {
        if(units!=2)return 0;
    }else {
        size_t cursor=0,previous=0,previous_name=0;
        while(cursor<units-1) {
            size_t start=cursor;
            /* Narrow names deliberately: this is not a guessed Unicode sort
             * or hidden '=C:' current-directory alias implementation. */
            while(cursor<units-1 && snapshot[cursor] && snapshot[cursor]!='=') {
                unsigned unit=snapshot[cursor++];if(unit<32 || unit>126)return 0;
            }
            size_t name=cursor-start;
            if(!name || cursor>=units-1 || snapshot[cursor++]!='=')return 0;
            if(previous_name) {
                size_t i=0;
                while(i<name && i<previous_name && environment_fold(snapshot[previous+i])==environment_fold(snapshot[start+i]))i++;
                if(i==name || (i<previous_name && environment_fold(snapshot[previous+i])>environment_fold(snapshot[start+i])))return 0;
            }
            while(cursor<units-1 && snapshot[cursor]) {
                unsigned unit=snapshot[cursor++];
                if(unit>=0xd800 && unit<=0xdbff) {
                    if(cursor>=units-1 || snapshot[cursor]<0xdc00 || snapshot[cursor]>0xdfff)return 0;
                    cursor++;
                }else if(unit>=0xdc00 && unit<=0xdfff)return 0;
            }
            if(cursor>=units-1 || snapshot[cursor++])return 0;
            previous=start;previous_name=name;
        }
        if(cursor!=units-1)return 0;
    }
    /* Validation and alias-safe snapshot complete before any state changes. */
    memset(state->environment,0,sizeof(state->environment));
    memcpy(state->environment,snapshot,units*sizeof(uint16_t));
    state->environment_units=units;return 1;
}
int jn_prepared_win32_program(JNPreparedWin32 *state,const char *name) {
    if(!state || !name)return 0;
    size_t length=0;
    while(name[length]) { if(length>=100 || (unsigned char)name[length]<32 || (unsigned char)name[length]>126)return 0;length++; }
    if(!length)return 0;
    memset(state->heap+256,0,104);memcpy(state->heap+256,name,length);
    memset(state->heap+1536,0,202);
    for(size_t index=0;index<length;index++)state->heap[1536+index*2]=(uint8_t)name[index];
    uint64_t value=HEAP_BASE+192;memcpy(state->heap+96,&value,8);
    value=HEAP_BASE+1536;memcpy(state->heap+112,&value,8);memcpy(state->heap+192,&value,8);
    return 1;
}
int jn_prepared_win32_install_files(JNPreparedWin32 *state,JNPreparedFiles *files) {
    if(!state || state->process_id || state->dll_search.configured || !jn_prepared_files_sealed(files) || files->owner)return 0;
    state->files->owner=NULL;jn_prepared_files_destroy(state->files);
    state->files=files;files->owner=state;return 1;
}
JNPreparedFiles *jn_prepared_win32_files(JNPreparedWin32 *state) { return state ? state->files:NULL; }
int jn_prepared_win32_install_registry(JNPreparedWin32 *state,JNPreparedRegistry *registry) {
    if(!state || state->process_id || state->registry || !registry || !registry->sealed || registry->owner)return 0;
    state->registry=registry;registry->owner=state;return 1;
}
void jn_prepared_win32_destroy(JNPreparedWin32 *state) {
    if(state) {
        if(state->files) { state->files->owner=NULL;jn_prepared_files_destroy(state->files); }
        if(state->registry) { state->registry->owner=NULL;jn_prepared_registry_destroy(state->registry); }
        if(state->critical!=state->critical_inline)free(state->critical);
        jn_prepared_gdi_destroy(state->gdi);free(state->heap);free(state);
    }
}
JNPreparedBackend jn_prepared_win32_backend(JNPreparedWin32 *state) { JNPreparedBackend backend={state,memory,accepts,invoke};return backend; }
static int worker_accepts(void *opaque,uint64_t token) {
    (void)opaque;const JNPreparedImport *entry=identify(token);if(!entry || strcmp(entry->library,"kernel32.dll"))return 0;
    const char *names[]={"TlsAlloc","TlsFree","TlsGetValue","TlsSetValue","FlsAlloc","FlsFree","FlsGetValue","FlsSetValue",
        "GetCurrentThreadId","GetCurrentProcessId","GetLastError","SetLastError","GetACP","IsValidCodePage","FlushProcessWriteBuffers","FreeLibraryWhenCallbackReturns",
        "GetModuleHandleW","GetProcAddress","GetCurrentProcessorNumber",
        "AreFileApisANSI","SetFileApisToANSI","SetFileApisToOEM",NULL};
    for(unsigned i=0;names[i];i++)if(!strcmp(entry->name,names[i]))return 1;
    return 0;
}
static int worker_invoke(void *opaque,JNPreparedCPU *cpu,uint64_t token) {
    JNPreparedWin32 *state=opaque;
    if(!worker_accepts(opaque,token) || state->process_id!=jn_prepared_process_id(cpu) ||
       !find_thread_values(state,jn_prepared_thread_id(cpu),0))return 0;
    return invoke(opaque,cpu,token);
}
int jn_prepared_win32_worker_services(JNPreparedWin32 *state,JNPreparedWorkerServices *output) {
    if(!state || !output)return 0;
    JNPreparedWorkerServices services={0};services.backend=(JNPreparedBackend){state,memory,worker_accepts,worker_invoke};
    services.ranges[0].base=HEAP_BASE;services.ranges[0].bytes=HEAP_BYTES;
    services.ranges[1].base=JN_PREPARED_KERNEL32_BASE;services.ranges[1].bytes=JN_PREPARED_KERNEL32_BYTES;services.range_count=2;
    services.reserve=reserve_worker_values;services.release=release_worker_values;*output=services;return 1;
}
unsigned jn_prepared_win32_critical_count(const JNPreparedWin32 *state) { return state ? state->critical_count : 0; }
void jn_prepared_win32_hooks(JNPreparedWin32 *state,const JNPreparedGDIHooks *hooks) { if(state)jn_prepared_gdi_hooks(state->gdi,hooks); }
int jn_prepared_win32_key(JNPreparedWin32 *state,unsigned key) { return state && jn_prepared_gdi_key(state->gdi,key); }
int jn_prepared_win32_key_state(JNPreparedWin32 *state,unsigned key,int down) { return state && jn_prepared_gdi_key_state(state->gdi,key,down); }
int jn_prepared_win32_close(JNPreparedWin32 *state) { return state && jn_prepared_gdi_close(state->gdi); }
unsigned jn_prepared_win32_frames(const JNPreparedWin32 *state) { return state ? jn_prepared_gdi_frames(state->gdi) : 0; }
