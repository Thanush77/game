/* Version 2 Mac bakery experiment. OWNED STATIC FIXTURES ONLY.
 * Adds typed local-goto ownership handoff and separate return-validation tokens.
 * No native artifact, loader, GTA or phone admission is supplied.
 * This is not native-artifact/receipt admission, dlopen support or a GTA API.
 * A staged frozen runtime includes this header; root/frozen sources stay intact.
 * Effect handlers are trusted, statically linked native fixture functions. They
 * execute ONE instruction's effects, without budget/guard/account calls. The
 * wrapper supplies those checks. No module or runtime object may be unloaded. */
#ifndef JSNOW_PREPARED_MAC_PREPARATION_V2_H
#define JSNOW_PREPARED_MAC_PREPARATION_V2_H
#include "PreparedPE.h"
#include "PreparedMacPreparationV2Binding.h"
#if !defined(__APPLE__)
#error "The Mac preparation experiment is owned macOS development code only"
#else
#include <TargetConditionals.h>
#if !TARGET_OS_OSX
#error "The Mac preparation experiment is not an iPhone runtime feature"
#endif
#endif

#define JN_MAC_PREPARATION_ABI 2U
#define JN_MAC_PREPARATION_UNSUPPORTED 1U
#define JN_MAC_PREPARATION_DIRECT_CALL 2U
#define JN_MAC_PREPARATION_MODULES 16U
#define JN_MAC_PREPARATION_INSTRUCTIONS 131072U
#define JN_MAC_PREPARATION_MODULE_INSTRUCTIONS 4096U

typedef struct {
    uint64_t address;
    unsigned length,flags;
    uint8_t expected[15];
    int (*effect)(JNPreparedCPU *);
} JNPreparedMacPreparationInstruction;
typedef struct {
    unsigned version,cpu_bytes;
    const char *runtime_binding,*input_sha256,*fixture_source_sha256;
    const JNPreparedMacPreparationInstruction *root;
    size_t root_count;
    /* Absolute CLOCK_MONOTONIC deadlines, fixed once before any execution.
     * Compilation/qualification waits count. No active-time subtraction. */
    uint64_t started_ns,native_deadline_ns,process_deadline_ns;
    uint64_t maximum_native_instructions,anchor_address,post_anchor_allowance;
} JNPreparedMacPreparationConfig;
typedef struct {
    unsigned version,cpu_bytes;
    const char *runtime_binding,*input_sha256,*fixture_source_sha256;
    const JNPreparedMacPreparationInstruction *instructions;
    size_t instruction_count;
    const uint64_t *return_sites;
    size_t return_count;
} JNPreparedMacPreparationModule;
typedef struct JNPreparedMacPreparationState JNPreparedMacPreparationState;

/* These intentionally named APIs accept static OWNED fixture pointers only.
 * Source tags bind the staged fixture, not an independently qualified artifact.
 * They must not be promoted to a production admission API by changing a flag. */
int jn_prepared_mac_preparation_configure_owned(JNPreparedSession *,const JNPreparedMacPreparationConfig *);
int jn_prepared_mac_preparation_install_static_owned(JNPreparedSession *,const JNPreparedMacPreparationModule *);
/* Owned comparison baseline only: install all static bodies BEFORE entry.
 * Requires zero native/API totals and OK; never resumes an existing stop. */
int jn_prepared_mac_preparation_install_static_baseline_owned(JNPreparedSession *,const JNPreparedMacPreparationModule *);
int jn_prepared_mac_preparation_paused(JNPreparedSession *,uint64_t *);
/* Diagnostic owned-fixture catalog inspection: returns copies, never pointers. */
int jn_prepared_mac_preparation_catalog_owned(JNPreparedSession *,
    JNPreparedMacPreparationInstruction *,size_t,size_t *,uint64_t *,size_t,size_t *,unsigned *);
int jn_prepared_mac_preparation_budget(JNPreparedCPU *,unsigned);

/* Staged core integration only. The original root program remains the fallback.
 * Same-image module yields are consumed by this wrapper, never by image-loader
 * transfer handling in session_step. */
int jn_prepared_mac_preparation_execute(JNPreparedCPU *);
int jn_prepared_mac_preparation_contains(JNPreparedCPU *,uint64_t,int);
int jn_prepared_mac_preparation_transfer(JNPreparedCPU *);
void jn_prepared_mac_preparation_dispose(JNPreparedMacPreparationState *);
#endif
