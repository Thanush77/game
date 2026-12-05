#ifndef JSNOW_STARTUP_OBSERVER_H
#define JSNOW_STARTUP_OBSERVER_H
#include "PreparedPE.h"
#define JN_STARTUP_API_LIMIT 1024U
#define JN_STARTUP_WINDOW_BYTES 384U
#define JN_STARTUP_STRING_BYTES 256U
typedef struct {
    uint64_t address;
    unsigned bytes,readable;
    uint8_t data[JN_STARTUP_WINDOW_BYTES];
} JNStartupWindow;
typedef struct {
    uint64_t address;
    unsigned unit_bytes,bytes,terminated,inaccessible,truncated,is_null,is_ordinal;
    uint8_t data[JN_STARTUP_STRING_BYTES];
} JNStartupString;
typedef struct {
    uint64_t address,value;
    unsigned readable,overflow;
} JNStartupStackSlot;
typedef struct {
    const JNPreparedImport *entry;
    uint64_t ip,target,stack_pointer,arguments[4],rax_before,rax_after;
    /* Diagnostic correlation to an earlier observed, handled GetProcAddress.
     * Not an independent export-image validation or DLL lifetime oracle. */
    char resolved_name[JN_STARTUP_STRING_BYTES];
    uint64_t resolved_module;
    unsigned resolved_lookup_call,resolved_ambiguous;
    JNStartupStackSlot stack_slots[2];
    uint32_t error_before,error_after;
    unsigned error_before_readable,error_after_readable;
    int handled;
    unsigned invocation_withheld;
    JNStartupString input_string;
    JNStartupWindow before,after;
} JNStartupAPICall;
typedef struct {
    JNPreparedBackend backend;
    JNPreparedCPU *cpu;
    uint64_t watch_address;
    JNStartupAPICall calls[JN_STARTUP_API_LIMIT];
    unsigned count,truncated;
    /* Diagnostic admission barrier, not a missing-service verdict. The caller
     * explicitly opts in before running an unqualified named-module lookup. */
    unsigned stop_before_named_module;
} JNStartupObserver;
typedef struct {
    uint32_t flags;
    JNStartupWindow stack,probes[8];
} JNStartupMemory;
JNPreparedBackend jn_startup_observer_backend(JNStartupObserver *,JNPreparedBackend);
void jn_startup_observer_memory(JNStartupObserver *,const JNPreparedGuestSnapshot *,JNStartupMemory *);
void jn_startup_observer_print_memory(const JNStartupMemory *);
void jn_startup_observer_print_calls(const JNStartupObserver *);
void jn_startup_observer_stop_at(uint64_t);
int jn_startup_observer_target_reached(void);
int jn_startup_observed_budget(JNPreparedCPU *,unsigned);
#endif
